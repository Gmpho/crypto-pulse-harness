import React, { useState, useEffect } from 'react';
import { TrendingUp, ArrowLeftRight, Grid3X3, ExternalLink, Activity } from 'lucide-react';

export const FundingRateArbWidget: React.FC = () => {
  const [fundingRates, setFundingRates] = useState<any[]>([]);
  const [activating, setActivating] = useState(false);
  const [actMsg, setActMsg] = useState('');
  useEffect(() => {
    fetch('/api/v1/market/funding-rates?symbol=BTC')
      .then(r => r.json())
      .then(d => setFundingRates(d.funding_rates || []))
      .catch(() => {});
  }, []);

  const activate = async () => {
    setActivating(true); setActMsg('');
    try {
      const r = await fetch('/api/v1/market/arbitrage/strategy', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ strategy_name: 'FundingRateArb' }),
      });
      const d = await r.json();
      setActMsg(d.status === 'SUCCESS' ? 'Activated!' : d.detail || 'Failed');
    } catch { setActMsg('Server error'); }
    setActivating(false);
    setTimeout(() => setActMsg(''), 3000);
  };

  return (
    <div className="glass-card rounded-2xl p-6 border border-crypto-cyan/20">
      <div className="flex items-center gap-2 mb-4">
        <TrendingUp className="w-5 h-5 text-crypto-cyan" />
        <h3 className="text-lg font-bold text-crypto-text">Funding Rate Arbitrage</h3>
      </div>
      <p className="text-xs text-crypto-muted mb-4">
        Delta-neutral strategy: long spot + short perpetual (or vice versa) to collect 8h funding payments.
      </p>
      {fundingRates.length > 0 && (
        <div className="space-y-2 mb-4">
          <div className="text-xs font-semibold text-crypto-muted uppercase font-mono">Live Funding Rates (BTC)</div>
          {fundingRates.slice(0, 5).map((fr, i) => (
            <div key={i} className="flex items-center justify-between text-sm font-mono p-2 rounded-lg bg-crypto-bg/40">
              <span className="text-crypto-muted">{fr.exchange || 'binance'}</span>
              <span className={fr.rate > 0 ? 'text-emerald-400' : 'text-rose-400'}>
                {(fr.rate * 100).toFixed(4)}%
              </span>
            </div>
          ))}
        </div>
      )}
      <button
        onClick={activate}
        disabled={activating}
        className="w-full mt-4 py-2 rounded-xl bg-crypto-cyan/20 border border-crypto-cyan/40 text-crypto-cyan text-xs font-bold hover:bg-crypto-cyan/30 transition-colors disabled:opacity-50"
      >
        {activating ? 'Activating...' : actMsg || 'Activate Strategy'}
      </button>
      <div className="flex items-center gap-2 text-xs text-crypto-muted">
        <Activity className="w-3 h-3 text-crypto-cyan" />
        <span>Requires Spot + Perpetual keys on same exchange</span>
      </div>
    </div>
  );
};

