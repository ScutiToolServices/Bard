<script setup lang="ts">
import { computed, nextTick, reactive, ref, useId, watch } from 'vue'
import { useApi } from '../api/api'
import { APP } from '../app.config'
import { serviceRoot } from '../lib/address'
import { useData } from '../lib/data'
import { usePoll } from '../lib/usePoll'
import { curlOf } from '../playground/curl'
import TakeRow from '../playground/TakeRow.vue'
import { linesOf, useSpeech } from '../playground/useSpeech'
import CodeBlock from '../ui/CodeBlock.vue'
import RetryButton from '../ui/RetryButton.vue'
import SelectMenu from '../ui/SelectMenu.vue'

const AUTOPLAY = `${APP.key}.autoplay`
const api = useApi()
const id = useId()
const form = reactive({ text: 'Hello from Bard.', voice: '', user: 'playground', perLine: false, autoplay: localStorage.getItem(AUTOPLAY) === '1' })
const errors = reactive({ text: '', user: '' })
const { data: settings } = useData('settings')
const limit = computed(() => Number(settings.value?.find(({ key }) => key === 'max_chars')?.value ?? 5000))

const { data: voices, error: voicesError, restart } = usePoll(() => api.listVoices('playground'))
const voiceOptions = computed(() => [{ value: '', label: 'Default voice' }, ...voices.value?.map((voice) => ({ value: voice, label: voice, group: 1 })) ?? []])

const { takes, running, run, stop } = useSpeech()
const texts = computed(() => form.perLine ? linesOf(form.text) : [form.text.trim()].filter(Boolean))
async function send() {
  errors.text = texts.value.length ? '' : 'Enter a text to speak.'
  errors.user = !form.user.trim() ? 'Enter a user name.' : /^[\x20-\x7e]+$/.test(form.user) ? '' : 'Use only plain letters, digits and symbols.'
  if (errors.text || errors.user) return
  played.clear()
  playing = 0
  await run(form.user.trim(), texts.value, form.voice)
}
const curl = computed(() => curlOf(serviceRoot(), form.user.trim(), { text: texts.value[0] ?? '', ...(form.voice && { voice: form.voice }) }))
const answers = computed(() => takes.value.flatMap(({ answer }) => answer ?? []).map((answer) => JSON.stringify(answer, null, 2)).join('\n'))

// Autoplay: one audio after the other, in the order they were sent.
const rows = ref<InstanceType<typeof TakeRow>[]>([])
const played = new Set<number>()
let playing = 0
async function playNext() {
  if (!form.autoplay || playing) return
  const index = takes.value.findIndex(({ id: take, audio }) => audio && !played.has(take))
  if (index < 0) return
  const mine = playing = takes.value[index].id
  played.add(mine)
  await nextTick()
  try {
    await rows.value[index]?.play()
  } catch {
    if (playing === mine) playing = 0 // the browser refused; the user can still press play
  }
}
function ended(take: number) {
  played.add(take)
  if (playing === take) playing = 0
  void playNext()
}
watch(() => takes.value.filter(({ audio }) => audio).length, playNext)
watch(() => form.autoplay, (on) => {
  localStorage.setItem(AUTOPLAY, on ? '1' : '0')
  if (on) return void playNext()
  for (const row of rows.value) row.pause()
  playing = 0
})
</script>

<template>
  <div class="page">
    <h2 class="sr-only">Playground</h2>
    <div class="grid wide">
      <form class="panel" novalidate @submit.prevent="send">
        <div class="head"><h3>Request</h3><p class="small muted">Sent as any program would. The access token is made for you.</p></div>
        <div class="field">
          <label class="row spread" :for="`${id}-text`"><span>Text</span><span class="number muted">{{ form.text.length.toLocaleString() }} / {{ limit.toLocaleString() }}</span></label>
          <textarea :id="`${id}-text`" v-model="form.text" rows="7" placeholder="What Bard should say" :aria-invalid="!!errors.text" :aria-describedby="`${id}-text-error`" @keydown.ctrl.enter="send" />
          <p :id="`${id}-text-error`" class="field-error" role="alert">{{ errors.text }}</p>
        </div>
        <div class="field-row">
          <div class="field">
            <span class="label">Voice</span>
            <SelectMenu v-model:value="form.voice" label="Voice" :options="voiceOptions" />
            <p v-if="voicesError" class="error small" role="alert">{{ voicesError }} <RetryButton :retry="restart" /></p>
            <p v-else class="hint" role="status">{{ !voices ? 'Loading voices…' : `${voices.length} available` }}</p>
          </div>
          <div class="field">
            <label :for="`${id}-user`">User name</label>
            <input :id="`${id}-user`" v-model="form.user" autocomplete="off" spellcheck="false" placeholder="playground" :aria-invalid="!!errors.user" :aria-describedby="`${id}-user-hint ${id}-user-error`">
            <p :id="`${id}-user-hint`" class="hint">Owns the audio and its storage limit.</p>
            <p :id="`${id}-user-error`" class="field-error" role="alert">{{ errors.user }}</p>
          </div>
        </div>
        <div class="field-row">
          <label class="switch"><span>One request per line</span><input v-model="form.perLine" type="checkbox" role="switch"></label>
          <label class="switch"><span>Play by itself</span><input v-model="form.autoplay" type="checkbox" role="switch"></label>
        </div>
        <div class="row actions">
          <button class="secondary" type="button" :disabled="!running" @click="stop">Stop</button>
          <button class="primary send" type="submit" :aria-disabled="running || undefined" :aria-busy="running"><span :class="{ unseen: running }">Speak</span><span v-if="running" class="spinner" /></button>
        </div>
      </form>
      <section class="panel" :aria-busy="running">
        <h3>Response</h3>
        <ol v-if="takes.length" class="takes"><TakeRow v-for="take in takes" ref="rows" :key="take.id" :take="take" @ended="ended(take.id)" /></ol>
        <p v-else class="muted empty">Send a request to hear the result.</p>
        <details class="collapse" :inert="!answers || undefined"><summary :class="{ muted: !answers }">Answer as JSON</summary><CodeBlock :text="answers" label="Copy the answer" /></details>
        <details class="collapse"><summary>Same request with curl</summary><CodeBlock :text="curl" label="Copy the command" /></details>
      </section>
    </div>
  </div>
</template>

<style scoped>
.actions { justify-content: flex-end; }
.send { display: grid; place-items: center; min-width: 96px; }
.send > * { grid-area: 1 / 1; }
.unseen { visibility: hidden; }
.takes { display: grid; gap: 8px; margin: 0; padding: 0; list-style: none; }
.empty { display: grid; place-items: center; min-height: 160px; }
@media (max-width: 767px) { .actions > button { flex: 1; min-height: 44px; } }
</style>
