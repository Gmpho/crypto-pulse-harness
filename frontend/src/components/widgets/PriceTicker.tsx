import { useState, useEffect } from 'react';
import { api, type CoinSnapshot } from '../../lib/api';
import { TrendingUp, TrendingDown } from 'lucide-react';

export function PriceTicker() {
  const [coins, setCoins] = useState<Record<string, CoinSnapshot>>({});
  const [loading, setLoading] = useState(true);

  const fetchPrices = async () => {
    try {
      const data = await api.prices('bitcoin,ethereum,solana');
      setCoins(data.coins);
    } catch {
      /* silent fallback */
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchPrices();
    const interval = setInterval(fetchPrices, 30000);
    return () => clearInterval(interval);
  }, []);

  const config = [
    { key: 'bitcoin', sym: 'BTC', name: 'Bitcoin' },
    { key: 'ethereum', sym: 'ETH', name: 'Ethereum' },
    { key: 'solana', sym: 'SOL', name: 'Solana' },
  ];

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4 max-w-4xl mx-auto">
      {config.map(({ key, sym, name }) => {
        const coin = coins[key];
        const price = coin?.price_usd ?? 0;
        const change = coin?.['24h_change_pct'] ?? 0;
        const isUp = change >= 0;

        return (
          <div key={key} className="glass-card rounded-2xl p-5 text-center transition-all duration-300">
            {loading && !coin ? (
              <div className="flex items-center justify-center h-20">
                <div className="w-6 h-6 border-2 border-crypto-purple border-t-transparent rounded-full animate-spin" />
              </div>
            ) : (
              <>
                <div className="flex items-center justify-center gap-2 mb-2">
                  <span className="text-sm font-semibold text-crypto-text">{name}</span>
                  <span className="text-xs font-mono px-2 py-0.5 rounded bg-crypto-purple/10 text-crypto-purple border border-crypto-purple/20">
                    {sym}
                  </span>
                </div>
                <div className="text-2xl font-bold font-mono text-crypto-text">
                  ${price.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </div>
                <div className={`flex items-center justify-center gap-1 mt-1 text-sm font-medium ${isUp ? 'text-crypto-green' : 'text-crypto-red'}`}>
                  {isUp ? <TrendingUp className="w-4 h-4" /> : <TrendingDown className="w-4 h-4" />}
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
