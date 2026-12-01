import React, { useState, useEffect } from 'react';
import { RefreshCw, AlertTriangle } from 'lucide-react';
import { apiFetch } from '../../lib/api';

interface TripletOpportunity {
  is_opportunity: boolean;
  triplet: string[];
  starting_usd: number;
  final_usd: number;
  expected_yield_usd: number;
  profit_pct: number;
  gap_before_fees_pct: number;
  direction: string;
  leg1_price: number;
  leg2_price: number;
  leg3_price: number;
  reason: string;
}

export const TriangularArbWidget: React.FC = () => {
  const [capitalUsd, setCapitalUsd] = useState<number>(30.0);
  const [takerFeePct, setTakerFeePct] = useState<number>(0.00075);
  const [minProfitPct, setMinProfitPct] = useState<number>(0.0015);
  const [opportunities, setOpportunities] = useState<TripletOpportunity[]>([]);
  const [allTriplets, setAllTriplets] = useState<TripletOpportunity[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [dataSource, setDataSource] = useState<string>('');

  const fetchTriangularScan = async (budget: number, fee: number, threshold: number) => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch(`/api/v1/market/triangular-scan?capital_usd=${budget}&taker_fee_pct=${fee}&min_net_profit_pct=${threshold}`);
      const data = await resp.json();
      if (!resp.ok) {
        setError(data.detail || `Server error (${resp.status})`);
        setOpportunities([]);
        setAllTriplets([]);
      } else {
        setOpportunities(data.opportunities || []);
        setAllTriplets(data.all_triplets || []);
        setDataSource(data.data_source || '');
        if (data.warning) {
          setError(data.warning);
        }
      }
    } catch (e: any) {
      setError('Cannot reach API server. Make sure the backend is running.');
      setOpportunities([]);
      setAllTriplets([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    // Hydrate the scanner controls from the user's saved strategy settings so
    // the same Minimum Target Profit / budget used by the bot drives the scan.
    apiFetch('/api/v1/market/arbitrage/settings?strategy_name=SmallBudgetTriangularArb')
      .then((r) => r.json())
      .then((data) => {
        let budget = capitalUsd;
        let threshold = minProfitPct;
        if (typeof data.min_profitability_pct === 'number') {
          threshold = data.min_profitability_pct / 100;
          setMinProfitPct(threshold);
        }
        if (typeof data.order_amount_usd === 'number') {
          budget = data.order_amount_usd;
          setCapitalUsd(budget);
        }
        fetchTriangularScan(budget, takerFeePct, threshold);
      })
      .catch(() => {
        fetchTriangularScan(capitalUsd, takerFeePct, minProfitPct);
      });
  }, []);

  return (
    <div className="glass-card rounded-2xl p-6 border border-crypto-purple/20">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
        <div>
          <div className="flex items-center gap-2">
            <span className={`w-2.5 h-2.5 rounded-full ${loading ? 'bg-crypto-gold animate-pulse' : opportunities.length > 0 ? 'bg-crypto-green' : 'bg-crypto-muted'} `} />
            <h2 className="text-xl font-bold text-crypto-text">Triangular Arbitrage Scanner</h2>
          </div>
          <p className="text-xs text-crypto-muted mt-1">
            {dataSource === 'binance_live'
              ? 'Live Binance market data — real-time arbitrage opportunities'
              : 'Zero-transfer intra-exchange micro-budget ($30–$100) triangular loops'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="text-xs text-crypto-muted font-medium">Budget (USD):</label>
          <input
            type="number"
            min="30"
            max="200"
            step="10"
            value={capitalUsd}
            onChange={(e) => setCapitalUsd(Number(e.target.value))}
            className="w-20 px-3 py-1.5 rounded-lg bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple"
          />
          <label className="text-xs text-crypto-muted font-medium">Fee %:</label>
          <input
            type="number"
            min="0"
            max="1"
            step="0.01"
            value={takerFeePct * 100}
            onChange={(e) => setTakerFeePct(Number(e.target.value) / 100)}
            className="w-20 px-3 py-1.5 rounded-lg bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple"
          />
          <label className="text-xs text-crypto-muted font-medium">Thresh %:</label>
          <input
            type="number"
            min="0"
            max="50"
            step="0.05"
            value={minProfitPct * 100}
            onChange={(e) => setMinProfitPct(Number(e.target.value) / 100)}
            className="w-20 px-3 py-1.5 rounded-lg bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple"
          />
          <button
            onClick={() => fetchTriangularScan(capitalUsd, takerFeePct, minProfitPct)}
            disabled={loading}
            className="px-4 py-1.5 rounded-lg bg-crypto-purple/20 border border-crypto-purple/40 text-crypto-purple text-xs font-semibold hover:bg-crypto-purple/30 transition-all duration-200"
          >
            {loading ? 'Scanning...' : 'Scan Market'}
          </button>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-400 text-sm flex items-center gap-2 mb-4">
          <AlertTriangle className="w-4 h-4 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {!loading && !error && opportunities.length === 0 ? (
        <div className="text-center py-8 text-crypto-muted text-sm border border-dashed border-crypto-border/40 rounded-xl">
          No micro-arbitrage gaps detected above {minProfitPct * 100}% fee-adjusted threshold for ${capitalUsd}
        </div>
      ) : (
        !error && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {opportunities.map((opp, idx) => (
              <div
                key={idx}
                className="p-4 rounded-xl bg-crypto-bg/40 border border-crypto-border/40 hover:border-crypto-purple/40 transition-all"
              >
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2 font-mono text-sm font-bold text-crypto-text">
                    <span className="px-2 py-0.5 rounded bg-crypto-purple/20 text-crypto-purple text-xs">
                      {opp.triplet[0].replace('USDT', '')}
                    </span>
                    <span>→</span>
                    <span className="px-2 py-0.5 rounded bg-crypto-cyan/20 text-crypto-cyan text-xs">BTC</span>
                    <span>→</span>
                    <span className="px-2 py-0.5 rounded bg-crypto-green/20 text-crypto-green text-xs">USDT</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase bg-cyan-500/10 text-cyan-400 border border-cyan-500/20">
                      {opp.direction === 'reverse' ? 'Reverse' : 'Forward'}
                    </span>
                    <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                      +{opp.profit_pct}% Yield
                    </span>
                  </div>
                </div>
                <div className="grid grid-cols-3 gap-2 text-xs mb-3 font-mono text-crypto-muted">
                  <div>
                    <div className="text-[10px] uppercase">Leg 1 Ask</div>
                    <div className="text-crypto-text font-bold">${opp.leg1_price}</div>
                  </div>
                  <div>
                    <div className="text-[10px] uppercase">Leg 2 Bid</div>
                    <div className="text-crypto-text font-bold">{opp.leg2_price}</div>
                  </div>
                  <div>
                    <div className="text-[10px] uppercase">Leg 3 Bid</div>
                    <div className="text-crypto-text font-bold">${opp.leg3_price}</div>
                  </div>
                </div>
                <div className="flex items-center justify-between pt-2 border-t border-crypto-border/30 text-xs">
                  <span className="text-crypto-muted">Expected Payout:</span>
                  <span className="font-mono font-bold text-emerald-400">${opp.final_usd} (+${opp.expected_yield_usd} net)</span>
                </div>
                <div className="flex items-center justify-between pt-1 text-xs">
                  <span className="text-crypto-muted">Before fees:</span>
                  <span className="font-mono text-crypto-text">{opp.gap_before_fees_pct != null ? `${opp.gap_before_fees_pct}%` : '—'}</span>
                </div>
              </div>
            ))}
          </div>
        )
      )}

      {/* Near-miss table: sub-threshold gaps ranked by yield, shown when nothing clears the fee threshold */}
      {!loading && opportunities.length === 0 && allTriplets.length > 0 && (
        <div className="mt-4 rounded-xl border border-crypto-border/30 overflow-hidden">
          <div className="px-4 py-2 bg-crypto-bg/60 text-xs font-semibold text-crypto-muted uppercase tracking-wider border-b border-crypto-border/30">
            Near-Miss Gaps (below fee threshold)
          </div>
          <div className="divide-y divide-crypto-border/20">
            {allTriplets.slice(0, 5).map((t, idx) => (
              <div key={idx} className="flex items-center justify-between px-4 py-2 text-xs font-mono">
                <span className="text-crypto-text">
                  {t.triplet.join(' → ')}
                  <span className="ml-1.5 text-[10px] uppercase text-crypto-muted">
                    {t.direction === 'reverse' ? 'rev' : 'fwd'}
                  </span>
                </span>
                <span className="text-crypto-muted">gross {t.gap_before_fees_pct}%</span>
                <span className={t.profit_pct >= 0 ? 'text-crypto-green' : 'text-crypto-red'}>
                  {t.profit_pct > 0 ? '+' : ''}{t.profit_pct}%
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {loading && (
        <div className="flex items-center justify-center py-8">
          <RefreshCw className="w-6 h-6 animate-spin text-crypto-purple" />
        </div>
      )}
    </div>
  );
};
