<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { MagicStick, Check, Microphone } from '@element-plus/icons-vue'
import { emptyExercise, type Exercise } from '../types'
import { useExerciseStore } from '../stores/exercises'
import SpeechPlayer from '../components/SpeechPlayer.vue'
import { analyzeSpeaking, analyzeText, generateXiaohongshu, scoreDictation } from '../api'
import { exerciseDb } from '../db'

const route = useRoute(), router = useRouter(), store = useExerciseStore()
const form = reactive<Exercise>(emptyExercise()), analyzing = ref(false), scoring = ref(false), speakingAnalysis = ref(false), generatingPost = ref(false), recording = ref(false), score = ref<number | null>(null)
const dictationMode = ref(false)
let recognition: { start: () => void; stop: () => void; onresult: ((event: any) => void) | null; onend: (() => void) | null; onerror: (() => void) | null; lang: string; continuous: boolean; interimResults: boolean } | null = null
const sections = ['朗读与听写', '句式与语法', '复述与复盘']
const fixedLongTermProblems = '听一句话时还停留在某个单词，整句话都练完了，反应跟不上。\n较长的句子听到后半部分时，容易忘记前面说了什么，最后整句就混乱了。\n听到每个单词后都急着翻译成中文，结果单词虽然听到了，却来不及理解整句话。'
const active = ref(0)
function plainAnalysis(value: string) {
  return value.replace(/^#{1,6}\s*/gm, '').replace(/`/g, '').replace(/^[-*]\s+/gm, '• ').replace(/^>\s*/gm, '')
}
async function hydrate() {
  if (route.params.id && route.params.id !== 'new') {
    const found = await exerciseDb.get(String(route.params.id))
    if (found) {
      Object.assign(form, found)
      form.longTermProblems = fixedLongTermProblems
      if (!form.analysis) form.analysis = [form.patterns, form.structure, form.grammar].filter(Boolean).join('\n\n')
      form.analysis = plainAnalysis(form.analysis)
    }
  } else Object.assign(form, emptyExercise())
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
function startDictation() {
  if (!form.original.trim()) return ElMessage.warning('请先粘贴英文原文')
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
  if (!form.mistakes.trim()) return ElMessage.warning('请先完成听写原因分析')
  form.todayChallenges = form.mistakes
  form.longTermProblems = fixedLongTermProblems
  generatingPost.value = true
  try {
    form.xiaohongshuContent = await generateXiaohongshu({
      title: form.title, todayChallenges: form.mistakes, longTermProblems: fixedLongTermProblems,
      practiceSteps: form.practiceSteps, original: form.original, mistakes: form.mistakes,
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
    <header class="page-head"><div><span class="eyebrow">DAILY PRACTICE</span><h1>{{ route.params.id ? '继续今天的练习' : '开始今天的练习' }}</h1><p>输入材料，完成听写、分析与复盘。</p></div><el-button type="primary" size="large" :icon="Check" @click="save">保存练习</el-button></header>
    <el-card class="meta" shadow="never"><el-form label-position="top"><el-row :gutter="18"><el-col :span="12"><el-form-item label="练习标题"><el-input v-model="form.title" placeholder="例如：How to build better habits" /></el-form-item></el-col><el-col :span="6"><el-form-item label="主题"><el-input v-model="form.topic" placeholder="演讲 / 生活 / 商务" /></el-form-item></el-col><el-col :span="6"><el-form-item label="日期"><el-date-picker v-model="form.date" type="date" value-format="YYYY-MM-DD" /></el-form-item></el-col></el-row></el-form></el-card>
    <div class="steps"><button v-for="(s,i) in sections" :key="s" :class="{active:active===i,done:active>i}" @click="active=i"><span>{{ i+1 }}</span>{{ s }}</button></div>
    <el-card v-show="active===0" shadow="never"><template #header><div class="card-title"><div><h2>朗读与听写</h2><span class="shadowing-status">{{ dictationMode ? '听写模式 · 原文已隐藏' : '跟读模式 · 原文已显示' }}</span></div><div class="mode-buttons"><el-button :type="dictationMode ? 'primary' : 'default'" @click="startDictation">听写模式</el-button><el-button :type="!dictationMode ? 'primary' : 'default'" @click="startShadowing">跟着音频读</el-button></div></div></template><template v-if="!dictationMode"><label>英文原文<el-input v-model="form.original" type="textarea" :rows="7" placeholder="Paste today's English material here..."/></label></template><div v-else class="hidden-original"><div class="hidden-icon">Aa</div><div><b>原文已隐藏</b><p>专心听声音并完成听写，需要跟读时请手动切换模式。</p></div></div><SpeechPlayer :text="form.original"/><div class="card-title practice-heading"><h2>听写练习</h2><el-button :disabled="dictationMode" :loading="scoring" @click="scoreIt">自动评分</el-button></div><div class="practice-grid bottom-practice"><label>听写内容<el-input v-model="form.dictation" type="textarea" :rows="9" placeholder="播放朗读，逐句写下你听到的内容..."/></label><label>听写困难原因分析<el-input v-model="form.mistakes" type="textarea" :rows="9" placeholder="自动评分后，将用简单的话说明哪些词没听清，以及可能的原因..."/></label></div><el-alert v-if="score!==null && !dictationMode" :title="`本次听写得分：${score} 分`" type="success" :closable="false" show-icon/><el-alert v-if="dictationMode" title="听写模式中不会显示评分和答案提示" type="info" :closable="false" show-icon/></el-card>
    <el-card v-show="active===1" shadow="never"><template #header><div class="card-title"><div><h2>实用短语与句式分析</h2><span class="shadowing-status">提取能直接使用的表达 · 分析 that、what 等句式 · 标出长句停顿</span></div><el-button type="primary" plain :icon="MagicStick" :loading="analyzing" @click="analyze">自动分析</el-button></div></template><div v-if="form.patterns || form.structure" class="analysis-sections"><section v-if="form.patterns"><h3>实用短语</h3><div class="analysis-display">{{ form.patterns }}</div></section><section v-if="form.structure"><h3>句式分析</h3><div class="analysis-display">{{ form.structure }}</div></section></div><div v-else-if="form.analysis" class="analysis-display">{{ form.analysis }}</div><div v-else class="analysis-empty"><span>Aa</span><p>点击“自动分析”，提取实用短语，分析句式并拆分较复杂的句子</p></div></el-card>
    <el-card v-show="active===2" shadow="never"><template #header><h2>复述与复盘</h2></template><div class="card-title"><label class="section-label">英语口述总结（语音转英文）</label><el-button :type="recording ? 'danger' : 'primary'" :icon="Microphone" @click="toggleRecording">{{ recording ? '停止录音' : '开始口述' }}</el-button></div><div v-if="recording" class="recording-tip"><span></span>正在聆听，请用英语口述…</div><el-input v-model="form.summary" type="textarea" :rows="7" placeholder="点击“开始口述”，识别的英文会显示在这里；也可以手动修改。" /><div class="card-title analysis-title"><div><h2>学习复盘</h2><p>查看当前水平、发挥得好的地方、需要提升的地方和下一次练习重点</p></div><el-button type="primary" plain :icon="MagicStick" :loading="speakingAnalysis" @click="analyzeOralSummary">自动分析口述</el-button></div><el-input v-model="form.reflection" type="textarea" :rows="12" placeholder="完成口述后点击“自动分析口述”，查看四项学习复盘..." /><section class="share-section"><div class="card-title"><div><h2>生成小红书学习记录</h2><p>今日卡点自动读取听写困难原因，长期问题使用固定内容</p></div><el-button type="primary" :icon="MagicStick" :loading="generatingPost" @click="generatePost">一键生成</el-button></div><div class="two-col"><label>今天的小卡点（来自听写原因分析）<el-input :model-value="form.mistakes" type="textarea" :rows="5" readonly placeholder="请先在朗读与听写页面完成自动评分" /></label><label>长期存在的问题（固定）<el-input :model-value="fixedLongTermProblems" type="textarea" :rows="5" readonly /></label></div><label>我的练习步骤<el-input v-model="form.practiceSteps" /></label><template v-if="form.xiaohongshuContent"><div class="generated-head"><b>生成结果</b><el-button size="small" @click="copyPost">复制全文</el-button></div><el-input v-model="form.xiaohongshuContent" type="textarea" :rows="18" /></template></section><div class="two-col"><label>下次复习日期<el-date-picker v-model="form.nextReviewAt" value-format="YYYY-MM-DD" type="date" /></label><label>掌握状态<el-select v-model="form.mastery"><el-option label="学习中" value="learning"/><el-option label="需要再次复习" value="review"/><el-option label="已掌握" value="mastered"/></el-select></label></div></el-card>
    <div class="nav-actions"><el-button :disabled="active===0" @click="active--">上一步</el-button><el-button v-if="active<2" type="primary" @click="active++">下一步</el-button><el-button v-else type="primary" @click="save">完成并保存</el-button></div>
  </div>
</template>
