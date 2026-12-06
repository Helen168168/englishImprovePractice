import axios from 'axios'

export const api = axios.create({ baseURL: '/api', timeout: 12000 })
export interface Analysis { patterns: string; structure: string }

export async function analyzeText(text: string): Promise<Analysis> {
  const { data } = await api.post<Analysis>('/analyze', { text }, { timeout: 120000 }); return data
}
export function apiErrorMessage(error: unknown, fallback: string) {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string' && detail.trim()) return detail
    if (error.code === 'ECONNABORTED') return '请求超时，请稍后重试'
    if (!error.response) return '无法连接 FastAPI 后端，请确认服务已启动'
  }
  return fallback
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
export async function generateSpeech(text: string, rate: number, signal?: AbortSignal) {
  const { data } = await api.post<Blob>('/speech', { text, rate }, {
    responseType: 'blob',
    timeout: 180000,
    signal,
  })
  return data
}
