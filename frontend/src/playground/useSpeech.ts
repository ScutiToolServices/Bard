import { onBeforeUnmount, ref } from 'vue'
import { useApi } from '../api/api'
import type { Speech } from '../api/api'
import { ApiError } from '../api/http'
import { errorText } from '../lib/format'

export interface Take {
  id: number
  text: string
  state: 'waiting' | 'running' | 'done' | 'failed' | 'stopped'
  /** What went wrong. */
  message: string
  ms?: number
  answer?: Speech
  /** An object URL of the audio. */
  audio?: string
}

export const linesOf = (text: string) => text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean)

/** Sends texts one after the other and keeps what came back. The first failure stops the rest. */
export function useSpeech() {
  const api = useApi()
  const takes = ref<Take[]>([])
  const running = ref(false)
  let request: AbortController | undefined
  let last = 0

  function clear() {
    request?.abort()
    for (const { audio } of takes.value) if (audio) URL.revokeObjectURL(audio)
    takes.value = []
  }

  async function run(user: string, texts: string[], voice?: string) {
    if (running.value) return
    clear()
    const { signal } = request = new AbortController()
    running.value = true
    takes.value = texts.map((text) => ({ id: ++last, text, state: 'waiting', message: '' }))
    for (const take of takes.value) {
      if (signal.aborted) break
      take.state = 'running'
      let ok = false
      const started = performance.now()
      try {
        const answer = await api.speak(user, { text: take.text, ...(voice && { voice }) }, signal)
        const audio = await api.getAudio(user, answer.file_id, signal)
        signal.throwIfAborted()
        Object.assign(take, { state: 'done', answer, audio: URL.createObjectURL(audio) })
        ok = true
      } catch (error) {
        take.state = signal.aborted ? 'stopped' : 'failed'
        if (!signal.aborted) take.message = `${error instanceof ApiError && error.status ? `HTTP ${error.status} · ` : ''}${errorText(error)}`
      }
      take.ms = Math.round(performance.now() - started)
      if (!ok) break
    }
    for (const take of takes.value) if (take.state === 'waiting') take.state = 'stopped'
    running.value = false
  }

  onBeforeUnmount(clear)
  return { takes, running, run, stop: () => request?.abort() }
}
