<template>
  <div class="app-shell">
    <header class="navbar navbar-expand bg-white border-bottom sticky-top">
      <div class="container">
        <RouterLink class="navbar-brand fw-bold text-success" :to="user ? dashboardPath : '/register'">
          <span class="brand-mark" aria-hidden="true"></span>
          <span>SangSafar</span> <span class="brand-tagline fw-normal">Trekking</span>
        </RouterLink>
        <div v-if="user" class="d-flex align-items-center gap-3">
          <span class="small text-secondary">{{ user.name }} · {{ roleLabel }}</span>
          <button class="btn btn-outline-secondary btn-sm" @click="logout">Sign out</button>
        </div>
      </div>
    </header>

    <main class="container py-5">
      <div v-if="notice" class="alert" :class="noticeType === 'error' ? 'alert-danger' : 'alert-success'">
        {{ notice }}
      </div>
      <RouterView />
    </main>
    <footer class="container border-top py-3 small text-secondary">SangSafar · Trek responsibly and leave no trace.</footer>
  </div>
</template>

<script setup>
import { computed, onMounted, provide, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import api from '../api'
import { portalContextKey } from '../portalContext'

const router = useRouter()
const token = ref(localStorage.getItem('trekToken'))
const role = ref(localStorage.getItem('trekRole') || '')
const user = ref(JSON.parse(localStorage.getItem('trekUser') || 'null'))
const busy = ref(false)
const notice = ref('')
const noticeType = ref('success')
const dashboard = ref({})
const report = ref({ bookings_by_status: {}, popular_treks: [] })
const treks = ref([])
const people = ref([])
const bookings = ref([])
const participants = ref([])
const participantTrek = ref(null)
const staffMembers = computed(() => people.value.filter((person) => person.role === 'staff' && person.is_active))
const roleLabel = computed(() => ({ admin: 'Admin', staff: 'Trek staff', user: 'Trekker' })[role.value] || '')
const dashboardPath = computed(() => ({ admin: '/admin', staff: '/staff', user: '/user' })[role.value] || '/login')
const statCards = computed(() => [
  { label: 'Treks', value: dashboard.value.total_treks || 0 },
  { label: 'Trekkers', value: dashboard.value.total_users || 0 },
  { label: 'Trek staff', value: dashboard.value.total_staff || 0 },
  { label: 'Bookings', value: dashboard.value.total_bookings || 0 },
])
const auth = reactive({ name: '', email: '', password: '' })
const profile = reactive({ name: '', email: '', phone: '', date_of_birth: '', blood_group: '' })
const trekForm = reactive({
  name: '', location: '', description: '', difficulty: 'Moderate',
  duration_days: 1, total_slots: 10, start_date: '', end_date: '',
})
const staffForm = reactive({ name: '', email: '', password: '' })
const editingTrekId = ref(null)
const filters = reactive({ q: '', location: '', difficulty: '', duration_days: '' })
const exportState = ref('')
const adminSearch = ref('')

function notify(message, type = 'success') {
  notice.value = message
  noticeType.value = type
  window.setTimeout(() => { notice.value = '' }, 4500)
}

function explainError(error) {
  return error.response?.data?.error || error.response?.data?.message || error.message || 'Request failed.'
}

async function loadDashboard() {
  if (!token.value) return
  try {
    const me = await api.get('/auth/profile')
    Object.assign(profile, me.data)
    user.value = { id: me.data.id, name: me.data.name, email: me.data.email, role: me.data.role }
    localStorage.setItem('trekUser', JSON.stringify(user.value))
    if (role.value === 'admin') {
      const [stats, reportResponse, trekResponse, peopleResponse, bookingResponse] = await Promise.all([
        api.get('/admin/dashboard'), api.get('/admin/reports'),
        api.get('/admin/treks', { params: { q: adminSearch.value } }),
        api.get('/admin/users', { params: { q: adminSearch.value } }), api.get('/admin/bookings'),
      ])
      dashboard.value = stats.data
      report.value = reportResponse.data
      treks.value = trekResponse.data.treks
      people.value = peopleResponse.data.users
      bookings.value = bookingResponse.data.bookings
    } else if (role.value === 'staff') {
      treks.value = (await api.get('/staff/treks')).data.treks
    } else {
      await Promise.all([searchTreks(), loadBookings()])
    }
  } catch (error) {
    notify(explainError(error), 'error')
    if (error.response?.status === 401 || error.response?.status === 403) logout()
  }
}

async function login(expectedRole) {
  busy.value = true
  try {
    const response = await api.post('/auth/login', { email: auth.email, password: auth.password })
    if (response.data.role !== expectedRole) {
      const roleNames = { admin: 'Admin', staff: 'Staff', user: 'User (Trekker)' }
      notify(`This account is for ${roleNames[response.data.role] || 'another role'}. Select the matching role and try again.`, 'error')
      return
    }
    await setSession(response.data)
  } catch (error) {
    notify(explainError(error), 'error')
  } finally {
    busy.value = false
  }
}

async function register() {
  busy.value = true
  try {
    await api.post('/auth/register', { name: auth.name, email: auth.email, password: auth.password })
    auth.password = ''
    notify('Account created. Sign in to start exploring.')
    await router.push('/login')
  } catch (error) {
    notify(explainError(error), 'error')
  } finally {
    busy.value = false
  }
}

async function setSession(data) {
  token.value = data.access_token
  role.value = data.role
  user.value = data.user
  localStorage.setItem('trekToken', token.value)
  localStorage.setItem('trekRole', role.value)
  localStorage.setItem('trekUser', JSON.stringify(user.value))
  await router.push(dashboardPath.value)
  await loadDashboard()
}

function logout() {
  token.value = ''
  role.value = ''
  user.value = null
  localStorage.removeItem('trekToken')
  localStorage.removeItem('trekRole')
  localStorage.removeItem('trekUser')
  router.push('/login')
}

async function saveTrek() {
  try {
    if (editingTrekId.value) {
      await api.put(`/admin/treks/${editingTrekId.value}`, { ...trekForm })
      notify('Trek updated.')
    } else {
      await api.post('/admin/treks', { ...trekForm })
      notify('Trek created and sent for approval.')
    }
    resetTrekForm()
    await loadDashboard()
  } catch (error) { notify(explainError(error), 'error') }
}

function startEditTrek(trek) {
  editingTrekId.value = trek.id
  Object.assign(trekForm, {
    name: trek.name,
    location: trek.location,
    description: trek.description,
    difficulty: trek.difficulty,
    duration_days: trek.duration_days,
    total_slots: trek.total_slots,
    start_date: trek.start_date,
    end_date: trek.end_date,
  })
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function resetTrekForm() {
  editingTrekId.value = null
  Object.assign(trekForm, {
    name: '', location: '', description: '', difficulty: 'Moderate',
    duration_days: 1, total_slots: 10, start_date: '', end_date: '',
  })
}

async function createStaff() {
  try {
    await api.post('/admin/staff', { ...staffForm })
    Object.assign(staffForm, { name: '', email: '', password: '' })
    notify('Staff account created.')
    await loadDashboard()
  } catch (error) { notify(explainError(error), 'error') }
}

async function setApproval(trek, status) {
  try {
    await api.put(`/admin/treks/${trek.id}/status`, { status })
    await loadDashboard()
  } catch (error) { notify(explainError(error), 'error') }
}

async function assignStaff(trek, staffId) {
  try {
    await api.put(`/admin/treks/${trek.id}/assign`, { staff_id: staffId ? Number(staffId) : null })
    notify('Staff assignment saved.')
    await loadDashboard()
  } catch (error) { notify(explainError(error), 'error') }
}

async function removeTrek(trek) {
  if (!window.confirm(`Remove ${trek.name}? Treks with booking history cannot be removed.`)) return
  try {
    await api.delete(`/admin/treks/${trek.id}`)
    notify('Trek removed.')
    await loadDashboard()
  } catch (error) { notify(explainError(error), 'error') }
}

async function toggleAccount(person) {
  try {
    await api.put(`/admin/users/${person.id}/active`, { is_active: !person.is_active })
    await loadDashboard()
  } catch (error) { notify(explainError(error), 'error') }
}

async function saveStaffTrek(trek) {
  try {
    await api.put(`/staff/treks/${trek.id}`, { status: trek.status, available_slots: Number(trek.available_slots) })
    notify('Trek updated.')
    await loadDashboard()
  } catch (error) { notify(explainError(error), 'error') }
}

async function showParticipants(trek) {
  try {
    participants.value = (await api.get(`/staff/treks/${trek.id}/bookings`)).data.bookings
    participantTrek.value = trek.id
  } catch (error) { notify(explainError(error), 'error') }
}

async function searchTreks() {
  try {
    const params = Object.fromEntries(Object.entries(filters).filter(([, value]) => value !== ''))
    treks.value = (await api.get('/treks', { params })).data.treks
  } catch (error) { notify(explainError(error), 'error') }
}

async function loadBookings() {
  try { bookings.value = (await api.get('/user/bookings')).data.bookings }
  catch (error) { notify(explainError(error), 'error') }
}

async function bookTrek(trek) {
  try {
    const response = await api.post('/user/bookings', { trek_id: trek.id })
    notify(response.data.message, response.data.email_sent ? 'success' : 'error')
    await Promise.all([searchTreks(), loadBookings()])
  } catch (error) { notify(explainError(error), 'error') }
}

async function cancelBooking(booking) {
  try {
    await api.put(`/user/bookings/${booking.id}/cancel`)
    notify('Booking cancelled.')
    await Promise.all([searchTreks(), loadBookings()])
  } catch (error) { notify(explainError(error), 'error') }
}

async function saveProfile() {
  try {
    await api.put('/auth/profile', {
      name: profile.name,
      phone: profile.phone,
      date_of_birth: profile.date_of_birth,
      blood_group: profile.blood_group,
    })
    notify('Profile updated.')
    await loadDashboard()
  } catch (error) { notify(explainError(error), 'error') }
}

async function exportHistory() {
  try {
    const response = await api.post('/user/export-csv')
    exportState.value = 'Export queued. Your CSV will be emailed when the background worker completes it.'
    pollExport(response.data.task_id)
  } catch (error) { notify(explainError(error), 'error') }
}

async function pollExport(taskId) {
  try {
    const result = await api.get(`/user/export-csv/${taskId}`)
    if (result.data.state === 'SUCCESS') exportState.value = result.data.result
    else if (result.data.state === 'FAILURE') exportState.value = `Export failed: ${result.data.result}`
    else window.setTimeout(() => pollExport(taskId), 2500)
  } catch (error) {
    exportState.value = `Could not check export status: ${explainError(error)}`
  }
}

provide(portalContextKey, {
  auth, busy, login, register, user, role, roleLabel, dashboardPath, loadDashboard,
  statCards, dashboard, report, treks, people, bookings, participants, participantTrek,
  staffMembers, profile, trekForm, staffForm, editingTrekId, filters, exportState,
  adminSearch, saveTrek, startEditTrek, resetTrekForm, createStaff, setApproval,
  assignStaff, removeTrek, toggleAccount, saveStaffTrek, showParticipants, searchTreks,
  bookTrek, cancelBooking, saveProfile, exportHistory,
})

onMounted(() => {
  if (token.value) loadDashboard()
})
</script>

<style>
body { background: var(--bs-body-bg); color: var(--bs-body-color); }
.app-shell { min-height: 100vh; }
.status-select { width: 150px; }
.slots-input { width: 100px; }
</style>
