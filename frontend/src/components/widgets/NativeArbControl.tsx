import React, { useState, useEffect, useCallback } from 'react';

export const NativeArbControl: React.FC = () => {
  const [running, setRunning] = useState<boolean>(false);
  const [profitThreshold, setProfitThreshold] = useState<number>(0.15);
  const [summary, setSummary] = useState<{ total_executed_loops: number; accumulated_net_gains_usd: number; recent_events: string[] }>({
    total_executed_loops: 0,
    accumulated_net_gains_usd: 0.0,
    recent_events: [],
  });
  const [loading, setLoading] = useState<boolean>(false);
  const [exchConnected, setExchConnected] = useState<boolean>(false);

  const fetchSummary = useCallback(async () => {
    try {
      const [histRes, statusRes] = await Promise.all([
        fetch('/api/v1/market/arbitrage/history-summary'),
        fetch('/api/v1/market/arbitrage/status'),
      ]);
      if (histRes.ok) {
        const data = await histRes.json();
        setSummary({
          total_executed_loops: data.total_executed_loops || 0,
          accumulated_net_gains_usd: data.accumulated_net_gains_usd || 0.0,
          recent_events: data.recent_events || [],
        });
      }
      if (statusRes.ok) {
        const status = await statusRes.json();
        setExchConnected(status.status === 'connected');
      }
    } catch {
      /* keep existing state on transient error */
    }
  }, []);

  useEffect(() => {
    fetchSummary();
    const interval = setInterval(fetchSummary, 4000);
    return () => clearInterval(interval);
  }, [fetchSummary]);

  const handleToggle = async (action: 'start' | 'stop') => {
    setLoading(true);
    try {
      const res = await fetch('/api/v1/market/arbitrage/control', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, strategy_name: 'SmallBudgetTriangularArb' }),
      });
      if (res.ok) {
        setRunning(action === 'start');
      }
    } catch {
      /* keep existing state */
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="glass-card rounded-2xl p-6 border border-crypto-purple/20">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
        <div>
          <div className="flex items-center gap-2">
            <span className={`w-2.5 h-2.5 rounded-full ${running ? 'bg-crypto-green animate-pulse' : exchConnected ? 'bg-crypto-gold' : 'bg-crypto-muted'}`} />
            <h3 className="text-lg font-bold text-crypto-text">Automated Trading Controls</h3>
          </div>
          <p className="text-xs text-crypto-muted mt-0.5">
            {!exchConnected
              ? 'Connect an exchange above to enable trading'
              : running
                ? 'Bot is live and scanning for opportunities'
                : 'Turn your trading bot on or off with a single click'}
          </p>
        </div>

        <button
          onClick={() => handleToggle(running ? 'stop' : 'start')}
          disabled={loading || !exchConnected}
          className={`px-5 py-2 rounded-xl text-xs font-bold transition-all shadow-md ${
            !exchConnected
              ? 'bg-crypto-muted/10 border border-crypto-border/30 text-crypto-muted cursor-not-allowed'
              : running
                ? 'bg-rose-500/20 border border-rose-500/40 text-rose-400 hover:bg-rose-500/30'
                : 'bg-emerald-500/20 border border-emerald-500/40 text-emerald-400 hover:bg-emerald-500/30'
          }`}
        >
          {loading ? 'Updating...' : !exchConnected ? 'No Exchange' : running ? 'Pause Bot' : 'Start Bot'}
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
          className="w-full h-1.5 bg-crypto-bg rounded-lg appearance-none cursor-pointer accent-crypto-purple"
        />
      </div>

      <div>
        <div className="text-xs font-semibold text-crypto-muted mb-2 uppercase font-mono">Recent Activity Updates</div>
        <div className="bg-black/60 p-4 rounded-xl font-mono text-[11px] text-crypto-muted space-y-1.5 max-h-40 overflow-y-auto border border-crypto-border/30">
          {summary.recent_events.length > 0 ? (
            summary.recent_events.map((ev, i) => (
              <div key={i} className="text-crypto-text/80 truncate">{ev}</div>
            ))
          ) : (
            <div className="text-crypto-muted text-center py-4">Bot is waiting for market opportunities...</div>
          )}
        </div>
      </div>
    </div>
  );
};
