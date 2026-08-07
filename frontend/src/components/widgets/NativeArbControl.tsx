import React, { useState, useEffect } from 'react';
import { api, ApiError } from '../../lib/api';

const STRATEGIES = [
  { value: 'SmallBudgetTriangularArb', label: 'Triangular Arbitrage' },
  { value: 'FundingRateArb', label: 'Funding Rate Arbitrage' },
  { value: 'CrossExchangeArb', label: 'Cross-Exchange Arbitrage' },
  { value: 'GridTrader', label: 'Grid Trading' },
  { value: 'CLOBMarketMaking', label: 'CLOB Market Making' },
  { value: 'TWAPExecution', label: 'TWAP Execution' },
  { value: 'DataDrivenDMan', label: 'Data-Driven DMan' },
  { value: 'XAMM', label: 'XAMM' },
  { value: 'AroonStrategy', label: 'Aroon Strategy' },
  { value: 'CandleSignal', label: 'Candle Signal' },
];

// Map canonical API strategy names (e.g. CandleSignalStrategy) back to the dropdown value.
const toDropdownValue = (name: string): string => {
  const match = STRATEGIES.find((s) => s.value === name);
  if (match) return name;
  if (name === 'CandleSignalStrategy') return 'CandleSignal';
  return name;
};

export const NativeArbControl: React.FC = () => {
  const [running, setRunning] = useState<boolean>(false);
  const [profitThreshold, setProfitThreshold] = useState<number>(0.4);
  const [savedThreshold, setSavedThreshold] = useState<number>(0.4);
  const [orderAmount, setOrderAmount] = useState<number>(30);
  const [strategy, setStrategy] = useState<string>('SmallBudgetTriangularArb');
  const [summary, setSummary] = useState<{
    total_executed_loops: number;
    accumulated_net_gains_usd: number;
    recent_events: string[];
    target_vs_actual?: Array<{ route: string; profit_usd: number; actual_pct: number; min_target_pct: number; met_target: boolean }>;
    saved_settings?: { min_profitability_pct?: number; order_amount_usd?: number; saved?: boolean };
  }>({
    total_executed_loops: 0,
    accumulated_net_gains_usd: 0.0,
    recent_events: [],
  });
  const [loading, setLoading] = useState<boolean>(false);
  const [saving, setSaving] = useState<boolean>(false);
  const [switchMsg, setSwitchMsg] = useState<string>('');
  const [switchStatus, setSwitchStatus] = useState<'info' | 'success' | 'error'>('info');
  const [initialLoad, setInitialLoad] = useState<boolean>(true);

  const fetchStatus = async () => {
    try {
      const data = await api.arbitrageStatus();
      if (data.active_strategy) {
        setStrategy(toDropdownValue(data.active_strategy));
      }
      if (typeof data.running === 'boolean') {
        setRunning(data.running);
      }
    } catch (e) {
      // Keep existing state on fetch error
    } finally {
      setInitialLoad(false);
    }
  };

  const fetchSettings = async () => {
    try {
      const data = await api.strategySettings('SmallBudgetTriangularArb');
      if (typeof data.min_profitability_pct === 'number') {
        setProfitThreshold(data.min_profitability_pct);
        setSavedThreshold(data.min_profitability_pct);
      }
      if (typeof data.order_amount_usd === 'number') {
        setOrderAmount(data.order_amount_usd);
      }
    } catch (e) {
      // Keep defaults on fetch error
    }
  };

  const handleSaveSettings = async () => {
    setSaving(true);
    setSwitchMsg('');
    setSwitchStatus('info');
    try {
      const data = await api.saveStrategySettings({
        min_profitability_pct: profitThreshold,
        order_amount_usd: orderAmount,
      });
      if (data.status === 'SUCCESS') {
        setSavedThreshold(profitThreshold);
        setSwitchMsg(`Target saved: +${profitThreshold.toFixed(2)}% (${profitThreshold}%)`);
        setSwitchStatus('success');
      } else {
        setSwitchMsg(data.error || 'Failed to save settings');
        setSwitchStatus('error');
      }
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : 'Failed to reach server';
      setSwitchMsg(msg);
      setSwitchStatus('error');
    } finally {
      setSaving(false);
      setTimeout(() => setSwitchMsg(''), 6000);
    }
  };

  const handleStrategySwitch = async (name: string) => {
    setSwitchMsg('');
    setSwitchStatus('info');
    try {
      const data = await api.switchStrategy(name);
      if (data.status === 'SUCCESS') {
        setStrategy(name);
        setSwitchMsg(`Switched to ${name}`);
        setSwitchStatus('success');
      } else {
        setSwitchMsg(`Failed: ${data.detail || 'unknown error'}`);
        setSwitchStatus('error');
      }
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : 'Failed to reach server';
      setSwitchMsg(msg);
      setSwitchStatus('error');
    }
    setTimeout(() => setSwitchMsg(''), 6000);
  };

  const fetchSummary = async () => {
    try {
      const data = await api.arbitrageHistory();
      setSummary({
        total_executed_loops: data.total_executed_loops || 0,
        accumulated_net_gains_usd: data.accumulated_net_gains_usd || 0.0,
        recent_events: data.recent_events || [],
        target_vs_actual: data.target_vs_actual || [],
        saved_settings: data.saved_settings || undefined,
      });
      // Keep the control in sync with the persisted target even if another
      // session saved a different value.
      if (data.saved_settings && typeof data.saved_settings.min_profitability_pct === 'number') {
        setSavedThreshold(data.saved_settings.min_profitability_pct);
        setProfitThreshold(data.saved_settings.min_profitability_pct);
      }
    } catch (e) {
      // Keep existing state on transient fetch error
    }
  };

  useEffect(() => {
    fetchStatus();
    fetchSummary();
    fetchSettings();
    const interval = setInterval(fetchSummary, 4000);
    return () => clearInterval(interval);
  }, []);

  const handleToggle = async (action: 'start' | 'stop') => {
    setLoading(true);
    setSwitchMsg('');
    setSwitchStatus('info');
    try {
      const data = await api.arbitrageControl(action, strategy);
      const ok = data.status === 'SUCCESS';
      setRunning(action === 'start' && ok);
      setSwitchMsg(data.message || `${action === 'start' ? 'Start' : 'Stop'} command published`);
      setSwitchStatus(ok ? 'success' : 'error');
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : 'Failed to reach server';
      setSwitchMsg(msg);
      setSwitchStatus('error');
    } finally {
      setLoading(false);
      setTimeout(() => setSwitchMsg(''), 6000);
    }
  };

  return (
    <div className="glass-card rounded-2xl p-6 border border-crypto-purple/20">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
        <div>
          <div className="flex items-center gap-2">
            <span className={`w-2.5 h-2.5 rounded-full ${running ? 'bg-crypto-green animate-pulse' : 'bg-crypto-gold'}`} />
            <h3 className="text-lg font-bold text-crypto-text">Automated Trading Controls</h3>
          </div>
          <p className="text-xs text-crypto-muted mt-0.5">
            Turn your trading bot on or off with a single click and adjust your profit targets.
          </p>
        </div>

        <button
          onClick={() => handleToggle(running ? 'stop' : 'start')}
          disabled={loading || initialLoad}
          className={`px-5 py-2 rounded-xl text-xs font-bold transition-all shadow-md flex items-center gap-2 ${
            running
              ? 'bg-rose-500/20 border border-rose-500/40 text-rose-400 hover:bg-rose-500/30'
              : 'bg-emerald-500/20 border border-emerald-500/40 text-emerald-400 hover:bg-emerald-500/30'
          }`}
        >
          {loading ? (
            <span>Updating...</span>
          ) : running ? (
            <>
              <svg className="w-4 h-4 text-rose-400" fill="currentColor" viewBox="0 0 24 24">
                <path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z" />
              </svg>
              <span>Pause Bot</span>
            </>
          ) : (
            <>
              <svg className="w-4 h-4 text-emerald-400" fill="currentColor" viewBox="0 0 24 24">
                <path d="M8 5v14l11-7z" />
              </svg>
              <span>Start Bot</span>
            </>
          )}
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-6">
        <div className="p-4 rounded-xl bg-crypto-bg/40 border border-crypto-border/30">
          <div className="text-xs text-crypto-muted uppercase font-mono">Completed Trades</div>
          <div className="text-2xl font-bold font-mono text-crypto-text mt-1">
            {summary.total_executed_loops} trades
          </div>
        </div>
        <div className="p-4 rounded-xl bg-crypto-bg/40 border border-crypto-border/30">
          <div className="text-xs text-crypto-muted uppercase font-mono">Total Earnings</div>
          <div className="text-2xl font-bold font-mono text-emerald-400 mt-1">
            +${summary.accumulated_net_gains_usd.toFixed(4)} USD
          </div>
        </div>
      </div>

      <div className="mb-5">
        <div className="text-xs font-semibold text-crypto-muted mb-2 uppercase font-mono">Active Strategy</div>
        <div className="flex items-center gap-2">
          <select
            value={strategy}
            onChange={(e) => handleStrategySwitch(e.target.value)}
            disabled={loading || initialLoad}
            className="flex-1 px-3 py-2 rounded-xl bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple disabled:opacity-50"
          >
            {STRATEGIES.map((s) => (
              <option key={s.value} value={s.value}>{s.label}</option>
            ))}
          </select>
          {switchMsg && (
            <span
              className={`text-[10px] font-mono whitespace-nowrap max-w-[200px] truncate ${
                switchStatus === 'success'
                  ? 'text-crypto-green'
                  : switchStatus === 'error'
                    ? 'text-rose-400'
                    : 'text-crypto-cyan'
              }`}
              title={switchMsg}
            >
              {switchMsg}
            </span>
          )}
        </div>
      </div>

      <div className="mb-6">
        <div className="flex items-center justify-between text-xs font-mono text-crypto-muted mb-2">
          <span>Minimum Target Profit:</span>
          <span className="text-crypto-purple font-bold">
            +{profitThreshold.toFixed(2)}%
            {savedThreshold === profitThreshold && (
              <span className="ml-2 px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 text-[10px] font-semibold">
                SAVED
              </span>
            )}
          </span>
        </div>
        <input
          type="range"
          min="0.10"
          max="1.00"
          step="0.05"
          value={profitThreshold}
          onChange={(e) => setProfitThreshold(parseFloat(e.target.value))}
          disabled={initialLoad || saving}
          className="w-full h-1.5 bg-crypto-bg rounded-lg appearance-none cursor-pointer accent-crypto-purple disabled:opacity-50"
        />
        <div className="flex items-center gap-3 mt-3">
          <label className="text-xs text-crypto-muted font-medium">Order Amt (USD):</label>
          <input
            type="number"
            min="5"
            max="200"
            step="5"
            value={orderAmount}
            onChange={(e) => setOrderAmount(Number(e.target.value))}
            disabled={initialLoad || saving}
            className="w-20 px-3 py-1.5 rounded-lg bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple disabled:opacity-50"
          />
          <button
            onClick={handleSaveSettings}
            disabled={initialLoad || saving}
            className="px-4 py-1.5 rounded-lg bg-crypto-purple/20 border border-crypto-purple/40 text-crypto-purple text-xs font-semibold hover:bg-crypto-purple/30 transition-all duration-200 disabled:opacity-50"
          >
            {saving ? 'Saving...' : 'Save Target'}
          </button>
          <span className="text-[10px] text-crypto-muted">
            Applied to the strategy config so the bot only records profits above this target.
          </span>
        </div>
      </div>

      {summary.target_vs_actual && summary.target_vs_actual.length > 0 && (
        <div className="mb-6 rounded-xl border border-crypto-border/30 overflow-hidden">
          <div className="px-4 py-2 bg-crypto-bg/60 text-xs font-semibold text-crypto-muted uppercase tracking-wider border-b border-crypto-border/30">
            Target vs Actual (per completed loop)
          </div>
          <div className="divide-y divide-crypto-border/20">
            {summary.target_vs_actual.map((t, i) => (
              <div key={i} className="flex items-center justify-between px-4 py-2 text-xs font-mono">
                <span className="text-crypto-text truncate">{t.route}</span>
                <span className="text-crypto-muted">target {t.min_target_pct}%</span>
                <span className={t.met_target ? 'text-crypto-green' : 'text-crypto-red'}>
                  actual {t.actual_pct}% {t.met_target ? '✓' : '✗'}
                </span>
                <span className="text-crypto-muted">+${t.profit_usd.toFixed(4)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div>
        <div className="text-xs font-semibold text-crypto-muted mb-2 uppercase font-mono">Recent Activity Updates</div>
        <div className="bg-black/60 p-4 rounded-xl font-mono text-[11px] text-crypto-muted space-y-1.5 max-h-40 overflow-y-auto border border-crypto-border/30">
          {summary.recent_events.length > 0 ? (
            summary.recent_events.map((ev, i) => (
              <div key={i} className="text-crypto-text/80 truncate">
                {ev}
              </div>
            ))
          ) : (
            <div className="text-crypto-muted text-center py-4">Bot is waiting for market opportunities...</div>
          )}
        </div>
      </div>
    </div>
  );
};
