<script setup lang="ts">
import { computed, reactive, ref, useId } from 'vue'
import { useApi } from '../api/api'
import type { Setting } from '../api/api'
import { change, refresh, useData } from '../lib/data'
import { errorText } from '../lib/format'
import { parseSetting } from '../settings/parse'
import Icon from '../ui/Icon.vue'
import RetryButton from '../ui/RetryButton.vue'
import SelectMenu from '../ui/SelectMenu.vue'
import { theme } from '../ui/theme'
import type { Theme } from '../ui/theme'
import { press } from '../ui/usePress'

const THEMES = [{ value: 'system', label: 'System' }, { value: 'light', label: 'Light' }, { value: 'dark', label: 'Dark' }]
const SOURCES = { saved: 'Changed here.', environment: 'From the environment.', default: '' }
const EXAMPLES: Record<string, string> = { data_path: 'The startup folder' }

const api = useApi()
const id = useId()
const { data, error, restart } = useData('settings')
/** Only what the user typed, so new data never replaces it. */
const drafts = reactive<Record<string, string>>({})
const errors = reactive<Record<string, string>>({})
const failure = ref('')
const button = ref<HTMLButtonElement>()

const hint = ({ help, source, restart }: Setting) => [
  help && !help.endsWith('.') ? `${help}.` : help, SOURCES[source], restart && !help.includes('after a restart') ? 'Applies after a restart.' : '',
].filter(Boolean).join(' ')
const shown = ({ key, value }: Setting) => drafts[key] ?? String(value)
const changed = computed(() => data.value?.filter((row) => drafts[row.key] !== undefined && drafts[row.key].trim() !== String(row.value)) ?? [])

async function store(values: Record<string, string | number | null>) {
  const sent = Object.fromEntries(Object.keys(values).map((key) => [key, drafts[key]]))
  const rows = await api.saveSettings(values)
  await change(api, 'settings', () => rows)
  for (const key in sent) if (drafts[key] === sent[key]) delete drafts[key]
  refresh(api, 'status').catch(() => {}) // the overview shows its own load error
}
async function save() {
  failure.value = ''
  const values: Record<string, string | number> = {}
  for (const row of data.value ?? []) errors[row.key] = ''
  for (const row of changed.value) {
    const parsed = parseSetting(row, drafts[row.key])
    if ('error' in parsed) errors[row.key] = parsed.error
    else values[row.key] = parsed.value
  }
  if (Object.values(errors).some(Boolean) || !changed.value.length) return
  const result = await press(button.value!, () => store(values), { lazy: true, loading: 'Saving', done: 'Saved' })
  if (result && !result.ok) failure.value = errorText(result.error)
}
async function reset(event: Event, { key }: Setting) {
  errors[key] = ''
  const result = await press(event.currentTarget as HTMLElement, async () => {
    delete drafts[key]
    await store({ [key]: null })
  }, { lazy: true, tip: 'Reset' })
  if (result && !result.ok) errors[key] = errorText(result.error)
}
</script>

<template>
  <div class="page">
    <h2 class="sr-only">Settings</h2>
    <p v-if="error" class="error" role="alert">{{ data ? 'Refresh failed, showing older settings.' : '' }} {{ error }} <RetryButton :retry="restart" /></p>
    <form v-if="data" class="panel" novalidate @submit.prevent="save">
      <h3>Speech and storage</h3>
      <div class="settings">
        <div v-for="row in data" :key="row.key" class="field">
          <div class="row spread label-row">
            <label :for="`${id}-${row.key}`">{{ row.label }}</label>
            <button class="icon-button" :class="{ unseen: row.source !== 'saved' }" type="button" :aria-label="`Reset ${row.label}`" title="Reset to the starting value" @click="reset($event, row)"><Icon name="retry" /></button>
          </div>
          <input :id="`${id}-${row.key}`" :value="shown(row)" :inputmode="row.kind === 'int' ? 'numeric' : undefined" autocomplete="off" spellcheck="false" :placeholder="EXAMPLES[row.key]"
            :aria-invalid="!!errors[row.key]" :aria-describedby="`${id}-${row.key}-hint ${id}-${row.key}-error`" @input="drafts[row.key] = ($event.target as HTMLInputElement).value">
          <p :id="`${id}-${row.key}-hint`" class="hint">{{ hint(row) }}</p>
          <p :id="`${id}-${row.key}-error`" class="field-error" role="alert">{{ errors[row.key] }}</p>
        </div>
      </div>
      <div class="row">
        <p class="field-error grow" role="alert">{{ failure }}</p>
        <button ref="button" class="primary" type="submit" :disabled="!changed.length" :data-widest="'Saving...\nFailed'">Save</button>
      </div>
    </form>
    <div v-else-if="!error" class="skeleton"><p class="sr-only" role="status">Loading settings…</p></div>
    <section class="panel">
      <h3>Appearance</h3>
      <div class="field">
        <span class="label">Theme</span>
        <SelectMenu :value="theme" label="Theme" :options="THEMES" @update:value="theme = $event as Theme" />
        <p class="hint">Changes at once, only in this browser. System follows your device.</p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.settings { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr)); gap: 12px 24px; }
.label-row { min-height: 32px; }
.label-row > label { font-size: 12px; font-weight: 600; }
.unseen { visibility: hidden; }
.hint { overflow-wrap: anywhere; }
.skeleton { height: 420px; }
</style>
