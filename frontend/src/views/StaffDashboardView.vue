<template>
  <section>
    <div class="d-flex flex-wrap justify-content-between align-items-end gap-3 mb-4">
      <div>
        <p class="text-success text-uppercase fw-bold small mb-1">{{ roleLabel }} workspace</p>
        <h1 class="h2 mb-0">Hello, {{ user?.name }}</h1>
      </div>
      <button class="btn btn-outline-success btn-sm" @click="loadDashboard">Refresh data</button>
    </div>

    <div class="row g-3">
      <div v-for="trek in treks" :key="trek.id" class="col-lg-6">
        <div class="card h-100 border-0 shadow-sm"><div class="card-body">
          <div class="d-flex justify-content-between"><h2 class="h5">{{ trek.name }}</h2><span class="badge text-bg-success">{{ trek.status }}</span></div>
          <p class="text-secondary">{{ trek.location }} · {{ trek.start_date }} to {{ trek.end_date }}</p>
          <p>{{ trek.registered_users }} registered · {{ trek.available_slots }} available</p>
          <div class="d-flex flex-wrap gap-2 align-items-center">
            <select v-model="trek.status" class="form-select form-select-sm status-select">
              <option>Open</option><option>Closed</option><option>In Progress</option><option>Completed</option>
            </select>
            <input v-model.number="trek.available_slots" class="form-control form-control-sm slots-input" type="number" min="0" aria-label="Available slots" />
            <button class="btn btn-success btn-sm" @click="saveStaffTrek(trek)">Save</button>
            <button class="btn btn-outline-secondary btn-sm" @click="showParticipants(trek)">Participants</button>
          </div>
          <ul v-if="participantTrek === trek.id" class="list-group list-group-flush mt-3">
            <li v-for="participant in participants" :key="participant.id" class="list-group-item px-0">
              {{ participant.user_name }} · {{ participant.user_email }} · {{ participant.status }}
            </li>
          </ul>
        </div></div>
      </div>
      <p v-if="!treks.length" class="text-secondary">No treks have been assigned to you yet.</p>
    </div>
  </section>
</template>

<script setup>
import { usePortalContext } from '../portalContext'

const {
  user, roleLabel, loadDashboard, treks, participants, participantTrek,
  saveStaffTrek, showParticipants,
} = usePortalContext()
</script>
