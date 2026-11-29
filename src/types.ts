export type Mastery = 'learning' | 'mastered' | 'review'

export interface Exercise {
  id: string
  title: string
  topic: string
  date: string
  original: string
  translation: string
  dictation: string
  mistakes: string
  patterns: string
  structure: string
  grammar: string
  analysis: string
  summary: string
  reflection: string
  todayChallenges: string
  longTermProblems: string
  practiceSteps: string
  xiaohongshuContent: string
  nextReviewAt: string
  reviewCount: number
  mastery: Mastery
  createdAt: string
  updatedAt: string
}

export const emptyExercise = (): Exercise => {
  const now = new Date()
  const next = new Date(now); next.setDate(next.getDate() + 1)
  return {
    id: crypto.randomUUID(), title: '', topic: '', date: now.toISOString().slice(0, 10),
    original: '', translation: '', dictation: '',
    mistakes: '', patterns: '', structure: '', grammar: '', analysis: '', summary: '', reflection: '',
    todayChallenges: '', longTermProblems: '听一句话时还停留在某个单词，整句话都练完了，反应跟不上。\n较长的句子听到后半部分时，容易忘记前面说了什么，最后整句就混乱了。\n听到每个单词后都急着翻译成中文，结果单词虽然听到了，却来不及理解整句话。', practiceSteps: '听写 → 对照原文 → 慢速反复听 → 跟着音频读 → 用自己的话复述', xiaohongshuContent: '',
    nextReviewAt: next.toISOString().slice(0, 10), reviewCount: 0, mastery: 'learning',
    createdAt: now.toISOString(), updatedAt: now.toISOString(),
  }
}
