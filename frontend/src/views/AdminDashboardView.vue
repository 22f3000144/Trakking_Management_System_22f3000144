<template>
  <section>
    <div class="d-flex flex-wrap justify-content-between align-items-end gap-3 mb-4">
      <div>
        <p class="text-success text-uppercase fw-bold small mb-1">{{ roleLabel }} workspace</p>
        <h1 class="h2 mb-0">Hello, {{ user?.name }}</h1>
      </div>
      <button class="btn btn-outline-success btn-sm" @click="loadDashboard">Refresh data</button>
    </div>

    <div class="row g-3 mb-4">
      <div v-for="item in statCards" :key="item.label" class="col-6 col-lg-3">
        <div class="card border-0 shadow-sm"><div class="card-body">
          <div class="text-secondary small">{{ item.label }}</div>
          <div class="fs-3 fw-bold">{{ item.value }}</div>
        </div></div>
      </div>
    </div>

    <div class="row g-4">
      <div class="col-lg-5">
        <div class="card border-0 shadow-sm mb-4">
          <div class="card-body">
            <h2 class="h5">{{ editingTrekId ? 'Update trek' : 'Create trek' }}</h2>
            <form class="vstack gap-2" @submit.prevent="saveTrek">
              <input v-model.trim="trekForm.name" class="form-control" placeholder="Trek name" required />
              <input v-model.trim="trekForm.location" class="form-control" placeholder="Location" required />
              <textarea v-model.trim="trekForm.description" class="form-control" placeholder="Description" rows="2" />
              <div class="row g-2">
                <div class="col"><select v-model="trekForm.difficulty" class="form-select">
                  <option>Easy</option><option>Moderate</option><option>Hard</option>
                </select></div>
                <div class="col"><input v-model.number="trekForm.duration_days" class="form-control" type="number" min="1" placeholder="Days" required /></div>
                <div class="col"><input v-model.number="trekForm.total_slots" class="form-control" type="number" min="1" placeholder="Slots" required /></div>
              </div>
              <div class="row g-2">
                <div class="col"><label class="small">Start date<input v-model="trekForm.start_date" class="form-control" type="date" required /></label></div>
                <div class="col"><label class="small">End date<input v-model="trekForm.end_date" class="form-control" type="date" required /></label></div>
              </div>
              <div class="d-flex gap-2">
                <button class="btn btn-success" :disabled="busy">{{ editingTrekId ? 'Save trek changes' : 'Add trek for approval' }}</button>
                <button v-if="editingTrekId" type="button" class="btn btn-outline-secondary" @click="resetTrekForm">:Cancel:</button>
              </div>
            </form>
          </div>
        </div>

        <div class="card border-0 shadow-sm">
          <div class="card-body">
            <h2 class="h5">Create trek staff</h2>
            <form class="vstack gap-2" @submit.prevent="createStaff">
              <input v-model.trim="staffForm.name" class="form-control" placeholder="Staff name" required />
              <input v-model.trim="staffForm.email" class="form-control" type="email" placeholder="Email" required />
              <input v-model="staffForm.password" class="form-control" type="password" minlength="8" placeholder="Temporary password (8+ characters)" required />
              <button class="btn btn-outline-success">Create staff account</button>
            </form>
          </div>
        </div>
      </div>

      <div class="col-lg-7">
        <div class="card border-0 shadow-sm mb-4">
          <div class="card-body">
            <h2 class="h5">Manage treks</h2>
            <input v-model.trim="adminSearch" class="form-control form-control-sm mb-3" placeholder="Search treks, users, and staff" @input="loadDashboard" />
            <div v-if="treks.length" class="table-responsive">
              <table class="table align-middle">
                <thead><tr><th>Trek</th><th>Status</th><th>Staff</th><th>Actions</th></tr></thead>
                <tbody><tr v-for="trek in treks" :key="trek.id">
                  <td><strong>{{ trek.name }}</strong><div class="small text-secondary">{{ trek.location }} · {{ trek.available_slots }}/{{ trek.total_slots }} slots</div></td>
                  <td><span class="badge text-bg-light">{{ trek.status }}</span></td>
                  <td><select class="form-select form-select-sm" :value="trek.staff_id || ''" @change="assignStaff(trek, $event.target.value)">
                    <option value="">Unassigned</option><option v-for="staff in staffMembers" :key="staff.id" :value="staff.id">{{ staff.name }}</option>
                  </select></td>
                  <td class="text-nowrap">
                    <button v-if="trek.status === 'Pending'" class="btn btn-success btn-sm me-1" @click="setApproval(trek, 'Approved')">Approve</button>
                    <button v-else-if="trek.status === 'Approved'" class="btn btn-outline-success btn-sm me-1" @click="setApproval(trek, 'Closed')">Close</button>
                    <button class="btn btn-outline-secondary btn-sm me-1" @click="startEditTrek(trek)">Edit</button>
                    <button class="btn btn-outline-danger btn-sm" @click="removeTrek(trek)">Remove</button>
                  </td>
                </tr></tbody>
              </table>
            </div>
            <p v-else class="text-secondary mb-0">No treks created yet.</p>
          </div>
        </div>

        <div class="card border-0 shadow-sm mb-4">
          <div class="card-body">
            <h2 class="h5">Accounts</h2>
            <div class="table-responsive"><table class="table align-middle mb-0">
              <thead><tr><th>Name</th><th>Role</th><th>Access</th><th></th></tr></thead>
              <tbody><tr v-for="person in people" :key="person.id">
                <td>{{ person.name }}<div class="small text-secondary">{{ person.email }}</div></td>
                <td class="text-capitalize">{{ person.role }}</td>
                <td>{{ person.is_active ? 'Active' : 'Deactivated' }}</td>
                <td><button class="btn btn-sm btn-outline-secondary" @click="toggleAccount(person)">{{ person.is_active ? 'Deactivate' : 'Reactivate' }}</button></td>
              </tr></tbody>
            </table></div>
          </div>
        </div>

        <div class="card border-0 shadow-sm">
          <div class="card-body">
            <h2 class="h5">All bookings</h2>
            <div class="table-responsive"><table class="table mb-0">
              <thead><tr><th>Trekker</th><th>Trek</th><th>Status</th></tr></thead>
              <tbody><tr v-for="booking in bookings" :key="booking.id">
                <td>{{ booking.user_name }}</td><td>{{ booking.trek_name }}</td><td>{{ booking.status }}</td>
              </tr></tbody>
            </table></div>
          </div>
        </div>
        <div class="card border-0 shadow-sm mt-4">
          <div class="card-body">
            <h2 class="h5">Trekking activity</h2>
            <div class="small text-secondary mb-2">Trek and booking totals by status</div>
            <div class="d-flex flex-wrap gap-2 mb-3">
              <span v-for="(count, status) in report.bookings_by_status" :key="status" class="badge text-bg-light">{{ status }}: {{ count }}</span>
            </div>
            <h3 class="h6">Most booked treks</h3>
            <ol class="mb-0"><li v-for="trek in report.popular_treks" :key="trek.trek_id">{{ trek.name }} · {{ trek.bookings }} bookings</li></ol>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { usePortalContext } from '../portalContext'

const {
  user, roleLabel, loadDashboard, statCards, report, treks, people, bookings,
  staffMembers, trekForm, staffForm, editingTrekId, adminSearch, busy, saveTrek,
  resetTrekForm, createStaff, assignStaff, setApproval, startEditTrek, removeTrek,
  toggleAccount,
} = usePortalContext()
</script>
