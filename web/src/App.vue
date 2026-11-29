<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { api, type Decision, type Position, type Status, type Summary, type Trade } from './api'
import EquityChart from './components/EquityChart.vue'
import PriceChart from './components/PriceChart.vue'
import ControlPanel from './components/ControlPanel.vue'

const status = ref<Status | null>(null)
const positions = ref<Position[]>([])
const summary = ref<Summary | null>(null)
const decisions = ref<Decision[]>([])
const trades = ref<Trade[]>([])
const error = ref<string | null>(null)
const actualizado = ref<Date | null>(null)

async function cargar() {
  try {
    const [s, p, su, d, t] = await Promise.all([
      api.status(),
      api.positions(),
      api.summary(),
      api.decisions(10),
      api.trades(10),
    ])
    status.value = s
    positions.value = p
    summary.value = su
    decisions.value = d
    trades.value = t
    error.value = null
    actualizado.value = new Date()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
}

let timer: number | undefined
onMounted(() => {
  void cargar()
  timer = window.setInterval(() => void cargar(), 30_000)
})
onUnmounted(() => window.clearInterval(timer))

const usd = (n: number | null | undefined) =>
  n == null ? '—' : n.toLocaleString('es-MX', { style: 'currency', currency: 'USD' })
const num = (n: number | null | undefined, d = 2) => (n == null ? '—' : n.toFixed(d))
const hora = (ms: number) =>
  new Date(ms).toLocaleString('es-MX', { dateStyle: 'short', timeStyle: 'short' })
const signo = (n: number | null | undefined) => (n == null ? '' : n >= 0 ? 'pos' : 'neg')

const muestraChica = computed(() => (summary.value?.operaciones ?? 0) < 20)
const pnlTotal = computed(() => (status.value ? status.value.equity - 1000 : 0))
</script>

<template>
  <div class="page">
    <header class="top">
      <h1>Trading Bot</h1>
      <span class="badge paper">{{ (status?.mode ?? 'paper').toUpperCase() }} · sin dinero real</span>
      <span v-if="status" class="badge" :class="status.bot_activo ? 'ok' : 'bad'">
        {{ status.bot_activo ? 'Bot activo' : 'Bot detenido o sin datos' }}
      </span>
      <span v-if="status?.pausado" class="badge warn">Pausado</span>
      <span v-if="status" class="muted">{{ status.broker }} · {{ status.timeframe }} · {{ status.symbols.join(', ') }}</span>
      <span class="spacer"></span>
      <span class="muted" v-if="actualizado">Actualizado {{ actualizado.toLocaleTimeString('es-MX') }}</span>
    </header>

    <div v-if="error" class="error">
      No se pudo conectar con la API ({{ error }}). ¿Está corriendo <code>uvicorn bot.api.app:app</code>?
    </div>

    <template v-if="status">
      <section class="cards">
        <div class="card">
          <h3>Equity</h3>
          <div class="big">{{ usd(status.equity) }}</div>
          <div class="sub" :class="signo(pnlTotal)">{{ usd(pnlTotal) }} vs. capital inicial</div>
        </div>
        <div class="card">
          <h3>Efectivo</h3>
          <div class="big">{{ usd(status.cash) }}</div>
          <div class="sub">{{ status.posiciones_abiertas }} posición(es) abierta(s)</div>
        </div>
        <div class="card">
          <h3>Aciertos</h3>
          <div class="big" v-if="summary?.operaciones">{{ num(summary.aciertos_pct, 1) }}%</div>
          <div class="big" v-else>—</div>
          <div class="sub" v-if="summary?.operaciones">
            {{ summary.ganadoras }} de {{ summary.operaciones }} operaciones · objetivo ≥ 20%
            <template v-if="summary.ic95"> · IC95%: {{ summary.ic95[0] }}–{{ summary.ic95[1] }}%</template>
          </div>
          <div class="sub" v-else>Aún no hay operaciones cerradas</div>
          <div class="sub" v-if="summary?.operaciones && muestraChica" style="color: var(--warn)">
            Muestra pequeña: se recomiendan al menos 20 operaciones.
          </div>
        </div>
        <div class="card">
          <h3>Resultado neto</h3>
          <div class="big" :class="signo(summary?.pnl_neto)">{{ usd(summary?.pnl_neto ?? 0) }}</div>
          <div class="sub">Comisiones: {{ usd(summary?.comisiones ?? 0) }}</div>
        </div>
        <div class="card">
          <h3>Última vela cerrada hace</h3>
          <div class="big">{{ status.retraso_min == null ? '—' : Math.round(status.retraso_min) + ' min' }}</div>
          <div class="sub">Se reinicia al procesar cada vela de {{ status.timeframe }}</div>
        </div>
      </section>
      <ControlPanel @cambio="cargar" />
      <EquityChart />
      <PriceChart :symbols="status.symbols" />
      <section class="panel">
        <h2>Posiciones abiertas</h2>
        <div class="scroll" v-if="positions.length">
          <table>
            <thead>
              <tr>
                <th>Símbolo</th><th class="num">Cantidad</th><th class="num">Entrada</th>
                <th class="num">Actual</th><th class="num">P/L</th>
                <th class="num">Stop</th><th class="num">Take profit</th><th>Desde</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in positions" :key="p.symbol">
                <td>{{ p.symbol }}</td>
                <td class="num">{{ num(p.qty, 6) }}</td>
                <td class="num">{{ usd(p.entry_price) }}</td>
                <td class="num">{{ usd(p.precio_actual) }}</td>
                <td class="num" :class="signo(p.pnl_pct)">{{ num(p.pnl_pct) }}%</td>
                <td class="num">{{ usd(p.stop) }}</td>
                <td class="num">{{ usd(p.take_profit) }}</td>
                <td>{{ hora(p.ts_entrada) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="empty">Sin posiciones abiertas.</p>
      </section>

      <section class="panel">
        <h2>Últimas operaciones</h2>
        <div class="scroll" v-if="trades.length">
          <table>
            <thead>
              <tr>
                <th>Símbolo</th><th>Salida</th><th class="num">Entrada</th><th class="num">Salida</th>
                <th class="num">P/L USD</th><th class="num">P/L %</th><th class="num">Comisión</th><th>Motivo</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="t in trades" :key="t.id">
                <td>{{ t.symbol }}</td>
                <td>{{ hora(t.ts_salida) }}</td>
                <td class="num">{{ usd(t.entry_price) }}</td>
                <td class="num">{{ usd(t.exit_price) }}</td>
                <td class="num" :class="signo(t.pnl)">{{ usd(t.pnl) }}</td>
                <td class="num" :class="signo(t.pnl_pct)">{{ num(t.pnl_pct) }}%</td>
                <td class="num">{{ usd(t.fees) }}</td>
                <td>{{ t.reason }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="empty">Aún no hay operaciones cerradas.</p>
      </section>

      <section class="panel">
        <h2>Últimas decisiones del modelo</h2>
        <div class="scroll" v-if="decisions.length">
          <table>
            <thead>
              <tr>
                <th>Vela</th><th>Símbolo</th><th>Acción</th><th class="num">Conf.</th>
                <th class="num">Seg.</th><th>Razón</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="d in decisions" :key="d.id">
                <td>{{ hora(d.ts_vela) }}</td>
                <td>{{ d.symbol }}</td>
                <td :class="'act-' + d.action">{{ d.action }}</td>
                <td class="num">{{ num(d.confidence) }}</td>
                <td class="num">{{ num(d.latency_s, 1) }}</td>
                <td>{{ d.error ? 'Error: ' + d.error : d.reason }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="empty">Aún no hay decisiones registradas.</p>
      </section>
    </template>
    <p v-else-if="!error" class="empty">Cargando…</p>
  </div>
</template>