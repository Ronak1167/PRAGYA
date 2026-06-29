import React, { useState, useEffect } from 'react';
import { Network, ShieldCheck, WifiOff, Bell, Moon, Search } from 'lucide-react';
import { getBackendHealth } from '../../api/client';

export default function Header() {
  const [time, setTime] = useState(new Date());
  const [status, setStatus] = useState<'online' | 'degraded' | 'offline' | 'checking'>('checking');

  useEffect(() => {
    const clockInterval = setInterval(() => setTime(new Date()), 1000);
    return () => clearInterval(clockInterval);
  }, []);

  useEffect(() => {
    const check = () =>
      getBackendHealth()
        .then((d) => setStatus(d.status === 'ready' ? 'online' : 'degraded'))
        .catch(() => setStatus('offline'));
    check();
    const id = setInterval(check, 30000);
    return () => clearInterval(id);
  }, []);

  const dotColor = {
    online: 'bg-[#10B981] shadow-[0_0_8px_rgba(16,185,129,0.8)]',
    degraded: 'bg-[#F59E0B] shadow-[0_0_8px_rgba(245,158,11,0.8)]',
    offline: 'bg-[#EF4444] shadow-[0_0_8px_rgba(239,68,68,0.8)]',
    checking: 'bg-slate-500 animate-pulse',
  }[status];

  return (
    <header className="h-16 shrink-0 border-b border-[#334155] bg-[#111827] px-6 flex items-center justify-between z-30 select-none">
      {/* Brand logo & title */}
      <div className="flex items-center gap-3">
        <div className="relative w-9 h-9">
          <div className="absolute inset-0 bg-[#2563EB]/20 border border-[#2563EB]/50 rounded-xl flex items-center justify-center text-[#2563EB]">
            <Network className="w-5 h-5" />
          </div>
          <div className="absolute inset-0 rounded-xl border border-[#2563EB]/25 animate-ping opacity-35" />
        </div>
        <div>
          <h1 className="text-lg font-bold tracking-tight text-[#F8FAFC] font-['Outfit'] leading-none">
            PRAGYA
          </h1>
          <p className="text-[9px] text-[#2563EB] font-bold uppercase tracking-widest mt-1">
            Air-Gapped NOC Copilot
          </p>
        </div>
      </div>

      {/* Center Group: Search Bar & Environmental Badges */}
      <div className="flex items-center gap-4">
        {/* Search */}
        <div className="relative w-64 hidden md:block">
          <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-500" />
          <input
            type="text"
            placeholder="Search network nodes, metrics, runbooks..."
            className="w-full bg-[#1E293B] border border-[#334155] rounded-lg pl-9 pr-4 py-1.5 text-xs text-[#F8FAFC] placeholder-slate-500 focus:outline-none focus:border-[#2563EB]/60 focus:ring-1 focus:ring-[#2563EB]/30 transition-all font-sans"
          />
        </div>

        {/* Badges */}
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1.5 bg-[#10B981]/15 text-[#10B981] border border-[#10B981]/30 px-2.5 py-1 rounded-lg text-[10px] font-bold tracking-wider uppercase">
            <ShieldCheck className="w-3.5 h-3.5" />
            <span>AIR-GAPPED ENVIRONMENT</span>
          </div>
          <div className="flex items-center gap-1.5 bg-slate-800/40 text-slate-400 border border-[#334155]/40 px-2.5 py-1 rounded-lg text-[10px]">
            <WifiOff className="w-3.5 h-3.5 text-slate-500" />
            <span>No Internet Connection</span>
          </div>
        </div>
      </div>

      {/* Right controls: model name, clock, alerts & profile */}
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-2 bg-slate-800/40 border border-[#334155]/40 px-2.5 py-1 rounded-lg text-[10px]">
          <span className="text-slate-500">Model:</span>
          <span className="text-[#2563EB] font-bold">Phi-3 Mini (Local)</span>
        </div>

        {/* Backend health status dot */}
        <div className="flex items-center gap-1.5 bg-slate-800/40 border border-[#334155]/40 px-2.5 py-1 rounded-lg text-[10px]">
          <div className={`w-1.5 h-1.5 rounded-full shrink-0 ${dotColor}`} />
          <span className="text-slate-400">Backend</span>
        </div>

        {/* Live digital clock */}
        <div className="text-right leading-none border-l border-[#334155] pl-4 pr-1 font-mono">
          <div className="text-xs text-[#F8FAFC] font-bold">
            {time.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true })}
          </div>
          <div className="text-[9px] text-slate-500 font-bold uppercase mt-0.5">
            {time.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}
          </div>
        </div>

        {/* Actions */}
        <div className="flex items-center gap-1.5 border-l border-[#334155] pl-3">
          <button className="p-1.5 hover:bg-white/5 rounded-lg text-slate-400 hover:text-white relative transition-colors">
            <Bell className="w-4 h-4" />
            <span className="absolute top-1.5 right-1.5 w-1.5 h-1.5 bg-[#EF4444] rounded-full animate-pulse" />
          </button>
          <button className="p-1.5 hover:bg-white/5 rounded-lg text-slate-400 hover:text-white transition-colors">
            <Moon className="w-4 h-4" />
          </button>
        </div>

        {/* User avatar */}
        <div className="w-8 h-8 rounded-full bg-[#1E293B] border border-[#334155] flex items-center justify-center font-bold text-xs text-[#F8FAFC]">
          P
        </div>
      </div>
    </header>
  );
}
