<script setup lang="ts">
import type { Connection } from '../api/api'
import Icon from '../ui/Icon.vue'
import { PROVIDERS } from './slot'

defineProps<{ connection: Connection }>()
const emit = defineEmits<{ edit: []; remove: [] }>()
</script>

<template>
  <article class="panel">
    <header class="row">
      <h3 class="grow" :title="connection.name">{{ connection.name }}</h3>
      <button class="icon-button" type="button" aria-haspopup="dialog" :aria-label="`Edit ${connection.name}`" title="Edit" @click="emit('edit')"><Icon name="edit" /></button>
      <button class="icon-button error" type="button" aria-haspopup="dialog" :aria-label="`Delete ${connection.name}`" :title="connection.used_by.length ? 'In use, so it cannot be deleted' : 'Delete'" :disabled="connection.used_by.length > 0" @click="emit('remove')"><Icon name="trash" /></button>
    </header>
    <p class="address" :title="connection.url">{{ connection.url }}</p>
    <p class="small muted">{{ PROVIDERS[connection.api] }} · {{ connection.token_set ? 'Key saved' : 'No key' }} · {{ connection.used_by.length ? 'In use' : 'Not used' }}</p>
  </article>
</template>

<style scoped>
.panel { gap: 8px; }
h3, .address { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
