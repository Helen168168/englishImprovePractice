<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { MagicStick, Check, Microphone, Picture } from '@element-plus/icons-vue'
import { emptyExercise, type Exercise } from '../types'
import { useExerciseStore } from '../stores/exercises'
import SpeechPlayer from '../components/SpeechPlayer.vue'
import DictationCover from '../components/DictationCover.vue'
import { analyzeSpeaking, analyzeText, generateXiaohongshu, scoreDictation } from '../api'
import { exerciseDb } from '../db'

const route = useRoute(), router = useRouter(), store = useExerciseStore()
const form = reactive<Exercise>(emptyExercise()), analyzing = ref(false), scoring = ref(false), speakingAnalysis = ref(false), generatingPost = ref(false), recording = ref(false), score = ref<number | null>(null)
const dictationMode = ref(false)
const coverRef = ref<InstanceType<typeof DictationCover> | null>(null)
const coverPreview = ref<{ cover: string; comparison: string } | null>(null)
const listeningMode = ref<'meaning' | 'dictation'>('meaning')
let recognition: { start: () => void; stop: () => void; onresult: ((event: any) => void) | null; onend: (() => void) | null; onerror: (() => void) | null; lang: string; continuous: boolean; interimResults: boolean } | null = null
const sections = ['听写读', '复盘', '媒体内容']
const dailyQuotes = [
  { en: 'Consistency matters more than perfection.', zh: '坚持比完美更重要。' },
  { en: "Don't let the fear of making mistakes hold you back.", zh: '不要让害怕犯错成为阻碍你前进的理由。' },
  { en: 'The more you practice, the more confident you become.', zh: '练习得越多，你就越自信。' },
  { en: 'Small steps every day lead to big changes over time.', zh: '每天进步一点点，时间终将带来巨大的改变。' },
  { en: "Learning English is not about passing a test. It's about opening doors to a bigger world.", zh: '学习英语不是为了通过考试，而是为了打开通往更广阔世界的大门。' },
  { en: "You don't have to be great to start, but you have to start to become great.", zh: '你不必足够优秀才开始，但你必须开始，才能变得优秀。' },
  { en: 'Mistakes are not failures. They are part of the learning process.', zh: '犯错不是失败，而是学习过程的一部分。' },
  { en: 'Every time you step outside your comfort zone, you give yourself a chance to grow.', zh: '每一次走出舒适区，都是在给自己一次成长的机会。' },
  { en: 'Knowledge becomes powerful when you put it into practice.', zh: '知识只有付诸实践，才能真正产生力量。' },
  { en: "Don't just learn English. Live in English.", zh: '不要只是学习英语，而是让英语成为生活的一部分。' },
]
const quoteDate = new Date()
const dailyQuote = dailyQuotes[Math.floor(new Date(quoteDate.getFullYear(), quoteDate.getMonth(), quoteDate.getDate()).getTime() / 86400000) % dailyQuotes.length]
const fixedLongTermProblems = '听一句话时还停留在某个单词，整句话都练完了，反应跟不上。\n较长的句子听到后半部分时，容易忘记前面说了什么，最后整句就混乱了。\n听到每个单词后都急着翻译成中文，结果单词虽然听到了，却来不及理解整句话。'
const active = ref(0)
const listeningGuides = computed(() => {
  const guides: Array<{ sentence: string; meaning: string; dictation: string }> = []
  let current: { sentence: string; meaning: string; dictation: string } | null = null
  for (const rawLine of form.structure.split('\n')) {
    const line = rawLine.trim()
    if (line.startsWith('• 原句：')) {
      if (current && (current.meaning || current.dictation)) guides.push(current)
      current = { sentence: line.slice('• 原句：'.length), meaning: '', dictation: '' }
    } else if (current && line.startsWith('理解意群：')) {
      current.meaning = line.slice('理解意群：'.length)
    } else if (current && line.startsWith('听写意群：')) {
      current.dictation = line.slice('听写意群：'.length)
    }
  }
  if (current && (current.meaning || current.dictation)) guides.push(current)
  return guides
})
const meaningListeningChunks = computed(() => listeningGuides.value.flatMap(guide =>
  guide.meaning.split(/\s+\/\s+/).map(chunk => chunk.trim()).filter(Boolean)
))
const dictationListeningChunks = computed(() => listeningGuides.value.flatMap(guide =>
  guide.dictation.split(/\s+\/\s+/).map(chunk => chunk.trim()).filter(Boolean)
))
const structureForDisplay = computed(() => form.structure
  .split('\n')
  .filter(line => {
    const value = line.trim()
    return !value.startsWith('理解意群：') && !value.startsWith('听写意群：')
  })
  .join('\n')
  .replace(/\n{3,}/g, '\n\n')
  .trim()
)
function plainAnalysis(value: string) {
  return value.replace(/^#{1,6}\s*/gm, '').replace(/`/g, '').replace(/^[-*]\s+/gm, '• ').replace(/^>\s*/gm, '')
}
async function hydrate() {
  if (route.params.id && route.params.id !== 'new') {
    const found = await exerciseDb.get(String(route.params.id))
    if (found) {
      Object.assign(form, found)
      form.longTermProblems = fixedLongTermProblems
      const outdatedAnalysis = form.original.trim() && (
        !form.structure?.trim() || form.structure.includes('听的时候可以这样分段')
      )
      if (outdatedAnalysis) {
        try {
          const result = await analyzeText(form.original)
          form.analysis = result.analysis
          form.patterns = result.patterns
          form.structure = result.structure
          await store.save(form)
        } catch {
          // Keep the saved result available when the local analysis service is offline.
        }
      }
      if (!form.analysis) form.analysis = [form.patterns, form.structure, form.grammar].filter(Boolean).join('\n\n')
      form.analysis = plainAnalysis(form.analysis)
    }
  } else {
    const fresh = emptyExercise()
    const exercises = await exerciseDb.all()
    const latestDay = exercises.reduce((maxDay, exercise) => {
      const matchedDay = exercise.title.match(/第\s*(\d+)\s*天/)?.[1]
      return Math.max(maxDay, matchedDay ? Number(matchedDay) : 0)
    }, 0)
    fresh.title = `第 ${latestDay + 1} 天打卡`
    Object.assign(form, fresh)
  }
}
async function save() { if (!form.title.trim() || !form.original.trim()) return ElMessage.warning('请填写标题和英文原文'); await store.save(form); ElMessage.success('练习已保存到本地'); router.replace(`/practice/${form.id}`) }
async function analyze() {
  if (!form.original.trim()) return ElMessage.warning('请先粘贴英文原文')
  analyzing.value = true
  try {
    const result = await analyzeText(form.original)
    form.analysis = result.analysis
    form.patterns = result.patterns
    form.structure = result.structure
    ElMessage.success('分析完成')
  } catch { ElMessage.error('分析服务未启动，请先运行 FastAPI 后端') } finally { analyzing.value = false }
}
async function scoreIt() {
  if (!form.original.trim()) return ElMessage.warning('请先填写英文原文')
  if (!form.dictation.trim()) return ElMessage.warning('请先完成听写内容')
  scoring.value = true
  try { const result = await scoreDictation(form.original, form.dictation); score.value = result.score; form.mistakes = result.diagnosis } catch { ElMessage.error('评分服务未启动') } finally { scoring.value = false }
}
async function generateDictationCover() {
  if (!form.original.trim()) return ElMessage.warning('请先填写英文原文')
  if (!form.dictation.trim()) return ElMessage.warning('请先完成听写内容')
  scoring.value = true
  try {
    const result = await scoreDictation(form.original, form.dictation)
    score.value = result.score
    form.mistakes = result.diagnosis
    await nextTick()
    coverPreview.value = await coverRef.value?.download() || null
    ElMessage.success('小红书轮播第 1、2 页已生成并下载')
  } catch (error) { ElMessage.error(error instanceof Error ? error.message : '封面生成失败，请确认评分服务已启动') }
  finally { scoring.value = false }
}
async function startDictation(mode: 'meaning' | 'dictation') {
  if (!form.original.trim()) return ElMessage.warning('请先粘贴英文原文')
  listeningMode.value = mode
  await analyze()
  dictationMode.value = true
}
function startShadowing() {
  if (!form.original.trim()) return ElMessage.warning('请先粘贴英文原文')
  dictationMode.value = false
}
function toggleRecording() {
  if (recording.value) { recognition?.stop(); return }
  const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
  if (!SpeechRecognition) return ElMessage.error('当前浏览器不支持语音识别，请使用最新版 Chrome 或 Edge')
  const instance = new SpeechRecognition()
  recognition = instance
  instance.lang = 'en-US'; instance.continuous = true; instance.interimResults = true
  const existing = form.summary.trim()
  instance.onresult = (event: any) => {
    let finalText = '', interimText = ''
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const text = event.results[i][0].transcript
      if (event.results[i].isFinal) finalText += text + ' '; else interimText += text
    }
    if (finalText) form.summary = `${form.summary.trim()} ${finalText}`.trim()
    if (!finalText && interimText && !form.summary.trim()) form.summary = interimText
  }
  instance.onend = () => { recording.value = false }
  instance.onerror = () => { recording.value = false; ElMessage.error('语音识别失败，请检查麦克风权限') }
  form.summary = existing
  instance.start(); recording.value = true
}
async function analyzeOralSummary() {
  if (!form.summary.trim()) return ElMessage.warning('请先录制或填写英语口述内容')
  speakingAnalysis.value = true
  try { form.reflection = await analyzeSpeaking(form.summary); ElMessage.success('口述分析完成') }
  catch { ElMessage.error('口述分析服务未启动') }
  finally { speakingAnalysis.value = false }
}
async function generatePost() {
  if (!form.original.trim() || !form.dictation.trim()) return ElMessage.warning('请先完成英文原文和听写内容')
  form.todayChallenges = form.mistakes
  form.longTermProblems = fixedLongTermProblems
  generatingPost.value = true
  try {
    const dictationResult = await scoreDictation(form.original, form.dictation)
    score.value = dictationResult.score
    form.mistakes = dictationResult.diagnosis
    form.xiaohongshuContent = await generateXiaohongshu({
      title: form.title, todayChallenges: form.mistakes, longTermProblems: fixedLongTermProblems,
      practiceSteps: form.practiceSteps, original: form.original, dictation: form.dictation,
      score: dictationResult.score, reflection: form.reflection, mistakes: form.mistakes,
      patterns: form.analysis, structure: '', grammar: '',
    })
    ElMessage.success('小红书内容已生成')
  } catch { ElMessage.error('内容生成服务未启动') }
  finally { generatingPost.value = false }
}
async function copyPost() {
  if (!form.xiaohongshuContent) return
  await navigator.clipboard.writeText(form.xiaohongshuContent)
  ElMessage.success('已复制，可直接粘贴到小红书')
}
onMounted(hydrate); watch(() => route.params.id, hydrate)
</script>

