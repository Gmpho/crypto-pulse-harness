import React, { useState } from 'react';

export const DeveloperCLIDrawer: React.FC = () => {
  const [open, setOpen] = useState<boolean>(false);

  return (
    <div className="glass-card rounded-2xl p-6 border border-crypto-purple/20">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-lg font-bold text-crypto-text">Developer Options</h3>
          <p className="text-xs text-crypto-muted">
            Advanced command-line references for developers and technical operators.
          </p>
        </div>
        <button
          onClick={() => setOpen(!open)}
          className="px-4 py-1.5 rounded-lg bg-crypto-purple/20 border border-crypto-purple/40 text-crypto-purple text-xs font-semibold hover:bg-crypto-purple/30 transition-all"
        >
          {open ? 'Hide Developer Commands ▲' : 'Show Developer Commands ▼'}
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
