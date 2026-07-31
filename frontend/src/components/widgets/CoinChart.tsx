import React, { useState, useEffect } from 'react';
import {
  ResponsiveContainer, ComposedChart, Area, Line, XAxis, YAxis, Tooltip,
  CartesianGrid,
} from 'recharts';
import { api, WATCHLIST } from '../../lib/api';

type PricePoint = { ts: number; price: number; label: string };

type CoinChartProps = {
  coinId: string;
  height?: number;
  onError?: (msg: string) => void;
};

function fmtPrice(v: number): string {
  if (v >= 1000) return `$${v.toLocaleString(undefined, { maximumFractionDigits: 0 })}`;
  if (v >= 1) return `$${v.toFixed(2)}`;
  return `$${v.toFixed(4)}`;
}

function toPoints(prices: [number, number][]): PricePoint[] {
  return prices.map(([ts, price]) => ({
    ts,
    price: Math.round(price * 100) / 100,
    label: new Date(ts).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }),
  }));
}

export const CoinChart: React.FC<CoinChartProps> = ({ coinId, height = 280, onError }) => {
  const [days, setDays] = useState<7 | 30>(7);
  const [points, setPoints] = useState<PricePoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [simulated, setSimulated] = useState(false);
  const [symbol, setSymbol] = useState('');

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    const coin = WATCHLIST.find((c) => c.id === coinId);
    setSymbol(coin?.symbol ?? coinId.toUpperCase());

    api.marketHistory(coinId, days)
      .then((d) => {
        if (cancelled) return;
        setPoints(toPoints(d.prices || []));
        setSimulated(d.status === 'SUCCESS_SIMULATED');
        setLoading(false);
      })
      .catch((e) => {
        if (cancelled) return;
        setLoading(false);
        onError?.(e.message || 'Failed to load chart');
      });

    return () => { cancelled = true; };
  }, [coinId, days]);

  const first = points[0]?.price ?? 0;
  const last = points[points.length - 1]?.price ?? 0;
  const changePct = first > 0 ? ((last - first) / first) * 100 : 0;
  const up = changePct >= 0;
  const color = up ? '#34d399' : '#fb7185';

  return (
    <div className="w-full" data-chart-capture>
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-baseline gap-2">
          <span className="text-sm font-bold text-crypto-text">{symbol}</span>
          {points.length > 0 && (
            <>
              <span className="text-lg font-mono font-bold text-crypto-text">{fmtPrice(last)}</span>
              <span className={`text-xs font-mono font-semibold ${up ? 'text-emerald-400' : 'text-rose-400'}`}>
                {up ? '+' : ''}{changePct.toFixed(2)}%
              </span>
            </>
          )}
          {simulated && (
            <span className="text-[10px] text-amber-400 border border-amber-400/30 rounded-full px-2 py-0.5">
              simulated
            </span>
          )}
        </div>
        <div className="flex items-center gap-1 bg-crypto-bg/40 border border-crypto-border/30 rounded-xl p-1">
          {([7, 30] as const).map((d) => (
            <button
              key={d}
              onClick={() => setDays(d)}
              className={`px-3 py-1 rounded-lg text-xs font-bold transition-colors ${
                days === d
                  ? 'bg-crypto-cyan/20 text-crypto-cyan border border-crypto-cyan/40'
                  : 'text-crypto-muted hover:text-crypto-cyan'
              }`}
            >
              {d}D
            </button>
          ))}
        </div>
      </div>

      <div style={{ height }}>
        {loading ? (
          <div className="flex items-center justify-center h-full text-xs text-crypto-muted animate-pulse">
            Loading chart...
          </div>
        ) : points.length === 0 ? (
          <div className="flex items-center justify-center h-full text-xs text-crypto-muted">
            No chart data available
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={points} margin={{ top: 8, right: 8, bottom: 0, left: 8 }}>
              <defs>
                <linearGradient id={`grad-${coinId}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={color} stopOpacity={0.35} />
                  <stop offset="100%" stopColor={color} stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" vertical={false} opacity={0.4} />
              <XAxis
                dataKey="label"
                tick={{ fill: '#64748b', fontSize: 10 }}
                axisLine={{ stroke: '#334155' }}
                tickLine={false}
                minTickGap={48}
              />
              <YAxis
                orientation="right"
                domain={['auto', 'auto']}
                tick={{ fill: '#64748b', fontSize: 10 }}
                axisLine={false}
                tickLine={false}
                width={64}
                tickFormatter={(v: number) => fmtPrice(v)}
              />
              <Tooltip
                contentStyle={{
                  background: '#0f172a',
                  border: '1px solid #334155',
                  borderRadius: 12,
                  fontSize: 12,
                }}
                labelStyle={{ color: '#94a3b8' }}
                formatter={(value: any) => [fmtPrice(Number(value)), 'Price']}
              />
              <Area
                type="monotone"
                dataKey="price"
                stroke={color}
                strokeWidth={2}
                fill={`url(#grad-${coinId})`}
                isAnimationActive={false}
              />
              <Line type="monotone" dataKey="price" stroke={color} strokeWidth={1.5} dot={false} isAnimationActive={false} />
            </ComposedChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
};
