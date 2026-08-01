import React, { useEffect, useState } from 'react';
import { FlaskConical, Play, RotateCcw, Wallet, TrendingUp, AlertTriangle, BarChart3, RefreshCw } from 'lucide-react';
import {
  api,
  type LabAccountResponse,
  type LabRunResult,
  type LabStrategy,
  type LabTradeRecord,
  type BacktestResult,
  WATCHLIST,
} from '../../lib/api';

const fmtUsd = (n: number, dp = 2) =>
  n.toLocaleString(undefined, { minimumFractionDigits: dp, maximumFractionDigits: dp });

function Stat({ label, value, tone = 'text-crypto-text' }: { label: string; value: string; tone?: string }) {
  return (
    <div className="p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/30">
      <div className="text-[10px] text-crypto-muted uppercase tracking-wider">{label}</div>
      <div className={`text-sm font-mono font-bold ${tone}`}>{value}</div>
    </div>
  );
}

export function LabPanel() {
  const [status, setStatus] = useState<LabAccountResponse | null>(null);
  const [strategies, setStrategies] = useState<LabStrategy[]>([]);
  const [trades, setTrades] = useState<LabTradeRecord[]>([]);

  const [coin, setCoin] = useState('bitcoin');
  const [strategy, setStrategy] = useState('ma_crossover');
  const [allocation, setAllocation] = useState(0.25);

  const [runMsg, setRunMsg] = useState('');
  const [runLoading, setRunLoading] = useState(false);

  // backtest hunt state
  const [btStrategy, setBtStrategy] = useState('ma_crossover');
  const [btCapital, setBtCapital] = useState(2.77);
  const [btDays, setBtDays] = useState(30);
  const [btSource, setBtSource] = useState<'synthetic' | 'market'>('synthetic');
  const [btResult, setBtResult] = useState<BacktestResult | null>(null);
  const [btLoading, setBtLoading] = useState(false);
  const [btError, setBtError] = useState('');

  const loadStatus = async () => {
    try {
      const s = await api.labStatus();
      setStatus(s);
      setRunMsg('');
    } catch (e: any) {
      setRunMsg(`Lab unavailable: ${e.message}`);
    }
  };

  useEffect(() => {
    api.labStatus().then(setStatus).catch((e: any) => setRunMsg(`Lab unavailable: ${e.message}`));
    api.labStrategies()
      .then((r) => setStrategies(r.strategies))
      .catch(() => {});
    api.labHistory()
      .then((r) => setTrades(r.trades))
      .catch(() => {});
  }, []);

  const runIteration = async () => {
    setRunLoading(true);
    setRunMsg('');
    try {
      const r: LabRunResult = await api.labRun({ coin_id: coin, strategy_id: strategy, allocation_pct: allocation });
      setRunMsg(r.status === 'SUCCESS' ? `Signal ${r.signal} @ $${r.price_usd} — ${r.events?.join(' | ') || 'no event'}` : r.reason || 'Run failed');
      const s = await api.labStatus();
      setStatus(s);
      const h = await api.labHistory();
      setTrades(h.trades);
    } catch (e: any) {
      setRunMsg(`Run failed: ${e.message}`);
    }
    setRunLoading(false);
  };

  const resetAccount = async () => {
    if (!confirm('Reset the paper account to $2.77? This clears all positions and trade history.')) return;
    try {
      const r = await api.labReset();
      setStatus({ ...status!, account: r.account });
      setTrades([]);
      setRunMsg('Paper account reset to starting balance.');
    } catch (e: any) {
      setRunMsg(`Reset failed: ${e.message}`);
    }
  };

  const runHunt = async () => {
    setBtLoading(true);
    setBtError('');
    try {
      const r = await api.runBacktest({
        strategy_id: btStrategy,
        initial_capital: btCapital,
        days: btDays,
        data_source: btSource,
        coin_id: coin,
      });
      setBtResult(r);
    } catch (e: any) {
      setBtError(e.message || 'Backtest failed');
    }
    setBtLoading(false);
  };

  const acct = status?.account;
  const pnlTone = (acct?.total_pnl_usd ?? 0) >= 0 ? 'text-crypto-green' : 'text-crypto-red';

  return (
    <div className="space-y-8">
      {/* ── Paper Account ── */}
      <div className="glass-card rounded-2xl p-6 border border-crypto-purple/20">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div className="flex items-center gap-2">
            <Wallet className="w-5 h-5 text-crypto-purple" />
            <h3 className="text-lg font-bold text-crypto-text">Paper Account</h3>
            <span className="px-2 py-0.5 text-[10px] font-mono font-semibold rounded-md bg-crypto-purple/15 text-crypto-purple border border-crypto-purple/30">
              HUNTING MODE
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={runIteration}
              disabled={runLoading || !status}
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-crypto-purple text-white text-sm font-bold hover:bg-purple-500 transition-colors disabled:opacity-50"
            >
              <Play className="w-4 h-4" />
              {runLoading ? 'Running...' : 'Run Iteration'}
            </button>
            <button
              onClick={resetAccount}
              disabled={!status}
              className="flex items-center gap-2 px-3 py-2 rounded-xl border border-crypto-border/60 text-crypto-muted hover:text-crypto-red hover:border-crypto-red/40 text-sm transition-colors disabled:opacity-50"
            >
              <RotateCcw className="w-4 h-4" />
              Reset
            </button>
            <button
              onClick={loadStatus}
              disabled={!status}
              className="p-2 rounded-xl border border-crypto-border/60 text-crypto-muted hover:text-crypto-text transition-colors disabled:opacity-50"
              aria-label="Refresh paper account"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>
        </div>

        {status && (
          <div className="flex items-center gap-2 mb-4 p-3 rounded-xl bg-amber-500/10 border border-amber-500/30">
            <AlertTriangle className="w-4 h-4 text-crypto-gold shrink-0" />
            <p className="text-xs text-crypto-muted">
              Live Binance spot rejects orders below ${status.account.live_floor_usd.toFixed(2)} (MIN_NOTIONAL). Hunting
              mode lets this isolated virtual account trade below the floor purely for practice — nothing here ever
              touches your real balance.
            </p>
          </div>
        )}

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4">
          <Stat label="Balance" value={acct ? `$${fmtUsd(acct.usd_balance)}` : '—'} />
          <Stat label="Portfolio" value={acct ? `$${fmtUsd(acct.total_portfolio_usd)}` : '—'} />
          <Stat label="PnL" value={acct ? `${acct.total_pnl_usd >= 0 ? '+' : ''}$${fmtUsd(acct.total_pnl_usd)}` : '—'} tone={pnlTone} />
          <Stat label="Trades" value={acct ? String(acct.total_trades) : '—'} />
        </div>

        <div className="flex flex-wrap gap-3 mb-4">
          <select
            value={coin}
            onChange={(e) => setCoin(e.target.value)}
            className="px-3 py-2 rounded-xl bg-crypto-bg/60 border border-crypto-border/50 text-crypto-text text-sm focus:outline-none focus:border-crypto-purple/50"
            aria-label="Coin"
          >
            {WATCHLIST.map((c) => (
              <option key={c.id} value={c.id}>
                {c.symbol} — {c.name}
              </option>
            ))}
          </select>
          <select
            value={strategy}
            onChange={(e) => setStrategy(e.target.value)}
            className="px-3 py-2 rounded-xl bg-crypto-bg/60 border border-crypto-border/50 text-crypto-text text-sm focus:outline-none focus:border-crypto-purple/50"
            aria-label="Strategy"
          >
            {strategies.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
          <div className="flex items-center gap-2">
            <label className="text-[10px] uppercase tracking-wider text-crypto-muted" htmlFor="allocation">
              Alloc
            </label>
            <input
              id="allocation"
              type="number"
              min={0.05}
              max={1}
              step={0.05}
              value={allocation}
              onChange={(e) => setAllocation(Math.min(1, Math.max(0.05, Number(e.target.value))))}
              className="w-20 px-3 py-2 rounded-xl bg-crypto-bg/60 border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple/50"
            />
          </div>
        </div>

        {runMsg && (
          <p className={`text-xs mb-3 ${runMsg.startsWith('Run failed') || runMsg.startsWith('Lab unavailable') ? 'text-crypto-red' : 'text-crypto-muted'}`}>
            {runMsg}
          </p>
        )}

        {acct && Object.keys(acct.positions).length > 0 && (
          <div className="mb-4">
            <div className="text-[10px] text-crypto-muted uppercase tracking-wider mb-1">Open Positions</div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-[10px] uppercase tracking-wider text-crypto-muted">
                    <th className="text-left py-1">Symbol</th>
                    <th className="text-right py-1">Amount</th>
                    <th className="text-right py-1">Value</th>
                    <th className="text-right py-1">PnL</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.values(acct.positions).map((p) => (
                    <tr key={p.symbol} className="border-t border-crypto-border/30">
                      <td className="py-1 font-mono text-crypto-text">{p.symbol}</td>
                      <td className="py-1 text-right font-mono text-crypto-muted">{p.amount.toFixed(6)}</td>
                      <td className="py-1 text-right font-mono text-crypto-text">${fmtUsd(p.value_usd)}</td>
                      <td className={`py-1 text-right font-mono ${p.pnl_usd >= 0 ? 'text-crypto-green' : 'text-crypto-red'}`}>
                        {p.pnl_usd >= 0 ? '+' : ''}${fmtUsd(p.pnl_usd)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {trades.length > 0 && (
          <div>
            <div className="text-[10px] text-crypto-muted uppercase tracking-wider mb-1">Trade History</div>
            <div className="overflow-x-auto max-h-48 overflow-y-auto">
              <table className="w-full text-sm">
                <thead className="sticky top-0 bg-crypto-bg/60">
                  <tr className="text-[10px] uppercase tracking-wider text-crypto-muted">
                    <th className="text-left py-1">Time</th>
                    <th className="text-left py-1">Side</th>
                    <th className="text-right py-1">Price</th>
                    <th className="text-right py-1">Qty</th>
                    <th className="text-right py-1">Total</th>
                  </tr>
                </thead>
                <tbody>
                  {trades
                    .slice()
                    .reverse()
                    .map((t, i) => (
                      <tr key={i} className="border-t border-crypto-border/30">
                        <td className="py-1 font-mono text-[11px] text-crypto-muted">{new Date(t.timestamp).toLocaleString()}</td>
                        <td className={`py-1 font-mono font-bold ${t.side === 'BUY' ? 'text-crypto-green' : 'text-crypto-red'}`}>{t.side}</td>
                        <td className="py-1 text-right font-mono text-crypto-text">${fmtUsd(t.price_usd)}</td>
                        <td className="py-1 text-right font-mono text-crypto-muted">{t.qty.toFixed(6)}</td>
                        <td className="py-1 text-right font-mono text-crypto-text">${fmtUsd(t.total_usd)}</td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* ── Backtest Hunt ── */}
      <div className="glass-card rounded-2xl p-6 border border-crypto-purple/20">
        <div className="flex items-center gap-2 mb-3">
          <BarChart3 className="w-5 h-5 text-crypto-purple" />
          <h3 className="text-lg font-bold text-crypto-text">Backtest Hunt</h3>
          <span className="px-2 py-0.5 text-[10px] font-mono font-semibold rounded-md bg-emerald-500/15 text-crypto-green border border-crypto-green/30">
            FIND AN EDGE
          </span>
        </div>
        <p className="text-xs text-crypto-muted mb-4">
          Hunt for a profitable strategy on a $2.77 account before trusting it with real money. Compare synthetic data
          against live CoinGecko market history across all three strategies.
        </p>

        <div className="flex flex-wrap items-end gap-3 mb-4">
          <div>
            <label className="block text-[10px] uppercase tracking-wider text-crypto-muted mb-1">Strategy</label>
            <select
              value={btStrategy}
              onChange={(e) => setBtStrategy(e.target.value)}
              className="px-3 py-2 rounded-xl bg-crypto-bg/60 border border-crypto-border/50 text-crypto-text text-sm focus:outline-none focus:border-crypto-purple/50"
            >
              {strategies.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[10px] uppercase tracking-wider text-crypto-muted mb-1">Coin (market)</label>
            <select
              value={coin}
              onChange={(e) => setCoin(e.target.value)}
              className="px-3 py-2 rounded-xl bg-crypto-bg/60 border border-crypto-border/50 text-crypto-text text-sm focus:outline-none focus:border-crypto-purple/50"
            >
              {WATCHLIST.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.symbol} — {c.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[10px] uppercase tracking-wider text-crypto-muted mb-1">Capital ($)</label>
            <input
              type="number"
              min={1}
              step={0.01}
              value={btCapital}
              onChange={(e) => setBtCapital(Number(e.target.value))}
              className="w-28 px-3 py-2 rounded-xl bg-crypto-bg/60 border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple/50"
            />
          </div>
          <div>
            <label className="block text-[10px] uppercase tracking-wider text-crypto-muted mb-1">Days</label>
            <input
              type="number"
              min={7}
              max={365}
              value={btDays}
              onChange={(e) => setBtDays(Number(e.target.value))}
              className="w-20 px-3 py-2 rounded-xl bg-crypto-bg/60 border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple/50"
            />
          </div>
          <div>
            <label className="block text-[10px] uppercase tracking-wider text-crypto-muted mb-1">Data</label>
            <div className="flex rounded-xl border border-crypto-border/50 overflow-hidden">
              {(['synthetic', 'market'] as const).map((s) => (
                <button
                  key={s}
                  onClick={() => setBtSource(s)}
                  className={`px-3 py-2 text-xs font-semibold transition-colors ${
                    btSource === s ? 'bg-crypto-purple text-white' : 'bg-crypto-bg/60 text-crypto-muted hover:text-crypto-text'
                  }`}
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
          <button
            onClick={runHunt}
            disabled={btLoading || strategies.length === 0}
            className="flex items-center gap-2 px-5 py-2 rounded-xl bg-crypto-purple text-white text-sm font-bold hover:bg-purple-500 transition-colors disabled:opacity-50"
          >
            <Play className="w-4 h-4" />
            {btLoading ? 'Hunting...' : 'Run Backtest'}
          </button>
        </div>

        {btError && <p className="text-xs text-crypto-red mb-3">{btError}</p>}

        {btResult && (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-3">
              <Stat label="Final Value" value={`$${fmtUsd(btResult.final_portfolio_value_usd)}`} />
              <Stat
                label="Return"
                value={`${btResult.total_return_pct >= 0 ? '+' : ''}${btResult.total_return_pct}%`}
                tone={btResult.total_return_pct >= 0 ? 'text-crypto-green' : 'text-crypto-red'}
              />
              <Stat label="Max Drawdown" value={`-${btResult.max_drawdown_pct}%`} tone="text-crypto-red" />
              <Stat label="Trades / Sharpe" value={`${btResult.total_trades} / ${btResult.sharpe_ratio}`} />
            </div>
            <div className="flex flex-wrap items-center gap-3 mb-3 text-xs font-mono text-crypto-muted">
              <span className="px-2 py-1 rounded-md bg-crypto-bg/40 border border-crypto-border/30">
                {btResult.strategy_name} · {btResult.data_source} {btResult.coin_id ? `· ${btResult.coin_id}` : ''} · {btDays}d
              </span>
              {btResult.min_notional_note && (
                <span className="px-2 py-1 rounded-md bg-amber-500/10 border border-amber-500/30 text-crypto-gold">
                  ⚠ {btResult.min_notional_note}
                </span>
              )}
            </div>
          </>
        )}
      </div>

      <div className="flex items-start gap-3 p-4 rounded-xl border border-crypto-border/40 bg-crypto-bg/30">
        <TrendingUp className="w-5 h-5 text-crypto-green shrink-0 mt-0.5" />
        <div className="text-xs text-crypto-muted leading-relaxed">
          <span className="font-bold text-crypto-text">Why a Paper Lab?</span> Your live Binance account holds ~$2.77 of
          dust — below the $5 order floor, so no real trade can fill. The Paper Lab is a fully isolated sandbox: it reads
          CoinGecko market data only, keeps state in a JSON file, and can never reach the live trading pipeline, your API
          keys, or your balance. Practice, find an edge, and only consider real capital once you've validated something
          here — ideally at a $100+ floor.
        </div>
      </div>
    </div>
  );
}
