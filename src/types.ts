export type Mastery = 'learning' | 'mastered' | 'review'

export interface Exercise {
  id: string
  title: string
  date: string
  original: string
  dictation: string
  mistakes: string
  patterns: string
  structure: string
  summary: string
  reflection: string
  xiaohongshuContent: string
  nextReviewAt: string
  reviewCount: number
  mastery: Mastery
}

export const emptyExercise = (): Exercise => {
  const now = new Date()
  const next = new Date(now); next.setDate(next.getDate() + 1)
  return {
    id: crypto.randomUUID(), title: '', date: now.toISOString().slice(0, 10),
    original: '', dictation: '', mistakes: '', patterns: '', structure: '', summary: '', reflection: '', xiaohongshuContent: '',
    nextReviewAt: next.toISOString().slice(0, 10), reviewCount: 0, mastery: 'learning',
  }
}
