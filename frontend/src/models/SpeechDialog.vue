<script setup lang="ts">
import { computed, reactive, ref, useId, watch } from 'vue'
import { useApi } from '../api/api'
import type { Models } from '../api/api'
import { change, refresh } from '../lib/data'
import { errorText } from '../lib/format'
import AppDialog from '../ui/AppDialog.vue'
import PasswordField from '../ui/PasswordField.vue'
import SelectMenu from '../ui/SelectMenu.vue'
import { press } from '../ui/usePress'
import { apiOf, directApi, slotChange, sourceOf, sources, urlError } from './slot'
import type { SlotForm } from './slot'

const props = defineProps<{ models: Models }>()
const open = defineModel<boolean>('open', { required: true })
const api = useApi()
const id = useId()
const form = reactive<SlotForm>({ source: 'builtin', url: '', model: '', token: '', forget: false })
const errors = reactive({ url: '', model: '' })
const result = ref<{ ok: boolean; message: string }>()
const busy = ref(false)
const submit = ref<HTMLButtonElement>()
const tester = ref<HTMLButtonElement>()

const slot = computed(() => props.models.slot)
/** Of a typed address; a saved connection has its own. */
const direct = computed(() => directApi(form.source))
const provider = computed(() => apiOf(form.source, props.models))
/** The server drops a key when the job changes to another API. */
const keepsToken = computed(() => slot.value.token_set && !slot.value.connection && direct.value === slot.value.api)

watch(open, (now) => {
  if (!now) return
  const { url, model, connection } = slot.value
  Object.assign(form, { source: sourceOf(slot.value), url: connection ? '' : url, model, token: '', forget: false })
  clear()
})
function clear() {
  Object.assign(errors, { url: '', model: '' })
  result.value = undefined
}
watch(form, clear)

function checked() {
  errors.url = direct.value ? urlError(form.url.trim(), direct.value) : ''
  errors.model = provider.value === 'openai' && !form.model.trim() ? 'Enter a model name.' : ''
  return !errors.url && !errors.model
}
async function run(button: HTMLButtonElement, loading: string, done: string, work: () => Promise<void>) {
  if (busy.value) return
  clear()
  if (!checked()) return
  busy.value = true
  const { ok, error } = await press(button, work, { lazy: true, loading, done }) ?? { ok: true }
  if (!ok && !result.value) result.value = { ok: false, message: errorText(error) }
  busy.value = false
}
const test = () => run(tester.value!, 'Testing', 'Works', async () => {
  result.value = await api.testSlot(slot.value.key, slotChange(form, props.models))
  if (!result.value.ok) throw new Error()
})
const save = () => run(submit.value!, 'Saving', 'Saved', async () => {
  const models = await api.saveSlot(slot.value.key, slotChange(form, props.models))
  await change(api, 'models', () => models)
  for (const name of ['health', 'status'] as const) refresh(api, name).catch(() => {}) // the page shows its own load error
  open.value = false
})
</script>

<template>
  <AppDialog v-model:open="open" :labelledby="`${id}-title`" :dismissible="!busy" data-size="medium">
    <form novalidate @submit.prevent="save">
      <h2 :id="`${id}-title`">{{ slot.label }}</h2>
      <div class="dialog-body">
        <div class="field">
          <span class="label">Runs on</span>
          <SelectMenu :value="form.source" label="Runs on" :disabled="busy" :options="sources(models)" @update:value="form.source = $event" />
          <p v-if="form.source === 'builtin'" class="hint">Inside this service. Save, then download it once.</p>
          <p v-else-if="!direct" class="hint">Uses the address and key of this saved connection.</p>
        </div>
        <div v-if="direct" class="field">
          <label :for="`${id}-url`">Address{{ direct === 'openai' ? ' (optional)' : '' }}</label>
          <input :id="`${id}-url`" v-model="form.url" type="url" autocomplete="off" spellcheck="false" :placeholder="direct === 'openai' ? 'The provider\'s own address' : 'http://host.docker.internal:PORT'" :aria-invalid="!!errors.url" :aria-describedby="`${id}-url-error`">
          <p :id="`${id}-url-error`" class="field-error">{{ errors.url }}</p>
        </div>
        <div v-if="provider === 'openai'" class="field">
          <label :for="`${id}-model`">Model</label>
          <input :id="`${id}-model`" v-model="form.model" autocomplete="off" spellcheck="false" maxlength="200" placeholder="Model name from your provider" :aria-invalid="!!errors.model" :aria-describedby="`${id}-model-error`">
          <p :id="`${id}-model-error`" class="field-error">{{ errors.model }}</p>
        </div>
        <template v-if="direct">
          <div class="field">
            <label :for="`${id}-token`">Key{{ direct === 'openai' ? '' : ' (optional)' }}</label>
            <PasswordField :id="`${id}-token`" v-model="form.token" secret="key" autocomplete="off" maxlength="500" :disabled="form.forget" :placeholder="keepsToken ? 'Saved. Type to replace it.' : 'Paste the key'" />
          </div>
          <label v-if="keepsToken" class="switch"><span>Remove the saved key</span><input v-model="form.forget" type="checkbox" role="switch"></label>
        </template>
        <p v-if="provider" class="hint">A server does not say which voices it has. List them under “Connected server voices” in Settings.</p>
      </div>
      <p class="field-error" :class="{ positive: result?.ok }" role="status">{{ result?.message }}</p>
      <div class="dialog-actions">
        <button v-show="provider" ref="tester" class="secondary test" type="button" :data-widest="'Testing...\nFailed'" @click="test">Test connection</button>
        <button class="secondary" type="button" data-close :disabled="busy" @click="open = false">Cancel</button>
        <button ref="submit" class="primary" type="submit" autofocus :data-widest="'Saving...\nFailed'">Save</button>
      </div>
    </form>
  </AppDialog>
</template>

<style scoped>
.dialog-actions { margin-top: 8px; }
.test { margin-inline-end: auto; }
.field-error.positive { color: var(--positive); }
</style>
