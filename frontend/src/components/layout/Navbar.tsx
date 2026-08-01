import { useState } from 'react';
import { Menu, X, LayoutDashboard, Shield, Cpu, Sparkles, Home, ChevronRight, ArrowLeftRight, Layers, Bot, BarChart3, FlaskConical } from 'lucide-react';
import { ThemeToggle } from './ThemeToggle';

export function Navbar() {
  const [isOpen, setIsOpen] = useState(false);

  const toggleMenu = () => setIsOpen(!isOpen);

  return (
    <header className="fixed top-0 left-0 right-0 z-50 border-b border-crypto-border/50 bg-crypto-bg/80 backdrop-blur-md">
      <nav className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        {/* Brand Logo */}
        <a href="/" className="flex items-center gap-2.5 group">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-crypto-purple to-crypto-cyan p-[1px] shadow-lg shadow-crypto-purple/20">
            <div className="w-full h-full bg-crypto-bg rounded-[11px] flex items-center justify-center text-white font-bold font-mono text-base group-hover:bg-transparent transition-colors">
              P
            </div>
          </div>
          <span className="text-lg font-bold text-crypto-text tracking-tight">
            Crypto<span className="text-crypto-purple">Pulse</span>
            <span className="ml-2 px-2 py-0.5 text-[10px] font-mono font-semibold rounded-md bg-crypto-purple/20 text-crypto-purple border border-crypto-purple/30">
              AI 2026
            </span>
          </span>
        </a>

        {/* Desktop Navigation Links */}
        <div className="hidden md:flex items-center gap-7">
          <a href="/" className="text-sm font-medium text-crypto-muted hover:text-crypto-text transition-colors flex items-center gap-1.5">
            <Home className="w-4 h-4 text-crypto-purple" />
            <span>Home</span>
          </a>
          <a href="/#features" className="text-sm font-medium text-crypto-muted hover:text-crypto-text transition-colors flex items-center gap-1.5">
            <Cpu className="w-4 h-4 text-crypto-cyan" />
            <span>Architecture</span>
          </a>
          <a href="/dashboard" className="text-sm font-medium text-crypto-muted hover:text-crypto-text transition-colors flex items-center gap-1.5">
            <LayoutDashboard className="w-4 h-4 text-crypto-gold" />
            <span>Dashboard</span>
          </a>
          <a href="/arbitrage" className="text-sm font-medium text-crypto-muted hover:text-crypto-text transition-colors flex items-center gap-1.5">
            <ArrowLeftRight className="w-4 h-4 text-crypto-cyan" />
            <span>Arbitrage</span>
          </a>
          <a href="/assistant" className="text-sm font-medium text-crypto-muted hover:text-crypto-text transition-colors flex items-center gap-1.5">
            <Bot className="w-4 h-4 text-crypto-purple" />
            <span>AI Assistant</span>
          </a>
          <a href="/strategies" className="text-sm font-medium text-crypto-muted hover:text-crypto-text transition-colors flex items-center gap-1.5">
            <Layers className="w-4 h-4 text-emerald-400" />
            <span>Strategies</span>
          </a>
          <a href="/charts" className="text-sm font-medium text-crypto-muted hover:text-crypto-text transition-colors flex items-center gap-1.5">
            <BarChart3 className="w-4 h-4 text-crypto-cyan" />
            <span>Charts</span>
          </a>
          <a href="/lab" className="text-sm font-medium text-crypto-muted hover:text-crypto-text transition-colors flex items-center gap-1.5">
            <FlaskConical className="w-4 h-4 text-crypto-purple" />
            <span>Paper Lab</span>
          </a>
          <a href="/#security" className="text-sm font-medium text-crypto-muted hover:text-crypto-text transition-colors flex items-center gap-1.5">
            <Shield className="w-4 h-4 text-crypto-green" />
            <span>Security</span>
          </a>
        </div>

        {/* Right CTA + Mobile Toggle */}
        <div className="flex items-center gap-3">
          <ThemeToggle />

          <a
            href="/dashboard"
            className="hidden sm:inline-flex items-center gap-2 px-4 py-2 text-sm font-semibold rounded-xl bg-crypto-purple text-white hover:bg-purple-500 transition-all duration-200 shadow-lg shadow-crypto-purple/25"
          >
            <Sparkles className="w-4 h-4" />
            <span>Open Cockpit</span>
          </a>

          {/* Hamburger Menu Toggle Button */}
          <button
            onClick={toggleMenu}
            aria-label="Toggle navigation menu"
            className="md:hidden p-2 rounded-xl border border-crypto-border/60 bg-crypto-card/60 text-crypto-text hover:bg-crypto-card focus:outline-none transition-colors"
          >
            {isOpen ? <X className="w-6 h-6 text-crypto-purple" /> : <Menu className="w-6 h-6 text-crypto-text" />}
          </button>
        </div>
      </nav>

      {/* Mobile Drawer Dropdown */}
      {isOpen && (
        <div className="md:hidden border-t border-crypto-border/50 bg-crypto-bg/95 backdrop-blur-xl px-4 pt-3 pb-6 space-y-2 animate-in slide-in-from-top-2 duration-200">
          <a
            href="/"
            onClick={() => setIsOpen(false)}
            className="flex items-center justify-between px-4 py-3 rounded-xl hover:bg-crypto-card/80 text-crypto-text text-sm font-medium transition-colors"
          >
            <div className="flex items-center gap-3">
              <Home className="w-5 h-5 text-crypto-purple" />
              <span>Home</span>
            </div>
            <ChevronRight className="w-4 h-4 text-crypto-muted" />
          </a>

          <a
            href="/dashboard"
            onClick={() => setIsOpen(false)}
            className="flex items-center justify-between px-4 py-3 rounded-xl hover:bg-crypto-card/80 text-crypto-text text-sm font-medium transition-colors"
          >
            <div className="flex items-center gap-3">
              <LayoutDashboard className="w-5 h-5 text-crypto-gold" />
              <span>Dashboard</span>
            </div>
            <ChevronRight className="w-4 h-4 text-crypto-muted" />
          </a>

          <a
            href="/arbitrage"
            onClick={() => setIsOpen(false)}
            className="flex items-center justify-between px-4 py-3 rounded-xl hover:bg-crypto-card/80 text-crypto-text text-sm font-medium transition-colors"
          >
            <div className="flex items-center gap-3">
              <ArrowLeftRight className="w-5 h-5 text-crypto-cyan" />
              <span>Arbitrage Engine</span>
            </div>
            <ChevronRight className="w-4 h-4 text-crypto-muted" />
          </a>

          <a
            href="/strategies"
            onClick={() => setIsOpen(false)}
            className="flex items-center justify-between px-4 py-3 rounded-xl hover:bg-crypto-card/80 text-crypto-text text-sm font-medium transition-colors"
          >
            <div className="flex items-center gap-3">
              <Layers className="w-5 h-5 text-emerald-400" />
              <span>Trading Strategies</span>
            </div>
            <ChevronRight className="w-4 h-4 text-crypto-muted" />
          </a>

          <a
            href="/assistant"
            onClick={() => setIsOpen(false)}
            className="flex items-center justify-between px-4 py-3 rounded-xl hover:bg-crypto-card/80 text-crypto-text text-sm font-medium transition-colors"
          >
            <div className="flex items-center gap-3">
              <Bot className="w-5 h-5 text-crypto-purple" />
              <span>AI Assistant</span>
            </div>
            <ChevronRight className="w-4 h-4 text-crypto-muted" />
          </a>

          <a
            href="/charts"
            onClick={() => setIsOpen(false)}
            className="flex items-center justify-between px-4 py-3 rounded-xl hover:bg-crypto-card/80 text-crypto-text text-sm font-medium transition-colors"
          >
            <div className="flex items-center gap-3">
              <BarChart3 className="w-5 h-5 text-crypto-cyan" />
              <span>Charts</span>
            </div>
            <ChevronRight className="w-4 h-4 text-crypto-muted" />
          </a>

          <a
            href="/lab"
            onClick={() => setIsOpen(false)}
            className="flex items-center justify-between px-4 py-3 rounded-xl hover:bg-crypto-card/80 text-crypto-text text-sm font-medium transition-colors"
          >
            <div className="flex items-center gap-3">
              <FlaskConical className="w-5 h-5 text-crypto-purple" />
              <span>Paper Lab</span>
            </div>
            <ChevronRight className="w-4 h-4 text-crypto-muted" />
          </a>

          <a
            href="/#security"
            onClick={() => setIsOpen(false)}
            className="flex items-center justify-between px-4 py-3 rounded-xl hover:bg-crypto-card/80 text-crypto-text text-sm font-medium transition-colors"
          >
            <div className="flex items-center gap-3">
              <Shield className="w-5 h-5 text-crypto-green" />
              <span>Security Invariants</span>
            </div>
            <ChevronRight className="w-4 h-4 text-crypto-muted" />
          </a>

          <div className="pt-2">
            <a
              href="/dashboard"
              onClick={() => setIsOpen(false)}
              className="flex items-center justify-center gap-2 w-full py-3 px-4 rounded-xl bg-crypto-purple text-white font-semibold text-sm shadow-lg shadow-crypto-purple/20"
            >
              <Sparkles className="w-4 h-4" />
              <span>Launch Dashboard Cockpit</span>
            </a>
          </div>
        </div>
      )}
    </header>
  );
}
