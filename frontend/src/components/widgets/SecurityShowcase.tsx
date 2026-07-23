import { Key, ShieldAlert, Sliders, CheckCircle2 } from 'lucide-react';

const items = [
  {
    icon: Key,
    title: 'Isolated Key Vaults',
    desc: 'Your exchange API keys are stored in encrypted environment vaults and are never exposed to public prompts or logs.',
  },
  {
    icon: ShieldAlert,
    title: 'Automated Market Shield',
    desc: 'Automatically pauses buy orders during market sell-offs or uncertain price chop to prevent unnecessary losses.',
  },
  {
    icon: Sliders,
    title: 'Strict Risk Limits',
    desc: 'Enforces hard mathematical bounds on position sizes, daily risk caps, and order slippage before execution.',
  },
  {
    icon: CheckCircle2,
    title: 'Verified Execution Rules',
    desc: 'Every trade intent undergoes automated verification checks to ensure compliance with risk rules.',
  },
];

const trustStats = [
  { value: '$200', label: 'Max Per Trade Cap' },
  { value: '0.5%', label: 'Max Slippage Limit' },
  { value: '100%', label: 'Risk Controlled' },
  { value: '41/41', label: 'Safety Tests Passed' },
];

export function SecurityShowcase() {
  return (
    <section id="security" className="max-w-6xl mx-auto px-4">
      <div className="text-center mb-12">
        <div className="inline-flex items-center px-3 py-1 rounded-full text-xs font-medium bg-crypto-green/10 text-crypto-green border border-crypto-green/20 mb-4">
          Capital &amp; Risk Security
        </div>
        <h2 className="text-3xl md:text-4xl font-bold text-crypto-text mb-4">
          Built for Safety &amp; Protection First
        </h2>
        <p className="text-crypto-muted max-w-2xl mx-auto">
          CryptoPulse operates with strict security controls so your automated trading stays safe, disciplined, and within your parameters.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5 mb-12">
        {items.map((item, idx) => {
          const IconComponent = item.icon;
          return (
            <div key={idx} className="glass-card rounded-2xl p-6 hover:translate-y-[-2px] transition-all duration-300">
              <div className="w-12 h-12 rounded-xl bg-crypto-cyan/10 border border-crypto-cyan/20 flex items-center justify-center text-crypto-cyan mb-4">
                <IconComponent className="w-6 h-6" />
              </div>
              <h3 className="text-lg font-semibold text-crypto-text mb-2">{item.title}</h3>
              <p className="text-sm text-crypto-muted leading-relaxed">{item.desc}</p>
            </div>
          );
        })}
      </div>

      <div className="glass-card rounded-2xl p-8">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-8">
          {trustStats.map((s, idx) => (
            <div key={idx} className="text-center">
              <div className="text-2xl md:text-3xl font-bold text-crypto-cyan mb-1">{s.value}</div>
              <div className="text-sm text-crypto-muted">{s.label}</div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
