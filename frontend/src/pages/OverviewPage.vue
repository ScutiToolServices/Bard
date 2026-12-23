<script setup lang="ts">
import { computed } from 'vue'
import { useData } from '../lib/data'
import { duration, relative } from '../lib/format'
import { downloading } from '../models/download'
import RetryButton from '../ui/RetryButton.vue'

const POLL_MS = 10_000
const health = useData('health', POLL_MS)
const status = useData('status', POLL_MS)
const tokens = useData('tokens')
const { data } = status
const error = computed(() => health.error.value || status.error.value || tokens.error.value)
const restart = async () => (await Promise.all([health.restart(), status.restart(), tokens.restart()])).every(Boolean)

const ready = computed(() => {
  if (health.error.value) return { tone: 'error', text: 'No answer', message: 'The state of the service could not be read.' }
  if (!health.data.value) return undefined
  if (health.data.value.ready) return { tone: 'positive', text: 'Ready', message: 'Programs can send text now.' }
  if (downloading.value) return { tone: '', text: 'Downloading', message: 'The built-in model is on its way.' }
  return { tone: 'error', text: 'Not ready', message: 'Download the built-in model, or check the connected server.' }
})
/** Then the way to the models matters more than a try. */
const blocked = computed(() => ready.value?.tone === 'error')
const usage = computed(() => data.value?.usage)
const live = computed(() => tokens.data.value?.filter(({ expires }) => !expires || expires > Date.now() / 1000).length)
const figures = computed(() => [
  { label: 'Requests', value: usage.value?.calls.toLocaleString() },
  { label: 'Failed', value: usage.value?.errors.toLocaleString() },
  { label: 'Average time', value: usage.value && (usage.value.calls ? `${usage.value.avg_ms.toLocaleString()} ms` : '–') },
  { label: 'Active tokens', value: live.value?.toLocaleString() },
])
</script>

<template>
  <div class="page">
    <h2 class="sr-only">Overview</h2>
    <p v-if="error" class="error" role="alert">{{ data ? 'Refresh failed, showing older data.' : '' }} {{ error }} <RetryButton :retry="restart" /></p>
    <div class="summary">
      <section class="panel lead" aria-labelledby="lead-title">
        <h3 id="lead-title">Speech</h3>
        <div role="status">
          <p class="lead-value" :class="ready?.tone"><span v-if="!ready" class="skeleton-value" /><template v-else>{{ ready.text }}</template></p>
          <p class="muted">{{ ready?.message ?? 'Asking for its state.' }}</p>
        </div>
        <div class="row wrap">
          <RouterLink :class="blocked ? 'secondary' : 'primary'" to="/playground">Try it</RouterLink>
          <RouterLink :class="blocked ? 'primary' : 'secondary'" to="/models">Open models</RouterLink>
        </div>
      </section>
      <dl class="figures" aria-label="Since the service started">
        <div v-for="figure in figures" :key="figure.label">
          <dt class="muted">{{ figure.label }}</dt>
          <dd class="number"><span v-if="figure.value === undefined" class="skeleton-value" /><template v-else>{{ figure.value }}</template></dd>
        </div>
      </dl>
    </div>
    <div class="grid wide">
      <section class="panel">
        <div class="head"><h3>Usage by user</h3><p class="small muted">Since the service started</p></div>
        <div v-if="!usage" class="skeleton rows" />
        <p v-else-if="!usage.users.length" class="muted">No requests yet.</p>
        <div v-else class="table-wrap" tabindex="0" role="region" aria-label="Usage by user">
          <table>
            <thead><tr><th scope="col">User</th><th scope="col" class="end">Requests</th><th scope="col" class="end">Failed</th><th scope="col" class="end">Average</th><th scope="col">Last</th></tr></thead>
            <tbody>
              <tr v-for="row in usage.users" :key="row.user">
                <td class="user">{{ row.user }}</td><td class="end">{{ row.calls.toLocaleString() }}</td><td class="end">{{ row.errors.toLocaleString() }}</td>
                <td class="end">{{ row.avg_ms.toLocaleString() }} ms</td><td>{{ relative(row.last_at) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
      <section class="panel">
        <h3>Service</h3>
        <div v-if="!data" class="skeleton rows" />
        <dl v-else class="facts">
          <template v-for="item in data.items" :key="item.label"><dt>{{ item.label }}</dt><dd>{{ item.value }}</dd></template>
          <dt>Running for</dt><dd>{{ duration(data.usage.uptime_s) }}</dd>
        </dl>
      </section>
    </div>
  </div>
</template>

<style scoped>
.summary { display: grid; grid-template-columns: minmax(0, 1fr) minmax(320px, 420px); gap: 16px; }
.lead { align-content: space-between; gap: 24px; min-height: 232px; padding: 24px; }
.lead-value { margin-block-end: 8px; font-size: 64px; font-weight: 650; letter-spacing: -.03em; line-height: 1.05; }
.lead .primary, .lead .secondary { min-width: 96px; }
/* No boxes: these only support the lead figure. */
.figures { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); margin: 0; }
.figures > div { display: flex; flex-direction: column-reverse; justify-content: center; min-width: 0; padding: 8px 16px; }
.figures > :nth-child(n + 3) { border-block-start: 1px solid var(--line); }
.figures > :nth-child(even) { border-inline-start: 1px solid var(--line); }
.figures dd { margin: 0; font-size: 28px; font-weight: 600; line-height: 1.2; }
.end { text-align: end; }
.user { min-width: 14ch; overflow-wrap: anywhere; }
td:not(.user), th { white-space: nowrap; }
.rows { height: 140px; background: var(--hover); }
@media (max-width: 899px) { .summary { grid-template-columns: minmax(0, 1fr); } .figures > div { min-height: 72px; } }
@media (max-width: 599px) { .lead { padding: 16px; } .lead-value { font-size: 48px; } }
</style>
