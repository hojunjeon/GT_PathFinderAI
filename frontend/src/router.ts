import { createRouter, createWebHistory } from 'vue-router'

import AnalysisDetailView from './views/AnalysisDetailView.vue'
import DashboardView from './views/DashboardView.vue'
import LoginRejectedView from './views/LoginRejectedView.vue'
import LoginView from './views/LoginView.vue'
import NewAnalysisView from './views/NewAnalysisView.vue'
import ProfileView from './views/ProfileView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'dashboard', component: DashboardView },
    { path: '/login', name: 'login', component: LoginView },
    { path: '/login/rejected', name: 'login-rejected', component: LoginRejectedView },
    { path: '/profile', name: 'profile', component: ProfileView },
    { path: '/analyses/new', name: 'new-analysis', component: NewAnalysisView },
    { path: '/analyses/:id', name: 'analysis-detail', component: AnalysisDetailView, props: true },
  ],
})

export default router
