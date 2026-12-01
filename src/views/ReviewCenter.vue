<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Search } from '@element-plus/icons-vue'
import { useExerciseStore } from '../stores/exercises'

const store = useExerciseStore(), query = ref(''), filter = ref('all')
const today = new Date().toISOString().slice(0, 10)
const list = computed(() => store.ordered.filter(x => {
  const match = `${x.title} ${x.original}`.toLowerCase().includes(query.value.toLowerCase())
  return match && (filter.value === 'all' || filter.value === 'due' && x.nextReviewAt <= today && x.mastery !== 'mastered' || filter.value === x.mastery)
}))
const due = computed(() => store.items.filter(x => x.nextReviewAt <= today && x.mastery !== 'mastered').length)
async function review(item: typeof store.items[number]) {
  item.reviewCount += 1
  await store.save(item)
  location.href = `/practice/${item.id}`
}
onMounted(store.load)
</script>

<template><div class="page"><header class="page-head"><div><span class="eyebrow">REVIEW CENTER</span><h1>复习中心</h1><p>重温薄弱点，把一次练习变成长久掌握。</p></div></header>
  <div class="stats"><div><b>{{ store.items.length }}</b><span>累计练习</span></div><div><b>{{ due }}</b><span>待复习</span></div><div><b>{{ store.items.reduce((n,x)=>n+x.reviewCount,0) }}</b><span>复习次数</span></div><div><b>{{ store.items.filter(x=>x.mastery==='mastered').length }}</b><span>已掌握</span></div></div>
  <el-card shadow="never"><div class="filters"><el-input v-model="query" :prefix-icon="Search" placeholder="搜索标题或原文" clearable/><el-radio-group v-model="filter"><el-radio-button value="all">全部</el-radio-button><el-radio-button value="due">待复习</el-radio-button><el-radio-button value="review">需加强</el-radio-button><el-radio-button value="mastered">已掌握</el-radio-button></el-radio-group></div>
    <el-empty v-if="!list.length" description="还没有符合条件的练习" />
    <div v-else class="history"><article v-for="item in list" :key="item.id"><div class="date"><b>{{ item.date.slice(8) }}</b><span>{{ item.date.slice(0,7) }}</span></div><div class="history-main"><div><el-tag size="small" type="success">已练习 {{ item.reviewCount + 1 }} 次</el-tag><el-tag v-if="item.nextReviewAt<=today && item.mastery!=='mastered'" size="small" type="warning">待复习</el-tag></div><h3>{{ item.title }}</h3><p>{{ item.original.slice(0,140) }}{{ item.original.length>140?'…':'' }}</p><small>下次复习 {{ item.nextReviewAt }}</small></div><div class="row-actions"><el-button @click="review(item)">复习</el-button></div></article></div>
  </el-card></div></template>

<style scoped>
.stats div{padding:12px 16px}
.stats b{font-size:24px;line-height:1.15}
.stats span{display:block;margin-top:3px}
.filters{align-items:center;padding:5px 0;margin-bottom:4px}
.filters :deep(.el-input__wrapper){min-height:36px;padding-top:0;padding-bottom:0;border:0;border-radius:11px;background:rgba(255,255,255,.78);box-shadow:0 0 0 1px #c9d9cd inset!important}
.filters :deep(.el-input__wrapper:hover),.filters :deep(.el-input__wrapper.is-focus){box-shadow:0 0 0 1px #8faf98 inset!important}
.filters :deep(.el-radio-button__inner){height:30px;padding:5px 15px;border-color:#c4d5c8;background:#eef3ea;color:#315f4c;line-height:18px;box-shadow:none}
.filters :deep(.el-radio-button:first-child .el-radio-button__inner){border-radius:10px 0 0 10px}
.filters :deep(.el-radio-button:last-child .el-radio-button__inner){border-radius:0 10px 10px 0}
.filters :deep(.el-radio-button__original-radio:checked + .el-radio-button__inner){border-color:#174f38;background:#174f38;color:#fff;box-shadow:-1px 0 0 0 #174f38}
.row-actions :deep(.el-button){min-height:36px;border-radius:11px}
.history{max-height:calc(100vh - 430px);min-height:220px;overflow-y:auto;padding-right:6px;scrollbar-width:thin;scrollbar-color:#b8cdbd transparent}
.history::-webkit-scrollbar{width:6px}
.history::-webkit-scrollbar-track{background:transparent}
.history::-webkit-scrollbar-thumb{border-radius:999px;background:#b8cdbd}
.history::-webkit-scrollbar-thumb:hover{background:#8faf98}
@media(max-width:800px){.history{max-height:58vh;min-height:260px}}
</style>
