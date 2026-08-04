import React, { useState, useEffect } from 'react';
import { BookOpen, Clock, BarChart3, ArrowLeftRight, TrendingUp, CandlestickChart, Activity } from 'lucide-react';
import { api, ApiError } from '../../lib/api';

const strategies = [
  {
    id: 'CLOBMarketMaking',
    name: 'CLOB Market Making',
    description: 'Layered limit orders on the order book. Places bids and asks across multiple price levels for continuous liquidity provision.',
    icon: BookOpen,
    color: 'text-crypto-purple',
    border: 'border-crypto-purple/20',
    bg: 'bg-crypto-purple/10',
  },
  {
    id: 'TWAPExecution',
    name: 'TWAP Execution',
    description: 'Time-weighted average price execution. Splits a large order into smaller slices over time to minimize market impact.',
    icon: Clock,
    color: 'text-crypto-cyan',
    border: 'border-crypto-cyan/20',
    bg: 'bg-crypto-cyan/10',
  },
  {
    id: 'DataDrivenDMan',
    name: 'Data-Driven DMan',
    description: 'Dynamic market making driven by order book imbalance. Skews spreads toward the thin side of the book.',
    icon: BarChart3,
    color: 'text-crypto-green',
    border: 'border-crypto-green/20',
    bg: 'bg-crypto-green/10',
  },
  {
    id: 'XAMM',
    name: 'XAMM',
    description: 'Cross-exchange market making. Detects price differences between two venues and provides liquidity on both.',
    icon: ArrowLeftRight,
    color: 'text-crypto-gold',
    border: 'border-crypto-gold/20',
    bg: 'bg-crypto-gold/10',
  },
  {
    id: 'AroonStrategy',
    name: 'Aroon Strategy',
    description: 'Aroon indicator-based trend detection. Goes long on strong up-trend signals, short on strong down-trend signals.',
    icon: TrendingUp,
    color: 'text-crypto-red',
    border: 'border-crypto-red/20',
    bg: 'bg-crypto-red/10',
  },
  {
    id: 'CandleSignal',
    name: 'Candle Signal',
    description: 'Multi-candle pattern + ML hybrid. Analyzes candle bodies over a lookback window and generates directional signals.',
    icon: CandlestickChart,
    color: 'text-crypto-blue',
    border: 'border-crypto-blue/20',
    bg: 'bg-crypto-blue/10',
  },
  {
    id: 'CLOBMarketMakingKucoin',
    name: 'CLOB MM — KuCoin',
    description: 'Spot market making on KuCoin paper trade. Layered limit orders around mid-price for continuous liquidity.',
    icon: BookOpen,
    color: 'text-crypto-purple',
    border: 'border-crypto-purple/20',
    bg: 'bg-crypto-purple/10',
  },
  {
    id: 'CLOBMarketMakingKraken',
    name: 'CLOB MM — Kraken',
    description: 'Spot market making on Kraken paper trade. Layered limit orders around mid-price for continuous liquidity.',
    icon: BookOpen,
    color: 'text-crypto-cyan',
    border: 'border-crypto-cyan/20',
    bg: 'bg-crypto-cyan/10',
  },
  {
    id: 'CLOBMarketMakingGateIO',
    name: 'CLOB MM — Gate.io',
    description: 'Spot market making on Gate.io paper trade. Layered limit orders around mid-price for continuous liquidity.',
    icon: BookOpen,
    color: 'text-crypto-green',
    border: 'border-crypto-green/20',
    bg: 'bg-crypto-green/10',
  },
  {
    id: 'CLOBMarketMakingOKX',
    name: 'CLOB MM — OKX',
    description: 'Spot market making on OKX paper trade. Layered limit orders around mid-price for continuous liquidity.',
    icon: BookOpen,
    color: 'text-crypto-gold',
    border: 'border-crypto-gold/20',
    bg: 'bg-crypto-gold/10',
  },
  {
    id: 'CLOBMarketMakingBybit',
    name: 'CLOB MM — Bybit',
    description: 'Spot market making on Bybit paper trade. Layered limit orders around mid-price for continuous liquidity.',
    icon: BookOpen,
    color: 'text-crypto-red',
    border: 'border-crypto-red/20',
    bg: 'bg-crypto-red/10',
  },
];

