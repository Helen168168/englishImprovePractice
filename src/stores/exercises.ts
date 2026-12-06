import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { exerciseDb } from '../db'
import type { Exercise } from '../types'

export const useExerciseStore = defineStore('exercises', () => {
  const items = ref<Exercise[]>([])
  const ordered = computed(() => [...items.value].sort((a, b) => b.date.localeCompare(a.date)))
  async function load() { items.value = await exerciseDb.all() }
  async function save(item: Exercise) {
    await exerciseDb.put({ ...item })
    const index = items.value.findIndex(x => x.id === item.id)
    if (index >= 0) items.value[index] = { ...item }; else items.value.push({ ...item })
  }
  return { items, ordered, load, save }
})
