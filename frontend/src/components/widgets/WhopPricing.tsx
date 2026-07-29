import { CreditCard, Rocket, Zap, Users, Infinity, Shield } from 'lucide-react';

const plans = [
  {
    id: 'free',
    name: 'Free',
    price: '$0',
    interval: 'forever',
    desc: 'Get started with paper trading and explore the platform.',
    features: [
      'Paper trading sandbox',
      '1 strategy (triangular arb)',
      'Real-time market data',
      'Community support',
    ],
    cta: 'Get Started Free',
    href: '/dashboard',
    featured: false,
    icon: Rocket,
  },
  {
    id: 'starter',
    name: 'Starter',
    price: '$19',
    interval: '/month',
    desc: 'Live trading on 1 exchange with full automation.',
    features: [
      'Everything in Free, plus:',
      'Live triangular arbitrage',
      '1 exchange connection (Binance)',
      'Exchange API key integration',
      'Email support',
    ],
    cta: 'Subscribe Now',
    href: 'https://whop.com/checkout/plan_Uins91MUqJUPu',
    featured: false,
    icon: Zap,
  },
  {
    id: 'pro',
    name: 'Pro',
    price: '$49',
    interval: '/month',
    desc: 'Multi-exchange arb with AI-powered derivatives signals.',
    features: [
      'Everything in Starter, plus:',
      'Multi-exchange arbitrage',
      'Derivatives signals (funding rates, OI)',
      'Unlimited strategies',
      'Priority support',
      'AI market analysis agent',
    ],
    cta: 'Subscribe Now',
    href: 'https://whop.com/checkout/plan_XagNioNG78uaJ',
    featured: true,
    icon: Infinity,
  },
];

export function WhopPricingSection() {
  return (
    <section id="pricing" className="max-w-6xl mx-auto px-4 pb-24">
      <div className="text-center mb-12">
        <h2 className="text-3xl md:text-4xl font-bold text-crypto-text mb-4">
          Simple Pricing,<br />
          <span className="gradient-text">No Hidden Fees</span>
        </h2>
        <p className="text-crypto-muted max-w-xl mx-auto">
          Start with free paper trading. Upgrade when you're ready to go live.
          Powered by Whop for secure payments and instant access.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 max-w-5xl mx-auto">
        {plans.map((plan) => {
          const Icon = plan.icon;
          return (
            <div
              key={plan.id}
              className={`relative rounded-2xl p-6 ${
                plan.featured
                  ? 'bg-gradient-to-b from-crypto-purple/20 to-crypto-card border-2 border-crypto-purple/40 shadow-xl shadow-crypto-purple/20'
                  : 'glass-card border border-crypto-border/50'
              }`}
            >
              {plan.featured && (
                <div className="absolute -top-3 left-1/2 -translate-x-1/2 px-4 py-1 rounded-full bg-crypto-purple text-white text-xs font-bold shadow-lg">
                  Most Popular
                </div>
              )}

              <div className="flex items-center gap-3 mb-4">
                <div className={`w-10 h-10 rounded-xl flex items-center justify-center ${
                  plan.featured ? 'bg-crypto-purple text-white' : 'bg-crypto-purple/10 text-crypto-purple'
                }`}>
                  <Icon className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-lg font-bold text-crypto-text">{plan.name}</h3>
                  <p className="text-xs text-crypto-muted">{plan.desc}</p>
                </div>
              </div>

              <div className="mb-6">
                <span className="text-3xl font-bold text-crypto-text">{plan.price}</span>
                <span className="text-crypto-muted text-sm ml-1">{plan.interval}</span>
              </div>

              <ul className="space-y-3 mb-8">
                {plan.features.map((f, i) => (
                  <li key={i} className="flex items-start gap-2 text-sm text-crypto-muted">
                    <CreditCard className="w-4 h-4 text-crypto-green mt-0.5 shrink-0" />
                    <span>{f}</span>
                  </li>
                ))}
              </ul>

              <a
                href={plan.href}
                className={`block text-center py-3 px-4 rounded-xl text-sm font-semibold transition-all duration-200 ${
                  plan.featured
                    ? 'bg-crypto-purple text-white hover:bg-purple-500 shadow-lg shadow-crypto-purple/25'
                    : 'glass-card text-crypto-text hover:bg-crypto-card border border-crypto-border/50'
                }`}
              >
                {plan.cta}
              </a>
            </div>
          );
        })}
      </div>

      <div className="mt-8 text-center">
        <p className="text-xs text-crypto-muted/60 flex items-center justify-center gap-2">
          <Shield className="w-3 h-3" />
          Secure payments powered by Whop &middot; Cancel anytime &middot; 14-day money-back
        </p>
      </div>
    </section>
  );
}