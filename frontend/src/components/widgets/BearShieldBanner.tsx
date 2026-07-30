import { useState, useEffect } from 'react';
import { Shield, ShieldAlert, ShieldCheck, ChevronDown, ChevronUp, RefreshCw } from 'lucide-react';
import { api, type ShieldStatus } from '../../lib/api';

export function BearShieldBanner() {
  const [data, setData] = useState<ShieldStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [expanded, setExpanded] = useState(false);

  const fetchStatus = async () => {
    try {
      const d = await api.shield();
      setData(d);
    } catch {
      setData(null);
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchStatus();
    const interval = setInterval(fetchStatus, 15000);
    return () => clearInterval(interval);
  }, []);

  if (loading) {
    return (
      <div className="glass-card rounded-2xl p-4 border border-crypto-border/30 flex items-center gap-3">
        <Shield className="w-5 h-5 text-crypto-muted" />
        <span className="text-sm text-crypto-muted">Market Shield loading...</span>
      </div>
    );
  }

  if (!data) {
    return null;
  }

  const isActive = data.active;
  const stance = data.stance || 'neutral';
  const conf = Math.round(data.confidence * 100);
  const shieldColor = isActive ? 'text-crypto-red' : stance === 'defensive' ? 'text-crypto-gold' : 'text-crypto-green';
  const borderColor = isActive ? 'border-crypto-red/40 neon-border-red' : stance === 'defensive' ? 'border-crypto-gold/30' : 'border-crypto-green/20';
  const bgGlow = isActive ? 'bg-crypto-red/5' : stance === 'defensive' ? 'bg-crypto-gold/5' : '';

  return (
    <div className={`glass-card rounded-2xl border ${borderColor} ${bgGlow} transition-all duration-300`}>
      <button onClick={() => setExpanded(!expanded)} className="w-full p-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          {isActive ? (
            <ShieldAlert className={`w-6 h-6 ${shieldColor} animate-pulse`} />
          ) : (
            <ShieldCheck className={`w-6 h-6 ${shieldColor}`} />
          )}
          <div className="text-left">
            <div className="flex items-center gap-2">
              <span className="text-sm font-bold text-crypto-text">Market Shield</span>
              <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${isActive ? 'bg-crypto-red/20 text-crypto-red' : stance === 'defensive' ? 'bg-crypto-gold/20 text-crypto-gold' : 'bg-crypto-green/20 text-crypto-green'}`}>
                {isActive ? 'Active' : stance === 'defensive' ? 'Watch' : 'Standing By'}
              </span>
            </div>
            <p className="text-[11px] text-crypto-muted mt-0.5">{data.reason || 'Monitoring market conditions'}</p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          {conf > 0 && <span className="text-xs font-mono text-crypto-muted">{conf}% confidence</span>}
          {expanded ? <ChevronUp className="w-4 h-4 text-crypto-muted" /> : <ChevronDown className="w-4 h-4 text-crypto-muted" />}
        </div>
      </button>

      {expanded && data && (
        <div className="px-4 pb-4 grid grid-cols-2 md:grid-cols-4 gap-3">
          <div className="p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/20">
            <div className="text-[10px] text-crypto-muted uppercase font-mono">Drawdown Threshold</div>
            <div className="text-sm font-bold text-crypto-text font-mono">{data.drawdown_threshold_pct}%</div>
          </div>
          <div className="p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/20">
            <div className="text-[10px] text-crypto-muted uppercase font-mono">Volatility Threshold</div>
            <div className="text-sm font-bold text-crypto-text font-mono">{data.volatility_threshold_pct}%</div>
          </div>
          <div className="p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/20">
            <div className="text-[10px] text-crypto-muted uppercase font-mono">Max Sequential Drops</div>
            <div className="text-sm font-bold text-crypto-text font-mono">{data.max_sequential_drops}</div>
          </div>
          <div className="p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/20">
            <div className="text-[10px] text-crypto-muted uppercase font-mono">Halted Orders</div>
            <div className="text-sm font-bold text-crypto-text font-mono">{data.halted_buy_orders}</div>
          </div>
        </div>
      )}
    </div>
  );
}
