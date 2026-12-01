import React, { useState, useEffect } from 'react';
import { ResponsiveContainer, PieChart, Pie, Cell, Tooltip, Legend } from 'recharts';
import type { PortfolioResponse, PortfolioPosition } from '../../lib/api';
import { apiFetch } from '../../lib/api';

const COLORS = [
  '#22d3ee', '#34d399', '#a78bfa', '#fb7185', '#fbbf24',
  '#60a5fa', '#f472b6', '#4ade80', '#f97316', '#2dd4bf',
];

type PortfolioChartProps = {
  height?: number;
  onError?: (msg: string) => void;
};

export const PortfolioChart: React.FC<PortfolioChartProps> = ({ height = 280, onError }) => {
  const [data, setData] = useState<PortfolioResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    apiFetch('/api/v1/market/portfolio') // sends the signed X-User-Token
      .then((r) => {
        if (!r.ok) throw new Error(`API ${r.status}`);
        return r.json();
      })
      .then((d: PortfolioResponse) => {
        if (cancelled) return;
        setData(d);
        setLoading(false);
      })
      .catch((e) => {
        if (cancelled) return;
        setError(e.message || 'Failed to load portfolio');
        setLoading(false);
        onError?.(e.message);
      });
    return () => { cancelled = true; };
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center" style={{ height }}>
        <span className="text-xs text-crypto-muted animate-pulse">Loading portfolio...</span>
      </div>
    );
  }

  if (error || !data || data.positions.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center text-center" style={{ height }}>
        <span className="text-xs text-crypto-muted">
          {error ? `Portfolio unavailable (${error})` : 'No balances found — connect an exchange to see your portfolio.'}
        </span>
      </div>
    );
  }

  const top = data.positions.slice(0, 8);
  const rest = data.positions.slice(8);
  const restValue = rest.reduce((s, p) => s + p.value_usd, 0);
  const chartData: PortfolioPosition[] =
    rest.length > 0
      ? [...top, { symbol: 'Other', amount: 0, price_usd: 0, value_usd: Math.round(restValue * 100) / 100, pct: 0 }]
      : top;

  return (
    <div className="w-full">
      <div className="flex items-baseline gap-2 mb-2">
        <span className="text-xl font-bold font-mono text-crypto-text">
          ${data.total_value_usd.toLocaleString(undefined, { maximumFractionDigits: 2 })}
        </span>
        <span className="text-xs text-crypto-muted">total · {data.asset_count} assets</span>
      </div>
      <div style={{ height }} className="flex items-center">
        <div className="w-1/2">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={chartData}
                dataKey="value_usd"
                nameKey="symbol"
                innerRadius="55%"
                outerRadius="85%"
                paddingAngle={2}
                stroke="#0f172a"
                strokeWidth={2}
                isAnimationActive={false}
              >
                {chartData.map((_, i) => (
                  <Cell key={i} fill={COLORS[i % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{ background: '#0f172a', border: '1px solid #334155', borderRadius: 12, fontSize: 12 }}
                labelStyle={{ color: '#94a3b8' }}
                formatter={(value: any, name: any) => [
                  `$${Number(value).toLocaleString(undefined, { maximumFractionDigits: 2 })}`,
                  name,
                ]}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>
        <div className="w-1/2 pl-2 space-y-1">
          {chartData.map((p, i) => (
            <div key={p.symbol} className="flex items-center justify-between text-xs">
              <span className="flex items-center gap-1.5 text-crypto-muted">
                <span className="w-2 h-2 rounded-full" style={{ background: COLORS[i % COLORS.length] }} />
                {p.symbol}
              </span>
              <span className="font-mono text-crypto-text">
                ${p.value_usd.toLocaleString(undefined, { maximumFractionDigits: 2 })}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
