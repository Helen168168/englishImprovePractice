import { createRouter, createWebHistory } from 'vue-router'
import PracticeEditor from './views/PracticeEditor.vue'
import ReviewCenter from './views/ReviewCenter.vue'

export default createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/practice/new' },
    { path: '/practice/new', component: PracticeEditor },
    { path: '/practice/:id', component: PracticeEditor, props: true },
    { path: '/review', component: ReviewCenter },
  ],
})
