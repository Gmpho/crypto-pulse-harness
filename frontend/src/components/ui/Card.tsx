import { cn } from '../../lib/utils';

interface CardProps {
  className?: string;
  children: React.ReactNode;
  hover?: boolean;
  bordered?: boolean;
}

export function Card({ className, children, hover = true, bordered = false }: CardProps) {
  return (
    <div
      className={cn(
        bordered ? 'gradient-border' : 'glass-card',
        'rounded-2xl p-6 transition-all duration-300',
        hover && 'hover:translate-y-[-2px]',
        className,
      )}
    >
      {children}
    </div>
  );
}

export function CardIcon({ className, children }: { className?: string; children: React.ReactNode }) {
  return (
    <div className={cn('w-12 h-12 rounded-xl flex items-center justify-center text-lg mb-4', className)}>
      {children}
    </div>
  );
}

export function CardTitle({ className, children }: { className?: string; children: React.ReactNode }) {
  return <h3 className={cn('text-lg font-semibold text-crypto-text mb-2', className)}>{children}</h3>;
}

export function CardDescription({ className, children }: { className?: string; children: React.ReactNode }) {
  return <p className={cn('text-sm text-crypto-muted leading-relaxed', className)}>{children}</p>;
}
