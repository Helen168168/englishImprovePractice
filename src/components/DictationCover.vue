<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { toPng } from 'html-to-image'

const props = defineProps<{
  title: string
  date: string
  score: number
  dictation: string
  original: string
}>()

const poster = ref<HTMLElement | null>(null)
const comparisonPoster = ref<HTMLElement | null>(null)
const dictationCopy = ref<HTMLElement | null>(null)
const originalCopy = ref<HTMLElement | null>(null)
const seriesLabel = computed(() => {
  const explicitDay = props.title.match(/第\s*(\d+)\s*天/)?.[1]
  const day = explicitDay || props.title.match(/\d+/)?.[0] || '1'
  return `第${day}天 · 英语听写挑战`
})
const scoreFontSize = computed(() => {
  const digits = String(Math.abs(props.score)).length
  if (digits >= 3) return '430px'
  if (digits === 2) return '680px'
  return '720px'
})
const scoreUnitFontSize = computed(() => String(Math.abs(props.score)).length >= 3 ? '96px' : '112px')
const scoreUnitLeft = computed(() => String(Math.abs(props.score)).length === 1 ? '430px' : '780px')
const seriesFontSize = computed(() => {
  const weightedLength = Math.max(seriesLabel.value.length * .82, 1)
  return `${Math.min(88, Math.max(48, Math.floor(980 / weightedLength)))}px`
})

function fits(element: HTMLElement) {
  return element.scrollHeight <= element.clientHeight + 1 && element.scrollWidth <= element.clientWidth + 1
}

function fitComparisonText(element: HTMLElement, label: string) {
  element.style.fontSize = '37px'
  element.style.lineHeight = '43px'
  if (fits(element)) return
  for (let fontSize = 36; fontSize >= 30; fontSize -= 1) {
    element.style.fontSize = `${fontSize}px`
    const minimumLineHeight = Math.ceil(fontSize * 1.15)
    const startingLineHeight = Math.min(43, Math.round(fontSize * 1.3))
    for (let lineHeight = startingLineHeight; lineHeight >= minimumLineHeight; lineHeight -= 1) {
      element.style.lineHeight = `${lineHeight}px`
      if (fits(element)) return
    }
  }
  throw new Error(`${label}超出卡片容量，请缩短内容后再导出`)
}

function saveImage(dataUrl: string, filename: string) {
  const link = document.createElement('a')
  link.download = filename
  link.href = dataUrl
  link.click()
}

async function download() {
  if (!poster.value || !comparisonPoster.value || !dictationCopy.value || !originalCopy.value) {
    throw new Error('海报尚未准备完成')
  }
  await nextTick()
  fitComparisonText(dictationCopy.value, '“我的听写”')
  fitComparisonText(originalCopy.value, '“英文原文”')

  const exportOptions = {
    width: 1080,
    height: 1440,
    pixelRatio: 1,
    cacheBust: true,
    backgroundColor: '#FAF7EF',
  }
  const coverDataUrl = await toPng(poster.value, exportOptions)
  const comparisonDataUrl = await toPng(comparisonPoster.value, exportOptions)
  saveImage(coverDataUrl, `英语听写-${props.date || '今日'}-${props.score}分-第1页.png`)
  saveImage(comparisonDataUrl, `英语听写-${props.date || '今日'}-听写对照-第2页.png`)
  return { cover: coverDataUrl, comparison: comparisonDataUrl }
}

defineExpose({ download })
</script>

<template>
  <div class="poster-stage" aria-hidden="true">
    <article ref="poster" class="dictation-poster">
      <div class="cover-series" :style="{ fontSize: seriesFontSize }">{{ seriesLabel }}</div>
      <svg class="cover-blob" viewBox="0 0 1080 1440" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
        <path fill="#DCEADF" d="M 30 465 C 85 302, 239 351, 407 328 C 539 311, 643 242, 782 242 C 921 242, 1036 335, 1048 453 C 1059 547, 1005 601, 982 682 C 958 775, 905 839, 810 895 C 715 950, 582 985, 446 978 C 286 971, 143 928, 70 822 C 13 741, -8 587, 30 465 Z" />
      </svg>
      <div class="cover-score"><div class="score-group"><span class="score-number"><b :style="{ fontSize: scoreFontSize }">{{ score }}</b></span><span class="score-unit" :style="{ fontSize: scoreUnitFontSize, left: scoreUnitLeft }">分</span></div></div>
      <h1 class="cover-question">这段英语，<br />我听错了<span>哪些词</span>？</h1>
    </article>

    <article ref="comparisonPoster" class="comparison-poster">
      <svg class="comparison-title-blob" viewBox="0 0 1080 1440" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
        <path fill="#DCEADF" d="M 29 174 C 48 119, 121 92, 222 92 C 332 92, 431 68, 516 64 C 591 60, 643 95, 653 142 C 664 192, 621 237, 539 250 C 431 267, 325 254, 222 264 C 124 274, 52 276, 33 229 C 24 211, 22 191, 29 174 Z" />
      </svg>
      <div class="comparison-series">{{ seriesLabel }}</div>
      <h1 class="comparison-heading">听写对照</h1>
      <section class="comparison-card comparison-dictation">
        <span class="comparison-tag">我的听写</span>
        <p ref="dictationCopy" class="comparison-copy">{{ dictation }}</p>
      </section>
      <section class="comparison-card comparison-original">
        <span class="comparison-tag">英文原文</span>
        <p ref="originalCopy" class="comparison-copy">{{ original }}</p>
      </section>
    </article>
  </div>
