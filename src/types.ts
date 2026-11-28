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
    todayChallenges: '', longTermProblems: '听一句话时还停留在某个单词，整句话都练完了，反应跟不上。\n复合句子结构不熟悉，常常听懂了前半部分，后半部分接不上，就混乱了。\n按照中式思维去理解整句话，导致听了每个单词，但是串起来中文一时翻译不出来。', practiceSteps: '听写 → 对照 → 变速精听 → 影子跟读 → 口述复盘', xiaohongshuContent: '',
    nextReviewAt: next.toISOString().slice(0, 10), reviewCount: 0, mastery: 'learning',
    createdAt: now.toISOString(), updatedAt: now.toISOString(),
  }
}
