import type { Setting } from '../api/api'

/** What the server gets for a typed value, or what is wrong with it. */
export function parseSetting({ kind, minimum, maximum }: Setting, text: string): { value: string | number } | { error: string } {
  const typed = text.trim()
  if (kind === 'text') return { value: typed }
  const value = Number(typed)
  const fits = typed !== '' && (kind === 'int' ? Number.isInteger(value) : Number.isFinite(value)) && value >= (minimum ?? -Infinity) && value <= (maximum ?? Infinity)
  if (fits) return { value }
  const range = minimum !== null && maximum !== null ? ` from ${minimum.toLocaleString()} to ${maximum.toLocaleString()}` : ''
  return { error: `Enter a ${kind === 'int' ? 'whole ' : ''}number${range}.` }
}
