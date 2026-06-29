import React from 'react';
import ReactMarkdown from 'react-markdown';
import { User, Sparkles, BookOpen, History, Loader2 } from 'lucide-react';

export interface ChatMessage {
  id?: number;
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp?: string;
  streaming?: boolean;
}

interface MessageProps {
  message: ChatMessage;
}

export default function Message({ message }: MessageProps) {
  const isUser = message.role === 'user';
  const isSystem = message.role === 'system';

  if (isSystem) {
    return (
      <div className="flex justify-center my-2">
        <div className="bg-[#1E293B] border border-[#334155]/60 text-slate-400 rounded-lg px-3.5 py-1.5 text-[9px] max-w-prose text-center font-mono">
          <ReactMarkdown>{message.content}</ReactMarkdown>
        </div>
      </div>
    );
  }

  return (
    <div className={`space-y-1 ${isUser ? 'text-right' : ''}`}>
      {/* Label & Timestamp */}
      <div className={`flex items-center gap-2 text-[9px] text-slate-500 px-1 font-semibold ${isUser ? 'justify-end' : ''}`}>
        <span>{isUser ? 'You' : 'PRAGYA Copilot'}</span>
        <span>•</span>
        <span>{message.timestamp || 'Just Now'}</span>
      </div>

      {/* Bubble Content */}
      <div className={`flex ${isUser ? 'justify-end' : ''}`}>
        <div
          className={`rounded-xl px-4 py-3 leading-relaxed shadow-sm border ${
            isUser
              ? 'bg-gradient-to-br from-[#2563EB] to-[#1D4ED8] border-[#2563EB]/40 text-white max-w-[85%]'
              : 'bg-[#1E293B] border-[#334155] text-slate-200 max-w-[90%]'
          }`}
        >
          {/* Markdown renderer */}
          <div className="prose prose-invert prose-sm max-w-none text-[11px] font-sans prose-code:text-[#3b82f6] prose-pre:bg-slate-950/60 prose-pre:border prose-pre:border-white/10">
            <ReactMarkdown>{message.content}</ReactMarkdown>
            {message.streaming && (
              <span className="inline-block w-1.5 h-3.5 bg-blue-400 rounded-sm animate-pulse ml-0.5 align-middle" />
            )}
          </div>

          {/* Action buttons inside response bubble */}
          {message.role === 'assistant' && !message.streaming && (
            <div className="flex gap-2 mt-3 pt-3 border-t border-[#334155]">
              <button className="flex items-center gap-1.5 bg-[#111827] hover:bg-slate-950/50 border border-[#334155] text-[9px] font-bold text-white px-2.5 py-1.5 rounded-lg transition-colors shadow-sm">
                <BookOpen className="w-3 h-3 text-slate-400" />
                Show Runbook
              </button>
              <button className="flex items-center gap-1.5 bg-[#111827] hover:bg-slate-950/50 border border-[#334155] text-[9px] font-bold text-white px-2.5 py-1.5 rounded-lg transition-colors shadow-sm">
                <History className="w-3 h-3 text-slate-400" />
                View Similar Incidents
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
