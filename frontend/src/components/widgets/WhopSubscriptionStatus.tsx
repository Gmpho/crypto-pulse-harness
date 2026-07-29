import { useState, useEffect } from 'react';
import { CreditCard, CheckCircle, AlertTriangle, Loader2, Settings2 } from 'lucide-react';

const WHOP_USER_KEY = 'whop_user_id';
const DEV_TIER_KEY = 'dev_tier_override';

type Tier = 'free' | 'starter' | 'pro';

export function WhopSubscriptionStatus() {
  const [membership, setMembership] = useState<{ status: string; tier: string | null } | null>(null);
  const [loading, setLoading] = useState(true);
  const [showDev, setShowDev] = useState(false);

  const setDevTier = (tier: Tier) => {
    localStorage.setItem(DEV_TIER_KEY, tier);
    if (tier === 'free') {
      localStorage.removeItem(WHOP_USER_KEY);
      setMembership({ status: 'inactive', tier: null });
    } else {
      localStorage.setItem(WHOP_USER_KEY, 'dev_user');
      setMembership({ status: 'active', tier });
    }
    setShowDev(false);
  };

  useEffect(() => {
    const devOverride = localStorage.getItem(DEV_TIER_KEY) as Tier | null;
    if (devOverride === 'starter' || devOverride === 'pro') {
      setMembership({ status: 'active', tier: devOverride });
      setLoading(false);
      return;
    }
    if (devOverride === 'free') {
      setMembership({ status: 'inactive', tier: null });
      setLoading(false);
      return;
    }

    const userId = localStorage.getItem(WHOP_USER_KEY) || '';
    if (!userId) {
      setLoading(false);
      return;
    }
    fetch(`/api/v1/whop/membership/me?user_id=${userId}`)
      .then((r) => r.json())
      .then((data) => setMembership(data))
      .catch(() => setMembership({ status: 'inactive', tier: null }))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="glass-card rounded-2xl p-4 border border-crypto-border/50">
        <div className="flex items-center gap-3">
          <Loader2 className="w-5 h-5 animate-spin text-crypto-muted" />
          <span className="text-sm text-crypto-muted">Checking subscription...</span>
        </div>
      </div>
    );
  }

  const userId = typeof window !== 'undefined' ? localStorage.getItem(WHOP_USER_KEY) : '';
  const isActive = membership?.status === 'active' && membership?.tier;

  return (
    <div className={`glass-card rounded-2xl p-4 border ${isActive ? 'border-emerald-500/20' : 'border-crypto-border/50'}`}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${isActive ? 'bg-emerald-500/10 text-emerald-400' : 'bg-amber-500/10 text-amber-400'}`}>
            {isActive ? <CheckCircle className="w-5 h-5" /> : <AlertTriangle className="w-5 h-5" />}
          </div>
          <div>
            <p className="text-sm font-semibold text-crypto-text capitalize">
              {isActive ? `${membership.tier} Plan` : 'Free Plan'}
            </p>
            <p className="text-xs text-crypto-muted">
              {isActive ? 'Active subscription' : (userId ? 'Trial or subscription expired' : 'Upgrade for live trading')}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {isActive ? (
            <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              Active
            </span>
          ) : (
            <a
              href="/#pricing"
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-crypto-purple text-white text-xs font-semibold hover:bg-purple-500 transition-colors"
            >
              <CreditCard className="w-3 h-3" />
              Upgrade
            </a>
          )}
          <button
            onClick={() => setShowDev(!showDev)}
            className="p-1.5 rounded-lg text-crypto-muted hover:text-crypto-text hover:bg-crypto-bg transition-colors"
            title="Dev: override tier"
          >
            <Settings2 className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
      {showDev && (
        <div className="mt-3 pt-3 border-t border-crypto-border/30">
          <p className="text-[10px] text-crypto-muted mb-2 font-mono">Dev: Simulate Tier</p>
          <div className="flex gap-2">
            {(['free', 'starter', 'pro'] as Tier[]).map((t) => {
              const active = t === (isActive ? membership?.tier : 'free') || (!isActive && t === 'free');
              return (
                <button
                  key={t}
                  onClick={() => setDevTier(t)}
                  className={`flex-1 px-2 py-1 rounded text-[10px] font-semibold uppercase transition-colors ${
                    active
                      ? 'bg-crypto-purple text-white'
                      : 'bg-crypto-bg text-crypto-muted hover:text-crypto-text border border-crypto-border/30'
                  }`}
                >
                  {t}
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
