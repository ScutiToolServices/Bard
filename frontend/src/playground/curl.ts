import type { SpeechFields } from '../api/api'

const quote = (value: string) => `'${value.replace(/'/g, "'\\''")}'`

/** The same two requests for a terminal. The token stays a placeholder. */
export function curlOf(root: string, user: string, fields: SpeechFields): string {
  const headers = [`-H ${quote('X-Internal-Token: <TOKEN>')}`, `-H ${quote(`X-Requester-Username: ${user}`)}`]
  return [
    [`curl -X POST ${quote(`${root}/api/speak`)}`, ...headers, `-H ${quote('Content-Type: application/json')}`, `--data-raw ${quote(JSON.stringify(fields))}`],
    [`curl ${quote(`${root}/api/files/<file_id>`)}`, ...headers, '-o speech.mp3'],
  ].map((parts) => parts.join(' \\\n  ')).join('\n\n')
}
