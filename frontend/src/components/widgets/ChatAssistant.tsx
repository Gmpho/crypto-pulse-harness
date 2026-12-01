import React, { useState, useEffect, useRef } from 'react';
import { Bot, Send, Sparkles, User, RefreshCw, Trash2, Globe, Paperclip, Camera, X, ImagePlus } from 'lucide-react';
import { fileToDataUri, getClipboardImage, captureChart } from '../../lib/chartCapture';
import { apiFetch } from '../../lib/api';

interface ChatMessage {
  sender: 'user' | 'assistant';
  text: string;
  provider?: string;
  image?: string;
}

const INITIAL_MESSAGES: ChatMessage[] = [
  {
    sender: 'assistant',
    text: 'Hello! I am your CryptoPulse AI Agent. Ask me about current market regimes, token technicals, live web news, or strategy execution.',
    provider: 'groq',
  },
];

/**
 * Formats markdown text into clean HTML elements, removing raw symbols like '## **'
 * while preserving emojis, bolding, headings, lists, and inline code.
 */
function FormattedText({ text }: { text: string }) {
  if (!text) return null;

  // Split lines
  const lines = text.split('\n');

  return (
    <div className="space-y-1.5 text-sm leading-relaxed">
      {lines.map((line, idx) => {
        const trimmed = line.trim();
        if (!trimmed) return <div key={idx} className="h-1" />;

        // Clean out combined '## **' or '### **' prefixes
        let cleanLine = trimmed
          .replace(/^#{1,6}\s*\*\*/, '')
          .replace(/\*\*\s*$/, '')
          .replace(/^#{1,6}\s*/, '');

        const isHeading = trimmed.startsWith('#');
        const isBullet = trimmed.startsWith('* ') || trimmed.startsWith('- ') || trimmed.startsWith('• ');

        if (isBullet) {
          cleanLine = cleanLine.replace(/^[*•-]\s*/, '');
        }

        // Helper to parse inline bolding **word**
        const parts = cleanLine.split(/(\*\*.*?\*\*)/g);
        const renderedParts = parts.map((part, pIdx) => {
          if (part.startsWith('**') && part.endsWith('**')) {
            return (
              <strong key={pIdx} className="font-bold text-crypto-text">
                {part.slice(2, -2)}
              </strong>
            );
          }
          return part;
        });

        if (isHeading) {
          return (
            <h4 key={idx} className="font-bold text-crypto-purple text-base mt-2 mb-1 flex items-center gap-1">
              {renderedParts}
            </h4>
          );
        }

        if (isBullet) {
          return (
            <div key={idx} className="flex items-start gap-2 pl-2">
              <span className="text-crypto-cyan font-bold">•</span>
              <div className="flex-1">{renderedParts}</div>
            </div>
          );
        }

        return <p key={idx}>{renderedParts}</p>;
      })}
    </div>
  );
}

export function ChatAssistant() {
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [webSearchEnabled, setWebSearchEnabled] = useState(true);
  const [imageData, setImageData] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState('');
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [messages, setMessages] = useState<ChatMessage[]>(() => {
    if (typeof window !== 'undefined') {
      try {
        const saved = localStorage.getItem('cryptopulse_chat_history');
        if (saved) {
          const parsed = JSON.parse(saved);
          if (Array.isArray(parsed) && parsed.length > 0) {
            return parsed;
          }
        }
      } catch (e) {
        console.error('Failed to load chat history from localStorage', e);
      }
    }
    return INITIAL_MESSAGES;
  });

  const chatContainerRef = useRef<HTMLDivElement>(null);

  // Auto-save messages to localStorage
  useEffect(() => {
    if (typeof window !== 'undefined') {
      try {
        localStorage.setItem('cryptopulse_chat_history', JSON.stringify(messages));
      } catch (e) {
        console.error('Failed to save chat history to localStorage', e);
      }
    }
  }, [messages]);

  // Auto-scroll chat view to bottom on new message
  useEffect(() => {
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
    }
  }, [messages, loading]);

  const handleClearHistory = () => {
    setMessages(INITIAL_MESSAGES);
    if (typeof window !== 'undefined') {
      try {
        localStorage.removeItem('cryptopulse_chat_history');
      } catch (e) {
        console.error('Failed to clear chat history from localStorage', e);
      }
    }
  };

  const handleSend = async (e: React.SyntheticEvent) => {
    e.preventDefault();

    const userText = input.trim();
    const img = imageData;
    if ((!userText && !img) || loading) return;

    setInput('');
    setImageData(null);
    setErrorMsg('');
    const updatedMessages: ChatMessage[] = [
      ...messages,
      { sender: 'user', text: userText || 'Analyze this chart.', image: img ?? undefined },
    ];
    setMessages(updatedMessages);
    setLoading(true);

    try {
      if (img) {
        // Vision path → protected /chat/scan (sends the signed user token)
        const mime = img.split(';')[0].split(':')[1] || 'image/png';
        const res = await apiFetch('/api/v1/chat/scan', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            text: userText || 'Analyze this chart.',
            image_base64: img,
            image_mime: mime,
          }),
        });

        if (res.ok) {
          const data = await res.json();
          setMessages((prev) => [
            ...prev,
            { sender: 'assistant', text: data.reply, provider: data.model_used || data.provider },
          ]);
        } else {
          setMessages((prev) => [
            ...prev,
            { sender: 'assistant', text: 'Chart analysis service unavailable. Please try again.' },
          ]);
        }
        setLoading(false);
        return;
      }

      // Build conversation history for multi-turn AI memory (last 6 turns)
      const historyPayload = updatedMessages.slice(-7, -1).map((m) => ({
        sender: m.sender,
        text: m.text,
      }));

      const res = await apiFetch('/api/v1/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: userText,
          history: historyPayload,
          symbol: 'BTCUSDT',
          enable_web_search: webSearchEnabled,
        }),
      });

      if (res.ok) {
        const data = await res.json();
        setMessages((prev) => [
          ...prev,
          { sender: 'assistant', text: data.reply, provider: data.provider },
        ]);
      } else {
        setMessages((prev) => [
          ...prev,
          { sender: 'assistant', text: 'Apologies, I encountered an issue querying market intelligence.' },
        ]);
      }
    } catch {
      setMessages((prev) => [
        ...prev,
        { sender: 'assistant', text: 'Market intelligence service unreachable.' },
      ]);
    }
    setLoading(false);
  };

  const handleAttach = async (file: File | undefined) => {
    if (!file) return;
    try {
      setErrorMsg('');
      const dataUri = await fileToDataUri(file);
      setImageData(dataUri);
    } catch (err) {
      setErrorMsg((err as Error).message || 'Failed to read image.');
    }
  };

  const handleCapture = async () => {
    const node = document.querySelector('[data-chart-capture]') as HTMLElement | null;
    if (!node) {
      setErrorMsg('No chart found on this page to capture.');
      return;
    }
    try {
      setErrorMsg('');
      const dataUri = await captureChart(node, 'cryptopulse-chart.png');
      setImageData(dataUri);
    } catch (err) {
      setErrorMsg((err as Error).message || 'Failed to capture chart.');
    }
  };

  const handlePaste = (e: React.ClipboardEvent) => {
    const imgPromise = getClipboardImage(e.clipboardData.items);
    if (imgPromise) {
      e.preventDefault();
      imgPromise.then(setImageData).catch((err) => setErrorMsg(err.message));
    }
  };

  return (
    <div className="glass-card rounded-2xl p-6 flex flex-col h-[520px]">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between pb-4 border-b border-crypto-border/40 mb-4 gap-2">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-crypto-purple/20 border border-crypto-purple/30 flex items-center justify-center text-crypto-purple">
            <Bot className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-base font-semibold text-crypto-text">CryptoPulse AI Assistant</h3>
            <p className="text-xs text-crypto-muted">Multi-Model Agent &amp; Live Market Intelligence</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {/* Live Web Search Toggle Switch */}
          <button
            type="button"
            onClick={() => setWebSearchEnabled(!webSearchEnabled)}
            title={webSearchEnabled ? 'Live Web Search Enabled' : 'Live Web Search Disabled'}
            className={`px-3 py-1.5 rounded-xl text-xs font-mono font-medium flex items-center gap-1.5 border transition-all duration-200 ${
              webSearchEnabled
                ? 'bg-crypto-cyan/20 border-crypto-cyan/40 text-crypto-cyan shadow-sm shadow-crypto-cyan/20'
                : 'bg-slate-900/60 border-crypto-border/40 text-crypto-muted hover:text-crypto-text'
            }`}
          >
            <Globe className={`w-3.5 h-3.5 ${webSearchEnabled ? 'animate-pulse text-crypto-cyan' : ''}`} />
            <span>Web Search {webSearchEnabled ? 'ON' : 'OFF'}</span>
          </button>

          <button
            type="button"
            onClick={handleClearHistory}
            title="Clear Chat History"
            className="p-1.5 rounded-lg bg-slate-800/60 hover:bg-red-500/20 text-crypto-muted hover:text-red-400 border border-crypto-border/40 transition-all duration-200"
          >
            <Trash2 className="w-4 h-4" />
          </button>

          <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-mono bg-crypto-green/10 text-crypto-green border border-crypto-green/20">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Active</span>
          </div>
        </div>
      </div>

      {/* Chat Messages Window */}
      <div ref={chatContainerRef} className="flex-1 overflow-y-auto space-y-3 pr-2 scroll-smooth">
        {messages.map((m, idx) => (
          <div
            key={idx}
            className={`flex items-start gap-3 ${m.sender === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            {m.sender === 'assistant' && (
              <div className="w-7 h-7 rounded-lg bg-crypto-purple/20 flex items-center justify-center text-crypto-purple shrink-0 mt-0.5">
                <Bot className="w-4 h-4" />
              </div>
            )}
            <div
              className={`max-w-[85%] rounded-xl p-3.5 text-sm leading-relaxed ${
                m.sender === 'user'
                  ? 'bg-crypto-purple text-white rounded-tr-none shadow-md shadow-crypto-purple/20'
                  : 'glass-card border border-crypto-border/40 text-crypto-text rounded-tl-none'
              }`}
            >
              {m.sender === 'assistant' ? <FormattedText text={m.text} /> : m.text}
              {m.image && (
                <img
                  src={m.image}
                  alt="attached chart"
                  className="mt-2 rounded-lg max-h-40 w-auto border border-white/10"
                />
              )}
              {m.provider && (
                <div className="text-[10px] opacity-60 font-mono mt-2 pt-1 border-t border-white/10 flex items-center justify-between">
                  <span>Model: {m.provider.toUpperCase()}</span>
                  {webSearchEnabled && <span className="text-crypto-cyan">Web RAG</span>}
                </div>
              )}
            </div>
            {m.sender === 'user' && (
              <div className="w-7 h-7 rounded-lg bg-crypto-cyan/20 flex items-center justify-center text-crypto-cyan shrink-0 mt-0.5">
                <User className="w-4 h-4" />
              </div>
            )}
          </div>
        ))}
        {loading && (
          <div className="flex items-center gap-2 text-crypto-muted text-xs font-mono p-2">
            <RefreshCw className="w-3.5 h-3.5 animate-spin text-crypto-purple" />
            <span>AI Agent is analyzing live market signals &amp; web search…</span>
          </div>
        )}
      </div>

      {/* Input Form */}
      <form onSubmit={handleSend} className="pt-4 border-t border-crypto-border/40 mt-2">
        {errorMsg && (
          <div className="mb-2 px-3 py-2 rounded-lg text-xs text-red-400 bg-red-500/10 border border-red-500/30 flex items-center justify-between">
            <span>{errorMsg}</span>
            <button type="button" onClick={() => setErrorMsg('')} className="text-red-400/70 hover:text-red-300">
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        )}
        {imageData && (
          <div className="mb-2 flex items-center gap-2">
            <div className="relative">
              <img src={imageData} alt="attachment preview" className="h-16 w-auto rounded-lg border border-crypto-border/50 object-cover" />
              <button
                type="button"
                onClick={() => setImageData(null)}
                title="Remove attachment"
                className="absolute -top-2 -right-2 w-5 h-5 rounded-full bg-red-500 text-white flex items-center justify-center hover:bg-red-400"
              >
                <X className="w-3 h-3" />
              </button>
            </div>
            <span className="text-xs text-crypto-muted font-mono">Chart attached — send to analyze</span>
          </div>
        )}
        <div className="flex items-center gap-2">
          <input
            type="file"
            accept="image/*"
            ref={fileInputRef}
            className="hidden"
            onChange={(e) => {
              handleAttach(e.target.files?.[0]);
              e.target.value = '';
            }}
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            title="Attach chart screenshot"
            className="p-2.5 rounded-xl bg-slate-800/60 hover:bg-slate-700/60 text-crypto-muted hover:text-crypto-cyan border border-crypto-border/50 transition-all"
          >
            <ImagePlus className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={handleCapture}
            title="Capture chart from this page"
            className="p-2.5 rounded-xl bg-slate-800/60 hover:bg-slate-700/60 text-crypto-muted hover:text-crypto-cyan border border-crypto-border/50 transition-all"
          >
            <Camera className="w-4 h-4" />
          </button>
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onPaste={handlePaste}
            placeholder="Ask AI assistant about BTC, ETH, regime or live news…"
            className="flex-1 px-4 py-2.5 rounded-xl bg-slate-900/60 border border-crypto-border/50 text-crypto-text text-sm placeholder:text-crypto-muted/60 focus:outline-none focus:border-crypto-purple transition-all"
          />
          <button
            type="submit"
            disabled={loading || (!input.trim() && !imageData)}
            className="px-4 py-2.5 rounded-xl bg-crypto-purple text-white hover:bg-purple-500 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200 shadow-md shadow-crypto-purple/20 flex items-center justify-center"
          >
            {imageData ? <Paperclip className="w-4 h-4" /> : <Send className="w-4 h-4" />}
          </button>
        </div>
      </form>
    </div>
  );
}
