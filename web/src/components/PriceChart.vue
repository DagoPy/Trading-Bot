<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue'
import {
  CandlestickSeries,
  ColorType,
  createChart,
  createSeriesMarkers,
  type IChartApi,
  type ISeriesApi,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
  type ISeriesMarkersPluginApi,
} from 'lightweight-charts'
import { api } from '../api'

const props = defineProps<{ symbols: string[] }>()
const symbol = ref(props.symbols[0] ?? '')
const el = ref<HTMLDivElement | null>(null)
const vacio = ref(false)
const error = ref<string | null>(null)

let chart: IChartApi | undefined
let series: ISeriesApi<'Candlestick'> | undefined
let markers: ISeriesMarkersPluginApi<Time> | undefined
let timer: number | undefined
let primera = true

const css = (n: string) => getComputedStyle(document.documentElement).getPropertyValue(n).trim()
const t = (ms: number) => Math.floor(ms / 1000) as UTCTimestamp

async function cargar() {
  if (!series || !markers || !symbol.value) return
  try {
    const [c, m] = await Promise.all([api.candles(symbol.value, 300), api.markers(symbol.value)])
    vacio.value = c.length === 0
    series.setData(c.map((v) => ({ time: t(v.ts), open: v.open, high: v.high, low: v.low, close: v.close })))
    const desde = c.length ? c[0].ts : 0
    const ms: SeriesMarker<Time>[] = m
      .filter((x) => x.ts >= desde)
      .map((x) =>
        x.tipo === 'entrada'
          ? { time: t(x.ts), position: 'belowBar', color: css('--ok'), shape: 'arrowUp', text: 'Compra' }
          : {
              time: t(x.ts),
              position: 'aboveBar',
              color: (x.pnl ?? 0) >= 0 ? css('--ok') : css('--bad'),
              shape: 'arrowDown',
              text: x.motivo ?? 'Venta',
            },
      )
    markers.setMarkers(ms)
    if (primera && c.length) {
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
  series = chart.addSeries(CandlestickSeries, {
    upColor: css('--ok'),
    downColor: css('--bad'),
    wickUpColor: css('--ok'),
    wickDownColor: css('--bad'),
    borderVisible: false,
  })
  markers = createSeriesMarkers(series, [])
  void cargar()
  timer = window.setInterval(() => void cargar(), 60_000)
})

watch(symbol, () => {
  primera = true
  void cargar()
})

onUnmounted(() => {
  window.clearInterval(timer)
  chart?.remove()
})
</script>

<template>
  <section class="panel">
    <div class="chart-head">
      <h2>Precio y operaciones</h2>
      <select v-model="symbol">
        <option v-for="s in props.symbols" :key="s" :value="s">{{ s }}</option>
      </select>
    </div>
    <div ref="el" class="chart"></div>
    <p v-if="vacio" class="empty">Sin velas para este símbolo.</p>
    <p v-if="error" class="empty">Error al cargar el gráfico: {{ error }}</p>
  </section>
</template>