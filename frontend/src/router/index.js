import { createRouter, createWebHistory } from 'vue-router'
import PortalLayout from '../layouts/PortalLayout.vue'
import LoginView from '../views/LoginView.vue'
import RegisterView from '../views/RegisterView.vue'
import AdminDashboardView from '../views/AdminDashboardView.vue'
import StaffDashboardView from '../views/StaffDashboardView.vue'
import UserDashboardView from '../views/UserDashboardView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      component: PortalLayout,
      redirect: '/register',
      children: [
        { path: 'login', name: 'login', component: LoginView },
        { path: 'register', name: 'register', component: RegisterView },
        { path: 'admin', name: 'admin-dashboard', component: AdminDashboardView, meta: { role: 'admin' } },
        { path: 'staff', name: 'staff-dashboard', component: StaffDashboardView, meta: { role: 'staff' } },
        { path: 'user', name: 'user-dashboard', component: UserDashboardView, meta: { role: 'user' } },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

router.beforeEach((to) => {
  const token = localStorage.getItem('trekToken')
  const role = localStorage.getItem('trekRole')

  if (to.meta.role && !token) return { name: 'login' }
  if (to.meta.role && role !== to.meta.role) {
    if (role === 'admin' || role === 'staff' || role === 'user') {
      return { path: `/${role}` }
    }
    return { name: 'login' }
  }
  if ((to.name === 'login' || to.name === 'register') && token) {
    if (role === 'admin' || role === 'staff' || role === 'user') {
      return { path: `/${role}` }
    }
  }
  return true
})

export default router
