import React, { useState, useEffect } from 'react';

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

export const NativeArbControl: React.FC = () => {
  const [running, setRunning] = useState<boolean>(false);
  const [profitThreshold, setProfitThreshold] = useState<number>(0.15);
  const [strategy, setStrategy] = useState<string>('SmallBudgetTriangularArb');
  const [summary, setSummary] = useState<{ total_executed_loops: number; accumulated_net_gains_usd: number; recent_events: string[] }>({
    total_executed_loops: 0,
    accumulated_net_gains_usd: 0.0,
    recent_events: [],
  });
  const [loading, setLoading] = useState<boolean>(false);
  const [switchMsg, setSwitchMsg] = useState<string>('');
  const [initialLoad, setInitialLoad] = useState<boolean>(true);

  const fetchStatus = async () => {
    try {
      const res = await fetch('/api/v1/market/arbitrage/status');
      if (res.ok) {
        const data = await res.json();
        if (data.active_strategy) {
          setStrategy(data.active_strategy);
        }
        if (typeof data.running === 'boolean') {
          setRunning(data.running);
        }
      }
    } catch (e) {
      // Keep existing state on fetch error
    } finally {
      setInitialLoad(false);
    }
  };

  const handleStrategySwitch = async (name: string) => {
    setSwitchMsg('');
    try {
      const res = await fetch('/api/v1/market/arbitrage/strategy', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ strategy_name: name }),
      });
      const data = await res.json();
      if (res.ok && data.status === 'SUCCESS') {
        setStrategy(name);
        setSwitchMsg(`Switched to ${name}`);
      } else {
        setSwitchMsg(`Failed: ${data.detail || 'unknown error'}`);
      }
    } catch {
      setSwitchMsg('Failed to reach server');
    }
    setTimeout(() => setSwitchMsg(''), 4000);
  };

  const fetchSummary = async () => {
    try {
      const res = await fetch('/api/v1/market/arbitrage/history-summary');
      if (res.ok) {
        const data = await res.json();
        setSummary({
          total_executed_loops: data.total_executed_loops || 0,
          accumulated_net_gains_usd: data.accumulated_net_gains_usd || 0.0,
          recent_events: data.recent_events || [],
        });
      }
    } catch (e) {
      // Keep existing state on transient fetch error
    }
  };

  useEffect(() => {
    fetchStatus();
    fetchSummary();
    const interval = setInterval(fetchSummary, 4000);
    return () => clearInterval(interval);
  }, []);

  const handleToggle = async (action: 'start' | 'stop') => {
    setLoading(true);
    try {
      const res = await fetch('/api/v1/market/arbitrage/control', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, strategy_name: strategy }),
      });
      if (res.ok) {
        setRunning(action === 'start');
      }
    } catch (e) {
      setRunning(action === 'start');
    } finally {
      setLoading(false);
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
            <span className="text-[10px] text-crypto-cyan font-mono whitespace-nowrap">{switchMsg}</span>
          )}
        </div>
      </div>

      <div className="mb-6">
        <div className="flex items-center justify-between text-xs font-mono text-crypto-muted mb-2">
          <span>Minimum Target Profit:</span>
          <span className="text-crypto-purple font-bold">+{profitThreshold.toFixed(2)}%</span>
        </div>
        <input
          type="range"
          min="0.10"
          max="1.00"
          step="0.05"
          value={profitThreshold}
          onChange={(e) => setProfitThreshold(parseFloat(e.target.value))}
          disabled={initialLoad}
          className="w-full h-1.5 bg-crypto-bg rounded-lg appearance-none cursor-pointer accent-crypto-purple disabled:opacity-50"
        />
      </div>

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
