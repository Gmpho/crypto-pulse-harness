import { useState, useEffect } from 'react';
import { Fish, TrendingUp, TrendingDown, ArrowUpRight, ArrowDownRight, RefreshCw, ChevronDown, Bell, Settings2, X } from 'lucide-react';
import { api, type WhaleTrackerData, type WhaleTransferData, type WhaleAlertData } from '../../lib/api';

const SEVERITY_COLOR: Record<string, string> = {
  critical: 'bg-red-500/15 text-red-400 border-red-500/30',
  high: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  medium: 'bg-crypto-gold/15 text-crypto-gold border-crypto-gold/30',
  low: 'bg-crypto-muted/15 text-crypto-muted border-crypto-muted/30',
};

function TransferRow({ t }: { t: WhaleTransferData }) {
  const isInflow = t.direction === 'exchange_inflow';
  const isOutflow = t.direction === 'exchange_outflow';
  const isBuy = isOutflow;
  const sev = 'severity' in t ? (t as WhaleAlertData).severity : '';
  return (
    <div className="flex items-center justify-between p-2 rounded-lg bg-crypto-bg/40 border border-crypto-border/20 text-xs">
      <div className="flex items-center gap-2 min-w-0">
        {isBuy ? (
          <ArrowUpRight className="w-3.5 h-3.5 text-crypto-green shrink-0" />
        ) : (
          <ArrowDownRight className="w-3.5 h-3.5 text-crypto-red shrink-0" />
        )}
        <span className="font-mono text-crypto-text truncate">{t.token_symbol}</span>
      </div>
      <div className="flex items-center gap-2">
        {sev && (
          <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold uppercase border ${SEVERITY_COLOR[sev] || ''}`}>
            {sev}
          </span>
        )}
        <span className="font-mono text-crypto-text">${(t.value_usd / 1000).toFixed(0)}K</span>
      </div>
    </div>
  );
}

export function WhaleTrackerCard() {
  const [data, setData] = useState<WhaleTrackerData | null>(null);
  const [alerts, setAlerts] = useState<WhaleAlertData[]>([]);
  const [transfers, setTransfers] = useState<WhaleTransferData[]>([]);
  const [loading, setLoading] = useState(true);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [tuningOpen, setTuningOpen] = useState(false);
  const [tuningSaved, setTuningSaved] = useState(false);

  const fetchData = async () => {
    try {
      const d = await api.whaleTracker();
      setData(d);
    } catch {
      setData(null);
    }
    try {
      const a = await api.whaleAlerts(20);
      setAlerts(a.alerts);
    } catch {
      setAlerts([]);
    }
    setLoading(false);
  };

  const fetchTransfers = async () => {
    try {
      const t = await api.whaleTransfers(50);
      setTransfers(t.transfers);
    } catch {
      setTransfers([]);
    }
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 15000);
    return () => clearInterval(interval);
  }, []);

  const openDrawer = () => {
    setDrawerOpen(true);
    fetchTransfers();
  };

  const saveTuning = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const params: Record<string, number> = {};
    const raw = {
      min_whale_usd: Number(form.get('min_whale_usd')),
      exchange_inflow_weight: Number(form.get('exchange_inflow_weight')),
      exchange_outflow_weight: Number(form.get('exchange_outflow_weight')),
      wall_support_weight: Number(form.get('wall_support_weight')),
      wall_resistance_weight: Number(form.get('wall_resistance_weight')),
    };
    for (const [k, v] of Object.entries(raw)) {
      if (Number.isFinite(v)) params[k] = v;
    }
    try {
      const res = await api.whaleTune(params);
      if (res.tuning) setData((d) => (d ? { ...d, tuning: res.tuning } : d));
      setTuningSaved(true);
      setTimeout(() => setTuningSaved(false), 2000);
    } catch {
      setTuningSaved(false);
    }
  };

  const score = data?.pressure_score;
  const buyPct = score ? Math.round(score.buy_pressure * 100) : 0;
  const sellPct = score ? Math.round(score.sell_pressure * 100) : 0;
  const totalPct = score ? Math.round(score.score * 100) : 0;
  const transfersList = data?.recent_transfers || [];
  const tuning = data?.tuning;

  const signalColor = score?.signal?.includes('buy') ? 'text-crypto-green' : score?.signal?.includes('sell') ? 'text-crypto-red' : 'text-crypto-muted';

  return (
    <div className="glass-card rounded-2xl p-5 border border-crypto-cyan/20">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <Fish className="w-5 h-5 text-crypto-cyan" />
          <h3 className="text-lg font-bold text-crypto-text">Whale Tracker</h3>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={openDrawer}
            className="relative p-1.5 rounded-lg bg-crypto-bg/40 border border-crypto-border/20 text-crypto-muted hover:text-crypto-cyan hover:border-crypto-cyan/40 transition-all"
            title="Whale detail drawer"
          >
            <Bell className="w-4 h-4" />
            {alerts.length > 0 && (
              <span className="absolute -top-1 -right-1 w-2 h-2 rounded-full bg-crypto-red" />
            )}
          </button>
          <button
            onClick={() => setTuningOpen((o) => !o)}
            className={`p-1.5 rounded-lg border border-crypto-border/20 transition-all ${tuningOpen ? 'text-crypto-cyan border-crypto-cyan/40 bg-crypto-bg/40' : 'text-crypto-muted hover:text-crypto-cyan hover:border-crypto-cyan/40'}`}
            title="Tune whale scoring"
          >
            <Settings2 className="w-4 h-4" />
          </button>
          {!loading && score && (
            <span className={`text-xs font-bold uppercase ${signalColor}`}>
              {score.signal.replace('_', ' ')}
            </span>
          )}
        </div>
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-24">
          <RefreshCw className="w-5 h-5 animate-spin text-crypto-muted" />
        </div>
      ) : !score ? (
        <p className="text-sm text-crypto-muted">No whale data available</p>
      ) : (
        <>
          <div className="mb-4">
            <div className="flex items-center justify-between text-xs text-crypto-muted mb-1">
              <span>Pressure Score</span>
              <span className="font-mono text-crypto-text">{totalPct}%</span>
            </div>
            <div className="h-2 rounded-full bg-crypto-bg/60 overflow-hidden">
              <div
                className="h-full rounded-full transition-all duration-500"
                style={{
                  width: `${totalPct}%`,
                  background: `linear-gradient(90deg, #22C55E, ${totalPct > 50 ? '#F59E0B' : '#22C55E'}, ${totalPct > 70 ? '#EF4444' : '#22C55E'})`,
                }}
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 mb-4">
            <div className="p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/20">
              <div className="flex items-center gap-1.5 mb-1">
                <TrendingUp className="w-3.5 h-3.5 text-crypto-green" />
                <span className="text-[10px] text-crypto-muted uppercase font-mono">Buy</span>
              </div>
              <span className="text-lg font-bold text-crypto-green font-mono">{buyPct}%</span>
            </div>
            <div className="p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/20">
              <div className="flex items-center gap-1.5 mb-1">
                <TrendingDown className="w-3.5 h-3.5 text-crypto-red" />
                <span className="text-[10px] text-crypto-muted uppercase font-mono">Sell</span>
              </div>
              <span className="text-lg font-bold text-crypto-red font-mono">{sellPct}%</span>
            </div>
          </div>

          {alerts.length > 0 && (
            <div className="mb-2 space-y-1.5">
              {alerts.slice(0, 2).map((a, i) => (
                <div key={i} className="flex items-center gap-2 p-2 rounded-lg bg-crypto-bg/40 border border-amber-500/20 text-xs">
                  <Bell className="w-3 h-3 text-amber-400 shrink-0" />
                  <span className="font-mono text-crypto-text truncate">{a.token_symbol}</span>
                  <span className="ml-auto font-mono text-amber-400">${(a.value_usd / 1000000).toFixed(1)}M {a.severity}</span>
                </div>
              ))}
            </div>
          )}

          <div className="mb-2">
            <div className="flex items-center justify-between text-[10px] text-crypto-muted uppercase font-mono mb-2">
              <span>Recent Transfers</span>
              <span>{score.whale_count_24h} in 24h</span>
            </div>
            <div className="space-y-1.5 max-h-32 overflow-y-auto">
              {transfersList.slice(0, 5).map((t, i) => (
                <TransferRow key={i} t={t} />
              ))}
            </div>
          </div>

          {tuningOpen && tuning && (
            <form onSubmit={saveTuning} className="mt-3 p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/30 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-crypto-muted uppercase font-mono">Live Tuning</span>
                {tuningSaved && <span className="text-[10px] text-crypto-green">Saved ✓</span>}
              </div>
              {([
                ['min_whale_usd', 'Min whale ($)'],
                ['exchange_inflow_weight', 'Inflow weight'],
                ['exchange_outflow_weight', 'Outflow weight'],
                ['wall_support_weight', 'Support wall'],
                ['wall_resistance_weight', 'Resistance wall'],
              ] as const).map(([key, label]) => (
                <label key={key} className="flex items-center justify-between gap-2 text-xs">
                  <span className="text-crypto-muted">{label}</span>
                  <input
                    name={key}
                    type="number"
                    step="0.05"
                    defaultValue={tuning[key as keyof typeof tuning] as number}
                    className="w-24 px-2 py-1 rounded-lg bg-crypto-bg border border-crypto-border/50 text-crypto-text text-xs font-mono text-right focus:outline-none focus:border-crypto-cyan"
                  />
                </label>
              ))}
              <button
                type="submit"
                className="w-full px-3 py-1.5 rounded-lg bg-crypto-cyan/20 border border-crypto-cyan/40 text-crypto-cyan text-xs font-semibold hover:bg-crypto-cyan/30 transition-all"
              >
                Apply Tuning
              </button>
            </form>
          )}

          <button
            onClick={openDrawer}
            className="w-full mt-3 flex items-center justify-center gap-1 px-3 py-2 rounded-lg bg-crypto-bg/40 border border-crypto-border/20 text-crypto-muted text-xs hover:text-crypto-cyan hover:border-crypto-cyan/40 transition-all"
          >
            View all transfers & alerts <ChevronDown className="w-3 h-3" />
          </button>
        </>
      )}

      {drawerOpen && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex justify-end" onClick={() => setDrawerOpen(false)}>
          <div className="w-full max-w-md h-full bg-crypto-card border-l border-crypto-border/30 p-6 overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between mb-6">
              <h3 className="text-lg font-bold text-crypto-text flex items-center gap-2">
                <Fish className="w-5 h-5 text-crypto-cyan" /> Whale Intelligence
              </h3>
              <button onClick={() => setDrawerOpen(false)} className="p-1.5 rounded-lg hover:bg-crypto-bg/40 text-crypto-muted">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="mb-6">
              <div className="flex items-center justify-between text-xs text-crypto-muted uppercase font-mono mb-2">
                <span>Alerts ({alerts.length})</span>
              </div>
              {alerts.length === 0 ? (
                <p className="text-xs text-crypto-muted">No high-severity whale moves in the window.</p>
              ) : (
                <div className="space-y-1.5">
                  {alerts.map((a, i) => (
                    <TransferRow key={i} t={a} />
                  ))}
                </div>
              )}
            </div>

            <div>
              <div className="flex items-center justify-between text-xs text-crypto-muted uppercase font-mono mb-2">
                <span>All Transfers ({transfers.length})</span>
              </div>
              {transfers.length === 0 ? (
                <p className="text-xs text-crypto-muted">No transfers recorded yet — the feed is polling live Binance Futures data.</p>
              ) : (
                <div className="space-y-1.5">
                  {transfers.map((t, i) => (
                    <TransferRow key={i} t={t} />
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
