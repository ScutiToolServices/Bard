import { expect, test } from 'vitest'
import { servicePort, serviceRoot } from '../lib/address'
import { parseSetting } from '../settings/parse'
import type { Setting } from '../api/api'
import { curlOf } from './curl'
import { linesOf } from './useSpeech'

test('the curl command quotes the text and never holds a token', () => {
  const command = curlOf('http://a:1', 'ann', { text: "it's $HOME" })
  expect(command).toContain(`--data-raw '{"text":"it'\\''s $HOME"}'`)
  expect(command).toContain('X-Internal-Token: <TOKEN>')
})

test('one request per line skips empty lines', () => {
  expect(linesOf('a\r\n\n  b ')).toEqual(['a', 'b'])
})

test('addresses keep a proxy path, but not the port of the proxy', () => {
  expect(serviceRoot('http://pc:29400/admin/#/connect')).toBe('http://pc:29400')
  expect(serviceRoot('http://hub:26500/s/bard/admin/#/connect')).toBe('http://hub:26500/s/bard')
  expect(servicePort(29400, 'http://pc:8000/admin/')).toBe('8000')
  expect(servicePort(29400, 'http://hub:26500/s/bard/admin/')).toBe('29400')
})

test('a setting is checked before it is sent', () => {
  const row = { kind: 'int', minimum: 1, maximum: 16 } as Setting
  expect(parseSetting(row, ' 4 ')).toEqual({ value: 4 })
  for (const text of ['', '0', '17', '1.5', 'x']) expect(parseSetting(row, text), text).toHaveProperty('error')
  expect(parseSetting({ ...row, kind: 'text' }, ' a ')).toEqual({ value: 'a' })
})
