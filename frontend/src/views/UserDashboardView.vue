<template>
  <section>
    <div class="d-flex flex-wrap justify-content-between align-items-end gap-3 mb-4">
      <div>
        <p class="text-success text-uppercase fw-bold small mb-1">{{ roleLabel }} workspace</p>
        <h1 class="h2 mb-0">Hello, {{ user?.name }}</h1>
      </div>
      <button class="btn btn-outline-success btn-sm" @click="loadDashboard">Refresh data</button>
    </div>

    <div class="row g-4">
      <div class="col-lg-8">
        <div class="card border-0 shadow-sm mb-4"><div class="card-body">
          <h2 class="h5">Explore open treks, Enjoy the outdoors</h2>
          <form class="row g-2 mb-3" @submit.prevent="searchTreks">
            <div class="col-md-5"><input v-model.trim="filters.q" class="form-control" placeholder="Search trek or location" /></div>
            <div class="col-md-3"><input v-model.trim="filters.location" class="form-control" placeholder="Location" /></div>
            <div class="col-md-2"><select v-model="filters.difficulty" class="form-select"><option value="">Any difficulty</option><option>Easy</option><option>Moderate</option><option>Hard</option></select></div>
            <div class="col-md-1"><input v-model="filters.duration_days" class="form-control" type="number" min="1" placeholder="Days" /></div>
            <div class="col-md-1"><button class="btn btn-outline-success w-100">Go</button></div>
          </form>
          <div class="row g-3">
            <div v-for="trek in treks" :key="trek.id" class="col-md-6">
              <div class="card h-100"><div class="card-body">
                <span class="badge text-bg-success float-end">{{ trek.difficulty }}</span>
                <h3 class="h5">{{ trek.name }}</h3><p class="text-secondary mb-2">{{ trek.location }}</p>
                <p class="small">{{ trek.description || 'A new route is waiting to be explored.' }}</p>
                <div class="small text-secondary mb-3">{{ trek.duration_days }} day(s) · {{ trek.start_date }} · {{ trek.available_slots }} slots</div>
                <button class="btn btn-success btn-sm" :disabled="trek.status !== 'Open' || !trek.available_slots" @click="bookTrek(trek)">
                  {{ trek.status === 'Open' ? 'Book trek' : trek.status }}
                </button>
              </div></div>
            </div>
          </div>
          <p v-if="!treks.length" class="text-secondary mb-0">No treks match those filters.</p>
        </div></div>
      </div>
      <div class="col-lg-4">
        <div class="card border-0 shadow-sm"><div class="card-body">
          <h2 class="h5">My trekking history</h2>
          <ul class="list-group list-group-flush">
            <li v-for="booking in bookings" :key="booking.id" class="list-group-item px-0">
              <div class="fw-semibold">{{ booking.trek_name }}</div>
              <div class="small text-secondary">{{ booking.location }} · {{ booking.status }}</div>
              <button v-if="booking.status === 'Booked'" class="btn btn-link btn-sm p-0" @click="cancelBooking(booking)">Cancel booking</button>
            </li>
          </ul>
          <p v-if="!bookings.length" class="text-secondary">Your bookings and completed treks will appear here.</p>
          <button class="btn btn-outline-success btn-sm mt-2" @click="exportHistory">Email history CSV</button>
          <div v-if="exportState" class="small text-secondary mt-2">{{ exportState }}</div>
        </div></div>
        <div class="card border-0 shadow-sm mt-3"><div class="card-body">
          <h2 class="h5">Your profile</h2>
          <form class="vstack gap-2" @submit.prevent="saveProfile">
            <input v-model.trim="profile.name" class="form-control" required aria-label="Name" />
            <input v-model.trim="profile.phone" class="form-control" placeholder="Phone" aria-label="Phone" />
            <label class="small">
              Date of birth
              <input v-model="profile.date_of_birth" class="form-control mt-1" type="date" aria-label="Date of birth" />
            </label>
            <label class="small">
              Blood group
              <select v-model="profile.blood_group" class="form-select mt-1" aria-label="Blood group">
                <option value="">Select blood group</option>
                <option v-for="group in ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']" :key="group" :value="group">
                  {{ group }}
                </option>
              </select>
            </label>
            <div class="small text-secondary">{{ profile.email }}</div>
            <button class="btn btn-outline-secondary btn-sm">Save profile</button>
          </form>
        </div></div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { usePortalContext } from '../portalContext'

const {
  user, roleLabel, loadDashboard, treks, bookings, filters, searchTreks,
  bookTrek, cancelBooking, exportState, exportHistory, profile, saveProfile,
} = usePortalContext()
</script>
