import { useState, useEffect } from 'react';
import { Card } from '../ui/Card';
import { Badge } from '../ui/Badge';
import { Loader2 } from 'lucide-react';

interface RegimeSignal {
  name: string;
  value: number;
  interpretation: string;
  weight: number;
  description: string;
}

interface RegimeData {
  status: string;
  regime: string;
  confidence: number;
  action: string;
  signals: RegimeSignal[];
}

export function MarketSentiment() {
  const [data, setData] = useState<RegimeData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch('/api/v1/regime')
      .then((r) => r.json())
      .then((d) => setData(d))
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <Card bordered>
        <div className="flex items-center justify-center py-6">
          <Loader2 className="w-5 h-5 animate-spin text-crypto-purple" />
        </div>
      </Card>
    );
  }

  if (!data) {
    return (
      <Card bordered>
        <h2 className="text-lg font-semibold text-crypto-text mb-2">Market Sentiment</h2>
        <p className="text-sm text-crypto-muted">Sentiment data unavailable</p>
      </Card>
    );
  }

  const isSimulated = data.status === 'SUCCESS_SIMULATED';
  const regime = data.regime || 'neutral';
  const confidence = data.confidence || 0;
  const action = data.action || 'neutral';
  const signals = Array.isArray(data.signals) ? data.signals : [];
  const fearGreed = signals.find((s) => s.name?.toLowerCase().includes('fear & greed'))?.value ?? 65;
  const btcDom = signals.find((s) => s.name?.toLowerCase().includes('dominance'))?.value ?? 58.2;

  const badgeVariant = regime === 'bull' ? 'success' : regime === 'bear' ? 'danger' : 'info';
  const actionLabel = action === 'long_bias' ? 'Long Bias' : action === 'short_bias' ? 'Short Bias' : 'Neutral';

  return (
    <Card bordered>
      <h2 className="text-lg font-semibold text-crypto-text mb-2">Market Sentiment</h2>
      <p className="text-sm text-crypto-muted mb-4">
        {isSimulated ? 'Estimated from on-chain data' : 'Real-time AI Regime Engine'}
      </p>
      <div className="flex items-center gap-3">
        <Badge variant={badgeVariant as any}>
          {regime.charAt(0).toUpperCase() + regime.slice(1)}
        </Badge>
        <span className="text-sm text-crypto-muted">{confidence}% confidence</span>
      </div>
      <div className="mt-4 space-y-3">
        <div className="flex items-center justify-between text-sm">
          <span className="text-crypto-muted">Fear & Greed Index</span>
          <span className="text-crypto-text font-mono">{fearGreed}</span>
        </div>
        <div className="flex items-center justify-between text-sm">
          <span className="text-crypto-muted">BTC Dominance</span>
          <span className="text-crypto-text font-mono">{btcDom}%</span>
        </div>
        <div className="flex items-center justify-between text-sm">
          <span className="text-crypto-muted">Current Stance</span>
          <Badge variant={action === 'long_bias' ? 'success' : action === 'short_bias' ? 'danger' : 'info'}>
            {actionLabel}
          </Badge>
        </div>
      </div>
      {!isSimulated && (
        <div className="mt-3 text-[10px] text-crypto-muted/50 text-right font-mono">
          live via Regime API
        </div>
      )}
    </Card>
  );
}
