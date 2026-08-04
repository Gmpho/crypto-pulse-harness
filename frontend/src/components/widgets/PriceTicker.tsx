import { useState, useEffect, useMemo } from 'react';
import { api, WATCHLIST, type CoinSnapshot, type CoinSignal } from '../../lib/api';
import {
  Star, TrendingUp, TrendingDown, Flame, Layers, Bell, BellCheck,
  LayoutGrid, Table, Grid3X3, Activity, Zap, ShieldCheck,
} from 'lucide-react';

type TabId = 'watchlist' | 'movers' | 'arb' | 'sector';
type ViewMode = 'card' | 'table' | 'heatmap';

const TABS: Array<{ id: TabId; label: string; icon: typeof Star }> = [
  { id: 'watchlist', label: 'Watchlist', icon: Star },
  { id: 'movers', label: 'Top Movers', icon: TrendingUp },
  { id: 'arb', label: 'Arb Hotlist', icon: Flame },
  { id: 'sector', label: 'Sector: L1/L2', icon: Layers },
];

const SECTOR_MAP: Record<string, string> = {
  bitcoin: 'L1',
  ethereum: 'L1',
  solana: 'L1',
  'avalanche-2': 'L1',
  polkadot: 'L1',
  'polygon-ecosystem-token': 'L2',
  cardano: 'L1',
  ripple: 'Asset',
  dogecoin: 'Meme',
  chainlink: 'Oracle',
};

function formatPrice(price: number): string {
  if (!price || price <= 0) return '$0.00';
  if (price >= 1000) return `$${price.toLocaleString('en-US', { maximumFractionDigits: 0 })}`;
  if (price >= 1) return `$${price.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  if (price >= 0.01) return `$${price.toLocaleString('en-US', { minimumFractionDigits: 3, maximumFractionDigits: 3 })}`;
  return `$${price.toLocaleString('en-US', { minimumFractionDigits: 5, maximumFractionDigits: 5 })}`;
}

function Sparkline({ data, change }: { data: number[]; change: number }) {
  const width = 96;
  const height = 28;
  const stroke = change >= 0 ? '#22C55E' : '#EF4444';

  if (!data || data.length < 2) {
    return (
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} className="mx-auto">
        <path d={`M0 ${height / 2} H ${width}`} stroke={stroke} strokeWidth="1.2" strokeDasharray="3 3" opacity="0.5" />
      </svg>
    );
  }

  const window = data.slice(-24);
  const min = Math.min(...window);
  const max = Math.max(...window);
  const range = max - min || 1;
  const pad = 3;
  const points = window
    .map((p, i) => {
      const x = pad + (i / (window.length - 1)) * (width - pad * 2);
      const y = height - pad - ((p - min) / range) * (height - pad * 2);
      return `${x.toFixed(2)},${y.toFixed(2)}`;
    })
    .join(' ');

  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} className="mx-auto">
      <polyline points={points} fill="none" stroke={stroke} strokeWidth="1.5" strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  );
}

const BADGE_STYLES: Record<string, string> = {
  bull: 'bg-crypto-green/10 text-crypto-green border-crypto-green/25',
  bear: 'bg-crypto-red/10 text-crypto-red border-crypto-red/25',
  neutral: 'bg-crypto-blue/10 text-crypto-blue border-crypto-blue/25',
  warning: 'bg-crypto-gold/10 text-crypto-gold border-crypto-gold/25',
};

const BADGE_ICONS: Record<string, typeof Zap> = {
  funding: Zap,
  vol_spike: Activity,
  vol: Activity,
  regime: ShieldCheck,
  whale: TrendingUp,
};

function SignalBadge({ badge }: { badge: { type: string; label: string; level: string } }) {
  const Icon = BADGE_ICONS[badge.type] || Activity;
  return (
    <span className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md border text-[10px] font-medium ${BADGE_STYLES[badge.level] || BADGE_STYLES.neutral}`}>
      <Icon className="w-3 h-3" />
      {badge.label}
    </span>
  );
}

