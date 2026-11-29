<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import {
  ColorType,
  createChart,
  LineSeries,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from 'lightweight-charts'
import { api } from '../api'

const el = ref<HTMLDivElement | null>(null)
const vacio = ref(false)
const error = ref<string | null>(null)

let chart: IChartApi | undefined
let series: ISeriesApi<'Line'> | undefined
let timer: number | undefined
let primera = true

const css = (n: string) => getComputedStyle(document.documentElement).getPropertyValue(n).trim()

async function cargar() {
  if (!series) return
  try {
    const data = await api.equity()
    vacio.value = data.length === 0
    const puntos = new Map<number, number>() // un valor por segundo: la serie exige tiempos únicos
    for (const p of data) puntos.set(Math.floor(p.ts / 1000), p.equity)
    series.setData(
      [...puntos.entries()].sort((a, b) => a[0] - b[0]).map(([time, value]) => ({ time: time as UTCTimestamp, value })),
    )
    if (primera && data.length) {
      chart?.timeScale().fitContent()
      primera = false
    }
    error.value = null
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
}

onMounted(() => {
  if (!el.value) return
  chart = createChart(el.value, {
    autoSize: true,
    layout: { background: { type: ColorType.Solid, color: css('--card') }, textColor: css('--muted') },
    grid: { vertLines: { color: css('--border') }, horzLines: { color: css('--border') } },
    timeScale: { timeVisible: true, secondsVisible: false },
  })
  series = chart.addSeries(LineSeries, { color: css('--accent'), lineWidth: 2 })
  void cargar()
  timer = window.setInterval(() => void cargar(), 60_000)
})

onUnmounted(() => {
  window.clearInterval(timer)
  chart?.remove()
})
</script>

<template>
  <section class="panel">
    <div class="chart-head">
      <h2>Curva de equity</h2>
      <span class="muted">Solo operaciones cerradas</span>
    </div>
    <div ref="el" class="chart"></div>
    <p v-if="vacio" class="empty">Se dibujará cuando haya operaciones cerradas.</p>
    <p v-if="error" class="empty">Error al cargar la curva: {{ error }}</p>
  </section>
</template>