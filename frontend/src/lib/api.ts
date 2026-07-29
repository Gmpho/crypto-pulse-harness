const API_BASE = import.meta.env.PUBLIC_API_URL || 'http://localhost:8000';

async function fetchJSON<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    throw new Error(`API ${res.status}: ${res.statusText}`);
  }
  return res.json();
}

export type CoinSnapshot = {
  status: string;
  coin_id: string;
  symbol: string;
  price_usd: number;
  '24h_volume': number;
  '24h_change_pct': number;
  trend: string;
};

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

export type BacktestResult = {
  strategy_name: string;
  initial_capital_usd: number;
  final_portfolio_value_usd: number;
  total_return_pct: number;
  sharpe_ratio: number;
  max_drawdown_pct: number;
  total_trades: number;
  win_rate_pct: number;
};

export const api = {
  health: () => fetchJSON<{ status: string }>('/health'),

  regime: () => fetchJSON<RegimeData>('/api/v1/regime'),
  crowdPositioning: () => fetchJSON('/api/v1/regime/crowd-positioning'),

  prices: (coins = 'bitcoin,ethereum,solana') =>
    fetchJSON<{ coins: Record<string, CoinSnapshot>; count: number }>(`/api/v1/market/prices?coins=${coins}`),

  snapshot: (coinId: string) => fetchJSON<CoinSnapshot>(`/api/v1/market/snapshot/${coinId}`),

  openInterest: (symbol = 'BTC') =>
    fetchJSON<OIData>(`/api/v1/market/open-interest?symbol=${symbol}`),

  fundingRates: (symbol = 'BTC') =>
    fetchJSON<FundingRateData>(`/api/v1/market/funding-rates?symbol=${symbol}`),

  backtestStrategies: () => fetchJSON<{ strategies: Array<{ id: string; name: string }> }>('/api/v1/backtest/strategies'),

  runBacktest: (opts: { strategy_id?: string; initial_capital?: number; days?: number; base_price?: number }) =>
    fetchJSON<BacktestResult>('/api/v1/backtest/run', {
      method: 'POST',
      body: JSON.stringify(opts),
    }),

  executions: (limit = 20) =>
    fetchJSON<{ executions: ExecutionEvent[]; count: number }>(`/api/v1/executions?limit=${limit}`),

  executionStatus: () => fetchJSON('/api/v1/executions/status'),

  botStatus: () => fetchJSON('/api/v1/bot/status'),
  botConfig: () => fetchJSON('/api/v1/bot/config'),

  runBot: (symbol = 'BTCUSDT', mode = 'paper') =>
    fetchJSON('/api/v1/bot/run', {
      method: 'POST',
      body: JSON.stringify({ symbol, mode }),
    }),

  memory: () => fetchJSON('/api/v1/memory'),
  heuristics: () => fetchJSON('/api/v1/memory/heuristics'),

  whopPlans: () => fetchJSON<{ plans: Array<{ id: string; name: string; price: number; interval: string; url: string }> }>('/api/v1/whop/plans'),
  whopMembership: (userId: string) => fetchJSON<{ status: string; tier: string | null }>(`/api/v1/whop/membership/${userId}`),
};
