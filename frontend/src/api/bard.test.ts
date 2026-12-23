import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { createMemoryHistory } from 'vue-router'
import page from '../../index.html?raw'
import { NAV } from '../app.config'
import { createAppRouter, sessionEnded } from '../router'
import { bardApi } from './bard'
import { PLAYGROUND_TOKEN } from './caller'

const PASSWORD = 'correct horse battery'
let tokens: { id: string; name: string; token: string }[]
let made = 0
const requests: { path: string; options: RequestInit }[] = []

AbortSignal.any ??= (signals) => signals[0] ?? new AbortController().signal

beforeEach(() => {
  tokens = []
  requests.length = 0
  sessionStorage.clear()
  vi.stubGlobal('fetch', async (path: string, options: RequestInit) => {
    requests.push({ path, options })
    const headers = options.headers as Record<string, string>
    const answer = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
    if (path === 'state') return answer({ needs_setup: false })
    if (path.startsWith('../api/')) {
      if (!tokens.some(({ token }) => token === headers['X-Internal-Token'])) return answer({ error: 'Invalid or missing token' }, 401)
      return path.endsWith('speak') ? answer({ error: 'too_long', message: 'The text is too long.' }, 400) : answer({ voices: ['af_heart'] })
    }
    if (headers['X-Admin-Password'] !== PASSWORD) return answer({ detail: 'Wrong password or setup code.' }, 401)
    if (path === 'tokens' && options.method === 'POST') {
      const token = { id: `t${++made}`, name: JSON.parse(String(options.body)).name, token: `bard_${made}` }
      tokens.push(token)
      return answer(token)
    }
    if (options.method === 'DELETE') tokens = tokens.filter(({ id }) => path !== `tokens/${id}`)
    return answer({ tokens, settings: [] })
  })
})
afterEach(() => vi.unstubAllGlobals())

test('a wrong password keeps the user signed out; a right one lasts for a reload', async () => {
  const ended = vi.fn()
  const api = bardApi(ended)
  await expect(api.signIn('wrong')).rejects.toThrow('Wrong password or setup code.')
  expect(await api.signedIn()).toBe(false)
  expect(ended).not.toHaveBeenCalled()
  await api.signIn(PASSWORD)
  expect(await bardApi(ended).signedIn()).toBe(true)
  await api.signOut()
  expect(await bardApi(ended).signedIn()).toBe(false)
})

test('a password that stopped working leads to login and back to the same page', async () => {
  sessionStorage.setItem('bard.admin', 'old password')
  const api = bardApi(() => sessionEnded(router))
  const router = createAppRouter(api, createMemoryHistory())
  await router.push('/tokens')
  await expect(api.listTokens()).rejects.toThrow('Wrong password')
  await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe('/login?next=/tokens'))
})

test('the playground makes one token, replaces a revoked one and removes it at sign-out', async () => {
  tokens = [{ id: 'left', name: PLAYGROUND_TOKEN, token: 'left' }, { id: 'armory', name: 'armory', token: 'keep' }]
  const ended = vi.fn()
  const api = bardApi(ended)
  await api.signIn(PASSWORD)
  await Promise.all([api.listVoices('ann'), api.listVoices('ann')])
  expect(tokens.map(({ name }) => name)).toEqual(['armory', PLAYGROUND_TOKEN])
  const first = tokens[1].id
  await api.revokeToken(first)
  expect(await api.listVoices('ann')).toEqual(['af_heart'])
  expect(tokens[1].id).not.toBe(first)
  const { options } = requests[requests.length - 1]
  expect(options.headers).toMatchObject({ 'X-Requester-Username': 'ann' })
  expect(options.headers).not.toHaveProperty('X-Admin-Password')
  await api.signOut()
  expect(tokens.map(({ id }) => id)).toEqual(['armory'])
  expect(ended).not.toHaveBeenCalled()
})

test('an error of the public API shows its text, not its code', async () => {
  const api = bardApi(() => {})
  await api.signIn(PASSWORD)
  await expect(api.speak('ann', { text: 'x' }, new AbortController().signal)).rejects.toThrow('The text is too long.')
})

test('every navigation item has a page, every icon a drawing', () => {
  const router = createAppRouter(bardApi(() => {}), createMemoryHistory())
  for (const { to } of NAV) expect(router.resolve(to).name, to).not.toBe('not-found')
  const sources = Object.values(import.meta.glob<string>('../**/*.vue', { query: '?raw', import: 'default', eager: true })).join('\n')
  const icons = [...NAV.map(({ icon }) => icon), ...[...sources.matchAll(/<Icon [^>]*(?<!:)\bname="([a-z-]+)"/g)].map(([, name]) => name)]
  for (const icon of icons) expect(page.includes(`id="i-${icon}"`), icon).toBe(true)
})
