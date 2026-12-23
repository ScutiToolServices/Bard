import { APP } from '../app.config'
import type { Api, Connection, Models, Setting, Slot, Speech, Status, Token } from './api'
import { PlaygroundCaller } from './caller'
import { HttpClient } from './http'
import type { RequestOptions } from './http'

const SAVED = `${APP.key}.admin`
const LEAVE_MS = 3000

/** The admin API, and the public API for the playground. The password lasts as long as the browser tab. */
export function bardApi(onSessionEnd: () => void): Api {
  let password = sessionStorage.getItem(SAVED) ?? ''
  let session = new AbortController()
  const admin = (): Record<string, string> => password ? { 'X-Admin-Password': password } : {}
  // Relative to `/admin/`, also below a proxy path.
  const http = new HttpClient({
    base: '',
    headers: admin,
    onSessionEnd() {
      if (!password) return
      end()
      onSessionEnd()
    },
  })
  // A refused caller token says nothing about the admin session.
  const open = new HttpClient({ base: '../', headers: () => ({}), onSessionEnd() {} })

  function end() {
    void caller.drop()
    password = ''
    sessionStorage.removeItem(SAVED)
    session.abort()
    session = new AbortController()
  }
  /** Signing out also stops what still runs. */
  const during = (options: RequestOptions): RequestOptions =>
    ({ ...options, signal: options.signal ? AbortSignal.any([options.signal, session.signal]) : session.signal })
  const send = <T = void>(path: string, options: RequestOptions = {}) => http.request<T>(path, during(options))
  const listTokens = async () => (await send<{ tokens: Token[] }>('tokens')).tokens
  const createToken: Api['createToken'] = (fields) => send('tokens', { method: 'POST', body: fields })
  const tokenPath = (id: string) => `tokens/${encodeURIComponent(id)}`

  const caller = new PlaygroundCaller({
    list: listTokens,
    create: createToken,
    revoke: (id) => fetch(tokenPath(id), { method: 'DELETE', headers: admin(), keepalive: true, signal: AbortSignal.timeout(LEAVE_MS) }),
  })
  window.addEventListener('pagehide', () => void caller.drop())
  const call = <T>(user: string, path: string, options: RequestOptions = {}) => caller.run((token) =>
    open.request<T>(path, during({ ...options, headers: { 'X-Internal-Token': token, 'X-Requester-Username': user } })))

  async function signIn(candidate: string) {
    password = candidate
    try {
      await send('settings', { signIn: true })
      sessionStorage.setItem(SAVED, candidate)
    } catch (error) {
      password = ''
      throw error
    }
  }
  const models = ({ backends, connections }: { backends: Slot[]; connections: Connection[] }): Models => ({ slot: backends[0], connections })
  const slot = (key: string) => `backends/${encodeURIComponent(key)}`
  const connection = (name: string) => `connections/${encodeURIComponent(name)}`

  return {
    signedIn: async () => password !== '',
    needsSetup: async () => (await send<{ needs_setup: boolean }>('state')).needs_setup,
    async setUp(code, candidate) {
      await send('setup', { method: 'POST', body: { code, password: candidate }, signIn: true })
      await signIn(candidate)
    },
    signIn,
    async signOut() {
      await caller.drop() // needs the password
      end()
    },
    getHealth: () => open.request('health', during({})),
    getStatus: () => send<Status>('status'),
    getModels: async () => models(await send('backends')),
    download: async () => (await send<{ message: string }>('download', { method: 'POST', slow: true })).message,
    saveSlot: async (key, change) => models(await send(slot(key), { method: 'PUT', body: change })),
    testSlot: (key, change) => send(`${slot(key)}/test`, { method: 'POST', body: change }),
    saveConnection: async (name, change) => models(await send(connection(name), { method: 'PUT', body: change })),
    deleteConnection: async (name) => models(await send(connection(name), { method: 'DELETE' })),
    getSettings: async () => (await send<{ settings: Setting[] }>('settings')).settings,
    saveSettings: async (values) => (await send<{ settings: Setting[] }>('settings', { method: 'PUT', body: { values } })).settings,
    listTokens,
    createToken,
    revokeToken: (id) => send(tokenPath(id), { method: 'DELETE' }),
    listVoices: async (user) => (await call<{ voices: string[] }>(user, 'api/voices')).voices,
    speak: (user, fields, signal) => call<Speech>(user, 'api/speak', { method: 'POST', body: fields, slow: true, signal }),
    getAudio: (user, file, signal) => call<Blob>(user, `api/files/${encodeURIComponent(file)}`, { blob: true, signal }),
  }
}
