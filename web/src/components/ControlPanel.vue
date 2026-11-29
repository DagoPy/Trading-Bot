<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { api, type Control } from '../api'

const emit = defineEmits<{ cambio: [] }>()
const ctl = ref<Control | null>(null)
const ocupado = ref(false)
const error = ref<string | null>(null)
let timer: number | undefined

async function refrescar() {
  try {
    ctl.value = await api.control()
    error.value = null
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
}

async function accion(a: 'pause' | 'resume' | 'close-all') {
  if (a === 'close-all' && !window.confirm('¿Cerrar TODAS las posiciones a mercado y pausar el bot?')) return
  ocupado.value = true
  try {
    ctl.value = await api.controlAccion(a)
    error.value = null
    emit('cambio')
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    ocupado.value = false
  }
}

onMounted(() => {
  void refrescar()
  timer = window.setInterval(() => void refrescar(), 10_000)
})
onUnmounted(() => window.clearInterval(timer))
</script>

<template>
  <section class="panel">
    <h2>Control del bot</h2>
    <p v-if="ctl" class="muted">
      <template v-if="ctl.cerrar_todo">Cierre de posiciones pendiente: el bot lo ejecutará en unos segundos (si está corriendo).</template>
      <template v-else-if="ctl.paused">Pausado: no abre entradas nuevas. Sigue gestionando stops, take profit y señales de venta.</template>
      <template v-else>Activo: puede abrir y cerrar operaciones.</template>
    </p>
    <div class="btns">
      <button class="btn" :disabled="ocupado || !ctl || ctl.paused" @click="accion('pause')">Pausar</button>
      <button class="btn" :disabled="ocupado || !ctl || !ctl.paused || ctl.cerrar_todo" @click="accion('resume')">Reanudar</button>
      <button class="btn danger" :disabled="ocupado || !ctl || ctl.cerrar_todo" @click="accion('close-all')">Cerrar todo y pausar</button>
    </div>
    <p v-if="error" class="empty">{{ error }}</p>
  </section>
</template>