export const CrossExchangeArbWidget: React.FC = () => {
  const [status, setStatus] = useState<any>(null);
  const [activating, setActivating] = useState(false);
  const [actMsg, setActMsg] = useState('');
  useEffect(() => {
    fetch('/api/v1/market/arbitrage/status')
      .then(r => r.json())
      .then(setStatus)
      .catch(() => {});
  }, []);

  const exchanges = status?.connected_exchanges || [];

  const activate = async () => {
    setActivating(true); setActMsg('');
    try {
      const r = await fetch('/api/v1/market/arbitrage/strategy', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ strategy_name: 'CrossExchangeArb' }),
      });
      const d = await r.json();
      setActMsg(d.status === 'SUCCESS' ? 'Activated!' : d.detail || 'Failed');
    } catch { setActMsg('Server error'); }
    setActivating(false);
    setTimeout(() => setActMsg(''), 3000);
  };

  return (
    <div className="glass-card rounded-2xl p-6 border border-crypto-gold/20">
      <div className="flex items-center gap-2 mb-4">
        <ArrowLeftRight className="w-5 h-5 text-crypto-gold" />
        <h3 className="text-lg font-bold text-crypto-text">Cross-Exchange Arbitrage</h3>
      </div>
      <p className="text-xs text-crypto-muted mb-4">
        Buy on the exchange with the lower price, sell on the exchange with the higher price.
      </p>
      <div className="space-y-2 mb-4">
        <div className="text-xs font-semibold text-crypto-muted uppercase font-mono">Connected Exchanges</div>
        {exchanges.length > 0 ? (
          exchanges.map((ex: string) => (
            <div key={ex} className="flex items-center gap-2 text-sm font-mono p-2 rounded-lg bg-emerald-500/10 border border-emerald-500/30">
              <span className="w-2 h-2 rounded-full bg-emerald-400" />
              <span className="text-emerald-400 capitalize">{ex}</span>
            </div>
          ))
        ) : (
          <div className="text-xs text-crypto-muted p-2 rounded-lg bg-crypto-bg/40">
            Connect at least 2 exchanges above to enable cross-exchange arb
          </div>
        )}
      </div>
      <button
        onClick={activate}
        disabled={activating}
        className="w-full mt-4 py-2 rounded-xl bg-crypto-gold/20 border border-crypto-gold/40 text-crypto-gold text-xs font-bold hover:bg-crypto-gold/30 transition-colors disabled:opacity-50"
      >
        {activating ? 'Activating...' : actMsg || 'Activate Strategy'}
      </button>
      <div className="flex items-center gap-2 text-xs text-crypto-muted">
        <ExternalLink className="w-3 h-3 text-crypto-gold" />
        <span>Works with any connected exchange pair</span>
      </div>
    </div>
  );
};

export const GridTraderWidget: React.FC = () => {
  const [activating, setActivating] = useState(false);
  const [actMsg, setActMsg] = useState('');

  const activate = async () => {
    setActivating(true); setActMsg('');
    try {
      const r = await fetch('/api/v1/market/arbitrage/strategy', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ strategy_name: 'GridTrader' }),
      });
      const d = await r.json();
      setActMsg(d.status === 'SUCCESS' ? 'Activated!' : d.detail || 'Failed');
    } catch { setActMsg('Server error'); }
    setActivating(false);
    setTimeout(() => setActMsg(''), 3000);
  };
  return (
    <div className="glass-card rounded-2xl p-6 border border-emerald-500/20">
      <div className="flex items-center gap-2 mb-4">
        <Grid3X3 className="w-5 h-5 text-emerald-400" />
        <h3 className="text-lg font-bold text-crypto-text">Grid Trading</h3>
      </div>
      <p className="text-xs text-crypto-muted mb-4">
        Place a ladder of buy orders below market and sell orders above. Collect profits on every price oscillation.
      </p>
      <div className="grid grid-cols-2 gap-3 mb-4">
        <div className="p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/30">
          <div className="text-[10px] text-crypto-muted uppercase font-mono">Grid Levels</div>
          <div className="text-lg font-bold font-mono text-crypto-text mt-0.5">5 × 2</div>
        </div>
        <div className="p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/30">
          <div className="text-[10px] text-crypto-muted uppercase font-mono">Spread</div>
          <div className="text-lg font-bold font-mono text-emerald-400 mt-0.5">1%</div>
        </div>
      </div>
      <button
        onClick={activate}
        disabled={activating}
        className="w-full mt-4 py-2 rounded-xl bg-emerald-500/20 border border-emerald-500/40 text-emerald-400 text-xs font-bold hover:bg-emerald-500/30 transition-colors disabled:opacity-50"
      >
        {activating ? 'Activating...' : actMsg || 'Activate Strategy'}
      </button>
      <div className="text-xs text-crypto-muted">
        <span className="text-emerald-400 font-semibold">&#9679;</span> Paper trade mode — ETH-USDT on Binance
      </div>
    </div>
  );
};
