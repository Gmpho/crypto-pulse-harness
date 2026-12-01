// Same-origin by default: requests go through nginx (/api proxy + API key
// injection) in production, and through the Astro dev server proxy locally.
// Set PUBLIC_API_URL only if the API is hosted on a different origin.
const API_BASE = import.meta.env.PUBLIC_API_URL || '';

const DEFAULT_TIMEOUT_MS = 15000;
const MAX_RETRIES = 2;
const RETRYABLE_STATUSES = new Set([408, 425, 429, 500, 502, 503, 504]);
/** Only retry idempotent requests automatically — never POST/PUT/PATCH/DELETE (avoid double-executing trades). */
const RETRYABLE_METHODS = new Set(['GET', 'HEAD', 'OPTIONS']);

const USER_TOKEN_KEY = 'crypto_pulse_user_token';

/** Read the cached signed user token from localStorage (never forged by the client). */
function getUserToken(): string | null {
  try {
    return localStorage.getItem(USER_TOKEN_KEY);
  } catch {
    return null;
  }
}

/** Mint a signed user token from the backend. Requires nginx-injected X-API-Key. */
export async function ensureUserToken(): Promise<string> {
  const cached = getUserToken();
  if (cached) return cached;
  const res = await fetch(`${API_BASE}/api/v1/auth/issue-token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({}),
  });
  if (!res.ok) {
    throw new ApiError(`Failed to obtain session token (${res.status})`, res.status);
  }
  const data = (await res.json()) as { token: string };
  try {
    localStorage.setItem(USER_TOKEN_KEY, data.token);
  } catch {
    // ignore storage failures — token still usable for this page load
  }
  return data.token;
}

export class ApiError extends Error {
  status?: number;
  detail?: string;

  constructor(message: string, status?: number, detail?: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

/** Fetch with a hard timeout (AbortController) and a small retry/backoff for transient failures. */
async function fetchWithRetry(path: string, init?: RequestInit): Promise<Response> {
  const timeoutMs = init?.signal ? DEFAULT_TIMEOUT_MS : DEFAULT_TIMEOUT_MS;
  const method = (init?.method || 'GET').toUpperCase();
  const retryable = RETRYABLE_METHODS.has(method);
  let lastError: Error | null = null;
  let tokenMinted = false;

  for (let attempt = 0; attempt <= MAX_RETRIES; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    // Allow callers to combine their own signal with the timeout signal.
    const signal = init?.signal ? AbortSignal.any([init.signal, controller.signal]) : controller.signal;
    try {
      const headers = new Headers(init?.headers);
      if (init?.body && !headers.has('Content-Type')) {
        headers.set('Content-Type', 'application/json');
      }
      if (!headers.has('X-User-Token') && !path.endsWith('/auth/issue-token')) {
        const cached = getUserToken();
        if (cached) headers.set('X-User-Token', cached);
      }
      const res = await fetch(`${API_BASE}${path}`, { ...init, headers, signal });
      if (res.status === 401 && !tokenMinted && !path.endsWith('/auth/issue-token')) {
        // RLS requires a signed token — mint one lazily and retry once.
        const token = await ensureUserToken();
        tokenMinted = true;
        headers.set('X-User-Token', token);
        lastError = new ApiError(`Server returned ${res.status}`, res.status);
        continue;
      }
      if (res.ok || !retryable || !RETRYABLE_STATUSES.has(res.status)) {
        return res;
      }
      lastError = new ApiError(`Server returned ${res.status}`, res.status);
    } catch (err) {
      if (init?.signal?.aborted) {
        // Caller intentionally aborted — do not retry.
        throw err;
      }
      const aborted = err instanceof DOMException && err.name === 'AbortError';
      lastError = aborted
        ? new ApiError(`Request timed out after ${timeoutMs / 1000}s: ${path}`)
        : err instanceof Error ? err : new Error(String(err));
    } finally {
      clearTimeout(timer);
    }
    if (attempt < MAX_RETRIES && retryable) {
      await new Promise((resolve) => setTimeout(resolve, 300 * (attempt + 1)));
    }
  }
  throw lastError || new Error('Request failed');
}

/**
 * Auth-aware fetch for widgets that need the signed user token.
 *
 * Injects the cached ``X-User-Token`` and lazily mints one on a 401. This is
 * required for endpoints protected by ``require_user`` now that nginx no
 * longer injects the shared API key into every ``/api`` request.
 */
export async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  return fetchWithRetry(path, init);
}

async function fetchJSON<T>(path: string, init?: RequestInit): Promise<T> {  const res = await fetchWithRetry(path, init);
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    // Empty or non-JSON body — keep null.
  }
  if (!res.ok) {
    const detail = body && typeof body === 'object' && 'detail' in body
      ? String((body as { detail: unknown }).detail)
      : undefined;
    throw new ApiError(`API ${res.status}${detail ? `: ${detail}` : ''}`, res.status, detail);
  }
  return body as T;
}

export type WatchlistCoin = {
  id: string;
  symbol: string;
  name: string;
};

export const WATCHLIST: WatchlistCoin[] = [
  { id: 'bitcoin', symbol: 'BTC', name: 'Bitcoin' },
  { id: 'ethereum', symbol: 'ETH', name: 'Ethereum' },
  { id: 'solana', symbol: 'SOL', name: 'Solana' },
  { id: 'ripple', symbol: 'XRP', name: 'Ripple' },
  { id: 'cardano', symbol: 'ADA', name: 'Cardano' },
  { id: 'dogecoin', symbol: 'DOGE', name: 'Dogecoin' },
  { id: 'avalanche-2', symbol: 'AVAX', name: 'Avalanche' },
  { id: 'polkadot', symbol: 'DOT', name: 'Polkadot' },
  { id: 'chainlink', symbol: 'LINK', name: 'Chainlink' },
  { id: 'polygon-ecosystem-token', symbol: 'POL', name: 'Polygon' },
];

export const WATCHLIST_IDS = WATCHLIST.map((c) => c.id).join(',');

export type SignalBadge = {
  type: string;
  label: string;
  level: 'bull' | 'bear' | 'neutral' | 'warning';
};

export type CoinSignal = {
  coin_id: string;
  symbol: string;
  badges: SignalBadge[];
  volatility_pct: number;
  momentum: number;
  score: number;
  funding?: { avg_rate?: number; bias?: string };
};

export type CoinSnapshot = {
  status: string;
  coin_id: string;
  symbol: string;
  price_usd: number;
  '24h_volume': number;
  '24h_change_pct': number;
  trend: string;
  sparkline?: number[];
};

export type MarketSignals = Record<string, CoinSignal>;

export type RegimeData = {
  status: string;
  regime: string;
  confidence: number;
  action: string;
  signal_summary?: { bullish: number; bearish: number; neutral: number };
  signals?: Record<string, unknown>;
};

export type OIData = {
  status: string;
  symbol: string;
  open_interest_usd?: number;
  oi_change_24h_pct?: number;
  oi_bias?: string;
};

export type FundingRateData = {
  status: string;
  symbol: string;
  avg_funding_rate?: number;
  funding_bias?: string;
  funding_rates?: Array<{ exchange: string; rate: number; time: string }>;
};

export type ExecutionEvent = {
  timestamp: number;
  datetime: string;
  event_type: string;
  node: string;
  details: string;
};

export type EquityPoint = { timestamp: string; value: number };
export type DrawdownPoint = { timestamp: string; drawdown_pct: number };

export type BacktestResult = {
  strategy_name: string;
  initial_capital_usd: number;
  final_portfolio_value_usd: number;
  total_return_pct: number;
  sharpe_ratio: number;
  max_drawdown_pct: number;
  total_trades: number;
  win_rate_pct: number;
  equity_curve?: EquityPoint[];
  drawdown_curve?: DrawdownPoint[];
  data_source?: string;
  coin_id?: string | null;
  min_notional_usd?: number;
  min_notional_note?: string;
};

export type MarketHistoryResponse = {
  status: string;
  coin_id: string;
  days: number;
  prices: [number, number][];
};

export type PortfolioPosition = {
  symbol: string;
  amount: number;
  price_usd: number;
  value_usd: number;
  pct: number;
};

export type PortfolioResponse = {
  status: string;
  total_value_usd: number;
  asset_count: number;
  positions: PortfolioPosition[];
};

export type ShieldStatus = {
  active: boolean;
  stance: string;
  confidence: number;
  reason: string;
  halted_buy_orders: number;
  halted_strategies: string[];
  drawdown_threshold_pct: number;
  volatility_threshold_pct: number;
  max_sequential_drops: number;
};

export type WhaleTransferData = {
  tx_hash: string;
  token_symbol: string;
  value_usd: number;
  from_label: string;
  to_label: string;
  direction: string;
  chain: string;
  timestamp: number;
};

export type WhaleTrackerData = {
  pressure_score: {
    score: number;
    buy_pressure: number;
    sell_pressure: number;
    whale_count_24h: number;
    signal: string;
  };
  recent_transfers: WhaleTransferData[];
  tuning?: {
    min_whale_usd: number;
    exchange_inflow_weight: number;
    exchange_outflow_weight: number;
    wall_support_weight: number;
    wall_resistance_weight: number;
    alert_severity_threshold_usd: number;
  };
};

export type WhaleAlertData = WhaleTransferData & { severity: string };

export type QueueStatus = {
  critical_depth: number;
  trading_depth: number;
  routine_depth: number;
  total_completed: number;
  recent_events: Array<{ event_type: string; data: Record<string, unknown>; timestamp: number }>;
};

export type TradeGuardData = {
  max_allocation_usd: number;
  max_slippage: number;
  max_portfolio_drawdown: number;
};

export type LabStrategy = {
  id: string;
  name: string;
  description: string;
};

export type LabPosition = {
  symbol: string;
  amount: number;
  avg_price: number;
  value_usd: number;
  pnl_usd: number;
  pnl_pct: number;
};

export type LabTradeRecord = {
  timestamp: string;
  symbol: string;
  side: 'BUY' | 'SELL';
  qty: number;
  price_usd: number;
  total_usd: number;
  fee_usd: number;
};

export type LabStatus = {
  mode: string;
  starting_balance_usd: number;
  usd_balance: number;
  positions: Record<string, LabPosition>;
  positions_value_usd: number;
  total_portfolio_usd: number;
  total_pnl_usd: number;
  total_pnl_pct: number;
  total_trades: number;
  fee_pct: number;
  min_notional_usd: number;
  enforce_min_notional: boolean;
  live_floor_usd: number;
  live_floor_note?: string;
};

export type LabAccountResponse = {
  enabled: boolean;
  isolated: boolean;
  hunting_mode: boolean;
  account: LabStatus;
};

export type LabRunResult = {
  status: string;
  reason?: string;
  coin_id?: string;
  symbol?: string;
  price_usd?: number;
  signal?: string;
  confidence?: number;
  strategy_id?: string;
  events?: string[];
  trades?: Array<{ status: string; record?: LabTradeRecord }>;
  live_floor_note?: string;
  usd_balance?: number;
  total_portfolio_usd?: number;
  total_pnl_usd?: number;
  total_trades?: number;
};

export type LabHistoryResponse = {
  trades: LabTradeRecord[];
  count: number;
};

export type ChartScanResponse = {
  reply: string;
  provider: string;
  model_used: string;
  latency_ms: number;
  web_sources?: string[] | null;
};

export type ChartScanRequest = {
  text?: string;
  image_base64?: string;
  image_mime?: string;
  coin?: string;
  days?: number;
};

export const api = {
  health: () => fetchJSON<{ status: string }>('/health'),

  regime: () => fetchJSON<RegimeData>('/api/v1/regime'),
  crowdPositioning: () => fetchJSON('/api/v1/regime/crowd-positioning'),

  prices: (coins = WATCHLIST_IDS) =>
    fetchJSON<{ coins: Record<string, CoinSnapshot>; count: number }>(`/api/v1/market/prices?coins=${coins}`),

  snapshot: (coinId: string) => fetchJSON<CoinSnapshot>(`/api/v1/market/snapshot/${coinId}`),

  marketSignals: () => fetchJSON<{ signals: MarketSignals; count: number }>('/api/v1/market/signals'),

  setPriceAlert: (alert: { coin_id: string; symbol: string; current_price: number; threshold_price: number; direction: string }) =>
    fetchJSON<{ status: string; message: string; alert: Record<string, unknown> }>('/api/v1/telegram/alert', {
      method: 'POST',
      body: JSON.stringify(alert),
    }),

  telegramAlerts: () => fetchJSON<{ alerts: Array<Record<string, unknown>>; count: number }>('/api/v1/telegram/alerts'),

  openInterest: (symbol = 'BTC') =>
    fetchJSON<OIData>(`/api/v1/market/open-interest?symbol=${symbol}`),

  fundingRates: (symbol = 'BTC') =>
    fetchJSON<FundingRateData>(`/api/v1/market/funding-rates?symbol=${symbol}`),

  marketHistory: (coin = 'bitcoin', days = 7) =>
    fetchJSON<MarketHistoryResponse>(`/api/v1/market/history?coin=${coin}&days=${days}`),

  // Protected endpoint — relative path so nginx injects X-API-Key (same pattern as PortfolioChart)
  scanChart: (payload: ChartScanRequest) =>
    fetch('/api/v1/chat/scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }).then(async (r) => {
      if (!r.ok) {
        const detail = await r.text();
        throw new Error(`API ${r.status}: ${detail || r.statusText}`);
      }
      return r.json() as Promise<ChartScanResponse>;
    }),

  backtestStrategies: () => fetchJSON<{ strategies: LabStrategy[] }>('/api/v1/backtest/strategies'),

  runBacktest: (opts: { strategy_id?: string; initial_capital?: number; days?: number; base_price?: number; data_source?: string; coin_id?: string }) =>
    fetchJSON<BacktestResult>('/api/v1/backtest/run', {
      method: 'POST',
      body: JSON.stringify(opts),
    }),

  labStatus: () => fetchJSON<LabAccountResponse>('/api/v1/lab/status'),

  labStrategies: () => fetchJSON<{ strategies: LabStrategy[] }>('/api/v1/lab/strategies'),

  labRun: (opts: { coin_id: string; strategy_id: string; allocation_pct?: number }) =>
    fetch('/api/v1/lab/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(opts),
    }).then(async (r) => {
      if (!r.ok) {
        const detail = await r.text();
        throw new Error(`API ${r.status}: ${detail || r.statusText}`);
      }
      return r.json() as Promise<LabRunResult>;
    }),

  labReset: () =>
    fetch('/api/v1/lab/reset', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
    }).then(async (r) => {
      if (!r.ok) {
        const detail = await r.text();
        throw new Error(`API ${r.status}: ${detail || r.statusText}`);
      }
      return r.json() as Promise<{ status: string; account: LabStatus }>;
    }),

  labHistory: () =>
    fetch('/api/v1/lab/history', {
      headers: { 'Content-Type': 'application/json' },
    }).then(async (r) => {
      if (!r.ok) {
        const detail = await r.text();
        throw new Error(`API ${r.status}: ${detail || r.statusText}`);
      }
      return r.json() as Promise<LabHistoryResponse>;
    }),

  executions: (limit = 20) =>
    fetchJSON<{ executions: ExecutionEvent[]; count: number }>(`/api/v1/executions?limit=${limit}`),

  executionStatus: () => fetchJSON('/api/v1/executions/status'),

  botStatus: () => fetchJSON('/api/v1/bot/status'),
  botConfig: () => fetchJSON('/api/v1/bot/config'),

  runBot: (symbol = 'BTCUSDT', confirmLive = false) =>
    fetchJSON('/api/v1/bot/run', {
      method: 'POST',
      // Execution mode is server-controlled (MODE env). Never send a mode
      // override from the browser; live additionally needs an admin token plus
      // this explicit confirmation flag.
      body: JSON.stringify({ symbol, confirm_live: confirmLive }),
    }),

  memory: () => fetchJSON('/api/v1/memory'),
  heuristics: () => fetchJSON('/api/v1/memory/heuristics'),

  whopPlans: () => fetchJSON<{ plans: Array<{ id: string; name: string; price: number; interval: string; url: string }> }>('/api/v1/whop/plans'),
  whopMembership: (userId: string) => fetchJSON<{ status: string; tier: string | null }>(`/api/v1/whop/membership/${userId}`),

  arbitrageStatus: () => fetchJSON<any>('/api/v1/market/arbitrage/status'),
  arbitrageHistory: () => fetchJSON<any>('/api/v1/market/arbitrage/history-summary'),
  arbitrageControl: (action: 'start' | 'stop', strategy: string) =>
    fetchJSON<any>('/api/v1/market/arbitrage/control', {
      method: 'POST',
      body: JSON.stringify({ action, strategy_name: strategy }),
    }),
  switchStrategy: (strategyName: string) =>
    fetchJSON<any>('/api/v1/market/arbitrage/strategy', {
      method: 'POST',
      body: JSON.stringify({ strategy_name: strategyName }),
    }),

  strategySettings: (strategyName = 'SmallBudgetTriangularArb') =>
    fetchJSON<any>(`/api/v1/market/arbitrage/settings?strategy_name=${strategyName}`),

  saveStrategySettings: (settings: { min_profitability_pct?: number; order_amount_usd?: number; taker_fee_pct?: number }, strategyName = 'SmallBudgetTriangularArb') =>
    fetchJSON<any>(`/api/v1/market/arbitrage/settings?strategy_name=${strategyName}`, {
      method: 'PUT',
      body: JSON.stringify(settings),
    }),

  shield: () => fetchJSON<ShieldStatus>('/api/v1/system/shield'),
  resetShield: () => fetchJSON<{ status: string; message: string }>('/api/v1/system/shield/reset', { method: 'POST' }),

  whaleTracker: () => fetchJSON<WhaleTrackerData>('/api/v1/system/whale-tracker'),
  whaleTransfers: (limit = 20) => fetchJSON<{ transfers: WhaleTransferData[]; count: number }>(`/api/v1/system/whale-tracker/transfers?limit=${limit}`),
  whaleAlerts: (limit = 20) => fetchJSON<{ alerts: WhaleAlertData[]; count: number }>(`/api/v1/system/whale-tracker/alerts?limit=${limit}`),
  whaleTune: (params: Record<string, number>) => fetchJSON<{ status: string; tuning: WhaleTrackerData['tuning'] }>('/api/v1/system/whale-tracker/tune', {
    method: 'POST',
    body: JSON.stringify(params),
  }),

  commandQueue: () => fetchJSON<QueueStatus>('/api/v1/system/command-queue'),
  enqueueTask: (handler: string, priority = 'routine', payload = {}) =>
    fetchJSON<{ status: string; task_id: string; priority: string }>('/api/v1/system/command-queue/enqueue', {
      method: 'POST',
      body: JSON.stringify({ handler, priority, payload }),
    }),

  tradeGuard: () => fetchJSON<TradeGuardData>('/api/v1/system/trade-guard'),
  verifyTrade: (opts: { symbol: string; side: string; quantity: number; target_price: number; current_market_price: number; available_balance_usd: number }) =>
    fetchJSON<{ approved: boolean; message: string; params: Record<string, unknown> }>('/api/v1/system/trade-guard/verify', {
      method: 'POST',
      body: JSON.stringify(opts),
    }),
};
