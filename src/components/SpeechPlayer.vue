<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { VideoPlay, VideoPause } from '@element-plus/icons-vue'

const props = withDefaults(defineProps<{ text: string; meaningChunks?: string[]; dictationChunks?: string[]; mode?: 'meaning' | 'dictation' }>(), {
  meaningChunks: () => [],
  dictationChunks: () => [],
  mode: 'meaning',
})
const emit = defineEmits<{ started: [] }>()
const playing = ref(false), speed = ref(1), index = ref(0), progress = ref(0)
const chunks = computed(() => {
  const selected = props.mode === 'meaning' ? props.meaningChunks : props.dictationChunks
  if (selected.length) return selected
  const text = props.text.replace(/\s+/g, ' ').trim()
  if (!text) return []
  if ('Segmenter' in Intl) {
    const segmenter = new Intl.Segmenter('en', { granularity: 'sentence' })
    return Array.from(segmenter.segment(text), item => item.segment.trim()).filter(Boolean)
  }
  return text.match(/[^.!?]+(?:[.!?]+["']?|$)/g)?.map(sentence => sentence.trim()).filter(Boolean) ?? []
})

function stop() { speechSynthesis.cancel(); playing.value = false }
function speakCurrent() {
  if (!playing.value || index.value >= chunks.value.length) { stop(); if (index.value >= chunks.value.length) { index.value = 0; progress.value = 0 }; return }
  speechSynthesis.cancel()
  const utterance = new SpeechSynthesisUtterance(chunks.value[index.value])
  utterance.lang = 'en-US'; utterance.rate = speed.value
  utterance.onend = () => { if (!playing.value) return; index.value++; progress.value = chunks.value.length ? index.value / chunks.value.length * 100 : 0; speakCurrent() }
  utterance.onerror = () => { playing.value = false }
  speechSynthesis.speak(utterance)
}
function toggle() { playing.value = !playing.value; if (playing.value) { emit('started'); speakCurrent() } else speechSynthesis.cancel() }
function seek(value: number) { index.value = Math.min(Math.floor(value / 100 * chunks.value.length), Math.max(0, chunks.value.length - 1)); progress.value = value; if (playing.value) speakCurrent() }
watch(speed, () => { if (playing.value) speakCurrent() })
watch(() => props.mode, () => { stop(); index.value = 0; progress.value = 0 })
watch(() => props.text, () => { stop(); index.value = 0; progress.value = 0 })
onBeforeUnmount(stop)
</script>

<template>
  <section class="player">
    <button class="play" :disabled="!text.trim()" @click="toggle"><el-icon><VideoPause v-if="playing"/><VideoPlay v-else/></el-icon></button>
    <div class="track"><div class="track-head"><b>{{ playing ? '正在朗读' : '准备就绪' }}</b><span>{{ Math.round(progress) }}%</span></div><el-slider v-model="progress" :show-tooltip="false" @change="seek" /></div>
    <el-segmented v-model="speed" :options="[{label:'1×',value:1},{label:'1.5×',value:1.5},{label:'2×',value:2}]" />
  </section>
</template>
