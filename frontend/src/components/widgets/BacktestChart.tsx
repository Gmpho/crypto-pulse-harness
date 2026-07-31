import React from 'react';
import {
  ResponsiveContainer, ComposedChart, Area, Bar, XAxis, YAxis, Tooltip, CartesianGrid,
} from 'recharts';
import type { EquityPoint, DrawdownPoint } from '../../lib/api';

type BacktestChartProps = {
  equityCurve: EquityPoint[];
  drawdownCurve: DrawdownPoint[];
  height?: number;
};

function fmtMoney(v: number): string {
  return `$${Number(v).toLocaleString(undefined, { maximumFractionDigits: 0 })}`;
}

export const BacktestChart: React.FC<BacktestChartProps> = ({ equityCurve, drawdownCurve, height = 280 }) => {
  if (!equityCurve || equityCurve.length === 0) {
    return null;
  }

  const ddByTs = new Map(drawdownCurve.map((d) => [d.timestamp, d.drawdown_pct]));
  const data = equityCurve.map((e) => ({
    ts: e.timestamp,
    value: e.value,
    drawdown: ddByTs.get(e.timestamp) ?? 0,
    label: new Date(e.timestamp).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit' }),
  }));

  const step = Math.max(1, Math.floor(data.length / 24));

  return (
    <div className="w-full">
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 8 }}>
            <defs>
              <linearGradient id="bt-equity" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#22d3ee" stopOpacity={0.35} />
                <stop offset="100%" stopColor="#22d3ee" stopOpacity={0.02} />
              </linearGradient>
              <linearGradient id="bt-dd" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#fb7185" stopOpacity={0.5} />
                <stop offset="100%" stopColor="#fb7185" stopOpacity={0.1} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" vertical={false} opacity={0.4} />
            <XAxis
              dataKey="label"
              tick={{ fill: '#64748b', fontSize: 10 }}
              axisLine={{ stroke: '#334155' }}
              tickLine={false}
              minTickGap={48}
              interval={step}
            />
            <YAxis
              yAxisId="value"
              orientation="right"
              domain={['auto', 'auto']}
              tick={{ fill: '#64748b', fontSize: 10 }}
              axisLine={false}
              tickLine={false}
              width={64}
              tickFormatter={(v: number) => fmtMoney(v)}
            />
            <YAxis
              yAxisId="dd"
              orientation="left"
              domain={[(dataMin: number) => Math.min(dataMin, 0) * 1.1, 0]}
              tick={{ fill: '#64748b', fontSize: 10 }}
              axisLine={false}
              tickLine={false}
              width={40}
              tickFormatter={(v: number) => `${v.toFixed(0)}%`}
            />
            <Tooltip
              contentStyle={{ background: '#0f172a', border: '1px solid #334155', borderRadius: 12, fontSize: 12 }}
              labelStyle={{ color: '#94a3b8' }}
              formatter={(value: any, name: any) => {
                if (name === 'value') return [fmtMoney(Number(value)), 'Portfolio'];
                if (name === 'drawdown') return [`${Number(value).toFixed(2)}%`, 'Drawdown'];
                return [value, name];
              }}
            />
            <Area
              yAxisId="value"
              type="monotone"
              dataKey="value"
              stroke="#22d3ee"
              strokeWidth={2}
              fill="url(#bt-equity)"
              isAnimationActive={false}
            />
            <Bar
              yAxisId="dd"
              dataKey="drawdown"
              fill="url(#bt-dd)"
              barSize={3}
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};
