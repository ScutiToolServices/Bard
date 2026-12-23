import type { Models, Provider, Slot, SlotChange } from '../api/api'

export const PROVIDERS: Record<Provider, string> = { localrouter: 'LocalRouter or compatible', openai: 'OpenAI' }
export const BUILTIN = 'Paradee, built in'

/** `builtin`, `api:<provider>` or `saved:<connection>`. */
export type Source = string
export interface SlotForm { source: Source; url: string; model: string; token: string; forget: boolean }

export const sourceOf = (slot: Slot): Source =>
  slot.connection ? `saved:${slot.connection}` : slot.mode === 'local' ? 'builtin' : `api:${slot.api}`

const after = (source: Source, prefix: string) => source.startsWith(prefix) ? source.slice(prefix.length) : undefined
/** Set only when the address is typed in the form. */
export const directApi = (source: Source) => after(source, 'api:') as Provider | undefined
export const savedName = (source: Source) => after(source, 'saved:')

export function sources({ slot, connections }: Models) {
  return [
    { value: 'builtin', label: BUILTIN },
    ...slot.apis.map((api) => ({ value: `api:${api}`, label: PROVIDERS[api], group: 1 })),
    ...connections.filter(({ api }) => slot.apis.includes(api)).map(({ name }) => ({ value: `saved:${name}`, label: `Saved: ${name}`, group: 2 })),
  ]
}

/** The API behind a source; nothing for the built-in model. */
export const apiOf = (source: Source, { connections }: Models): Provider | undefined =>
  directApi(source) ?? connections.find(({ name }) => name === savedName(source))?.api

/** OpenAI has an address of its own; every other server needs one. */
export const urlError = (url: string, api: Provider) =>
  /^https?:\/\/\S+$/i.test(url) || (!url && api === 'openai') ? '' : 'Enter an address that starts with http:// or https://.'

/** A typed token replaces the saved one, `forget` removes it, neither keeps it. */
export const tokenChange = (token: string, forget: boolean) => forget ? { token: '' } : token.trim() ? { token: token.trim() } : {}

/** The key of a saved connection stays with that connection, although the server would copy it to the job. */
const leaves = ({ slot }: Models) => slot.connection !== ''

export function slotChange(form: SlotForm, models: Models): SlotChange {
  const api = apiOf(form.source, models)
  const connection = savedName(form.source)
  const model = api === 'openai' ? { model: form.model.trim() } : {}
  if (connection !== undefined) return { connection, ...model }
  if (!api) return { url: '', ...(leaves(models) && { token: '' }) }
  return { url: form.url.trim(), api, ...model, ...tokenChange(form.token, form.forget || (leaves(models) && !form.token.trim())) }
}
