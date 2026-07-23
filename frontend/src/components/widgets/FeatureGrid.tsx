import { Bot, ShieldCheck, Activity, Lock, Zap, Cpu } from 'lucide-react';

const features = [
  {
    icon: Bot,
    title: '24/7 AI Market Analysis',
    desc: 'Continuously monitors crypto price action, trading volume, and momentum indicators so your bot never misses a market trend.',
  },
  {
    icon: ShieldCheck,
    title: 'Automated Bear Market Shield',
    desc: 'Detects high-risk market downturns in real time and automatically pauses buy orders to preserve your trading capital.',
  },
  {
    icon: Activity,
    title: 'Multi-Exchange Data Sync',
    desc: 'Aggregates real-time price feeds, order book liquidations, and funding rates from Binance, CoinGecko, and CoinGlass.',
  },
  {
    icon: Lock,
    title: 'Strict Risk & Capital Limits',
    desc: 'Calculates exact trade sizing and maximum allowable slippage before any order is submitted to the exchange.',
  },
  {
    icon: Zap,
    title: 'Instant Execution Vault',
    desc: 'Connects directly to exchange APIs for sub-second execution with automated order tracking and status reporting.',
  },
  {
    icon: Cpu,
    title: 'Multi-Model Intelligence',
    desc: 'Uses specialized AI models with automatic failover to ensure continuous market analysis even during peak volatility.',
  },
];

export function FeatureGrid() {
  return (
    <section id="features" className="max-w-6xl mx-auto px-4">
      <div className="text-center mb-12">
        <h2 className="text-3xl md:text-4xl font-bold text-crypto-text mb-4">
          Automated Crypto Intelligence Built for Results
        </h2>
        <p className="text-crypto-muted max-w-2xl mx-auto">
          An automated trading engine designed to analyze markets, control risk, and execute trades with precision 24 hours a day.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        {features.map((f, idx) => {
          const IconComponent = f.icon;
          return (
            <div key={idx} className="glass-card rounded-2xl p-6 hover:translate-y-[-2px] transition-all duration-300">
              <div className="w-12 h-12 rounded-xl bg-crypto-purple/10 border border-crypto-purple/20 flex items-center justify-center text-crypto-purple mb-4">
                <IconComponent className="w-6 h-6" />
              </div>
              <h3 className="text-lg font-semibold text-crypto-text mb-2">{f.title}</h3>
              <p className="text-sm text-crypto-muted leading-relaxed">{f.desc}</p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
