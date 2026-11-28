import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { exerciseDb } from '../db'
import type { Exercise } from '../types'

export const useExerciseStore = defineStore('exercises', () => {
  const items = ref<Exercise[]>([])
  const loading = ref(false)
  const ordered = computed(() => [...items.value].sort((a, b) => b.date.localeCompare(a.date)))
  async function load() { loading.value = true; try { items.value = await exerciseDb.all() } finally { loading.value = false } }
  async function save(item: Exercise) {
    item.updatedAt = new Date().toISOString(); await exerciseDb.put({ ...item })
    const index = items.value.findIndex(x => x.id === item.id)
    if (index >= 0) items.value[index] = { ...item }; else items.value.push({ ...item })
  }
  async function remove(id: string) { await exerciseDb.remove(id); items.value = items.value.filter(x => x.id !== id) }
  return { items, ordered, loading, load, save, remove }
})
