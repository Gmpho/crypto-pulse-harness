import React, { useState } from 'react';

export const DeveloperCLIDrawer: React.FC = () => {
  const [open, setOpen] = useState<boolean>(false);

  return (
    <div className="glass-card rounded-2xl p-6 border border-crypto-purple/20">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-lg font-bold text-crypto-text flex items-center gap-2">
            <svg className="w-5 h-5 text-crypto-purple" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M8 9l3 3-3 3m5 0h3M5 20h14a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
            </svg>
            <span>Developer Options</span>
          </h3>
          <p className="text-xs text-crypto-muted mt-0.5">
            Advanced command-line references for developers and technical operators.
          </p>
        </div>
        <button
          onClick={() => setOpen(!open)}
          className="px-4 py-1.5 rounded-lg bg-crypto-purple/20 border border-crypto-purple/40 text-crypto-purple text-xs font-semibold hover:bg-crypto-purple/30 transition-all flex items-center gap-1.5"
        >
          <span>{open ? 'Hide Developer Commands' : 'Show Developer Commands'}</span>
          <svg
            className={`w-3.5 h-3.5 transform transition-transform duration-200 ${open ? 'rotate-180' : ''}`}
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 9l-7 7-7-7" />
          </svg>
        </button>
      </div>

      {open && (
        <div className="mt-6 space-y-4 pt-4 border-t border-crypto-border/30">
          <div>
            <div className="text-xs font-bold text-crypto-text mb-1">1. Attach Terminal Directly to Container</div>
            <pre className="p-3 rounded-xl bg-black/60 text-emerald-400 font-mono text-xs overflow-x-auto border border-crypto-border/40">
              docker attach crypto-pulse-hummingbot
            </pre>
          </div>

          <div>
            <div className="text-xs font-bold text-crypto-text mb-1">2. Run Sovereign Agent Swarm via CLI</div>
            <pre className="p-3 rounded-xl bg-black/60 text-emerald-400 font-mono text-xs overflow-x-auto border border-crypto-border/40">
              python -m crypto_pulse.cli run --mode paper --symbol BTCUSDT
            </pre>
          </div>

          <div>
            <div className="text-xs font-bold text-crypto-text mb-1">3. Scan Micro-Arbitrage Opportunities via CLI</div>
            <pre className="p-3 rounded-xl bg-black/60 text-emerald-400 font-mono text-xs overflow-x-auto border border-crypto-border/40">
              python -m crypto_pulse.cli arbitrage --capital 30 --min-profit 0.15
            </pre>
          </div>

          <div>
            <div className="text-xs font-bold text-crypto-text mb-1">4. Direct REST API Provisioning Payload</div>
            <pre className="p-3 rounded-xl bg-black/60 text-emerald-400 font-mono text-xs overflow-x-auto border border-crypto-border/40">
{`curl -X POST http://localhost:8000/api/v1/market/arbitrage/connect \\
  -H "Content-Type: application/json" \\
  -d '{"exchange":"binance","api_key":"YOUR_KEY","secret_key":"YOUR_SECRET"}'`}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
};
