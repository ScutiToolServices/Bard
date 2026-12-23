<script setup lang="ts">
import { computed } from 'vue'
import { useApi } from '../api/api'
import type { Health, Models } from '../api/api'
import Icon from '../ui/Icon.vue'
import { download, downloading } from './download'
import { BUILTIN, PROVIDERS, apiOf, sourceOf } from './slot'

const props = defineProps<{ models: Models; health?: Health; failed?: boolean }>()
const emit = defineEmits<{ edit: [] }>()
const api = useApi()

const slot = computed(() => props.models.slot)
const builtin = computed(() => slot.value.mode === 'local')
const state = computed(() => {
  if (builtin.value && downloading.value) return { tone: '', text: 'Downloading', message: 'This can take several minutes. You can use another page, but keep this tab open.' }
  if (!props.health) return props.failed ? { tone: 'error', text: 'Unknown', message: 'The state could not be read.' } : { tone: '', text: 'Checking', message: 'Asking for its state.' }
  if (props.health.ready) return { tone: 'positive', text: 'Ready', message: 'Ready to speak.' }
  return { tone: 'error', text: 'Not ready', message: builtin.value ? 'Download the model before you use it.' : 'The server did not answer. Check its address, key and model.' }
})
const facts = computed(() => {
  const { url, model, token_set, connection } = slot.value
  if (builtin.value) return [['Runs on', 'This service'], ['Model', BUILTIN]]
  return [
    ['Runs on', PROVIDERS[apiOf(sourceOf(slot.value), props.models) ?? slot.value.api]],
    ...(connection ? [['Connection', connection]] : []),
    ['Address', url],
    ['Model', model || "The server's own"],
    ['Key', token_set ? 'Saved' : 'Not saved'],
  ]
})
</script>

<template>
  <article class="panel">
    <header class="row">
      <div class="grow">
        <h3>{{ slot.label }}</h3>
        <p class="small muted">Turns text into spoken audio.</p>
      </div>
      <button class="icon-button" type="button" aria-haspopup="dialog" :aria-label="`Edit ${slot.label}`" title="Edit" @click="emit('edit')"><Icon name="edit" /></button>
    </header>
    <dl>
      <div v-for="[name, value] in facts" :key="name"><dt>{{ name }}</dt><dd :title="value">{{ value }}</dd></div>
    </dl>
    <footer>
      <progress v-if="builtin && downloading" class="progress" aria-label="Downloading the built-in model" />
      <div class="row spread foot">
        <div role="status">
          <p class="state" :class="state.tone">{{ state.text }}</p>
          <p class="small muted">{{ state.message }}</p>
        </div>
        <button v-if="builtin" :class="health && !health.ready ? 'primary' : 'secondary'" type="button" :disabled="downloading" @click="download(api)">Download built-in model</button>
      </div>
    </footer>
  </article>
</template>

<style scoped>
header { align-items: flex-start; }
dl { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr)); gap: 12px 16px; margin: 0; }
dl > div { min-width: 0; }
dt { color: var(--muted); font-size: 12px; }
dd { margin: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; }
footer { position: relative; padding-block-start: 12px; border-block-start: 1px solid var(--line); }
/* On the line, so it moves nothing. */
.progress { position: absolute; inset: -3px 0 auto; }
.foot { min-height: calc(3lh + 2px); }
.foot > button { flex: none; }
@media (max-width: 599px) { .foot { flex-direction: column; align-items: stretch; } }
</style>
