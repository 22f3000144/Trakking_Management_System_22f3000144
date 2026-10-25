import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import App from '../App.vue'
import router from '../router'

describe('Portal routes', () => {
  it('renders the registration route inside the shared portal layout', async () => {
    localStorage.clear()
    await router.push('/register')
    await router.isReady()
    const wrapper = mount(App, { global: { plugins: [router] } })
    expect(wrapper.text()).toContain('SangSafar')
    expect(wrapper.text()).toContain('Create account')
  })

  it('offers role-specific sign-in options on the login route', async () => {
    localStorage.clear()
    await router.push('/login')
    await router.isReady()
    const wrapper = mount(App, { global: { plugins: [router] } })
    expect(wrapper.text()).toContain('Sign in as')
    expect(wrapper.text()).toContain('User (Trekker)')
    expect(wrapper.text()).toContain('Staff')
    expect(wrapper.text()).toContain('Admin')
  })

  it('defines separate views for auth and each dashboard role', () => {
    expect(router.getRoutes().map((route) => route.path)).toEqual(expect.arrayContaining([
      '/login', '/register', '/admin', '/staff', '/user',
    ]))
  })

  it('redirects unauthenticated dashboard visits to login', async () => {
    localStorage.clear()
    await router.push('/admin')
    expect(router.currentRoute.value.name).toBe('login')
  })
})
