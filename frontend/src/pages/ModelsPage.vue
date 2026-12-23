<script setup lang="ts">
import { ref } from 'vue'
import { useApi } from '../api/api'
import type { Connection } from '../api/api'
import { change, useData } from '../lib/data'
import ConnectionCard from '../models/ConnectionCard.vue'
import ConnectionDialog from '../models/ConnectionDialog.vue'
import SpeechCard from '../models/SpeechCard.vue'
import SpeechDialog from '../models/SpeechDialog.vue'
import ConfirmDialog from '../ui/ConfirmDialog.vue'
import Icon from '../ui/Icon.vue'
import RetryButton from '../ui/RetryButton.vue'

const api = useApi()
const { data: models, error, restart } = useData('models')
const { data: health, error: healthError, restart: check } = useData('health', 10_000)
const editing = ref(false)
const connecting = ref(false)
const removing = ref(false)
const target = ref<Connection>()

function edit(connection?: Connection) {
  target.value = connection
  connecting.value = true
}
function ask(connection: Connection) {
  target.value = connection
  removing.value = true
}
async function remove() {
  const left = await api.deleteConnection(target.value!.name)
  await change(api, 'models', () => left)
}
</script>

<template>
  <div class="page">
    <h2 class="sr-only">Models</h2>
    <p v-if="error" class="error" role="alert">{{ error }} <RetryButton :retry="restart" /></p>
    <p v-else-if="healthError" class="error" role="alert">{{ healthError }} <RetryButton :retry="check" /></p>
    <template v-if="models">
      <SpeechCard :models="models" :health="health" :failed="!!healthError" @edit="editing = true" />
      <div class="section">
        <h3>Saved connections</h3>
        <p class="muted">Save an address and its key once, then choose it for speech. A change here applies wherever it is used.</p>
      </div>
      <div class="grid cards">
        <button class="new-tile" type="button" aria-haspopup="dialog" @click="edit()">
          <span class="plus"><Icon name="plus" /></span><strong>New connection</strong>
        </button>
        <ConnectionCard v-for="one in models.connections" :key="one.name" :connection="one" @edit="edit(one)" @remove="ask(one)" />
      </div>
      <SpeechDialog v-model:open="editing" :models="models" />
      <ConnectionDialog v-model:open="connecting" :models="models" :connection="target" />
      <ConfirmDialog v-model:open="removing" title="Delete this connection?" action="Delete" :work="remove">The address and key of “{{ target?.name }}” are removed. This cannot be undone.</ConfirmDialog>
    </template>
    <template v-else-if="!error">
      <div class="skeleton" />
      <p class="sr-only" role="status">Loading models…</p>
    </template>
  </div>
</template>

<style scoped>
.section { display: grid; gap: 4px; margin-block-start: 8px; }
.cards { grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr)); grid-auto-rows: minmax(120px, auto); }
.skeleton { height: 220px; }
</style>
