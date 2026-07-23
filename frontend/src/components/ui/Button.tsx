import { cn } from '../../lib/utils';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'outline';
  size?: 'sm' | 'md' | 'lg';
}

export function Button({ variant = 'primary', size = 'md', className, children, ...props }: ButtonProps) {
  const base = 'inline-flex items-center justify-center font-semibold rounded-xl transition-all duration-200 cursor-pointer';
  const variants: Record<string, string> = {
    primary: 'bg-crypto-purple hover:bg-purple-500 text-white shadow-lg shadow-crypto-purple/25',
    secondary: 'glass-card text-crypto-text hover:bg-crypto-card',
    ghost: 'text-crypto-muted hover:text-crypto-text hover:bg-white/5',
    outline: 'border border-crypto-border text-crypto-text hover:border-crypto-purple hover:text-crypto-purple bg-transparent',
  };
  const sizes: Record<string, string> = {
    sm: 'px-4 py-2 text-sm',
    md: 'px-6 py-3 text-sm',
    lg: 'px-8 py-4 text-base',
  };
  return (
    <button className={cn(base, variants[variant], sizes[size], className)} {...props}>
      {children}
    </button>
  );
}
