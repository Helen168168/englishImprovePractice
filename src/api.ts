import axios from 'axios'

export const api = axios.create({ baseURL: '/api', timeout: 12000 })
export interface Analysis { analysis: string; patterns: string; structure: string }

export async function analyzeText(text: string): Promise<Analysis> {
  const { data } = await api.post<Analysis>('/analyze', { text }); return data
}
export async function scoreDictation(original: string, dictation: string) {
  const { data } = await api.post<{ score: number; missing: string[]; extra: string[]; diagnosis: string }>('/dictation/score', { original, dictation }); return data
}
export async function analyzeSpeaking(text: string) {
  const { data } = await api.post<{ analysis: string }>('/speaking/analyze', { text }); return data.analysis
}
export async function generateXiaohongshu(payload: Record<string, string | number>) {
  const { data } = await api.post<{ content: string }>('/xiaohongshu/generate', payload); return data.content
}
export async function translateToChinese(text: string) {
  const { data } = await api.post<{ translation: string }>('/translate', { text }); return data.translation
}
