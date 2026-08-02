import React, { useState, useRef } from 'react';
import { ScanSearch, ImagePlus, Camera, Send, X, Loader2 } from 'lucide-react';
import { api, WATCHLIST } from '../../lib/api';
import type { ChartScanResponse } from '../../lib/api';
import { fileToDataUri, captureChart, getClipboardImage, formatScanMeta } from '../../lib/chartCapture';

type Mode = 'live' | 'vision';

export function ChartScanPanel({ coinId }: { coinId: string }) {
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [mode, setMode] = useState<Mode>('live');
  const [result, setResult] = useState<ChartScanResponse | null>(null);
  const [error, setError] = useState('');
  const [pendingImage, setPendingImage] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const coinName = WATCHLIST.find((c) => c.id === coinId)?.name || coinId;

  const runScan = async (payload: { coin?: string; days?: number; image_base64?: string; image_mime?: string }) => {
    if (loading) return;
    setLoading(true);
    setError('');
    setResult(null);
    try {
      const res = await api.scanChart({
        text: question.trim() || undefined,
        ...payload,
      });
      setResult(res);
    } catch (err) {
      setError((err as Error).message || 'Scan failed. Please try again.');
    }
    setLoading(false);
  };

  const handleLiveData = () => {
    setMode('live');
    setPendingImage(null);
    runScan({ coin: coinId, days: 7 });
  };

  const handleFile = async (file: File | undefined) => {
    if (!file) return;
    try {
      setError('');
      setMode('vision');
      const dataUri = await fileToDataUri(file);
      setPendingImage(dataUri);
      const mime = dataUri.split(';')[0].split(':')[1] || 'image/png';
      await runScan({ image_base64: dataUri, image_mime: mime });
    } catch (err) {
      setError((err as Error).message || 'Failed to read image.');
    }
  };

  const handleCapture = async () => {
    const node = document.querySelector('[data-chart-capture]') as HTMLElement | null;
    if (!node) {
      setError('No chart found to capture on this page.');
      return;
    }
    try {
      setError('');
      setMode('vision');
      const dataUri = await captureChart(node, 'cryptopulse-chart.png');
      setPendingImage(dataUri);
      const mime = dataUri.split(';')[0].split(':')[1] || 'image/png';
      await runScan({ image_base64: dataUri, image_mime: mime });
    } catch (err) {
      setError((err as Error).message || 'Failed to capture chart.');
    }
  };

  const handlePaste = (e: React.ClipboardEvent) => {
    const imgPromise = getClipboardImage(e.clipboardData.items);
    if (imgPromise) {
      e.preventDefault();
      setMode('vision');
      setPendingImage('clipboard');
      imgPromise
        .then(async (dataUri) => {
          setPendingImage(dataUri);
          const mime = dataUri.split(';')[0].split(':')[1] || 'image/png';
          await runScan({ image_base64: dataUri, image_mime: mime });
        })
        .catch((err) => {
          setPendingImage(null);
          setError(err.message);
        });
    }
  };

  return (
    <div className="border-t border-crypto-border/30 pt-5 mt-6">
      <div className="flex items-center gap-2 mb-3">
        <ScanSearch className="w-4 h-4 text-crypto-cyan" />
        <h3 className="text-sm font-bold text-crypto-text">AI Chart Analysis</h3>
        <span className="text-[10px] text-crypto-muted font-mono ml-auto">
          {mode === 'live' ? `LIVE DATA · ${coinName}` : 'VISION · SCREENSHOT'}
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-2 mb-3">
        <button
          type="button"
          onClick={handleLiveData}
          disabled={loading}
          className={`px-3 py-1.5 rounded-xl text-xs font-medium border transition-all flex items-center gap-1.5 ${
            mode === 'live'
              ? 'bg-crypto-cyan/20 border-crypto-cyan/40 text-crypto-cyan'
              : 'bg-slate-800/60 border-crypto-border/40 text-crypto-muted hover:text-crypto-text'
          }`}
        >
          <ScanSearch className="w-3.5 h-3.5" />
          Analyze Live Data
        </button>
        <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          disabled={loading}
          className={`px-3 py-1.5 rounded-xl text-xs font-medium border transition-all flex items-center gap-1.5 ${
            mode === 'vision' && !pendingImage
              ? 'bg-crypto-cyan/20 border-crypto-cyan/40 text-crypto-cyan'
              : 'bg-slate-800/60 border-crypto-border/40 text-crypto-muted hover:text-crypto-text'
          }`}
        >
          <ImagePlus className="w-3.5 h-3.5" />
          Scan Screenshot
        </button>
        <button
          type="button"
          onClick={handleCapture}
          disabled={loading}
          className="px-3 py-1.5 rounded-xl text-xs font-medium border border-crypto-border/40 bg-slate-800/60 text-crypto-muted hover:text-crypto-cyan transition-all flex items-center gap-1.5"
        >
          <Camera className="w-3.5 h-3.5" />
          Capture This Chart
        </button>
      </div>

      <input
        type="file"
        accept="image/*"
        ref={fileInputRef}
        className="hidden"
        onChange={(e) => {
          handleFile(e.target.files?.[0]);
          e.target.value = '';
        }}
      />

      {pendingImage && (
        <div className="flex items-center gap-2 mb-3">
          {pendingImage !== 'clipboard' ? (
            <img src={pendingImage} alt="chart to analyze" className="h-16 w-auto rounded-lg border border-crypto-border/50 object-cover" />
          ) : (
            <span className="text-xs text-crypto-muted font-mono">Pasted image attached…</span>
          )}
          <button
            type="button"
            onClick={() => setPendingImage(null)}
            title="Clear attachment"
            className="w-5 h-5 rounded-full bg-red-500/20 text-red-400 flex items-center justify-center hover:bg-red-500/40"
          >
            <X className="w-3 h-3" />
          </button>
        </div>
      )}

      <div className="flex items-center gap-2">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onPaste={handlePaste}
          placeholder={`Ask about ${coinName} or the attached chart…`}
          className="flex-1 px-3 py-2 rounded-xl bg-crypto-bg/60 border border-crypto-border/50 text-crypto-text text-sm placeholder:text-crypto-muted/60 focus:outline-none focus:border-crypto-cyan/50"
        />
        <button
          type="button"
          onClick={() => (mode === 'live' ? handleLiveData() : runScan({ image_base64: pendingImage ?? undefined }))}
          disabled={loading || (mode === 'vision' && !pendingImage)}
          title="Ask with question"
          className="px-3 py-2 rounded-xl bg-crypto-purple text-white hover:bg-purple-500 disabled:opacity-50 disabled:cursor-not-allowed transition-all flex items-center"
        >
          <Send className="w-4 h-4" />
        </button>
      </div>

      {error && <p className="text-xs text-rose-400 mt-3">{error}</p>}

      {loading && (
        <div className="mt-4 p-4 rounded-xl bg-crypto-bg/40 border border-crypto-border/30 flex items-center gap-2 text-crypto-muted text-xs font-mono">
          <Loader2 className="w-4 h-4 animate-spin text-crypto-cyan" />
          Analyzing {mode === 'live' ? `${coinName} price series` : 'chart image'}…
        </div>
      )}

      {result && !loading && (
        <div className="mt-4 p-4 rounded-xl glass-card border border-crypto-cyan/20">
          <p className="text-sm text-crypto-text whitespace-pre-wrap leading-relaxed">{result.reply}</p>
          <div className="mt-3 pt-2 border-t border-white/10 text-[10px] font-mono text-crypto-muted flex items-center justify-between">
            <span>{formatScanMeta(result.provider, result.model_used, result.latency_ms)}</span>
            {result.web_sources && result.web_sources.length > 0 && (
              <span className="text-crypto-cyan">Web RAG · {result.web_sources.length} sources</span>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
