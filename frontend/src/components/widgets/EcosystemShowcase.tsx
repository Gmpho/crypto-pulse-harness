import { TrendingUp, BarChart2, Globe, Layers } from 'lucide-react';

const integrations = [
  {
    name: 'Binance',
    icon: TrendingUp,
    desc: 'Real-time order execution & spot pricing',
  },
  {
    name: 'CoinGecko',
    icon: BarChart2,
    desc: 'Comprehensive market snapshots & volume data',
  },
  {
    name: 'GetRegime',
    icon: Globe,
    desc: 'Macro market trend & sentiment classification',
  },
  {
    name: 'CoinGlass',
    icon: Layers,
    desc: 'Funding rates & liquidation data feeds',
  },
];

export function EcosystemShowcase() {
  return (
    <section className="max-w-6xl mx-auto px-4">
      <div className="text-center mb-10">
        <h2 className="text-3xl md:text-4xl font-bold text-crypto-text mb-4">
          Powered by Trusted Market Data
        </h2>
        <p className="text-crypto-muted max-w-2xl mx-auto">
          Connected to industry-standard data feeds to supply real-time market signals for intelligent automated decisions.
        </p>
      </div>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {integrations.map((w, idx) => {
          const IconComponent = w.icon;
          return (
            <div key={idx} className="glass-card rounded-2xl p-5 text-center hover:translate-y-[-2px] transition-all duration-300">
              <div className="w-12 h-12 rounded-xl bg-crypto-purple/10 border border-crypto-purple/20 flex items-center justify-center text-crypto-purple mx-auto mb-3">
                <IconComponent className="w-6 h-6" />
              </div>
              <h3 className="text-sm font-semibold text-crypto-text mb-1">{w.name}</h3>
              <p className="text-xs text-crypto-muted">{w.desc}</p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
