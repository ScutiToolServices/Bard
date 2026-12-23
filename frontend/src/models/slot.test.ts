import { expect, test } from 'vitest'
import type { Models } from '../api/api'
import { slotChange, sourceOf, sources, urlError } from './slot'

const models: Models = {
  slot: { key: 'speech', label: 'Speech', apis: ['localrouter', 'openai'], api: 'localrouter', model: '', mode: 'local', url: '', token_set: false, connection: '' },
  connections: [
    { name: 'Home', url: 'http://home', api: 'localrouter', token_set: true, used_by: [] },
    { name: 'Cloud', url: 'https://api.openai.com', api: 'openai', token_set: true, used_by: [] },
  ],
}
const form = { source: 'builtin', url: ' http://a:1 ', model: ' tts ', token: '', forget: false }

test('a slot opens on the source it uses', () => {
  expect(sourceOf(models.slot)).toBe('builtin')
  expect(sourceOf({ ...models.slot, mode: 'remote', api: 'openai' })).toBe('api:openai')
  expect(sourceOf({ ...models.slot, mode: 'remote', connection: 'Home' })).toBe('saved:Home')
  expect(sources(models).map(({ value }) => value)).toEqual(['builtin', 'api:localrouter', 'api:openai', 'saved:Home', 'saved:Cloud'])
})

test('each source sends only its own fields', () => {
  expect(slotChange(form, models)).toEqual({ url: '' })
  expect(slotChange({ ...form, source: 'api:localrouter' }, models)).toEqual({ url: 'http://a:1', api: 'localrouter' })
  expect(slotChange({ ...form, source: 'saved:Home' }, models)).toEqual({ connection: 'Home' })
  expect(slotChange({ ...form, source: 'saved:Cloud' }, models)).toEqual({ connection: 'Cloud', model: 'tts' })
})

test('a key stays unless it is replaced or removed', () => {
  const openai = { ...form, source: 'api:openai' }
  expect(slotChange(openai, models)).not.toHaveProperty('token')
  expect(slotChange({ ...openai, token: ' k ' }, models)).toMatchObject({ token: 'k', model: 'tts' })
  expect(slotChange({ ...openai, forget: true }, models)).toMatchObject({ token: '' })
})

test('the key of a saved connection does not move to the job', () => {
  const connected = { ...models, slot: { ...models.slot, mode: 'remote' as const, connection: 'Home', token_set: true } }
  expect(slotChange(form, connected)).toEqual({ url: '', token: '' })
  expect(slotChange({ ...form, source: 'api:localrouter' }, connected)).toMatchObject({ token: '' })
  expect(slotChange({ ...form, source: 'api:localrouter', token: 'k' }, connected)).toMatchObject({ token: 'k' })
})

test('only OpenAI may leave the address empty', () => {
  expect(urlError('', 'openai')).toBe('')
  expect(urlError('', 'localrouter')).not.toBe('')
  expect(urlError('host:1', 'openai')).not.toBe('')
})
