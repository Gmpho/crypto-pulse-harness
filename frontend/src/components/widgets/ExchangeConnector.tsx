import React, { useState, useEffect } from 'react';
import { apiFetch } from '../../lib/api';

export const ExchangeConnector: React.FC = () => {
  const [exchange, setExchange] = useState('binance');
  const [apiKey, setApiKey] = useState('');
  const [secretKey, setSecretKey] = useState('');
  const [passphrase, setPassphrase] = useState('');
  const [loading, setLoading] = useState(false);
  const [showKeys, setShowKeys] = useState(false);
  const [msg, setMsg] = useState<{ type: 'success' | 'error' | ''; text: string }>({ type: '', text: '' });
  const [connectedExchanges, setConnectedExchanges] = useState<string[]>([]);
  const [balances, setBalances] = useState<Record<string, any>>({});

  const inputType = showKeys ? 'text' : 'password';

  const fetchConnectedExchanges = async () => {
    try {
      const res = await apiFetch('/api/v1/market/arbitrage/connectors');
      if (res.ok) {
        const data = await res.json();
        setConnectedExchanges(data.connected_exchanges || []);
      }
    } catch (e) {
      // Fallback state
    }
  };

  const fetchBalances = async () => {
    try {
      const res = await apiFetch('/api/v1/market/arbitrage/status');
      if (res.ok) {
        const data = await res.json();
        setBalances(data.balances || {});
      }
    } catch (e) {
      // silent
    }
  };

  useEffect(() => {
    fetchConnectedExchanges();
    fetchBalances();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setMsg({ type: '', text: '' });

    try {
      const res = await apiFetch('/api/v1/market/arbitrage/connect', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ exchange, api_key: apiKey, secret_key: secretKey, passphrase }),
      });
      const data = await res.json();
      setLoading(false);

      if (res.ok && data.status === 'SUCCESS') {
        setMsg({ type: 'success', text: 'Exchange connected successfully!' });
        setApiKey('');
        setSecretKey('');
        setPassphrase('');
        fetchConnectedExchanges();
      } else {
        setMsg({ type: 'error', text: data.detail || 'Could not save connection details.' });
      }
    } catch (err: any) {
      setLoading(false);
      setMsg({ type: 'error', text: 'Unable to reach the server. Please try again.' });
    }
  };

  return (
    <div className="glass-card rounded-2xl p-6 border border-crypto-purple/20">
      <div className="mb-4">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-bold text-crypto-text flex items-center gap-2">
            <svg className="w-5 h-5 text-crypto-purple" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 7a2 2 0 012 2m4 0a6 6 0 01-7.743 5.743L11 17H9v2H7v2H4a1 1 0 01-1-1v-2.586a1 1 0 01.293-.707l5.964-5.964A6 6 0 1121 9z" />
            </svg>
            <span>Connect Your Exchange Account</span>
          </h3>
        </div>
        <p className="text-xs text-crypto-muted mt-1">
          Link your exchange keys to automate trading without typing complex setup commands.
        </p>
      </div>

      {/* Connected Exchanges Status Bar */}
      <div className="mb-6 p-3.5 rounded-xl bg-crypto-bg/40 border border-crypto-border/30">
        <div className="text-xs font-semibold text-crypto-muted mb-2 uppercase font-mono flex items-center justify-between">
          <span>Connected Exchanges ({connectedExchanges.length})</span>
          <button
            type="button"
            onClick={() => { fetchConnectedExchanges(); fetchBalances(); }}
            className="text-[10px] text-crypto-purple hover:underline flex items-center gap-1"
          >
            <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
            <span>Refresh</span>
          </button>
        </div>

        {connectedExchanges.length > 0 ? (
          <div className="flex flex-wrap gap-2 mb-3">
            {connectedExchanges.map((exch) => (
              <span
                key={exch}
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-mono font-bold uppercase bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
              >
                <svg className="w-3.5 h-3.5 text-emerald-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 13l4 4L19 7" />
                </svg>
                <span>{exch}</span>
              </span>
            ))}
          </div>
        ) : (
          <div className="text-xs text-crypto-muted font-mono flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-crypto-gold animate-ping" />
            <span>No exchanges connected yet — submit your keys below.</span>
          </div>
        )}

        {/* Portfolio Balance Summary */}
        {Object.keys(balances).length > 0 && (
          <div className="mt-3 p-3 rounded-xl bg-crypto-bg/60 border border-crypto-border/30">
            <div className="text-[10px] font-semibold text-crypto-muted uppercase font-mono mb-2">Portfolio Balances</div>
            <div className="flex flex-wrap gap-1.5">
              {Object.entries(balances).filter(([, v]: [string, any]) => v.total > 0).map(([asset, info]: [string, any]) => (
                <span key={asset} className="text-[11px] font-mono text-crypto-text/80 px-2 py-0.5 rounded-md bg-crypto-bg/50">
                  {asset}: <span className="text-crypto-text font-semibold">{Number(info.total).toFixed(4)}</span>
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-xs font-semibold text-crypto-muted mb-1">Select Exchange</label>
          <select
            value={exchange}
            onChange={(e) => setExchange(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple"
          >
            <option value="binance">Binance</option>
            <option value="kucoin">KuCoin</option>
            <option value="okx">OKX</option>
            <option value="bybit">Bybit</option>
            <option value="kraken">Kraken</option>
            <option value="gate_io">Gate.io</option>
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
          <button
            type="button"
            onClick={() => setShowKeys(!showKeys)}
            className="absolute right-3 top-[34px] text-crypto-muted hover:text-crypto-text transition-colors"
          >
            {showKeys ? (
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l3.59 3.59m0 0A9.953 9.953 0 0112 5c4.478 0 8.268 2.943 9.543 7a10.025 10.025 0 01-4.132 5.411m0 0L21 21" />
              </svg>
            ) : (
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
              </svg>
            )}
          </button>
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
          <button
            type="button"
            onClick={() => setShowKeys(!showKeys)}
            className="absolute right-3 top-[34px] text-crypto-muted hover:text-crypto-text transition-colors"
          >
            {showKeys ? (
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l3.59 3.59m0 0A9.953 9.953 0 0112 5c4.478 0 8.268 2.943 9.543 7a10.025 10.025 0 01-4.132 5.411m0 0L21 21" />
              </svg>
            ) : (
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
              </svg>
            )}
          </button>
        </div>

        {(exchange === 'okx' || exchange === 'kucoin') && (
          <div>
            <label className="block text-xs font-semibold text-crypto-muted mb-1">Passphrase</label>
            <input
              type={inputType}
              placeholder="Enter Passphrase..."
              value={passphrase}
              onChange={(e) => setPassphrase(e.target.value)}
              required
              className="w-full px-3 py-2 rounded-xl bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono focus:outline-none focus:border-crypto-purple"
            />
          </div>
        )}

        <button
          type="submit"
          disabled={loading}
          className="w-full py-2.5 rounded-xl bg-crypto-purple text-white text-sm font-semibold hover:bg-crypto-purple/80 transition-all duration-200 shadow-lg shadow-crypto-purple/25 disabled:opacity-50 flex items-center justify-center gap-2"
        >
          {loading ? (
            <>
              <svg className="w-4 h-4 animate-spin text-white" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
              </svg>
              <span>Connecting Account...</span>
            </>
          ) : (
            <>
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
              </svg>
              <span>Save Exchange Connection</span>
            </>
          )}
        </button>

        {msg.text && (
          <div
            className={`p-3 rounded-xl text-xs font-medium text-center ${
              msg.type === 'success'
                ? 'bg-emerald-500/10 border border-emerald-500/30 text-emerald-400'
                : 'bg-rose-500/10 border border-rose-500/30 text-rose-400'
            }`}
          >
            {msg.text}
          </div>
        )}
      </form>
    </div>
  );
};
