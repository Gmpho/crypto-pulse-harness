import { useState, useEffect } from 'react';
import { Fish, TrendingUp, TrendingDown, ArrowUpRight, ArrowDownRight, ExternalLink, RefreshCw } from 'lucide-react';
import { api, type WhaleTrackerData, type WhaleTransferData } from '../../lib/api';

function TransferRow({ t }: { t: WhaleTransferData }) {
  const isInflow = t.direction === 'exchange_inflow';
  const isOutflow = t.direction === 'exchange_outflow';
  const isBuy = isOutflow;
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
      <span className="font-mono text-crypto-text">${(t.value_usd / 1000).toFixed(0)}K</span>
    </div>
  );
}

export function WhaleTrackerCard() {
  const [data, setData] = useState<WhaleTrackerData | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchData = async () => {
    try {
      const d = await api.whaleTracker();
      setData(d);
    } catch {
      setData(null);
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 15000);
    return () => clearInterval(interval);
  }, []);

  const score = data?.pressure_score;
  const buyPct = score ? Math.round(score.buy_pressure * 100) : 0;
  const sellPct = score ? Math.round(score.sell_pressure * 100) : 0;
  const totalPct = score ? Math.round(score.score * 100) : 0;
  const transfers = data?.recent_transfers || [];

  const signalColor = score?.signal?.includes('buy') ? 'text-crypto-green' : score?.signal?.includes('sell') ? 'text-crypto-red' : 'text-crypto-muted';

  return (
    <div className="glass-card rounded-2xl p-5 border border-crypto-cyan/20">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <Fish className="w-5 h-5 text-crypto-cyan" />
          <h3 className="text-lg font-bold text-crypto-text">Whale Tracker</h3>
        </div>
        {!loading && score && (
          <span className={`text-xs font-bold uppercase ${signalColor}`}>
            {score.signal.replace('_', ' ')}
          </span>
        )}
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

          <div className="mb-2">
            <div className="flex items-center justify-between text-[10px] text-crypto-muted uppercase font-mono mb-2">
              <span>Recent Transfers</span>
              <span>{score.whale_count_24h} in 24h</span>
            </div>
            <div className="space-y-1.5 max-h-32 overflow-y-auto">
              {transfers.slice(0, 5).map((t, i) => (
                <TransferRow key={i} t={t} />
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
