import { useState, useEffect } from 'react';
import { Shield, ShieldCheck, ShieldX, DollarSign, Gauge, TrendingDown } from 'lucide-react';
import { api, type TradeGuardData } from '../../lib/api';

export function TradeGuardCard() {
  const [data, setData] = useState<TradeGuardData | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchStatus = async () => {
    try {
      const d = await api.tradeGuard();
      setData(d);
    } catch {
      setData(null);
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchStatus();
    const interval = setInterval(fetchStatus, 20000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="glass-card rounded-2xl p-5 border border-crypto-gold/20">
      <div className="flex items-center gap-2 mb-4">
        <ShieldCheck className="w-5 h-5 text-crypto-gold" />
        <h3 className="text-lg font-bold text-crypto-text">Trade Guard</h3>
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-20">
          <Shield className="w-5 h-5 animate-pulse text-crypto-muted" />
        </div>
      ) : !data ? (
        <p className="text-sm text-crypto-muted">Trade guard unavailable</p>
      ) : (
        <div className="space-y-3">
          <div className="flex items-center justify-between p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/20">
            <div className="flex items-center gap-2">
              <DollarSign className="w-4 h-4 text-crypto-cyan" />
              <span className="text-xs text-crypto-muted">Max Allocation</span>
            </div>
            <span className="text-sm font-bold font-mono text-crypto-text">${data.max_allocation_usd.toFixed(0)}</span>
          </div>
          <div className="flex items-center justify-between p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/20">
            <div className="flex items-center gap-2">
              <Gauge className="w-4 h-4 text-crypto-gold" />
              <span className="text-xs text-crypto-muted">Max Slippage</span>
            </div>
            <span className="text-sm font-bold font-mono text-crypto-text">{(data.max_slippage * 100).toFixed(2)}%</span>
          </div>
          <div className="flex items-center justify-between p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/20">
            <div className="flex items-center gap-2">
              <TrendingDown className="w-4 h-4 text-crypto-red" />
              <span className="text-xs text-crypto-muted">Max Drawdown</span>
            </div>
            <span className="text-sm font-bold font-mono text-crypto-text">{(data.max_portfolio_drawdown * 100).toFixed(0)}%</span>
          </div>
          <div className="flex items-center gap-2 p-2 rounded-lg bg-crypto-green/10 border border-crypto-green/20">
            <ShieldCheck className="w-3.5 h-3.5 text-crypto-green" />
            <span className="text-[11px] text-crypto-green font-medium">All risk gates active</span>
          </div>
        </div>
      )}
    </div>
  );
}
