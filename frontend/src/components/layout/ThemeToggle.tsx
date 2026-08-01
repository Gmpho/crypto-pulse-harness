import { useEffect, useState } from 'react';
import { Sun, Moon } from 'lucide-react';

export function ThemeToggle() {
  const [isDark, setIsDark] = useState(true);

  useEffect(() => {
    setIsDark(document.documentElement.classList.contains('dark'));
  }, []);

  const toggle = () => {
    const next = !isDark;
    setIsDark(next);
    document.documentElement.classList.toggle('dark', next);
    try {
      localStorage.setItem('crypto-theme', next ? 'dark' : 'light');
    } catch {
      /* ignore storage errors */
    }
  };

  return (
    <button
      onClick={toggle}
      aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
      title={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
      className="p-2 rounded-xl border border-crypto-border/60 bg-crypto-card/60 text-crypto-text hover:bg-crypto-card transition-colors"
    >
      {isDark ? <Sun className="w-5 h-5 text-crypto-gold" /> : <Moon className="w-5 h-5 text-crypto-purple" />}
    </button>
  );
}
