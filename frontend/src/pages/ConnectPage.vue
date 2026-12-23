<script setup lang="ts">
import { computed, useId } from 'vue'
import { servicePort, serviceRoot } from '../lib/address'
import { useData } from '../lib/data'
import InputGroup from '../ui/InputGroup.vue'
import RetryButton from '../ui/RetryButton.vue'

const id = useId()
const { data, error, restart } = useData('status')
const root = serviceRoot()
const addresses = computed(() => {
  if (!data.value) return []
  const port = servicePort(data.value.connect.port)
  return [
    { label: 'Where you opened this page', url: root, hint: 'For other machines, when it is a network name or address.' },
    { label: 'A program on the same PC', url: `http://127.0.0.1:${port}`, hint: 'Only works on the machine that runs Bard.' },
    { label: 'A Docker container on the same PC', url: `http://host.docker.internal:${port}`, hint: 'On Linux the container needs host-gateway.' },
  ]
})
</script>

<template>
  <div class="page">
    <h2 class="sr-only">Connect</h2>
    <p class="muted">Programs send a token from <RouterLink to="/tokens">Tokens</RouterLink> as <code>X-Internal-Token</code>. HTTP requests also name the user in <code>X-Requester-Username</code>, MCP calls in <code>_meta.requester.username</code>.</p>
    <p v-if="error" class="error" role="alert">{{ error }} <RetryButton :retry="restart" /></p>
    <div v-if="data" class="grid wide">
      <section class="panel">
        <h3>Addresses</h3>
        <div v-for="(one, index) in addresses" :key="one.label" class="field">
          <label :for="`${id}-a${index}`">{{ one.label }}</label>
          <InputGroup :id="`${id}-a${index}`" :model-value="one.url" class="mono" action="copy" readonly :aria-describedby="`${id}-h${index}`" />
          <p :id="`${id}-h${index}`" class="hint">{{ one.hint }}</p>
        </div>
      </section>
      <section class="panel">
        <h3>Endpoints</h3>
        <div v-for="(one, index) in data.connect.paths" :key="one.path + one.method" class="field">
          <label :for="`${id}-e${index}`">{{ one.label }}</label>
          <InputGroup :id="`${id}-e${index}`" :model-value="root + one.path" class="mono" :before="one.method" action="copy" readonly />
        </div>
      </section>
    </div>
    <div v-else-if="!error" class="grid wide"><div v-for="n in 2" :key="n" class="skeleton" /><p class="sr-only" role="status">Loading addresses…</p></div>
  </div>
</template>

<style scoped>
.skeleton { height: 320px; }
</style>
