import React, { useState } from 'react';
import { PriceTicker } from './PriceTicker';
import { CoinChart } from './CoinChart';
import { WATCHLIST } from '../../lib/api';

export function DashboardChartsSection() {
  const [selected, setSelected] = useState('bitcoin');
  const [error, setError] = useState('');

  const handleSelect = (coinId: string) => {
    setSelected(coinId);
    setError('');
  };

  return (
    <>
      <div className="glass-card rounded-2xl p-6 border border-crypto-cyan/20 neon-border-purple">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-lg font-bold text-crypto-text">Market Overview</h2>
            <p className="text-xs text-crypto-muted">24h watchlist and price action — click a coin to chart it below</p>
          </div>
          <div className="flex items-center gap-2 text-xs text-crypto-muted font-mono">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            <span>Live</span>
          </div>
        </div>
        <PriceTicker onSelectCoin={handleSelect} />
      </div>

      <div className="glass-card rounded-2xl p-6 border border-crypto-cyan/20">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-lg font-bold text-crypto-text">Price Charts</h2>
            <p className="text-xs text-crypto-muted">Real market history via CoinGecko</p>
          </div>
        </div>

        <div className="flex items-center gap-1.5 flex-wrap mb-4 bg-crypto-bg/40 border border-crypto-border/30 rounded-xl p-1">
          {WATCHLIST.slice(0, 10).map((coin) => (
            <button
              key={coin.id}
              onClick={() => handleSelect(coin.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors ${
                selected === coin.id
                  ? 'bg-crypto-cyan/20 text-crypto-cyan border border-crypto-cyan/40'
                  : 'text-crypto-muted hover:text-crypto-cyan border border-transparent'
              }`}
            >
              {coin.symbol}
            </button>
          ))}
        </div>

        <CoinChart coinId={selected} height={260} onError={setError} />
        {error && <p className="text-xs text-rose-400 mt-2">{error}</p>}
      </div>
    </>
  );
}
