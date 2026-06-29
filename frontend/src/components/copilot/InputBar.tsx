import React, { useRef } from 'react';
import { Send, Loader2 } from 'lucide-react';

interface InputBarProps {
  input: string;
  onChange: (value: string) => void;
  onSubmit: (e: React.FormEvent) => void;
  isStreaming: boolean;
}

export default function InputBar({
  input,
  onChange,
  onSubmit,
  isStreaming,
}: InputBarProps) {
  const inputRef = useRef<HTMLInputElement>(null);

  return (
    <div className="p-4 bg-[#111827] border-t border-[#334155] shrink-0 space-y-2 select-none">
      <form onSubmit={onSubmit} className="flex gap-2.5 relative">
        <input
          ref={inputRef}
          type="text"
          id="copilot-query-field"
          value={input}
          onChange={(e) => onChange(e.target.value)}
          placeholder="Ask about network issues, runbooks, vtysh diagnostics commands..."
          className="flex-1 bg-slate-950/60 border border-[#334155] rounded-xl px-4 py-2.5 pr-12 text-[#F8FAFC] placeholder-slate-500 focus:outline-none focus:border-[#2563EB]/70 focus:ring-1 focus:ring-[#2563EB]/30 transition-all text-xs"
          disabled={isStreaming}
        />
        <button
          type="submit"
          id="copilot-submit-btn"
          disabled={!input.trim() || isStreaming}
          className="absolute right-2 top-2 bottom-2 bg-[#2563EB] hover:bg-[#2563EB]/85 disabled:opacity-40 disabled:cursor-not-allowed text-white px-3 rounded-lg transition-all flex items-center justify-center shadow-md border border-[#2563EB]/20"
        >
          {isStreaming ? (
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
          ) : (
            <Send className="w-3.5 h-3.5" />
          )}
        </button>
      </form>
      
      {/* Disclaimer footer status label */}
      <div className="text-[9px] text-slate-500 font-semibold flex items-center justify-center gap-1.5 pt-0.5 font-mono select-none">
        <span className="text-[#10B981] font-bold">✔</span> All responses generated locally by Phi-3 Mini
      </div>
    </div>
  );
}
