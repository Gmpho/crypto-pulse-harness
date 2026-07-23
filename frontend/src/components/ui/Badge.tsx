import { cn } from '../../lib/utils';

interface BadgeProps {
  variant?: 'default' | 'success' | 'danger' | 'warning' | 'info';
  className?: string;
  children: React.ReactNode;
}

export function Badge({ variant = 'default', className, children }: BadgeProps) {
  const variants: Record<string, string> = {
    default: 'bg-crypto-card text-crypto-muted',
    success: 'bg-crypto-green/10 text-crypto-green border border-crypto-green/20',
    danger: 'bg-crypto-red/10 text-crypto-red border border-crypto-red/20',
    warning: 'bg-crypto-gold/10 text-crypto-gold border border-crypto-gold/20',
    info: 'bg-crypto-cyan/10 text-crypto-cyan border border-crypto-cyan/20',
  };
  return (
    <span className={cn('inline-flex items-center px-3 py-1 rounded-full text-xs font-medium', variants[variant], className)}>
      {children}
    </span>
  );
}
