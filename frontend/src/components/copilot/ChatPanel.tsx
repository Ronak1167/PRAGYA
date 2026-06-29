import React, { useState, useRef, useEffect, useCallback } from 'react';
import { Sparkles, Loader2, ShieldAlert } from 'lucide-react';
import { queryCopilot, openCopilotStream, PredictionAlert } from '../../api/client';
import Message, { ChatMessage } from './Message';
import InputBar from './InputBar';

interface ChatPanelProps {
  contextAlert: PredictionAlert | null;
}

export default function ChatPanel({ contextAlert }: ChatPanelProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: 'assistant',
      content:
        'I am **PRAGYA**, your offline NOC Copilot. I analyze live telemetry, correlation logs, and SHAP indicators to resolve network anomalies.\n\n' +
        'Select an active prediction alert on the dashboard and click **Analyze with Copilot**, or type a query below.',
      timestamp: '10:24 AM',
    },
  ]);
  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingId, setStreamingId] = useState<number | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, isStreaming, scrollToBottom]);

  // Load new context when alert prediction changes
  useEffect(() => {
    if (!contextAlert) return;
    const tti = contextAlert.time_to_impact_seconds
      ? `${Math.floor(contextAlert.time_to_impact_seconds / 60)}m ${contextAlert.time_to_impact_seconds % 60}s`
      : '3m 0s';

    const now = new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: true });

    setMessages((prev) => [
      ...prev,
      {
        role: 'system',
        content: `🔴 Alert context loaded — **${contextAlert.node.toUpperCase()}** | ${contextAlert.fault_type.replace(/_/g, ' ')} | Risk: ${(contextAlert.risk_score * 100).toFixed(0)}% | TTI: ${tti}`,
        timestamp: now,
      },
    ]);
  }, [contextAlert]);

  const handleSendMessage = async (queryText: string) => {
    if (!queryText.trim() || isStreaming) return;

    const query = queryText.trim();
    const now = new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: true });
    setInput('');
    setIsStreaming(true);

    setMessages((prev) => [...prev, { role: 'user', content: query, timestamp: now }]);

    const streamingMsgId = Date.now();
    setStreamingId(streamingMsgId);
    setMessages((prev) => [
      ...prev,
      { role: 'assistant', content: '', id: streamingMsgId, streaming: true, timestamp: now },
    ]);

    try {
      const stream = openCopilotStream(query, contextAlert?.id ?? null);

      for await (const chunk of stream) {
        if (chunk.type === 'token') {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === streamingMsgId
                ? { ...m, content: m.content + chunk.data }
                : m
            )
          );
        } else if (chunk.type === 'error') {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === streamingMsgId
                ? { ...m, content: `⚠️ ${chunk.data}`, streaming: false }
                : m
            )
          );
        }
      }
    } catch (err: any) {
      console.warn('Stream failed, trying fallback API query:', err.message);
      try {
        const res = await queryCopilot(query, contextAlert?.id ?? null);
        setMessages((prev) =>
          prev.map((m) =>
            m.id === streamingMsgId
              ? { ...m, content: res.response, streaming: false }
              : m
          )
        );
      } catch (fallbackErr) {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === streamingMsgId
              ? {
                  ...m,
                  content: '⚠️ Unable to connect to local LLM. Ensure Phi-3 service is running.',
                  streaming: false,
                }
              : m
          )
        );
      }
    } finally {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === streamingMsgId ? { ...m, streaming: false } : m
        )
      );
      setIsStreaming(false);
      setStreamingId(null);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    handleSendMessage(input);
  };

  return (
    <div className="flex flex-col h-full bg-transparent text-[11px] min-h-0 overflow-hidden">
      {/* Mini Bar context badge */}
      {contextAlert && (
        <div className="px-5 py-2 border-b border-[#334155]/60 bg-slate-950/20 shrink-0">
          <div className="bg-[#1E293B] border border-[#334155] text-[9px] text-slate-300 font-semibold px-2.5 py-1 rounded-lg flex items-center gap-1.5 leading-none w-max shadow-sm">
            <ShieldAlert className="w-3.5 h-3.5 text-[#2563EB]" />
            <span>
              Active Context: <strong className="text-white font-bold">{contextAlert.fault_type.replace(/_/g, ' ')} ({contextAlert.node.toUpperCase()})</strong>
            </span>
          </div>
        </div>
      )}

      {/* Message Chat List scrollbox */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4 min-h-0">
        {messages.map((msg, idx) => (
          <Message key={idx} message={msg} />
        ))}

        {/* Inference loading state */}
        {isStreaming && streamingId && messages.find((m) => m.id === streamingId)?.content === '' && (
          <div className="space-y-1 animate-pulse">
            <div className="flex items-center gap-2 text-[9px] text-slate-500 px-1 font-semibold">
              <span>PRAGYA Copilot</span>
              <span>•</span>
              <span>Thinking...</span>
            </div>
            <div className="flex">
              <div className="bg-[#1E293B] border border-[#334155] rounded-xl px-4 py-3 text-[#2563EB] flex items-center gap-2 text-xs">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                Retrieving runbook database & reasoning...
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Sticky Bottom Input Area */}
      <InputBar
        input={input}
        onChange={setInput}
        onSubmit={handleSubmit}
        isStreaming={isStreaming}
      />
    </div>
  );
}
