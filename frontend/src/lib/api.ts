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
};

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

  shield: () => fetchJSON<ShieldStatus>('/api/v1/system/shield'),
  resetShield: () => fetchJSON<{ status: string; message: string }>('/api/v1/system/shield/reset', { method: 'POST' }),

  whaleTracker: () => fetchJSON<WhaleTrackerData>('/api/v1/system/whale-tracker'),
  whaleTransfers: (limit = 20) => fetchJSON<{ transfers: WhaleTransferData[]; count: number }>(`/api/v1/system/whale-tracker/transfers?limit=${limit}`),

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