export function PriceTicker({ onSelectCoin }: { onSelectCoin?: (coinId: string) => void } = {}) {
  const [tab, setTab] = useState<TabId>('watchlist');
  const [view, setView] = useState<ViewMode>('card');
  const [coins, setCoins] = useState<Record<string, CoinSnapshot>>({});
  const [signals, setSignals] = useState<Record<string, CoinSignal>>({});
  const [loading, setLoading] = useState(true);
  const [alerts, setAlerts] = useState<Set<string>>(new Set());

  const fetchPrices = async () => {
    try {
      const [priceRes, signalRes] = await Promise.allSettled([api.prices(), api.marketSignals()]);
      if (priceRes.status === 'fulfilled') {
        setCoins(priceRes.value.coins);
      }
      if (signalRes.status === 'fulfilled') {
        setSignals(signalRes.value.signals);
      }
      // On failure we keep the last good data (stale-while-revalidate) instead of blanking the ticker.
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

  const setAlert = async (coin: { id: string; symbol: string }) => {
    if (alerts.has(coin.id)) return;
    const snapshot = coins[coin.id];
    if (!snapshot) return;
    const change = snapshot['24h_change_pct'] ?? 0;
    const direction = change >= 0 ? 'above' : 'below';
    const threshold = change >= 0
      ? snapshot.price_usd * 1.05
      : snapshot.price_usd * 0.95;
    try {
      await api.setPriceAlert({
        coin_id: coin.id,
        symbol: coin.symbol,
        current_price: snapshot.price_usd,
        threshold_price: threshold,
        direction,
      });
      setAlerts((prev) => new Set(prev).add(coin.id));
    } catch {
      /* silent */
    }
  };

  const entries = useMemo(() => {
    return WATCHLIST.map(({ id, symbol, name }) => ({
      id,
      symbol,
      name,
      coin: coins[id],
      signal: signals[id],
      sector: SECTOR_MAP[id] || 'Other',
    }));
  }, [coins, signals]);

  const sorted = useMemo(() => [...entries].sort((a, b) => {
    const ac = Math.abs(a.coin?.['24h_change_pct'] ?? 0);
    const bc = Math.abs(b.coin?.['24h_change_pct'] ?? 0);
    return bc - ac;
  }), [entries]);

  const arbSorted = useMemo(() => [...entries].sort((a, b) => {
    const av = a.signal?.volatility_pct ?? 0;
    const bv = b.signal?.volatility_pct ?? 0;
    return bv - av;
  }), [entries]);

  const visible = useMemo(() => {
    if (tab === 'movers') return sorted;
    if (tab === 'arb') return arbSorted;
    if (tab === 'sector') {
      return [...entries].sort((a, b) => (SECTOR_MAP[a.id] || '').localeCompare(SECTOR_MAP[b.id] || ''));
    }
    return entries;
  }, [tab, entries, sorted, arbSorted]);

  const renderSpark = (entry: { id: string; coin?: CoinSnapshot }) => (
    <Sparkline data={entry.coin?.sparkline || []} change={entry.coin?.['24h_change_pct'] ?? 0} />
  );

  const renderBadges = (entry: { id: string; signal?: CoinSignal }) => (
    <div className="flex flex-wrap justify-center gap-1">
      {entry.signal?.badges?.length ? entry.signal.badges.map((b) => <SignalBadge key={b.type + b.label} badge={b} />) : null}
    </div>
  );

  const renderBell = (entry: { id: string; symbol: string }) => (
    <button
      onClick={(e) => { e.stopPropagation(); setAlert(entry); }}
      title="Set Telegram price alert"
      className={`p-1.5 rounded-lg border transition-all ${
        alerts.has(entry.id)
          ? 'border-crypto-green/40 text-crypto-green bg-crypto-green/10'
          : 'border-crypto-border/50 text-crypto-muted hover:text-crypto-cyan hover:border-crypto-cyan/40'
      }`}
    >
      {alerts.has(entry.id) ? <BellCheck className="w-3.5 h-3.5" /> : <Bell className="w-3.5 h-3.5" />}
    </button>
  );

  const renderCard = (entry: { id: string; symbol: string; name: string; coin?: CoinSnapshot; signal?: CoinSignal; sector: string }) => (
    <div
      key={entry.id}
      onClick={() => onSelectCoin?.(entry.id)}
      className="glass-card rounded-2xl p-4 transition-all duration-300 cursor-pointer hover:border-crypto-cyan/40"
    >
      <div className="flex items-center justify-between mb-1">
        <div className="flex items-center gap-2">
          <span className="text-sm font-semibold text-crypto-text">{entry.name}</span>
          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-crypto-purple/10 text-crypto-purple border border-crypto-purple/20">
            {entry.coin?.symbol || entry.symbol}
          </span>
        </div>
        {renderBell(entry)}
      </div>
      <div className="text-xl font-bold font-mono text-crypto-text">
        {formatPrice(entry.coin?.price_usd ?? 0)}
      </div>
      <div className={`flex items-center justify-center gap-1 mt-1 text-xs font-medium ${(entry.coin?.['24h_change_pct'] ?? 0) >= 0 ? 'text-crypto-green' : 'text-crypto-red'}`}>
        {(entry.coin?.['24h_change_pct'] ?? 0) >= 0 ? <TrendingUp className="w-3.5 h-3.5" /> : <TrendingDown className="w-3.5 h-3.5" />}
        <span>{entry.coin && (entry.coin['24h_change_pct'] >= 0 ? '+' : '')}{(entry.coin?.['24h_change_pct'] ?? 0).toFixed(2)}%</span>
      </div>
      <div className="mt-2">{renderSpark(entry)}</div>
      <div className="mt-2">{renderBadges(entry)}</div>
    </div>
  );

  const renderTable = () => (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-crypto-muted text-xs uppercase tracking-wider border-b border-crypto-border/30">
            <th className="text-left py-2 pr-2 font-medium">Coin</th>
            <th className="text-right py-2 px-2 font-medium">Price</th>
            <th className="text-right py-2 px-2 font-medium">24h</th>
            <th className="text-right py-2 px-2 font-medium hidden md:table-cell">Volume</th>
            <th className="py-2 px-2 font-medium hidden lg:table-cell">Trend</th>
            <th className="py-2 px-2 font-medium">Signal</th>
            <th className="py-2 px-2 font-medium" />
          </tr>
        </thead>
        <tbody>
          {visible.map((entry) => {
            const change = entry.coin?.['24h_change_pct'] ?? 0;
            const volume = entry.coin?.['24h_volume'] ?? 0;
            return (
              <tr
                key={entry.id}
                onClick={() => onSelectCoin?.(entry.id)}
                className="border-b border-crypto-border/20 hover:bg-crypto-purple/5 cursor-pointer"
              >
                <td className="py-2 pr-2">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-crypto-text">{entry.name}</span>
                    <span className="text-[10px] font-mono text-crypto-muted">{entry.coin?.symbol || entry.symbol}</span>
                  </div>
                </td>
                <td className="text-right py-2 px-2 font-mono font-semibold text-crypto-text">{formatPrice(entry.coin?.price_usd ?? 0)}</td>
                <td className={`text-right py-2 px-2 font-mono font-medium ${change >= 0 ? 'text-crypto-green' : 'text-crypto-red'}`}>
                  {entry.coin && (change >= 0 ? '+' : '')}{change.toFixed(2)}%
                </td>
                <td className="text-right py-2 px-2 font-mono text-crypto-muted hidden md:table-cell">
                  ${(volume / 1e9).toFixed(1)}B
                </td>
                <td className="py-2 px-2 hidden lg:table-cell">
                  <div className="flex justify-end">{renderSpark(entry)}</div>
                </td>
                <td className="py-2 px-2">
                  <div className="flex justify-end gap-1">{renderBadges(entry)}</div>
                </td>
                <td className="py-2 px-2 text-right">{renderBell(entry)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );

  const renderHeatmap = () => (
    <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-2">
      {visible.map((entry) => {
        const change = entry.coin?.['24h_change_pct'] ?? 0;
        const intensity = Math.min(1, Math.abs(change) / 6);
        const bg = change >= 0
          ? `rgba(34, 197, 94, ${0.12 + intensity * 0.5})`
          : `rgba(239, 68, 68, ${0.12 + intensity * 0.5})`;
        return (
          <div key={entry.id} className="rounded-xl p-3 border border-crypto-border/30" style={{ background: bg }}>
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-crypto-text">{entry.coin?.symbol || entry.symbol}</span>
              <span className={`text-xs font-mono font-semibold ${change >= 0 ? 'text-crypto-green' : 'text-crypto-red'}`}>
                {change >= 0 ? '+' : ''}{change.toFixed(1)}%
              </span>
            </div>
            <div className="text-sm font-mono font-semibold text-crypto-text mt-1">{formatPrice(entry.coin?.price_usd ?? 0)}</div>
            <div className="flex justify-end mt-1">{renderBell(entry)}</div>
          </div>
        );
      })}
    </div>
  );

  const sectionLabel = tab === 'sector'
    ? visible.length
      ? `${visible[0].sector} / ${visible[visible.length - 1].sector}`
      : ''
    : tab === 'movers'
      ? 'Sorted by 24h move'
      : tab === 'arb'
        ? 'Sorted by volatility (arb potential)'
        : 'All watchlist coins';

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div className="flex items-center gap-1.5 flex-wrap bg-crypto-bg/40 border border-crypto-border/30 rounded-xl p-1">
          {TABS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setTab(id)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
                tab === id
                  ? 'bg-crypto-purple/15 text-crypto-purple border border-crypto-purple/30'
                  : 'text-crypto-muted border border-transparent hover:text-crypto-text'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-1.5 bg-crypto-bg/40 border border-crypto-border/30 rounded-xl p-1">
          <button
            onClick={() => setView('card')}
            title="Card view"
            className={`p-1.5 rounded-lg transition-all ${view === 'card' ? 'text-crypto-purple bg-crypto-purple/15' : 'text-crypto-muted hover:text-crypto-text'}`}
          >
            <LayoutGrid className="w-4 h-4" />
          </button>
          <button
            onClick={() => setView('table')}
            title="Table view"
            className={`p-1.5 rounded-lg transition-all ${view === 'table' ? 'text-crypto-purple bg-crypto-purple/15' : 'text-crypto-muted hover:text-crypto-text'}`}
          >
            <Table className="w-4 h-4" />
          </button>
          <button
            onClick={() => setView('heatmap')}
            title="Heatmap view"
            className={`p-1.5 rounded-lg transition-all ${view === 'heatmap' ? 'text-crypto-purple bg-crypto-purple/15' : 'text-crypto-muted hover:text-crypto-text'}`}
          >
            <Grid3X3 className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div className="flex items-center justify-between mb-3 text-xs text-crypto-muted font-mono">
        <span>{sectionLabel}</span>
        {loading && <span className="animate-pulse">syncing…</span>}
      </div>

      {loading && Object.keys(coins).length === 0 ? (
        <div className="flex items-center justify-center h-40">
          <div className="w-8 h-8 border-2 border-crypto-purple border-t-transparent rounded-full animate-spin" />
        </div>
      ) : view === 'card' ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
          {visible.map((entry) => renderCard(entry))}
        </div>
      ) : view === 'heatmap' ? (
        renderHeatmap()
      ) : (
        renderTable()
      )}
    </div>
  );
}
