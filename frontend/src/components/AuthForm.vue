<template>
  <div class="col-lg-5 offset-lg-1">
    <div class="card shadow-sm border-0">
      <div class="card-body p-4">
        <h2 class="h4 mb-3">{{ mode === 'register' ? 'Join SangSafar' : 'Welcome back' }}</h2>
        <form class="vstack gap-3" @submit.prevent="submit">
          <label v-if="mode === 'register'" class="form-label mb-0">
            Name
            <input v-model.trim="auth.name" class="form-control mt-1" required autocomplete="name" />
          </label>
          <label v-if="mode === 'login'" class="form-label mb-0">
            Sign in as
            <select v-model="selectedRole" class="form-select mt-1">
              <option value="user">User (Trekker)</option>
              <option value="staff">Staff</option>
              <option value="admin">Admin</option>
            </select>
          </label>
          <label class="form-label mb-0">
            Email
            <input v-model.trim="auth.email" class="form-control mt-1" required type="email" autocomplete="email" />
          </label>
          <label class="form-label mb-0">
            Password
            <input v-model="auth.password" class="form-control mt-1" required type="password" minlength="8" autocomplete="current-password" />
          </label>
          <button class="btn btn-success" :disabled="busy">
            {{ busy ? 'Please wait…' : mode === 'register' ? 'Create account' : 'Sign in' }}
          </button>
        </form>
        <RouterLink class="btn btn-link px-0 mt-2" :to="mode === 'register' ? '/login' : '/register'">
          {{ mode === 'register' ? 'Already registered? Sign in' : 'New trekker? Create an account' }}
        </RouterLink>
        <hr />
        <p class="small text-secondary mb-0">
          Staff and administrators sign in using accounts created by the administrator.
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { usePortalContext } from '../portalContext'

const props = defineProps({
  mode: {
    type: String,
    required: true,
  },
})

const { auth, busy, login, register } = usePortalContext()
const selectedRole = ref('user')

function submit() {
  if (props.mode === 'register') register()
  else login(selectedRole.value)
}
</script>
