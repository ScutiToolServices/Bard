import { inject } from 'vue'
import type { InjectionKey } from 'vue'

export interface Health { ready: boolean }

export interface Caller { user: string; calls: number; errors: number; avg_ms: number; last_at: number }
export interface Endpoint { label: string; method: string; path: string }
export interface Status {
  items: { label: string; value: string }[]
  usage: { uptime_s: number; calls: number; errors: number; avg_ms: number; users: Caller[] }
  connect: { host: string; port: number; paths: Endpoint[] }
}

/** The API a server speaks. */
export type Provider = 'localrouter' | 'openai'
/** Where a job runs. `connection` names a saved connection, or is empty. */
export interface Slot {
  key: string
  label: string
  apis: Provider[]
  api: Provider
  model: string
  mode: 'local' | 'remote'
  url: string
  token_set: boolean
  connection: string
}
export interface Connection { name: string; url: string; api: Provider; token_set: boolean; used_by: string[] }
export interface Models { slot: Slot; connections: Connection[] }
/** A token that is left out stays saved; an empty one is removed. */
export type SlotChange = { connection: string; model?: string } | { url: string; api?: Provider; model?: string; token?: string }
export interface ConnectionChange { url: string; api: Provider; token?: string }

export interface Setting {
  key: string
  label: string
  kind: 'int' | 'float' | 'bool' | 'text'
  value: string | number | boolean
  source: 'saved' | 'environment' | 'default'
  restart: boolean
  help: string
  minimum: number | null
  maximum: number | null
}

export interface Token {
  id: string
  name: string
  /** Unix seconds, as the other times. */
  created: number
  last_used: number | null
  /** Calls per minute. */
  rate?: number
  expires?: number
}
export interface TokenFields { name: string; rate?: number; expires_days?: number }

export interface SpeechFields { text: string; voice?: string }
export interface Speech { file_id: string; duration_s: number; voice: string }

export interface Api {
  signedIn(): Promise<boolean>
  /** No password is set yet: the app opens its first-run page. */
  needsSetup(): Promise<boolean>
  setUp(code: string, password: string): Promise<void>
  signIn(password: string): Promise<void>
  signOut(): Promise<void>
  getHealth(): Promise<Health>
  getStatus(): Promise<Status>
  getModels(): Promise<Models>
  /** Answers when the whole download ended, with a text for the user. */
  download(): Promise<string>
  saveSlot(key: string, change: SlotChange): Promise<Models>
  testSlot(key: string, change: SlotChange): Promise<{ ok: boolean; message: string }>
  saveConnection(name: string, change: ConnectionChange): Promise<Models>
  deleteConnection(name: string): Promise<Models>
  getSettings(): Promise<Setting[]>
  /** `null` goes back to the starting value. Answers with all settings as they are now. */
  saveSettings(values: Record<string, string | number | null>): Promise<Setting[]>
  listTokens(): Promise<Token[]>
  /** `token` comes only now; the server keeps no readable copy. */
  createToken(fields: TokenFields): Promise<Token & { token: string }>
  revokeToken(id: string): Promise<void>
  /** The three below are the public API, called as any program would, for `user`. */
  listVoices(user: string): Promise<string[]>
  speak(user: string, fields: SpeechFields, signal: AbortSignal): Promise<Speech>
  getAudio(user: string, file: string, signal: AbortSignal): Promise<Blob>
}

export const apiKey: InjectionKey<Api> = Symbol('api')
export const useApi = () => inject(apiKey)!
