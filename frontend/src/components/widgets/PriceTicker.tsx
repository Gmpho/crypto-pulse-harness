import { useState, useEffect } from 'react';
import { api, type CoinSnapshot } from '../../lib/api';

export function PriceTicker() {
  const [coins, setCoins] = useState<Record<string, CoinSnapshot>>({});
  const [loading, setLoading] = useState(true);

  const fetchPrices = async () => {
    try {
      const data = await api.prices('bitcoin,ethereum,solana');
      setCoins(data.coins);
    } catch { /* silent */ }
    setLoading(false);
  };

  useEffect(() => {
    fetchPrices();
    const interval = setInterval(fetchPrices, 30000);
    return () => clearInterval(interval);
  }, []);

  const config = [
    { key: 'bitcoin', label: 'Bitcoin', sym: 'BTC', icon: '₿' },
    { key: 'ethereum', label: 'Ethereum', sym: 'ETH', icon: 'Ξ' },
    { key: 'solana', label: 'Solana', sym: 'SOL', icon: 'SOL' },
  ];

  return (
    <div class="grid grid-cols-1 md:grid-cols-3 gap-4 max-w-4xl mx-auto">
      {config.map(({ key, label, sym, icon }) => {
        const coin = coins[key];
        const price = coin?.price_usd ?? 0;
        const change = coin?.['24h_change_pct'] ?? 0;
        const isUp = change >= 0;
        return (
          <div class="glass-card rounded-2xl p-5 text-center transition-all duration-300">
            {loading && !coin ? (
              <div class="flex items-center justify-center h-20">
                <div class="w-6 h-6 border-2 border-crypto-purple border-t-transparent rounded-full animate-spin" />
              </div>
            ) : (
              <>
                <div class="flex items-center justify-center gap-2 mb-2">
                  <span class="text-lg font-mono font-bold text-crypto-muted">{icon}</span>
                  <span class="text-sm text-crypto-muted">{sym}</span>
                </div>
                <div class="text-2xl font-bold font-mono text-crypto-text">
                  ${price.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </div>
                <div class={`flex items-center justify-center gap-1 mt-1 text-sm font-medium ${isUp ? 'text-crypto-green' : 'text-crypto-red'}`}>
                  <span>{isUp ? '▲' : '▼'}</span>
                  <span>{isUp ? '+' : ''}{change.toFixed(2)}%</span>
                </div>
              </>
            )}
          </div>
        );
      })}
    </div>
  );
}
