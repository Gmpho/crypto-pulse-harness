import { useState, useEffect, useRef } from 'react';
import { Bot, Send, Sparkles, User, RefreshCw, Trash2 } from 'lucide-react';

interface ChatMessage {
  sender: 'user' | 'assistant';
  text: string;
  provider?: string;
}

const INITIAL_MESSAGES: ChatMessage[] = [
  {
    sender: 'assistant',
    text: 'Hello! I am your CryptoPulse AI Agent. Ask me about current market regimes, token technicals, or strategy execution.',
    provider: 'groq',
  },
];

export function ChatAssistant() {
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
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

    if (!input.trim() || loading) return;

    const userText = input.trim();
    setInput('');
    const updatedMessages: ChatMessage[] = [...messages, { sender: 'user', text: userText }];
    setMessages(updatedMessages);
    setLoading(true);

    try {
      // Build conversation history for multi-turn AI memory (last 6 turns)
      const historyPayload = updatedMessages.slice(-7, -1).map((m) => ({
        sender: m.sender,
        text: m.text,
      }));

      const res = await fetch('/api/v1/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: userText,
          history: historyPayload,
          symbol: 'BTCUSDT',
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

  return (
    <div className="glass-card rounded-2xl p-6 flex flex-col h-[480px]">
      <div className="flex items-center justify-between pb-4 border-b border-crypto-border/40 mb-4">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-crypto-purple/20 border border-crypto-purple/30 flex items-center justify-center text-crypto-purple">
            <Bot className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-base font-semibold text-crypto-text">CryptoPulse AI Assistant</h3>
            <p className="text-xs text-crypto-muted">Multi-Model Agent &amp; Market Intelligence</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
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
              className={`max-w-[80%] rounded-xl p-3.5 text-sm leading-relaxed ${
                m.sender === 'user'
                  ? 'bg-crypto-purple text-white rounded-tr-none shadow-md shadow-crypto-purple/20'
                  : 'glass-card border border-crypto-border/40 text-crypto-text rounded-tl-none'
              }`}
            >
              {m.text}
              {m.provider && (
                <div className="text-[10px] opacity-60 font-mono mt-1.5 pt-1 border-t border-white/10">
                  Model Provider: {m.provider.toUpperCase()}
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
            <span>AI Agent is analyzing market signals…</span>
          </div>
        )}
      </div>

      <form onSubmit={handleSend} className="pt-4 border-t border-crypto-border/40 flex items-center gap-2 mt-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask AI assistant about BTC, ETH, regime or signals…"
          className="flex-1 px-4 py-2.5 rounded-xl bg-slate-900/60 border border-crypto-border/50 text-crypto-text text-sm placeholder:text-crypto-muted/60 focus:outline-none focus:border-crypto-purple transition-all"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="px-4 py-2.5 rounded-xl bg-crypto-purple text-white hover:bg-purple-500 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200 shadow-md shadow-crypto-purple/20 flex items-center justify-center"
        >
          <Send className="w-4 h-4" />
        </button>
      </form>
    </div>
  );
}
