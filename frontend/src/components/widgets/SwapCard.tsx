import { useState, useEffect } from 'react';
import { ArrowDownUp } from 'lucide-react';

export function SwapCard() {
  const [fromCoin, setFromCoin] = useState('USDT');
  const [toCoin, setToCoin] = useState('BTC');
  const [fromAmount, setFromAmount] = useState(100);
  const [toAmount, setToAmount] = useState(0);
  const [prices, setPrices] = useState<Record<string, number>>({});
  const [slippage, setSlippage] = useState(0.5);
  const [showConfirm, setShowConfirm] = useState(false);
  const [swapDone, setSwapDone] = useState(false);

  const handlePreview = () => setShowConfirm(true);

  const handleConfirmSwap = () => {
    setShowConfirm(false);
    setSwapDone(true);
    setTimeout(() => setSwapDone(false), 4000);
  };

  useEffect(() => {
    fetch('/api/v1/market/prices?coins=bitcoin,ethereum,solana')
      .then(r => r.json())
      .then(data => {
        const map: Record<string, number> = { USDT: 1 };
        if (data.coins) {
          if (data.coins.bitcoin) map['BTC'] = data.coins.bitcoin.price_usd;
          if (data.coins.ethereum) map['ETH'] = data.coins.ethereum.price_usd;
          if (data.coins.solana) map['SOL'] = data.coins.solana.price_usd;
        }
        setPrices(map);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    const fromPrice = prices[fromCoin] || 0;
    const toPrice = prices[toCoin] || 0;
    if (fromPrice > 0 && toPrice > 0) {
      const raw = (fromAmount * fromPrice) / toPrice;
      const adjusted = raw * (1 - slippage / 100);
      setToAmount(adjusted);
    }
  }, [fromAmount, fromCoin, toCoin, prices, slippage]);

  const swapPair = () => {
    setFromCoin(toCoin);
    setToCoin(fromCoin);
  };

  const coins = ['USDT', 'BTC', 'ETH', 'SOL'];

  return (
    <div className="glass-card rounded-2xl p-6 border border-crypto-cyan/20">
      <div className="flex items-center gap-2 mb-4">
        <ArrowDownUp className="w-4 h-4 text-crypto-cyan" />
        <h3 className="text-lg font-bold text-crypto-text">Quick Swap</h3>
      </div>

      <div className="space-y-3">
        <div className="p-4 rounded-xl bg-crypto-bg/40 border border-crypto-border/30">
          <div className="flex items-center justify-between mb-2">
            <span className="text-[10px] font-semibold text-crypto-muted uppercase">You Pay</span>
            <span className="text-[10px] text-crypto-muted font-mono">
              ${fromCoin !== 'USDT' ? (fromAmount * (prices[fromCoin] || 0)).toFixed(2) : fromAmount.toFixed(2)} USD
            </span>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="number"
              value={fromAmount}
              onChange={(e) => setFromAmount(parseFloat(e.target.value) || 0)}
              className="flex-1 bg-transparent text-2xl font-bold font-mono text-crypto-text focus:outline-none"
            />
            <select
              value={fromCoin}
              onChange={(e) => setFromCoin(e.target.value)}
              className="px-3 py-1.5 rounded-lg bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono"
            >
              {coins.map(c => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
        </div>

        <div className="flex justify-center -my-2 relative z-10">
          <button
            onClick={swapPair}
            className="p-2 rounded-full bg-crypto-bg border border-crypto-border/50 hover:border-crypto-cyan/50 text-crypto-muted hover:text-crypto-cyan transition-all"
          >
            <ArrowDownUp className="w-4 h-4" />
          </button>
        </div>

        <div className="p-4 rounded-xl bg-crypto-bg/40 border border-crypto-border/30">
          <div className="flex items-center justify-between mb-2">
            <span className="text-[10px] font-semibold text-crypto-muted uppercase">You Receive</span>
            <span className="text-[10px] text-crypto-muted font-mono">
              ${(toAmount * (prices[toCoin] || 0)).toFixed(2)} USD
            </span>
          </div>
          <div className="flex items-center gap-2">
            <span className="flex-1 text-2xl font-bold font-mono text-crypto-cyan">
              {toAmount.toFixed(6)}
            </span>
            <select
              value={toCoin}
              onChange={(e) => setToCoin(e.target.value)}
              className="px-3 py-1.5 rounded-lg bg-crypto-bg border border-crypto-border/50 text-crypto-text text-sm font-mono"
            >
              {coins.map(c => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
        </div>

        <div className="p-3 rounded-xl bg-crypto-bg/30 border border-crypto-border/20">
          <div className="flex items-center justify-between text-[10px] font-mono text-crypto-muted">
            <span>Est. Rate</span>
            <span>1 {fromCoin} = {(toAmount / fromAmount).toFixed(8)} {toCoin}</span>
          </div>
          <div className="flex items-center justify-between text-[10px] font-mono text-crypto-muted mt-1">
            <span>Slippage</span>
            <select
              value={slippage}
              onChange={(e) => setSlippage(parseFloat(e.target.value))}
              className="bg-transparent text-crypto-text focus:outline-none"
            >
              <option value={0.1}>0.1%</option>
              <option value={0.5}>0.5%</option>
              <option value={1}>1.0%</option>
              <option value={2}>2.0%</option>
            </select>
          </div>
          <div className="flex items-center justify-between text-[10px] font-mono text-crypto-muted mt-1">
            <span>Network Fee</span>
            <span className="text-crypto-gold">Est. $0.50 - $2.00</span>
          </div>
        </div>

        <button
          onClick={handlePreview}
          className="w-full py-3 rounded-xl bg-gradient-to-r from-crypto-cyan to-crypto-purple text-white text-sm font-bold hover:opacity-90 transition-opacity shadow-lg shadow-crypto-cyan/20"
        >
          Preview Swap
        </button>

        {swapDone && (
          <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs font-medium text-center">
            Swap submitted! {fromAmount} {fromCoin} → {toAmount.toFixed(6)} {toCoin}
          </div>
        )}
      </div>

      {/* Confirmation Modal */}
      {showConfirm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={() => setShowConfirm(false)}>
          <div className="bg-slate-900 border border-crypto-border/50 rounded-2xl p-6 max-w-sm w-full mx-4 shadow-2xl" onClick={(e) => e.stopPropagation()}>
            <h3 className="text-lg font-bold text-crypto-text mb-4">Confirm Swap</h3>
            <div className="space-y-3 text-sm font-mono">
              <div className="flex justify-between">
                <span className="text-crypto-muted">You Pay</span>
                <span className="text-crypto-text font-bold">{fromAmount} {fromCoin}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-crypto-muted">You Receive</span>
                <span className="text-crypto-cyan font-bold">{toAmount.toFixed(6)} {toCoin}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-crypto-muted">Rate</span>
                <span className="text-crypto-text">1 {fromCoin} = {(toAmount / fromAmount).toFixed(8)} {toCoin}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-crypto-muted">Slippage</span>
                <span className="text-crypto-text">{slippage}%</span>
              </div>
            </div>
            <div className="flex gap-3 mt-6">
              <button
                onClick={() => setShowConfirm(false)}
                className="flex-1 py-2.5 rounded-xl border border-crypto-border/50 text-crypto-muted text-sm font-medium hover:bg-crypto-bg transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={handleConfirmSwap}
                className="flex-1 py-2.5 rounded-xl bg-gradient-to-r from-crypto-cyan to-crypto-purple text-white text-sm font-bold hover:opacity-90 transition-opacity"
              >
                Confirm Swap
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
