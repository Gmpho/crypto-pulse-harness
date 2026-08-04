import React, { useState, useEffect } from 'react';
import { ensureUserToken } from '../../lib/api';

export const TelegramLinkCard: React.FC = () => {
  const [status, setStatus] = useState<{ linked: boolean; chat_id?: string; telegram_username?: string; otp_code?: string; bot_username?: string }>({
    linked: false,
    otp_code: 'CP-89412',
    bot_username: 'CryptoPulseBot',
  });
  const [loading, setLoading] = useState<boolean>(false);
  const [copied, setCopied] = useState<boolean>(false);
  const [testing, setTesting] = useState<boolean>(false);
  const [testMsg, setTestMsg] = useState<{ type: 'success' | 'error' | ''; text: string }>({ type: '', text: '' });

  const fetchStatus = async () => {
    try {
      const token = await ensureUserToken();
      const res = await fetch('/api/v1/telegram/status', { headers: { 'X-User-Token': token } });
      if (res.ok) {
        const data = await res.json();
        setStatus(data);
      }
    } catch (e) {
      // Keep existing state on transient error
    }
  };

  useEffect(() => {
    fetchStatus();
    const interval = setInterval(fetchStatus, 5000);
    return () => clearInterval(interval);
  }, []);

  const handleGenerateNewCode = async () => {
    setLoading(true);
    try {
      const token = await ensureUserToken();
      const res = await fetch('/api/v1/telegram/generate-link', {
        method: 'POST',
        headers: { 'X-User-Token': token },
      });
      if (res.ok) {
        const data = await res.json();
        setStatus((prev) => ({ ...prev, otp_code: data.otp_code }));
      }
    } catch (e) {
      // Fallback
    } finally {
      setLoading(false);
    }
  };

  const copyCode = () => {
    if (status.otp_code) {
      navigator.clipboard.writeText(`/start ${status.otp_code}`);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const handleTestConnection = async () => {
    setTesting(true);
    setTestMsg({ type: '', text: '' });
    try {
      const token = await ensureUserToken();
      const res = await fetch('/api/v1/telegram/test', {
        method: 'POST',
        headers: { 'X-User-Token': token },
      });
      const data = await res.json();
      if (res.ok && data.status === 'SUCCESS') {
        setTestMsg({ type: 'success', text: data.message || 'Connection test passed.' });
      } else {
        setTestMsg({ type: 'error', text: data.detail || 'Connection test failed.' });
      }
    } catch (e) {
      setTestMsg({ type: 'error', text: 'Unable to reach the server.' });
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="glass-card rounded-2xl p-6 border border-crypto-purple/20">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="text-lg font-bold text-crypto-text flex items-center gap-2">
            <svg className="w-5 h-5 text-crypto-cyan" fill="currentColor" viewBox="0 0 24 24">
              <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm4.64 6.8c-.15 1.58-.8 5.42-1.13 7.19-.14.75-.42 1-.68 1.03-.58.05-1.02-.38-1.58-.75-.88-.58-1.38-.94-2.23-1.5-.99-.65-.35-1.01.22-1.59.15-.15 2.71-2.48 2.76-2.69.01-.03.01-.14-.07-.2-.08-.06-.19-.04-.27-.02-.12.03-1.99 1.27-5.62 3.72-.53.36-1.01.54-1.44.53-.47-.01-1.38-.27-2.05-.49-.83-.27-1.49-.42-1.43-.89.03-.25.38-.51 1.07-.78 4.2-1.83 7.01-3.04 8.42-3.63 4.01-1.67 4.84-1.96 5.39-1.97.12 0 .39.03.57.17.15.12.19.28.21.4.02.14.03.34 0 .54z"/>
            </svg>
            <span>Telegram Alerts</span>
            <span
              className={`text-[10px] px-2.5 py-0.5 rounded-full font-mono font-semibold ${
                status.linked
                  ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                  : 'bg-crypto-gold/20 text-crypto-gold border border-crypto-gold/30'
              }`}
            >
              {status.linked ? 'CONNECTED' : 'NOT LINKED'}
            </span>
          </h3>
          <p className="text-xs text-crypto-muted mt-0.5">
            Receive instant trade fill alerts and profit reports on your phone.
          </p>
        </div>
      </div>

      {status.linked ? (
        <div className="space-y-3">
          <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-between text-xs">
            <div>
              <div className="text-crypto-muted">Linked Account:</div>
              <div className="font-mono font-bold text-emerald-400 text-sm mt-0.5">
                {status.telegram_username ? `@${status.telegram_username}` : `Chat ID: ${status.chat_id}`}
              </div>
            </div>
            <svg className="w-5 h-5 text-emerald-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 13l4 4L19 7" />
            </svg>
          </div>

          <button
            onClick={handleTestConnection}
            disabled={testing}
            className="w-full py-2.5 rounded-xl bg-crypto-cyan/20 text-crypto-cyan border border-crypto-cyan/40 text-xs font-semibold flex items-center justify-center gap-2 hover:bg-crypto-cyan/30 transition-all disabled:opacity-50"
          >
            {testing ? (
              <>
                <svg className="w-4 h-4 animate-spin text-crypto-cyan" fill="none" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
                </svg>
                <span>Testing...</span>
              </>
            ) : (
              <>
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 10V3L4 14h7v7l9-11h-7z" />
                </svg>
                <span>Test Connection</span>
              </>
            )}
          </button>

          {testMsg.text && (
            <div
              className={`p-3 rounded-xl text-xs font-medium text-center ${
                testMsg.type === 'success'
                  ? 'bg-emerald-500/10 border border-emerald-500/30 text-emerald-400'
                  : 'bg-rose-500/10 border border-rose-500/30 text-rose-400'
              }`}
            >
              {testMsg.text}
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-4">
          <div className="p-4 rounded-xl bg-black/50 border border-crypto-border/40 space-y-2">
            <div className="text-xs text-crypto-muted flex justify-between items-center">
              <span>Your Passcode:</span>
              <button
                onClick={handleGenerateNewCode}
                disabled={loading}
                className="text-[11px] text-crypto-purple hover:underline"
              >
                {loading ? 'Generating...' : 'Refresh Code'}
              </button>
            </div>
            <div className="flex items-center justify-between gap-2">
              <div className="font-mono font-bold text-crypto-purple text-lg tracking-wider">
                {status.otp_code || 'CP-89412'}
              </div>
              <button
                onClick={copyCode}
                className="px-3 py-1 rounded-lg bg-crypto-purple/20 text-crypto-purple border border-crypto-purple/40 text-xs font-semibold hover:bg-crypto-purple/30 transition-all flex items-center gap-1"
              >
                <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
                </svg>
                <span>{copied ? 'Copied!' : 'Copy /start Command'}</span>
              </button>
            </div>
          </div>

          <a
            href={`https://t.me/${status.bot_username || 'CryptoPulseBot'}?start=${status.otp_code || 'CP-89412'}`}
            target="_blank"
            rel="noopener noreferrer"
            className="w-full py-2.5 rounded-xl bg-crypto-purple text-white text-xs font-semibold flex items-center justify-center gap-2 hover:bg-crypto-purple/80 transition-all shadow-lg shadow-crypto-purple/25"
          >
            <span>Open @{status.bot_username || 'CryptoPulseBot'} in Telegram</span>
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
            </svg>
          </a>
        </div>
      )}
    </div>
  );
};