<template>
  <div class="page">
    <DictationCover ref="coverRef" :title="form.title" :date="form.date" :score="score ?? 0" :dictation="form.dictation" :original="form.original" />
    <header class="page-head practice-toolbar"><div class="daily-quote"><strong>{{ dailyQuote.en }}</strong><span>{{ dailyQuote.zh }}</span></div><div class="practice-row"><div class="inline-field title-field"><span>打卡标题</span><el-input v-model="form.title" placeholder="第 26 天打卡" /></div><div class="inline-field review-field"><span>下次复习</span><el-date-picker v-model="form.nextReviewAt" value-format="YYYY-MM-DD" type="date" /></div><div class="inline-field mastery-field"><span>掌握状态</span><el-select v-model="form.mastery"><el-option label="学习" value="learning"/><el-option label="复习" value="review"/><el-option label="已掌握" value="mastered"/></el-select></div><el-button type="primary" size="large" :icon="Check" @click="save">保存练习</el-button></div></header>
    <div class="steps"><button v-for="(s,i) in sections" :key="s" :class="{active:active===i,done:active>i}" @click="active=i"><span>{{ i+1 }}</span>{{ s }}</button></div>
    <el-card v-show="active===0" shadow="never">
      <template #header><div class="card-title"><span class="shadowing-status">{{ dictationMode ? `${listeningMode === 'meaning' ? '理解意群' : '听写意群'} · 原文已隐藏` : '原文已显示' }}</span><div class="mode-buttons"><el-button :type="dictationMode && listeningMode === 'meaning' ? 'primary' : 'default'" :loading="analyzing && listeningMode === 'meaning'" @click="startDictation('meaning')">理解意群</el-button><el-button :type="dictationMode && listeningMode === 'dictation' ? 'primary' : 'default'" :loading="analyzing && listeningMode === 'dictation'" @click="startDictation('dictation')">听写意群</el-button><el-button :type="!dictationMode ? 'primary' : 'default'" @click="startShadowing">查看原文</el-button><el-button :disabled="dictationMode" :loading="scoring" @click="scoreIt">听写评分</el-button></div></div></template>
      <SpeechPlayer :text="form.original" :meaning-chunks="meaningListeningChunks" :dictation-chunks="dictationListeningChunks" :mode="listeningMode"/>
      <template v-if="!dictationMode"><label>英文原文<el-input v-model="form.original" type="textarea" :rows="7" placeholder="Paste today's English material here..."/></label></template>
      <div v-else class="hidden-original"><div class="hidden-icon">Aa</div><div><b>原文已隐藏</b><p>播放器将按照你选择的意群方式逐段朗读。</p></div></div>
      <div class="practice-grid bottom-practice"><label>听写内容<el-input v-model="form.dictation" type="textarea" :rows="9" placeholder="播放朗读，逐句写下你听到的内容..."/></label><label>听写困难原因分析<el-input v-model="form.mistakes" type="textarea" :rows="9" placeholder="自动评分后，将用简单的话说明哪些词没听清，以及可能的原因..."/></label></div>
      <el-alert v-if="score!==null && !dictationMode" :title="`本次听写得分：${score} 分`" type="success" :closable="false" show-icon/>
      <el-alert v-if="dictationMode" title="听写模式中不会显示评分和答案提示" type="info" :closable="false" show-icon/>
    </el-card>
    <el-card v-show="active===1" shadow="never">
      <template #header><div class="card-title"><span class="shadowing-status">句式分析 · 英语口述 · 学习复盘</span><el-button type="primary" plain :icon="MagicStick" :loading="analyzing" @click="analyze">自动分析句式</el-button></div></template>
      <div v-if="form.patterns || structureForDisplay" class="analysis-sections"><section v-if="form.patterns"><h3>实用短语</h3><div class="analysis-display">{{ form.patterns }}</div></section><section v-if="structureForDisplay"><h3>句式分析</h3><div class="analysis-display">{{ structureForDisplay }}</div></section></div>
      <div v-else-if="form.analysis" class="analysis-display">{{ form.analysis }}</div><div v-else class="analysis-empty"><span>Aa</span><p>点击“自动分析句式”，提取实用短语并讲解句式结构</p></div>
      <div class="card-title analysis-title"><label class="section-label">英语口述总结（语音转英文）</label><el-button :type="recording ? 'danger' : 'primary'" :icon="Microphone" @click="toggleRecording">{{ recording ? '停止录音' : '开始口述' }}</el-button></div>
      <div v-if="recording" class="recording-tip"><span></span>正在聆听，请用英语口述…</div>
      <el-input v-model="form.summary" type="textarea" :rows="7" placeholder="点击“开始口述”，识别的英文会显示在这里；也可以手动修改。" />
      <div class="card-title analysis-title"><div><h2>学习复盘</h2><p>查看当前水平、发挥得好的地方、需要提升的地方和下一次练习重点</p></div><el-button type="primary" plain :icon="MagicStick" :loading="speakingAnalysis" @click="analyzeOralSummary">自动分析口述</el-button></div>
      <el-input v-model="form.reflection" type="textarea" :rows="12" placeholder="完成口述后点击“自动分析口述”，查看四项学习复盘..." />
    </el-card>
    <el-card v-show="active===2" shadow="never">
      <template #header><div class="card-title"><span class="shadowing-status">生成小红书轮播封面和学习笔记</span><div class="mode-buttons"><el-button type="danger" :icon="Picture" :loading="scoring" @click="generateDictationCover">生成封面</el-button><el-button type="primary" :icon="MagicStick" :loading="generatingPost" @click="generatePost">一键生成内容</el-button></div></div></template>
      <div v-if="coverPreview" class="cover-previews"><div class="cover-preview"><h3>第 1 页 · 成绩封面</h3><img :src="coverPreview.cover" alt="成绩封面预览" /></div><div class="cover-preview"><h3>第 2 页 · 听写对照</h3><img :src="coverPreview.comparison" alt="听写对照预览" /></div></div>
      <section class="share-section"><div class="card-title"><div><h2>小红书学习记录</h2><p>自动核对原文与听写稿，结合当天分数和学习复盘生成笔记</p></div></div><template v-if="form.xiaohongshuContent"><div class="generated-head"><b>生成结果</b><el-button size="small" @click="copyPost">复制全文</el-button></div><el-input v-model="form.xiaohongshuContent" type="textarea" :rows="18" /></template></section>
    </el-card>
  </div>
