import React, { useState } from 'react';
import { CoinChart } from './CoinChart';
import { ChartScanPanel } from './ChartScanPanel';
import { WATCHLIST } from '../../lib/api';

export function ChartsPagePanel() {
  const [coinId, setCoinId] = useState('bitcoin');
  const [error, setError] = useState('');

  return (
    <>
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-lg font-bold text-crypto-text">Price History</h2>
          <p className="text-xs text-crypto-muted">CoinGecko market data with 7d / 30d ranges</p>
        </div>
        <span className="text-xs text-crypto-muted font-mono">Select a coin below</span>
      </div>

      <div className="mb-2">
        <select
          value={coinId}
          onChange={(e) => { setCoinId(e.target.value); setError(''); }}
          className="w-full sm:w-64 px-4 py-2.5 rounded-xl bg-crypto-bg/60 border border-crypto-border/50 text-crypto-text text-sm font-medium focus:outline-none focus:border-crypto-cyan/50"
        >
          {WATCHLIST.map((coin) => (
            <option key={coin.id} value={coin.id}>
              {coin.symbol} — {coin.name}
            </option>
          ))}
        </select>
      </div>

      <CoinChart coinId={coinId} height={360} onError={setError} />
      {error && <p className="text-xs text-rose-400 mt-2">{error}</p>}

      <ChartScanPanel coinId={coinId} />
    </>
  );
}
