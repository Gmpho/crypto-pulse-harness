const stats = [
  { value: '24/7', label: 'Automated Trading Engine', sub: 'Continuous Market Watch' },
  { value: '< 200ms', label: 'Market Data Sync', sub: 'Real-time Feed Latency' },
  { value: '0.5%', label: 'Max Slippage Cap', sub: 'Strict Price Protection' },
  { value: '100%', label: 'Risk Verified', sub: 'Automated Capital Guards' },
];

export function StatsBar() {
  return (
    <section className="max-w-5xl mx-auto px-4">
      <div className="glass-card rounded-2xl p-8">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-8">
          {stats.map((stat, idx) => (
            <div key={idx} className="text-center">
              <div className="text-3xl md:text-4xl font-bold gradient-text mb-1">{stat.value}</div>
              <div className="text-sm text-crypto-muted">{stat.label}</div>
              {stat.sub && <div className="text-xs text-crypto-muted/60 mt-0.5">{stat.sub}</div>}
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
