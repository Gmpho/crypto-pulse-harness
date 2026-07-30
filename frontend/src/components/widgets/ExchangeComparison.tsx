import { useState, useEffect, useCallback } from 'react';
import { RefreshCw, TrendingUp, TrendingDown, ArrowRightLeft } from 'lucide-react';

interface ExchangePrice {
  exchange: string;
  symbol: string;
  bid: number;
  ask: number;
  spread_pct: number;
  volume_24h: number;
}

export function ExchangeComparison() {
  const [prices, setPrices] = useState<ExchangePrice[]>([]);
  const [loading, setLoading] = useState(true);
  const [pair, setPair] = useState('BTCUSDT');

  const fetchPrices = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch(`/api/v1/market/exchange-prices?symbol=${pair}`);
      if (res.ok) {
        const data = await res.json();
        setPrices(data.prices || []);
      }
    } catch {
      /* silent */
    } finally {
      setLoading(false);
    }
  }, [pair]);

  useEffect(() => {
    fetchPrices();
    const interval = setInterval(fetchPrices, 15000);
    return () => clearInterval(interval);
  }, [fetchPrices]);

  const bestBid = prices.length ? Math.max(...prices.map(p => p.bid)) : 0;
  const bestAsk = prices.length ? Math.min(...prices.map(p => p.ask)) : 0;
  const arbSpread = bestBid > 0 && bestAsk > 0 ? ((bestBid - bestAsk) / bestAsk * 100) : 0;

  return (
    <div className="glass-card rounded-2xl p-6 border border-crypto-purple/20">
      <div className="flex items-center justify-between mb-4">
        <div>
          <div className="flex items-center gap-2">
            <ArrowRightLeft className="w-4 h-4 text-crypto-purple" />
            <h3 className="text-lg font-bold text-crypto-text">Exchange Price Comparison</h3>
          </div>
          <p className="text-xs text-crypto-muted mt-0.5">Real-time bid/ask across connected exchanges</p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={pair}
            onChange={(e) => setPair(e.target.value)}
            className="px-2 py-1 rounded-lg bg-crypto-bg border border-crypto-border/50 text-crypto-text text-xs font-mono"
          >
            <option value="BTCUSDT">BTC/USDT</option>
            <option value="ETHUSDT">ETH/USDT</option>
            <option value="SOLUSDT">SOL/USDT</option>
          </select>
          <button
            onClick={fetchPrices}
            disabled={loading}
            className="p-1.5 rounded-lg hover:bg-crypto-bg transition-colors"
          >
            <RefreshCw className={`w-4 h-4 text-crypto-muted ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {arbSpread > 0 && (
        <div className={`p-3 rounded-xl mb-4 text-xs font-mono border ${arbSpread > 0.5 ? 'bg-emerald-500/10 border-emerald-500/30' : 'bg-amber-500/5 border-amber-500/20'}`}>
          <div className="flex items-center justify-between">
            <span className="text-crypto-muted">Cross-exchange arb spread</span>
            <span className={`font-bold ${arbSpread > 0.5 ? 'neon-green' : 'text-crypto-gold'}`}>
              {arbSpread.toFixed(3)}% ({bestAsk.toFixed(2)} → {bestBid.toFixed(2)})
            </span>
          </div>
        </div>
      )}

      {loading && prices.length === 0 ? (
        <div className="flex items-center justify-center py-8">
          <RefreshCw className="w-5 h-5 animate-spin text-crypto-purple" />
        </div>
      ) : prices.length === 0 ? (
        <div className="text-center py-6 text-sm text-crypto-muted border border-dashed border-crypto-border/40 rounded-xl">
          No exchange data available. Connect exchanges first.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-xs font-mono">
            <thead>
              <tr className="text-crypto-muted border-b border-crypto-border/30">
                <th className="text-left py-2 pr-3">Exchange</th>
                <th className="text-right px-3">Bid</th>
                <th className="text-right px-3">Ask</th>
                <th className="text-right px-3">Spread</th>
                <th className="text-right pl-3">24h Vol</th>
              </tr>
            </thead>
            <tbody>
              {prices.map((p, i) => {
                const isBestBid = p.bid >= bestBid;
                const isBestAsk = p.ask <= bestAsk;
                return (
                  <tr key={i} className="border-b border-crypto-border/20 hover:bg-crypto-bg/40 transition-colors">
                    <td className="py-2.5 pr-3 font-bold text-crypto-text">{p.exchange}</td>
                    <td className={`text-right px-3 ${isBestBid ? 'neon-green font-bold' : 'text-crypto-text'}`}>
                      ${p.bid.toFixed(2)}
                      {isBestBid && <TrendingUp className="w-3 h-3 inline ml-1 text-crypto-green" />}
                    </td>
                    <td className={`text-right px-3 ${isBestAsk ? 'neon-red font-bold' : 'text-crypto-text'}`}>
                      ${p.ask.toFixed(2)}
                      {isBestAsk && <TrendingDown className="w-3 h-3 inline ml-1 text-crypto-red" />}
                    </td>
                    <td className={`text-right px-3 ${p.spread_pct > 0.1 ? 'text-crypto-gold' : 'text-crypto-muted'}`}>
                      {p.spread_pct.toFixed(3)}%
                    </td>
                    <td className="text-right pl-3 text-crypto-muted">
                      ${(p.volume_24h / 1000000).toFixed(1)}M
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
