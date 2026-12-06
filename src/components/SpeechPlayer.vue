<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { RefreshRight, VideoPause, VideoPlay } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { generateSpeech } from '../api'

const props = defineProps<{ text: string }>()
const emit = defineEmits<{ started: [] }>()
const audio = ref<HTMLAudioElement | null>(null)
const rate = ref(0)
const playing = ref(false), loading = ref(false), progress = ref(0), currentTime = ref(0), duration = ref(0)
const cache = new Map<string, string>()
let currentUrl = ''
let controller: AbortController | null = null
const cacheKey = computed(() => `${rate.value}:${props.text.trim()}`)

function revokeUrls() { for (const url of cache.values()) URL.revokeObjectURL(url); cache.clear() }
function stop(reset = false) {
  controller?.abort(); controller = null; audio.value?.pause(); playing.value = false; loading.value = false
  if (reset && audio.value) { audio.value.removeAttribute('src'); audio.value.load(); currentUrl = ''; progress.value = 0; currentTime.value = 0; duration.value = 0 }
}
async function ensureAudio() {
  const key = cacheKey.value
  let url = cache.get(key)
  if (!url) {
    controller = new AbortController(); loading.value = true
    try { const blob = await generateSpeech(props.text.trim(), rate.value, controller.signal); url = URL.createObjectURL(blob); cache.set(key, url) }
    finally { controller = null; loading.value = false }
  }
  if (audio.value && currentUrl !== url) {
    audio.value.src = url; currentUrl = url; audio.value.load()
    await new Promise<void>((resolve, reject) => {
      const ready = () => { cleanup(); resolve() }, failed = () => { cleanup(); reject(new Error('音频加载失败')) }
      const cleanup = () => { audio.value?.removeEventListener('loadedmetadata', ready); audio.value?.removeEventListener('error', failed) }
      audio.value?.addEventListener('loadedmetadata', ready, { once: true }); audio.value?.addEventListener('error', failed, { once: true })
    })
  }
}
async function play(restart = false) {
  if (!props.text.trim() || loading.value) return
  try {
    await ensureAudio()
    if (!audio.value) return
    if (restart || audio.value.ended) audio.value.currentTime = 0
    await audio.value.play(); playing.value = true; emit('started')
  } catch (error: any) {
    if (error?.code === 'ERR_CANCELED' || error?.name === 'CanceledError') return
    const detail = error?.response?.data instanceof Blob ? await error.response.data.text().catch(() => '') : ''
    let message = 'Edge TTS 英文语音生成失败，请检查网络连接后重试'
    try { message = JSON.parse(detail).detail || message } catch { /* use the clear fallback */ }
    ElMessage.error(message)
  }
}
function toggle() { if (playing.value) { audio.value?.pause(); playing.value = false } else void play() }
function seek(value: number) { if (audio.value && duration.value) { audio.value.currentTime = value / 100 * duration.value; currentTime.value = audio.value.currentTime; progress.value = value } }
function updateProgress() {
  if (!audio.value) return
  duration.value = Number.isFinite(audio.value.duration) ? audio.value.duration : 0
  currentTime.value = Number.isFinite(audio.value.currentTime) ? audio.value.currentTime : 0
  progress.value = duration.value ? currentTime.value / duration.value * 100 : 0
}
function seconds(value: number) { return Math.max(0, Math.floor(value)) }
function totalSeconds(value: number) { return Math.max(0, Math.ceil(value)) }
watch(rate, () => stop(true))
watch(() => props.text, () => { stop(true); revokeUrls() })
onBeforeUnmount(() => { stop(true); revokeUrls() })
</script>

<template>
  <section class="player">
    <audio ref="audio" preload="metadata" @timeupdate="updateProgress" @loadedmetadata="updateProgress" @play="playing=true" @pause="playing=false" @ended="playing=false" />
    <button class="play" :disabled="!text.trim() || loading" :aria-label="playing ? '暂停' : '播放'" @click="toggle">
      <span v-if="loading" class="spinner"/><el-icon v-else><VideoPause v-if="playing"/><VideoPlay v-else/></el-icon>
    </button>
    <div class="track"><el-slider v-model="progress" :show-tooltip="false" @change="seek" /></div>
    <span class="time-display">{{ seconds(currentTime) }} 秒 / {{ totalSeconds(duration) }} 秒</span>
    <button class="repeat" :disabled="!text.trim() || loading" title="从头重复播放" @click="play(true)"><el-icon><RefreshRight/></el-icon></button>
    <div class="speed-wrap"><el-segmented class="speed-control" v-model="rate" :options="[{label:'1×',value:0},{label:'1.25×',value:25},{label:'1.5×',value:50},{label:'2×',value:100}]" /></div>
    <span class="ai-label">Edge TTS</span>
  </section>
</template>

<style scoped>
.player{display:flex;align-items:center;min-height:48px;margin:10px 0 16px;padding:5px 12px;gap:12px;border:1px solid #c9d9cd;border-radius:999px;background:rgba(220,234,223,.72);box-shadow:0 5px 16px rgba(23,79,56,.05)}
.play,.repeat{display:grid;place-items:center;border:0;cursor:pointer}.play{width:32px;height:32px;font-size:15px;flex:0 0 32px;border-radius:50%;background:#174F38;color:#fff}.repeat{width:28px;height:28px;border-radius:50%;background:transparent;color:#527161;font-size:16px}.play:disabled,.repeat:disabled{cursor:not-allowed;opacity:.5}
.track{flex:1;min-width:80px}.track :deep(.el-slider__button){width:10px;height:10px;border-width:2px}.time-display{min-width:82px;color:#527161;font-size:11px;font-variant-numeric:tabular-nums;text-align:center;white-space:nowrap}.speed-wrap{display:flex;align-items:center}.speed-control{--el-segmented-bg-color:rgba(255,255,255,.55);--el-segmented-item-selected-bg-color:#fff;--el-segmented-item-selected-color:#174F38;--el-border-radius-base:999px;min-height:27px;padding:2px}.speed-control :deep(.el-segmented__item){min-width:44px;min-height:23px;padding:0 6px;border-radius:999px;color:#527161;font-size:11px;font-weight:700;white-space:nowrap}.ai-label{color:#6b8175;font-size:10px;white-space:nowrap}.spinner{width:14px;height:14px;border:2px solid rgba(255,255,255,.45);border-top-color:#fff;border-radius:50%;animation:spin .8s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}
@media(max-width:760px){.player{flex-wrap:wrap;border-radius:20px}.track{min-width:calc(100% - 92px)}.speed-wrap:first-of-type{margin-left:44px}.ai-label{margin-left:auto}}
</style>
