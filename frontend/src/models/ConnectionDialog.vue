<script setup lang="ts">
import { computed, reactive, ref, useId, watch } from 'vue'
import { useApi } from '../api/api'
import type { Connection, Models, Provider } from '../api/api'
import { change, refresh } from '../lib/data'
import { errorText } from '../lib/format'
import AppDialog from '../ui/AppDialog.vue'
import PasswordField from '../ui/PasswordField.vue'
import SelectMenu from '../ui/SelectMenu.vue'
import { press } from '../ui/usePress'
import { PROVIDERS, tokenChange, urlError } from './slot'

/** Without `connection` it adds a new one. */
const props = defineProps<{ models: Models; connection?: Connection }>()
const open = defineModel<boolean>('open', { required: true })
const api = useApi()
const id = useId()
const form = reactive({ name: '', api: 'localrouter' as Provider, url: '', token: '', forget: false })
const errors = reactive({ name: '', url: '', server: '' })
const busy = ref(false)
const submit = ref<HTMLButtonElement>()
const keepsToken = computed(() => !!props.connection?.token_set && form.api === props.connection.api)

watch(open, (now) => {
  if (!now) return
  const { name = '', api: provider = 'localrouter', url = '' } = props.connection ?? {}
  Object.assign(form, { name, api: provider, url, token: '', forget: false })
  Object.assign(errors, { name: '', url: '', server: '' })
})

async function save() {
  if (busy.value) return
  const name = form.name.trim()
  const taken = !props.connection && props.models.connections.some((one) => one.name === name)
  errors.name = !name ? 'Enter a name.' : taken ? 'A connection with this name exists already.' : ''
  errors.url = urlError(form.url.trim(), form.api)
  errors.server = ''
  if (errors.name || errors.url) return
  busy.value = true
  const result = await press(submit.value!, async () => {
    const models = await api.saveConnection(name, { url: form.url.trim(), api: form.api, ...tokenChange(form.token, form.forget) })
    await change(api, 'models', () => models)
    refresh(api, 'health').catch(() => {}) // the page shows its own load error
    open.value = false
  }, { lazy: true, loading: 'Saving', done: 'Saved' })
  if (result && !result.ok) errors.server = errorText(result.error)
  busy.value = false
}
</script>

<template>
  <AppDialog v-model:open="open" :labelledby="`${id}-title`" :dismissible="!busy" data-size="medium">
    <form novalidate @submit.prevent="save">
      <h2 :id="`${id}-title`">{{ connection ? connection.name : 'New connection' }}</h2>
      <div class="dialog-body">
        <div v-show="!connection" class="field">
          <label :for="`${id}-name`">Name</label>
          <input :id="`${id}-name`" v-model="form.name" :autofocus="!connection" autocomplete="off" spellcheck="false" maxlength="40" placeholder="Home router" :aria-invalid="!!errors.name" :aria-describedby="`${id}-name-error`">
          <p :id="`${id}-name-error`" class="field-error">{{ errors.name }}</p>
        </div>
        <div class="field">
          <span class="label">API</span>
          <SelectMenu :value="form.api" label="API" :disabled="busy" :options="models.slot.apis.map((value) => ({ value, label: PROVIDERS[value] }))" @update:value="form.api = $event as Provider" />
        </div>
        <div class="field">
          <label :for="`${id}-url`">Address{{ form.api === 'openai' ? ' (optional)' : '' }}</label>
          <input :id="`${id}-url`" v-model="form.url" :autofocus="!!connection" type="url" autocomplete="off" spellcheck="false" :placeholder="form.api === 'openai' ? 'The provider\'s own address' : 'http://host.docker.internal:PORT'" :aria-invalid="!!errors.url" :aria-describedby="`${id}-url-error`">
          <p :id="`${id}-url-error`" class="field-error">{{ errors.url }}</p>
        </div>
        <div class="field">
          <label :for="`${id}-token`">Key{{ form.api === 'openai' ? '' : ' (optional)' }}</label>
          <PasswordField :id="`${id}-token`" v-model="form.token" secret="key" autocomplete="off" maxlength="500" :disabled="form.forget" :placeholder="keepsToken ? 'Saved. Type to replace it.' : 'Paste the key'" />
        </div>
        <label v-if="keepsToken" class="switch"><span>Remove the saved key</span><input v-model="form.forget" type="checkbox" role="switch"></label>
      </div>
      <p class="field-error" role="alert">{{ errors.server }}</p>
      <div class="dialog-actions">
        <button class="secondary" type="button" data-close :disabled="busy" @click="open = false">Cancel</button>
        <button ref="submit" class="primary" type="submit" :data-widest="'Saving...\nFailed'">Save</button>
      </div>
    </form>
  </AppDialog>
</template>

<style scoped>
.dialog-actions { margin-top: 8px; }
</style>
