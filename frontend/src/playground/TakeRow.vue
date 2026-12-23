<script setup lang="ts">
import { ref } from 'vue'
import Icon from '../ui/Icon.vue'
import type { Take } from './useSpeech'

defineProps<{ take: Take }>()
const emit = defineEmits<{ ended: [] }>()
const player = ref<HTMLAudioElement>()
defineExpose({ play: () => player.value?.play(), pause: () => player.value?.pause() })

const STATES = { waiting: 'Waiting', running: 'Speaking', done: 'Done', failed: 'Failed', stopped: 'Not sent' }
</script>

<template>
  <li>
    <div class="row spread">
      <span class="state" :class="{ positive: take.state === 'done', error: take.state === 'failed' }">{{ take.state === 'stopped' && take.ms !== undefined ? 'Stopped' : STATES[take.state] }}</span>
      <span class="small muted number"><template v-if="take.answer">{{ take.answer.voice }} · {{ take.answer.duration_s.toFixed(1) }} s of audio · </template><template v-if="take.ms !== undefined">{{ take.ms.toLocaleString() }} ms</template></span>
    </div>
    <p class="text" :title="take.text">{{ take.text }}</p>
    <!-- One height for every state, so nothing moves when the audio arrives. -->
    <div class="row slot">
      <template v-if="take.audio">
        <audio ref="player" class="grow" controls :src="take.audio" :aria-label="`Audio of: ${take.text.slice(0, 80)}`" @ended="emit('ended')" />
        <a class="icon-button" :href="take.audio" :download="`bard-${take.answer!.file_id.slice(0, 8)}.mp3`" aria-label="Download the audio" title="Download"><Icon name="download" /></a>
      </template>
      <div v-else-if="take.state === 'running'" class="skeleton grow" />
      <p v-else-if="take.message" class="error" role="alert">{{ take.message }}</p>
    </div>
  </li>
</template>

<style scoped>
li { display: grid; gap: 8px; min-width: 0; padding: 12px; border: 1px solid var(--line); border-radius: var(--radius); background: var(--panel); }
.text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.slot { min-height: 40px; }
audio { min-width: 0; width: 100%; height: 40px; }
.skeleton { height: 40px; background: var(--hover); }
</style>
