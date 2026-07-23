import { ArrowRight, Play } from 'lucide-react';

export function CTASection() {
  return (
    <section className="max-w-4xl mx-auto px-4 text-center">
      <div className="gradient-border rounded-3xl p-10 md:p-14">
        <h2 className="text-3xl md:text-4xl font-bold text-crypto-text mb-4">
          Start Automating Your Strategy Today
        </h2>
        <p className="text-crypto-muted max-w-xl mx-auto mb-8">
          Run paper trading tests, scan live market trends, or backtest strategies against historical candles in seconds.
        </p>
        <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
          <a
            href="/dashboard"
            className="inline-flex items-center gap-2 px-8 py-4 text-base font-semibold rounded-xl bg-crypto-purple text-white hover:bg-purple-500 transition-all duration-200 shadow-lg shadow-crypto-purple/25"
          >
            <span>Open Bot Dashboard</span>
            <ArrowRight className="w-5 h-5" />
          </a>
          <a
            href="/dashboard"
            className="inline-flex items-center gap-2 px-8 py-4 text-base font-semibold rounded-xl glass-card text-crypto-text hover:bg-crypto-card transition-all duration-200"
          >
            <Play className="w-4 h-4 text-crypto-green" />
            <span>Run Market Scan</span>
          </a>
        </div>
        <p className="text-xs text-crypto-muted/60 mt-4">
          Paper Trading Supported &middot; Real-Time Risk Protection Enabled
        </p>
      </div>
    </section>
  );
}