// Map API active_strategy (canonical script name) back to grid ids.
const activeId = (apiName: string | null): string | null => {
  if (!apiName) return null;
  const norm = apiName.replace('_', '').replace('-', '').toLowerCase();
  const found = strategies.find((s) => s.id.replace('_', '').toLowerCase() === norm);
  if (found) return found.id;
  if (norm === 'candlesignalstrategy') return 'CandleSignal';
  return null;
};

export function AdvancedStrategyGrid() {
  const [activating, setActivating] = useState<string | null>(null);
  const [messages, setMessages] = useState<Record<string, string>>({});
  const [running, setRunning] = useState(false);
  const [active, setActive] = useState<string | null>(null);

  const refreshStatus = async () => {
    try {
      const data = await api.arbitrageStatus();
      setRunning(Boolean(data.running));
      setActive(activeId(data.active_strategy));
    } catch {
      setRunning(false);
      setActive(null);
    }
  };

  useEffect(() => {
    refreshStatus();
    const timer = setInterval(refreshStatus, 5000);
    return () => clearInterval(timer);
  }, []);

  const deploy = async (id: string) => {
    setActivating(id);
    setMessages((prev) => ({ ...prev, [id]: '' }));
    try {
      const data = await api.switchStrategy(id);
      setMessages((prev) => ({ ...prev, [id]: data.status === 'SUCCESS' ? 'Deployed!' : data.detail || 'Failed' }));
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : 'Server error';
      setMessages((prev) => ({ ...prev, [id]: msg }));
    }
    setActivating(null);
    await refreshStatus();
    setTimeout(() => setMessages((prev) => ({ ...prev, [id]: '' })), 4000);
  };

  return (
    <div>
      <div className="flex items-center gap-2 mb-2">
        <Activity className="w-5 h-5 text-crypto-purple" />
        <h3 className="text-lg font-bold text-crypto-text">Advanced Strategies</h3>
        <span
          className={`ml-auto flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wide px-2 py-1 rounded-full border ${
            running
              ? 'text-crypto-green border-crypto-green/30 bg-crypto-green/10'
              : 'text-crypto-muted border-crypto-muted/30 bg-crypto-muted/10'
          }`}
        >
          <span className={`w-1.5 h-1.5 rounded-full ${running ? 'bg-crypto-green animate-pulse' : 'bg-crypto-muted'}`} />
          {running ? 'Engine Running' : 'Engine Stopped'}
        </span>
      </div>
      <p className="text-xs text-crypto-muted mb-4">
        Additional Hummingbot strategies — deploy to the arbitrage engine via MQTT
      </p>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {strategies.map((s) => {
          const Icon = s.icon;
          const msg = messages[s.id];
          const isActive = running && active === s.id;
          return (
            <div
              key={s.id}
              className={`glass-card rounded-2xl p-5 border transition-all duration-300 ${
                isActive
                  ? 'border-crypto-green/50 shadow-[0_0_20px_rgba(52,211,153,0.15)]'
                  : `${s.border} hover:translate-y-[-2px]`
              }`}
            >
              <div className="flex items-start justify-between mb-1">
                <div className={`w-10 h-10 rounded-xl ${s.bg} flex items-center justify-center`}>
                  <Icon className={`w-5 h-5 ${s.color}`} />
                </div>
                {isActive && (
                  <span className="flex items-center gap-1 text-[9px] font-bold uppercase tracking-wide text-crypto-green bg-crypto-green/10 border border-crypto-green/30 rounded-full px-2 py-0.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-crypto-green animate-pulse" />
                    Active
                  </span>
                )}
              </div>
              <h4 className="text-sm font-bold text-crypto-text mb-1">{s.name}</h4>
              <p className="text-[11px] text-crypto-muted leading-relaxed mb-4 min-h-[2.5rem]">{s.description}</p>
              <button
                onClick={() => deploy(s.id)}
                disabled={activating === s.id}
                className={`w-full py-2 rounded-xl text-xs font-bold transition-colors disabled:opacity-50 ${s.bg} ${s.color} border ${s.border} hover:opacity-80`}
              >
                {activating === s.id ? 'Deploying...' : msg || 'Deploy to Engine'}
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}
