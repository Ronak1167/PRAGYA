import React from 'react';
import {
  LayoutDashboard,
  Network,
  Activity,
  ShieldAlert,
  MessageSquareCode,
  BookOpen,
  LineChart,
  Settings,
} from 'lucide-react';

export default function Sidebar() {
  const menuItems = [
    { name: 'Dashboard', icon: LayoutDashboard, active: true },
    { name: 'Network', icon: Network },
    { name: 'Telemetry', icon: Activity },
    { name: 'Predictions', icon: ShieldAlert, badge: 2 },
    { name: 'AI Copilot', icon: MessageSquareCode },
    { name: 'Runbooks', icon: BookOpen },
    { name: 'Analytics', icon: LineChart },
    { name: 'Settings', icon: Settings },
  ];

  return (
    <aside className="w-[280px] shrink-0 border-r border-[#334155] bg-[#111827] flex flex-col justify-between p-4 min-h-0 h-full select-none z-20">
      {/* Upper Area: Navigation Links */}
      <div className="space-y-4">
        <div className="text-[10px] text-slate-500 uppercase tracking-widest px-2 font-bold">
          Navigation
        </div>
        <nav className="space-y-1">
          {menuItems.map((item) => {
            const Icon = item.icon;
            return (
              <a
                key={item.name}
                href="#"
                onClick={(e) => e.preventDefault()}
                className={`flex items-center justify-between px-3 py-2 rounded-lg text-xs font-semibold transition-all duration-150 ${
                  item.active
                    ? 'bg-[#2563EB]/15 text-[#2563EB] border border-[#2563EB]/30'
                    : 'text-slate-400 hover:text-[#F8FAFC] hover:bg-slate-800/40 border border-transparent'
                }`}
              >
                <div className="flex items-center gap-3">
                  <Icon className="w-4 h-4 shrink-0" />
                  <span>{item.name}</span>
                </div>
                {item.badge && (
                  <span className="bg-[#EF4444] text-[#F8FAFC] text-[9px] font-bold px-1.5 py-0.5 rounded-full shrink-0">
                    {item.badge}
                  </span>
                )}
              </a>
            );
          })}
        </nav>
      </div>

      {/* Lower Area: System Status & Data Retention widgets */}
      <div className="space-y-4 pt-4 border-t border-[#334155]">
        {/* System Status widget */}
        <div className="space-y-1.5">
          <div className="text-[10px] uppercase tracking-wider text-slate-500 font-bold px-1">
            System Status
          </div>
          <div className="bg-[#1E293B]/40 border border-[#334155]/60 rounded-xl p-3 space-y-1.5 text-[10px] text-slate-300">
            {[
              { name: 'Telemetry', status: 'Healthy' },
              { name: 'Database', status: 'Healthy' },
              { name: 'AI Model', status: 'Healthy' },
              { name: 'Vector DB', status: 'Healthy' },
            ].map((s) => (
              <div key={s.name} className="flex justify-between items-center">
                <span className="text-slate-400 font-medium">{s.name}</span>
                <span className="text-[#10B981] font-bold">{s.status}</span>
              </div>
            ))}
            <div className="flex justify-between items-center pt-2 border-t border-[#334155]/50 text-[9px]">
              <span className="text-slate-500 font-medium">Services</span>
              <span className="text-[#10B981] font-bold uppercase tracking-wider">All Running</span>
            </div>
          </div>
        </div>

        {/* Data Retention widget */}
        <div className="space-y-1.5">
          <div className="text-[10px] uppercase tracking-wider text-slate-500 font-bold px-1">
            Data Retention
          </div>
          <div className="bg-[#1E293B]/40 border border-[#334155]/60 rounded-xl p-3 space-y-2.5 text-[10px] text-slate-300">
            <div className="flex justify-between items-center font-semibold">
              <span className="text-slate-400">15 Days</span>
              <span className="text-white font-bold">72%</span>
            </div>
            <div className="w-full h-1.5 bg-slate-900 rounded-full overflow-hidden">
              <div className="h-full bg-[#10B981] rounded-full" style={{ width: '72%' }} />
            </div>
            <div className="text-[9px] text-slate-500 flex justify-between font-mono">
              <span>Usage:</span>
              <span className="text-slate-300">45.6 GB / 64 GB</span>
            </div>
          </div>
        </div>
      </div>
    </aside>
  );
}
