export interface Status {
  mode: string
  broker: string
  timeframe: string
  symbols: string[]
  cash: number
  equity: number
  posiciones_abiertas: number
  ultima_vela_procesada: number | null
  retraso_min: number | null
  bot_activo: boolean
  pausado: boolean
  ultima_decision: string | null
}

export interface Position {
  symbol: string
  qty: number
  entry_price: number
  stop: number
  take_profit: number
  ts_entrada: number
  precio_actual: number | null
  valor: number | null
  pnl_pct: number | null
}

export interface Summary {
  operaciones: number
  ganadoras?: number
  aciertos_pct?: number
  ic95?: [number, number]
  cumple_20?: boolean
  pnl_neto?: number
  comisiones?: number
  profit_factor?: number | null
  salidas?: Record<string, number>
}

export interface Decision {
  id: number
  ts_vela: number
  symbol: string
  action: 'BUY' | 'SELL' | 'HOLD'
  confidence: number
  reason: string
  latency_s: number
  error: string | null
}

export interface Trade {
  id: number
  symbol: string
  ts_entrada: number
  ts_salida: number
  entry_price: number
  exit_price: number
  pnl: number
  pnl_pct: number
  fees: number
  reason: string
}

export interface Candle { ts: number; open: number; high: number; low: number; close: number }
export interface Marker { ts: number; tipo: 'entrada' | 'salida'; pnl?: number; motivo?: string }
export interface EquityPoint { ts: number; equity: number }

export interface Control { paused: boolean; cerrar_todo: boolean }

async function post<T>(path: string): Promise<T> {
  const r = await fetch(`/api${path}`, { method: 'POST' })
  if (!r.ok) {
    const d = (await r.json().catch(() => null)) as { detail?: string } | null
    throw new Error(d?.detail ?? `${path}: HTTP ${r.status}`)
  }
  return (await r.json()) as T
}

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`/api${path}`)
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`)
  return (await r.json()) as T
}

export const api = {
  status: () => get<Status>('/status'),
  positions: () => get<Position[]>('/positions'),
  summary: () => get<Summary>('/summary'),
  decisions: (limit = 10) => get<Decision[]>(`/decisions?limit=${limit}`),
  trades: (limit = 10) => get<Trade[]>(`/trades?limit=${limit}`),
  candles: (symbol: string, limit = 300) =>
    get<Candle[]>(`/candles?symbol=${encodeURIComponent(symbol)}&limit=${limit}`),
  markers: (symbol: string) => get<Marker[]>(`/markers?symbol=${encodeURIComponent(symbol)}`),
  equity: () => get<EquityPoint[]>('/equity'),
  control: () => get<Control>('/control'),
  controlAccion: (accion: 'pause' | 'resume' | 'close-all') => post<Control>(`/control/${accion}`),
}