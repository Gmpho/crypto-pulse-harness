import React, { useState } from 'react';
import { FlaskConical, Play } from 'lucide-react';
import { api, type BacktestResult } from '../../lib/api';
import { BacktestChart } from './BacktestChart';

export function BacktestPanel() {
  const [days, setDays] = useState(30);
  const [capital, setCapital] = useState(10000);
  const [result, setResult] = useState<BacktestResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const run = async () => {
    setLoading(true);
    setError('');
    try {
      const r = await api.runBacktest({ strategy_id: 'ma_crossover', initial_capital: capital, days });
      setResult(r);
    } catch (e: any) {
      setError(e.message || 'Backtest failed');
    }
    setLoading(false);
  };

  const hasCurve = (result?.equity_curve?.length ?? 0) > 0;

  return (
    <div className="glass-card rounded-2xl p-6 border border-crypto-purple/20">
      <div className="flex items-center gap-2 mb-4">
        <FlaskConical className="w-5 h-5 text-crypto-purple" />
        <h3 className="text-lg font-bold text-crypto-text">Strategy Backtester</h3>
      </div>
      <p className="text-xs text-crypto-muted mb-4">
        Run the MA Crossover (7/25) strategy against synthetic OHLCV data and inspect the equity curve and drawdown.
      </p>

      <div className="flex flex-wrap items-end gap-3 mb-4">
        <div>
          <label className="block text-[10px] uppercase tracking-wider text-crypto-muted mb-1">Days</label>
          <input
            type="number"
            min={7}
            max={365}
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="w-24 px-3 py-2 rounded-xl bg-crypto-bg/60 border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple/50"
          />
        </div>
        <div>
          <label className="block text-[10px] uppercase tracking-wider text-crypto-muted mb-1">Capital ($)</label>
          <input
            type="number"
            min={100}
            value={capital}
            onChange={(e) => setCapital(Number(e.target.value))}
            className="w-32 px-3 py-2 rounded-xl bg-crypto-bg/60 border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple/50"
          />
        </div>
        <button
          onClick={run}
          disabled={loading}
          className="flex items-center gap-2 px-5 py-2 rounded-xl bg-crypto-purple text-white text-sm font-bold hover:bg-purple-500 transition-colors disabled:opacity-50"
        >
          <Play className="w-4 h-4" />
          {loading ? 'Running...' : 'Run Backtest'}
        </button>
      </div>

      {error && <p className="text-xs text-rose-400 mb-3">{error}</p>}

      {result && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4">
          <div className="p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/30">
            <div className="text-[10px] text-crypto-muted uppercase tracking-wider">Final Value</div>
            <div className="text-sm font-mono font-bold text-crypto-text">
              ${result.final_portfolio_value_usd.toLocaleString()}
            </div>
          </div>
          <div className="p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/30">
            <div className="text-[10px] text-crypto-muted uppercase tracking-wider">Return</div>
            <div className={`text-sm font-mono font-bold ${result.total_return_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
              {result.total_return_pct >= 0 ? '+' : ''}{result.total_return_pct}%
            </div>
          </div>
          <div className="p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/30">
            <div className="text-[10px] text-crypto-muted uppercase tracking-wider">Max Drawdown</div>
            <div className="text-sm font-mono font-bold text-rose-400">-{result.max_drawdown_pct}%</div>
          </div>
          <div className="p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/30">
            <div className="text-[10px] text-crypto-muted uppercase tracking-wider">Sharpe</div>
            <div className="text-sm font-mono font-bold text-crypto-text">{result.sharpe_ratio}</div>
          </div>
        </div>
      )}

      {hasCurve && <BacktestChart equityCurve={result!.equity_curve!} drawdownCurve={result!.drawdown_curve!} height={280} />}
      {result && !hasCurve && (
        <p className="text-xs text-crypto-muted">Equity curve data unavailable for this run.</p>
      )}
    </div>
  );
}