</template>

<style scoped>
.cover-preview{margin-top:20px;padding:18px;border:1px solid #dceadf;border-radius:16px;background:#faf7ef;text-align:center}
.cover-preview h3{margin:0 0 14px;color:#174f38}
.cover-preview img{display:block;width:min(100%,420px);height:auto;margin:0 auto;border-radius:12px;box-shadow:0 10px 30px rgba(23,79,56,.14)}
.cover-previews{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}
.share-section>.two-col,.share-section>label{display:none}
.share-section .card-title p{font-size:0}
.share-section .card-title p::after{content:"自动核对原文与听写稿，结合当天分数和学习复盘，生成可直接发布的每日英语听写笔记";font-size:13px}
.practice-toolbar{display:block}
.daily-quote{display:flex;flex-direction:column;gap:4px;margin:0 0 16px!important;color:#174f38;line-height:1.3}
.daily-quote strong{font-family:Georgia,"Times New Roman",serif;font-size:25px;font-weight:700}
.daily-quote span{color:#527161;font-size:13px;font-weight:600}
.practice-row{display:flex;align-items:flex-end;gap:14px;width:100%;min-width:0}
.practice-row>.el-button{flex:0 0 auto;margin-left:auto;margin-bottom:1px}
:deep(.el-card__header){padding:5px 12px}
.inline-field{display:flex;flex-direction:column;align-items:flex-start;gap:4px;color:#527161;font-size:11px;font-weight:700;white-space:nowrap}
.title-field .el-input{width:170px}
.review-field .el-date-editor{width:140px!important}
.mastery-field .el-select{width:125px!important}
.inline-field :deep(.el-input__wrapper),.inline-field :deep(.el-select__wrapper){min-height:36px;border:0;border-radius:11px;background:rgba(255,255,255,.78);box-shadow:none!important}
.inline-field :deep(.el-input__inner),.inline-field :deep(.el-select__selected-item){color:#174f38;font-weight:650}
.inline-field :deep(.el-input__wrapper:hover),.inline-field :deep(.el-select__wrapper:hover),.inline-field :deep(.is-focus){box-shadow:0 0 0 1px #8faf98 inset!important}
@media(max-width:800px){.daily-quote strong{font-size:21px}.daily-quote span{font-size:12px}.practice-row{align-items:flex-start;flex-wrap:wrap}.inline-field{flex:1;min-width:150px}.title-field .el-input,.review-field .el-date-editor,.mastery-field .el-select{width:100%!important}.practice-row>.el-button{margin-left:auto}}
</style>
