<template>
  <section class="row align-items-center g-5">
    <div class="col-lg-6">
      <p class="text-success text-uppercase fw-bold small mb-2">Find your next trail</p>
      <h1 class="display-4 fw-bold">Make the outdoors your next destination.</h1>
      <p class="lead text-secondary">
        Discover guided and safe treks, reserve your place, and keep every adventure in one place.
      </p>
      <RouterLink class="btn btn-success" to="/register">Create trekker account</RouterLink>
    </div>
    <AuthForm mode="login" />
  </section>
</template>

<script setup>
import AuthForm from '../components/AuthForm.vue'
</script>
