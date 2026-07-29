import React, { useState, useEffect, useCallback } from 'react';
import { Eye, EyeOff, ShieldAlert, CheckCircle, XCircle, RefreshCw } from 'lucide-react';

const WHOP_USER_KEY = 'whop_user_id';

interface BalanceInfo {
  free: number;
  locked: number;
  total: number;
}

interface ArbStatus {
  status: string;
  active_exchange: string | null;
  connected_exchanges: string[];
  vault_has_keys: boolean;
  balances: Record<string, BalanceInfo>;
}

export const ExchangeConnector: React.FC = () => {
  const [exchange, setExchange] = useState('binance');
  const [apiKey, setApiKey] = useState('');
  const [secretKey, setSecretKey] = useState('');
  const [passphrase, setPassphrase] = useState('');
  const [loading, setLoading] = useState(false);
  const [showKeys, setShowKeys] = useState(false);
  const [msg, setMsg] = useState<{ type: 'success' | 'error' | ''; text: string }>({ type: '', text: '' });

  const [arbStatus, setArbStatus] = useState<ArbStatus | null>(null);
  const [statusLoading, setStatusLoading] = useState(true);

  const fetchStatus = useCallback(async () => {
    try {
      const res = await fetch('/api/v1/market/arbitrage/status');
      if (res.ok) {
        const data = await res.json();
        setArbStatus(data);
      }
    } catch {
      /* silent */
    } finally {
      setStatusLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchStatus();
    const interval = setInterval(fetchStatus, 30000);
    return () => clearInterval(interval);
  }, [fetchStatus]);

  const inputType = showKeys ? 'text' : 'password';

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setMsg({ type: '', text: '' });

    const userId = localStorage.getItem(WHOP_USER_KEY) || 'default';

    try {
      const res = await fetch('/api/v1/market/arbitrage/connect', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ exchange, api_key: apiKey, secret_key: secretKey, passphrase, user_id: userId }),
      });
      const data = await res.json();
      setLoading(false);

      if (res.ok && data.status === 'SUCCESS') {
        setMsg({ type: 'success', text: `Connected to ${exchange}!` });
        setApiKey('');
        setSecretKey('');
        setPassphrase('');
        await fetchStatus();
      } else {
        setMsg({ type: 'error', text: data.detail || 'Could not save connection details.' });
      }
    } catch (err: any) {
      setLoading(false);
      setMsg({ type: 'error', text: 'Unable to reach the server. Please try again.' });
    }
  };

  const isConnected = arbStatus?.status === 'connected';
  const activeExch = arbStatus?.active_exchange;
  const balances = arbStatus?.balances || {};
  const balanceEntries = Object.entries(balances);

  return (
    <div className="glass-card rounded-2xl p-6 border border-crypto-purple/20">
      <div className="mb-4">
        <h3 className="text-lg font-bold text-crypto-text">Connect Your Exchange Account</h3>
        <p className="text-xs text-crypto-muted">
          Easily link your exchange keys to automate trading without typing complex setup commands.
        </p>
      </div>

      {statusLoading ? (
        <div className="flex items-center justify-center py-4">
          <RefreshCw className="w-5 h-5 animate-spin text-crypto-purple" />
        </div>
      ) : isConnected ? (
        <div className="space-y-4">
          <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30">
            <div className="flex items-center gap-2 mb-2">
              <CheckCircle className="w-5 h-5 text-emerald-400" />
              <span className="text-sm font-bold text-emerald-400">Connected to {activeExch}</span>
            </div>
            <p className="text-xs text-crypto-muted">
              Keys are persisted and verified. You can reconnect with different keys below.
            </p>
          </div>

          {balanceEntries.length > 0 && (
            <div className="p-3 rounded-xl bg-crypto-bg/40 border border-crypto-border/30">
              <div className="text-xs font-semibold text-crypto-muted mb-2 uppercase font-mono">Live Balances</div>
              <div className="space-y-1.5">
                {balanceEntries.map(([asset, bal]) => (
                  <div key={asset} className="flex items-center justify-between text-sm font-mono">
                    <span className="font-bold text-crypto-text">{asset}</span>
                    <span className="text-crypto-text">{bal.total.toFixed(asset === 'USDT' ? 2 : 6)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <button
            onClick={fetchStatus}
            className="flex items-center justify-center gap-1.5 w-full py-1.5 rounded-lg text-xs text-crypto-muted hover:text-crypto-text border border-dashed border-crypto-border/30"
          >
            <RefreshCw className="w-3 h-3" />
            Refresh Balances
          </button>

          <div className="border-t border-crypto-border/30 pt-4">
            <p className="text-xs text-crypto-muted mb-3">Connect a different exchange:</p>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-crypto-muted mb-1">Select Exchange</label>
                <select
                  value={exchange}
                  onChange={(e) => setExchange(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple"
                >
                  <option value="binance">Binance</option>
                  <option value="okx">OKX</option>
                  <option value="bybit">Bybit</option>
                  <option value="hyperliquid">Hyperliquid</option>
                </select>
              </div>
              <div className="relative">
                <label className="block text-xs font-semibold text-crypto-muted mb-1">API Key</label>
                <input
                  type={inputType}
                  placeholder="Paste your API Key..."
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  required
                  className="w-full px-3 py-2 pr-10 rounded-xl bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple"
                />
              </div>
              <div className="relative">
                <label className="block text-xs font-semibold text-crypto-muted mb-1">API Secret</label>
                <input
                  type={inputType}
                  placeholder="Paste your API Secret..."
                  value={secretKey}
                  onChange={(e) => setSecretKey(e.target.value)}
                  required
                  className="w-full px-3 py-2 pr-10 rounded-xl bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple"
                />
              </div>
              {exchange === 'okx' && (
                <div className="relative">
                  <label className="block text-xs font-semibold text-crypto-muted mb-1">Passphrase</label>
                  <input
                    type={inputType}
                    placeholder="Enter Passphrase..."
                    value={passphrase}
                    onChange={(e) => setPassphrase(e.target.value)}
                    required
                    className="w-full px-3 py-2 pr-10 rounded-xl bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple"
                  />
                </div>
              )}
              <button
                type="button"
                onClick={() => setShowKeys(!showKeys)}
                className="flex items-center justify-center gap-1.5 w-full py-1.5 rounded-lg text-xs text-crypto-muted hover:text-crypto-text hover:bg-crypto-bg transition-colors border border-dashed border-crypto-border/30"
              >
                {showKeys ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                {showKeys ? 'Hide keys' : 'Show keys'}
              </button>
              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 rounded-xl bg-crypto-purple text-white text-sm font-semibold hover:bg-crypto-purple/80 transition-all duration-200 shadow-lg shadow-crypto-purple/25 disabled:opacity-50"
              >
                {loading ? 'Connecting Account...' : 'Save Exchange Connection'}
              </button>
            </form>
          </div>

          {msg.text && (
            <div className={`p-3 rounded-xl text-xs font-medium text-center ${msg.type === 'success' ? 'bg-emerald-500/10 border border-emerald-500/30 text-emerald-400' : 'bg-rose-500/10 border border-rose-500/30 text-rose-400'}`}>
              {msg.text}
            </div>
          )}
        </div>
      ) : (
        <>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-crypto-muted mb-1">Select Exchange</label>
              <select
                value={exchange}
                onChange={(e) => setExchange(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple"
              >
                <option value="binance">Binance</option>
                <option value="okx">OKX</option>
                <option value="bybit">Bybit</option>
                <option value="hyperliquid">Hyperliquid</option>
              </select>
            </div>
            <div className="relative">
              <label className="block text-xs font-semibold text-crypto-muted mb-1">API Key</label>
              <input
                type={inputType}
                placeholder="Paste your API Key..."
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                required
                className="w-full px-3 py-2 pr-10 rounded-xl bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple"
              />
            </div>
            <div className="relative">
              <label className="block text-xs font-semibold text-crypto-muted mb-1">API Secret</label>
              <input
                type={inputType}
                placeholder="Paste your API Secret..."
                value={secretKey}
                onChange={(e) => setSecretKey(e.target.value)}
                required
                className="w-full px-3 py-2 pr-10 rounded-xl bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple"
              />
            </div>
            {exchange === 'okx' && (
              <div className="relative">
                <label className="block text-xs font-semibold text-crypto-muted mb-1">Passphrase</label>
                <input
                  type={inputType}
                  placeholder="Enter Passphrase..."
                  value={passphrase}
                  onChange={(e) => setPassphrase(e.target.value)}
                  required
                  className="w-full px-3 py-2 pr-10 rounded-xl bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple"
                />
              </div>
            )}
            <button
              type="button"
              onClick={() => setShowKeys(!showKeys)}
              className="flex items-center justify-center gap-1.5 w-full py-1.5 rounded-lg text-xs text-crypto-muted hover:text-crypto-text hover:bg-crypto-bg transition-colors border border-dashed border-crypto-border/30"
            >
              {showKeys ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
              {showKeys ? 'Hide keys' : 'Show keys'}
            </button>
            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-xl bg-crypto-purple text-white text-sm font-semibold hover:bg-crypto-purple/80 transition-all duration-200 shadow-lg shadow-crypto-purple/25 disabled:opacity-50"
            >
              {loading ? 'Connecting Account...' : 'Save Exchange Connection'}
            </button>

            {msg.text && (
              <div className={`p-3 rounded-xl text-xs font-medium text-center ${msg.type === 'success' ? 'bg-emerald-500/10 border border-emerald-500/30 text-emerald-400' : 'bg-rose-500/10 border border-rose-500/30 text-rose-400'}`}>
                {msg.text}
              </div>
            )}
          </form>

          <div className="p-3 rounded-xl bg-amber-500/5 border border-amber-500/20 mt-4">
            <div className="flex items-center gap-1.5 mb-1.5">
              <ShieldAlert className="w-3.5 h-3.5 text-amber-400" />
              <span className="text-xs font-semibold text-amber-400">Security Best Practices</span>
            </div>
            <ul className="text-xs text-crypto-muted space-y-1 list-disc list-inside">
              <li>Use IP-whitelisted API keys — restrict to your server's IP only</li>
              <li>Enable <strong>Trading</strong> permissions only — never enable <strong>Withdrawals</strong></li>
              <li>Set position size limits on your exchange</li>
            </ul>
          </div>
        </>
      )}
    </div>
  );
};
