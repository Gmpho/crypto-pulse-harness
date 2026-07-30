import React, { useState } from 'react';
import { BookOpen, Clock, BarChart3, ArrowLeftRight, TrendingUp, CandlestickChart, Activity } from 'lucide-react';

const strategies = [
  {
    id: 'CLOBMarketMaking',
    name: 'CLOB Market Making',
    description: 'Layered limit orders on the order book. Places bids and asks across multiple price levels for continuous liquidity provision.',
    icon: BookOpen,
    color: 'text-crypto-purple',
    border: 'border-crypto-purple/20',
    bg: 'bg-crypto-purple/10',
    status: 'not-deployed' as const,
  },
  {
    id: 'TWAPExecution',
    name: 'TWAP Execution',
    description: 'Time-weighted average price execution. Splits a large order into smaller slices over time to minimize market impact.',
    icon: Clock,
    color: 'text-crypto-cyan',
    border: 'border-crypto-cyan/20',
    bg: 'bg-crypto-cyan/10',
    status: 'not-deployed' as const,
  },
  {
    id: 'DataDrivenDMan',
    name: 'Data-Driven DMan',
    description: 'Dynamic market making driven by order book imbalance. Skews spreads toward the thin side of the book.',
    icon: BarChart3,
    color: 'text-crypto-green',
    border: 'border-crypto-green/20',
    bg: 'bg-crypto-green/10',
    status: 'not-deployed' as const,
  },
  {
    id: 'XAMM',
    name: 'XAMM',
    description: 'Cross-exchange market making. Detects price differences between two venues and provides liquidity on both.',
    icon: ArrowLeftRight,
    color: 'text-crypto-gold',
    border: 'border-crypto-gold/20',
    bg: 'bg-crypto-gold/10',
    status: 'not-deployed' as const,
  },
  {
    id: 'AroonStrategy',
    name: 'Aroon Strategy',
    description: 'Aroon indicator-based trend detection. Goes long on strong up-trend signals, short on strong down-trend signals.',
    icon: TrendingUp,
    color: 'text-crypto-red',
    border: 'border-crypto-red/20',
    bg: 'bg-crypto-red/10',
    status: 'not-deployed' as const,
  },
  {
    id: 'CandleSignal',
    name: 'Candle Signal',
    description: 'Multi-candle pattern + ML hybrid. Analyzes candle bodies over a lookback window and generates directional signals.',
    icon: CandlestickChart,
    color: 'text-crypto-blue',
    border: 'border-crypto-blue/20',
    bg: 'bg-crypto-blue/10',
    status: 'not-deployed' as const,
  },
];

export function AdvancedStrategyGrid() {
  const [activating, setActivating] = useState<string | null>(null);
  const [messages, setMessages] = useState<Record<string, string>>({});

  const deploy = async (id: string) => {
    setActivating(id);
    setMessages((prev) => ({ ...prev, [id]: '' }));
    try {
      const res = await fetch('/api/v1/market/arbitrage/strategy', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ strategy_name: id }),
      });
      const data = await res.json();
      setMessages((prev) => ({ ...prev, [id]: data.status === 'SUCCESS' ? 'Deployed!' : data.detail || 'Failed' }));
    } catch {
      setMessages((prev) => ({ ...prev, [id]: 'Server error' }));
    }
    setActivating(null);
    setTimeout(() => setMessages((prev) => ({ ...prev, [id]: '' })), 3000);
  };

  return (
    <div>
      <div className="flex items-center gap-2 mb-2">
        <Activity className="w-5 h-5 text-crypto-purple" />
        <h3 className="text-lg font-bold text-crypto-text">Advanced Strategies</h3>
      </div>
      <p className="text-xs text-crypto-muted mb-4">
        Additional Hummingbot strategies — deploy to the arbitrage engine via MQTT
      </p>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {strategies.map((s) => {
          const Icon = s.icon;
          const msg = messages[s.id];
          return (
            <div key={s.id} className={`glass-card rounded-2xl p-5 border ${s.border} hover:translate-y-[-2px] transition-all duration-300`}>
              <div className={`w-10 h-10 rounded-xl ${s.bg} flex items-center justify-center mb-3`}>
                <Icon className={`w-5 h-5 ${s.color}`} />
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
