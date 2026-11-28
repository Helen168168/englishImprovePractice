<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessageBox } from 'element-plus'
import { Search, Delete } from '@element-plus/icons-vue'
import { useExerciseStore } from '../stores/exercises'

const store = useExerciseStore(), query = ref(''), filter = ref('all')
const today = new Date().toISOString().slice(0, 10)
const list = computed(() => store.ordered.filter(x => {
  const match = `${x.title} ${x.topic} ${x.original}`.toLowerCase().includes(query.value.toLowerCase())
  return match && (filter.value === 'all' || filter.value === 'due' && x.nextReviewAt <= today && x.mastery !== 'mastered' || filter.value === x.mastery)
}))
const due = computed(() => store.items.filter(x => x.nextReviewAt <= today && x.mastery !== 'mastered').length)
async function remove(id: string) { await ElMessageBox.confirm('删除后无法恢复，确定删除这条练习吗？', '删除练习', { type: 'warning' }); await store.remove(id) }
async function review(item: typeof store.items[number]) {
  item.reviewCount += 1
  await store.save(item)
  location.href = `/practice/${item.id}`
}
onMounted(store.load)
</script>

<template><div class="page"><header class="page-head"><div><span class="eyebrow">REVIEW CENTER</span><h1>复习中心</h1><p>重温薄弱点，把一次练习变成长久掌握。</p></div><el-button type="primary" size="large" @click="$router.push('/practice/new')">新建练习</el-button></header>
  <div class="stats"><div><b>{{ store.items.length }}</b><span>累计练习</span></div><div><b>{{ due }}</b><span>待复习</span></div><div><b>{{ store.items.reduce((n,x)=>n+x.reviewCount,0) }}</b><span>复习次数</span></div><div><b>{{ store.items.filter(x=>x.mastery==='mastered').length }}</b><span>已掌握</span></div></div>
  <el-card shadow="never"><div class="filters"><el-input v-model="query" :prefix-icon="Search" placeholder="搜索标题、主题或原文" clearable/><el-radio-group v-model="filter"><el-radio-button value="all">全部</el-radio-button><el-radio-button value="due">待复习</el-radio-button><el-radio-button value="review">需加强</el-radio-button><el-radio-button value="mastered">已掌握</el-radio-button></el-radio-group></div>
    <el-empty v-if="!list.length" description="还没有符合条件的练习" />
    <div v-else class="history"><article v-for="item in list" :key="item.id"><div class="date"><b>{{ item.date.slice(8) }}</b><span>{{ item.date.slice(0,7) }}</span></div><div class="history-main"><div><el-tag size="small" type="success">已练习 {{ item.reviewCount + 1 }} 次</el-tag><el-tag size="small" effect="plain">{{ item.topic || '未分类' }}</el-tag><el-tag v-if="item.nextReviewAt<=today && item.mastery!=='mastered'" size="small" type="warning">待复习</el-tag></div><h3>{{ item.title }}</h3><p>{{ item.original.slice(0,140) }}{{ item.original.length>140?'…':'' }}</p><small>下次复习 {{ item.nextReviewAt }}</small></div><div class="row-actions"><el-button @click="review(item)">查看 / 复习</el-button><el-button circle type="danger" plain :icon="Delete" @click="remove(item.id)"/></div></article></div>
  </el-card></div></template>
