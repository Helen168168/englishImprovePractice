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
    <div class="track"><el-slider v-model="progress" :show-tooltip="false" @change="seek" /></div>
    <div class="speed-wrap"><el-segmented class="speed-control" v-model="speed" :options="[{label:'1×',value:1},{label:'1.5×',value:1.5},{label:'2×',value:2}]" /></div>
  </section>
</template>

<style scoped>
.player{min-height:48px;margin:10px 0 16px;padding:5px 12px;gap:12px;border:1px solid #c9d9cd;border-radius:999px;background:rgba(220,234,223,.72);box-shadow:0 5px 16px rgba(23,79,56,.05)}
.play{width:32px;height:32px;font-size:15px;flex:0 0 32px;background:#174F38;color:#fff}
.track-head{font-size:12px}
.track :deep(.el-slider__button){width:10px;height:10px;border-width:2px}
.speed-wrap{display:flex;align-items:center;padding:0;border:0;background:transparent;box-shadow:none}
.speed-control{--el-segmented-bg-color:transparent;--el-segmented-item-selected-bg-color:transparent;--el-border-radius-base:999px;min-height:19px;padding:0}
.speed-control :deep(.el-segmented__item){min-width:44px;min-height:19px;padding:0 5px;border-radius:999px;color:#527161;font-size:10px;font-weight:700;white-space:nowrap;transition:.2s ease}
.speed-control :deep(.el-segmented__item:hover){color:#174F38;background:transparent}
.speed-control :deep(.el-segmented__item-selected),.speed-control :deep(.el-segmented__item.is-selected){color:#174F38;background:transparent;font-weight:900}
@media(max-width:600px){.speed-wrap{width:100%;justify-content:space-between}.speed-control{flex:1}.speed-control :deep(.el-segmented__group){width:100%}.speed-control :deep(.el-segmented__item){flex:1}}
</style>
