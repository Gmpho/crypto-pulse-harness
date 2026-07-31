import { useState, useEffect, useRef } from 'react';
import { ListOrdered, AlertCircle, TrendingUp, Clock, Activity } from 'lucide-react';
import { api, type QueueStatus } from '../../lib/api';

export function CommandQueueMonitor() {
  const [data, setData] = useState<QueueStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const eventsListRef = useRef<HTMLDivElement>(null);

  const fetchStatus = async () => {
    try {
      const d = await api.commandQueue();
      setData(d);
    } catch {
      setData(null);
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchStatus();
    const interval = setInterval(fetchStatus, 5000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    if (eventsListRef.current) {
      eventsListRef.current.scrollTop = eventsListRef.current.scrollHeight;
    }
  }, [data?.recent_events]);

  const totalDepth = (data?.critical_depth || 0) + (data?.trading_depth || 0) + (data?.routine_depth || 0);
  const maxDepth = Math.max(data?.critical_depth || 0, data?.trading_depth || 0, data?.routine_depth || 0, 1);

  return (
    <div className="glass-card rounded-2xl p-5 border border-crypto-purple/20">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <ListOrdered className="w-5 h-5 text-crypto-purple" />
          <h3 className="text-lg font-bold text-crypto-text">Command Queue</h3>
        </div>
        <div className="flex items-center gap-1.5 text-xs text-crypto-muted">
          <span className={`w-2 h-2 rounded-full ${loading ? 'bg-crypto-gold' : 'bg-crypto-green'} animate-pulse`} />
          <span className="font-mono">{data?.total_completed || 0} done</span>
        </div>
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-24">
          <Activity className="w-5 h-5 animate-spin text-crypto-muted" />
        </div>
      ) : !data ? (
        <p className="text-sm text-crypto-muted">Queue unavailable</p>
      ) : (
        <>
          <div className="space-y-2 mb-4">
            {[
              { label: 'Critical', key: 'critical_depth' as const, color: 'bg-crypto-red', icon: AlertCircle },
              { label: 'Trading', key: 'trading_depth' as const, color: 'bg-crypto-gold', icon: TrendingUp },
              { label: 'Routine', key: 'routine_depth' as const, color: 'bg-crypto-cyan', icon: Clock },
            ].map(({ label, key, color, icon: Icon }) => {
              const val = data[key];
              return (
                <div key={key} className="flex items-center gap-3">
                  <Icon className="w-3.5 h-3.5 text-crypto-muted shrink-0" />
                  <span className="text-xs text-crypto-muted w-16">{label}</span>
                  <div className="flex-1 h-2 rounded-full bg-crypto-bg/60 overflow-hidden">
                    <div className={`h-full rounded-full transition-all duration-500 ${color}`} style={{ width: `${(val / maxDepth) * 100}%` }} />
                  </div>
                  <span className="text-xs font-mono text-crypto-text w-6 text-right">{val}</span>
                </div>
              );
            })}
          </div>

          <div>
            <div className="text-[10px] text-crypto-muted uppercase font-mono mb-2">Recent Events</div>
            <div className="max-h-28 overflow-y-auto space-y-1" ref={eventsListRef}>
              {data.recent_events.length === 0 ? (
                <p className="text-xs text-crypto-muted italic">No events yet</p>
              ) : (
                data.recent_events.map((evt, i) => (
                  <div key={i} className="flex items-center gap-2 p-1.5 rounded-lg bg-crypto-bg/30 text-xs">
                    <span className="w-1.5 h-1.5 rounded-full bg-crypto-purple/60 shrink-0" />
                    <span className="font-mono text-crypto-text truncate">{evt.event_type}</span>
                  </div>
                ))
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