</template>

<style scoped>
.poster-stage{position:fixed;left:-12000px;top:0;width:1080px;height:1440px;pointer-events:none;z-index:-1}
.dictation-poster{position:relative;box-sizing:border-box;width:1080px;height:1440px;overflow:hidden;background:#FAF7EF;color:#174F38;font-family:"Microsoft YaHei",Arial,sans-serif;padding:60px}
.cover-series{position:absolute;z-index:2;left:62px;right:58px;top:80px;overflow:hidden;line-height:1;font-weight:900;letter-spacing:0;white-space:nowrap}
.cover-blob{position:absolute;z-index:0;inset:0;width:1080px;height:1440px}
.cover-score{position:absolute;z-index:1;left:60px;right:30px;top:325px;height:575px;display:flex;align-items:flex-end;color:#174F38;white-space:nowrap}
.score-group{position:relative;width:100%;height:100%}
.score-number{position:absolute;left:0;bottom:0;display:inline-flex;align-items:flex-end;justify-content:center;box-sizing:border-box;padding:10px}
.cover-score b{font-family:Arial,"Microsoft YaHei",sans-serif;line-height:.82;font-weight:900;letter-spacing:-24px}
.score-unit{position:absolute;top:565px;font-size:112px;line-height:1;font-weight:900}
.cover-question{position:absolute;z-index:2;left:62px;right:42px;top:995px;margin:0;color:#174F38;font-size:114px;line-height:1.35;font-weight:900;text-align:left;letter-spacing:-3px}
.cover-question span{position:relative;display:inline-block}
.cover-question span::after{content:"";position:absolute;left:0;right:0;bottom:-6px;height:10px;border-radius:8px;background:#A14F3E;transform:rotate(-2deg)}
.poster-header{position:relative;height:150px;z-index:1}
.poster-header h1{margin:0;font-size:68px;line-height:1;font-weight:900;letter-spacing:-3px}
.poster-meta{display:flex;justify-content:space-between;align-items:center;margin:18px 4px 0;font-size:30px;line-height:1;font-weight:700}
.poster-meta strong:first-child{max-width:640px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.score-card{position:relative;z-index:1;box-sizing:border-box;height:220px;border-radius:42px;background:#DFEEE4;display:flex;align-items:center;justify-content:space-between;padding:34px 40px}
.score-main>span{display:block;font-size:34px;font-weight:700;line-height:1}
.score-main>div{display:flex;align-items:flex-end;height:112px;margin-top:4px}
.score-main b{font-family:Arial,sans-serif;font-size:118px;line-height:1;font-weight:900;letter-spacing:-5px}
.score-main em{margin:0 0 10px 16px;font-size:42px;line-height:1;font-weight:800;font-style:normal}
.score-card h2{max-width:570px;margin:35px 0 0;font-size:44px;line-height:1.15;font-weight:900;text-align:right}
.content-card{position:relative;z-index:1;box-sizing:border-box;height:390px;margin-top:28px;border-radius:34px;background:#fff;padding:108px 32px 30px;overflow:hidden}
.card-tag{position:absolute;left:28px;top:32px;box-sizing:border-box;min-width:156px;height:52px;border-radius:26px;padding:0 24px;color:#fff;font-size:27px;line-height:52px;font-weight:700;text-align:center}
.dictation-card .card-tag{background:#A14F3E}
.original-card .card-tag{background:#366756}
.content-card p{margin:0;color:#222222;font-family:Arial,"Microsoft YaHei",sans-serif;font-weight:650;line-height:1.36;white-space:normal;overflow:hidden;overflow-wrap:anywhere}
.dictation-poster footer{position:absolute;z-index:1;left:0;right:0;bottom:62px;color:#245440;font-size:30px;line-height:1;font-weight:800;text-align:center}
.comparison-poster{position:absolute;left:0;top:0;box-sizing:border-box;width:1080px;height:1440px;overflow:hidden;background:#FAF7EF;color:#174F38;font-family:"Microsoft YaHei",Arial,sans-serif}
.comparison-title-blob{position:absolute;z-index:0;inset:0;width:1080px;height:1440px}
.comparison-series{position:absolute;z-index:2;left:44px;top:22px;font-size:36px;line-height:1;font-weight:800;white-space:nowrap}
.comparison-heading{position:absolute;z-index:2;left:64px;top:96px;margin:0;font-size:126px;line-height:1;font-weight:900;letter-spacing:-5px;white-space:nowrap}
.comparison-card{position:absolute;z-index:2;left:28px;box-sizing:border-box;width:1024px;height:548px;border-radius:42px;padding:106px 34px 32px;overflow:hidden}
.comparison-dictation{background:#fff}
.comparison-dictation{top:292px}
.comparison-original{top:864px;background:#DCEADF}
.comparison-tag{position:absolute;left:28px;top:20px;box-sizing:border-box;width:276px;height:68px;border-radius:34px;padding:0;color:#fff;font-size:42px;line-height:68px;font-weight:800;text-align:center}
.comparison-dictation .comparison-tag{background:#A14F3E}
.comparison-original .comparison-tag{background:#174F38}
.comparison-copy{box-sizing:border-box;width:100%;height:410px;margin:0;overflow:hidden;color:#1E3028;font-family:Arial,"Microsoft YaHei",sans-serif;font-size:37px;line-height:43px;font-weight:500;text-align:left;white-space:normal;overflow-wrap:anywhere;word-break:break-word}
</style>
