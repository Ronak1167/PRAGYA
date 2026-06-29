import React, { useMemo } from 'react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { Activity, RefreshCw } from 'lucide-react';
import { TelemetrySnapshot } from '../../api/client';

interface TelemetryPanelProps {
  nodeId: string | null;
  telemetry: TelemetrySnapshot | null;
}

export default function TelemetryPanel({ nodeId, telemetry }: TelemetryPanelProps) {
  // Process raw data into Recharts friendly format, or make mock baseline data
  const chartData = useMemo(() => {
    if (telemetry && telemetry.metrics) {
      const m = telemetry.metrics;
      const length = Math.max(
        m.cpu_pct?.length || 0,
        m.latency_ms?.length || 0,
        m.packet_loss_pct?.length || 0
      );

      if (length > 0) {
        return Array.from({ length }).map((_, index) => {
          const cpu = m.cpu_pct?.[index];
          const latency = m.latency_ms?.[index];
          const loss = m.packet_loss_pct?.[index];
          const tx = m.tx_bytes_rate?.[index];

          const dateStr = cpu?.timestamp || latency?.timestamp || loss?.timestamp || '';
          let timeLabel = '';
          if (dateStr) {
            const date = new Date(dateStr);
            timeLabel = date.toLocaleTimeString('en-IN', { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' });
          }

          return {
            time: timeLabel || `${index * 5}s`,
            cpu: cpu?.value ?? 0,
            latency: latency?.value ?? 0,
            loss: loss?.value ?? 0,
            tx: tx ? (tx.value / (1024 * 1024)) : 0, // MB/s
          };
        });
      }
    }

    // High quality mock datasets to match the NOC dashboard styling if no live metrics available
    return [
      { time: '10:15:00', cpu: 45, latency: 15, loss: 0.1, tx: 12.4 },
      { time: '10:16:00', cpu: 52, latency: 18, loss: 0.0, tx: 15.1 },
      { time: '10:17:00', cpu: 48, latency: 24, loss: 0.2, tx: 14.8 },
      { time: '10:18:00', cpu: 62, latency: 45, loss: 1.4, tx: 22.1 },
      { time: '10:19:00', cpu: 78, latency: 85, loss: 2.8, tx: 42.5 },
      { time: '10:20:00', cpu: 87, latency: 120, loss: 5.5, tx: 58.2 },
      { time: '10:21:00', cpu: 81, latency: 90, loss: 3.2, tx: 50.4 },
    ];
  }, [telemetry]);

  const activeNodeLabel = nodeId ? nodeId.toUpperCase() : 'ALL NODES';

  return (
    <div className="bg-[#111827] border border-[#334155] rounded-2xl p-4 flex flex-col h-full min-h-0 select-none">
      
      {/* Panel Header */}
      <div className="flex justify-between items-center shrink-0 mb-3.5">
        <h2 className="text-xs uppercase tracking-wider font-bold text-[#F8FAFC] flex items-center gap-2">
          <Activity className="w-3.5 h-3.5 text-[#2563EB]" />
          TELEMETRY LIVE OVERVIEW ({activeNodeLabel})
        </h2>
        <div className="flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-[#10B981] animate-pulse" />
          <span className="text-[9px] text-[#10B981] font-bold uppercase tracking-wider">
            Auto-Refreshing
          </span>
        </div>
      </div>

      {/* Grid of live Recharts charts */}
      <div className="flex-1 grid grid-cols-2 gap-4 min-h-0">
        
        {/* Latency & Packet Loss Chart */}
        <div className="bg-[#1E293B]/45 border border-[#334155]/60 rounded-xl p-3 flex flex-col min-h-0">
          <div className="flex justify-between text-[10px] font-bold text-slate-400 mb-2 leading-none">
            <span>Latency (ms) & Packet Loss (%)</span>
            <span className="text-[#EF4444] font-mono">Real-time</span>
          </div>
          <div className="flex-1 min-h-0 relative h-full w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData} margin={{ top: 5, right: 5, left: -25, bottom: 0 }}>
                <defs>
                  <linearGradient id="colorLatency" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#2563EB" stopOpacity={0.2}/>
                    <stop offset="95%" stopColor="#2563EB" stopOpacity={0}/>
                  </linearGradient>
                  <linearGradient id="colorLoss" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#EF4444" stopOpacity={0.2}/>
                    <stop offset="95%" stopColor="#EF4444" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="#334155" strokeDasharray="3 3" opacity={0.3} />
                <XAxis dataKey="time" stroke="#64748b" fontSize={8} tickLine={false} />
                <YAxis stroke="#64748b" fontSize={8} tickLine={false} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', borderRadius: '8px', fontSize: '9px' }}
                />
                <Area type="monotone" dataKey="latency" name="Latency" stroke="#2563EB" strokeWidth={1.5} fillOpacity={1} fill="url(#colorLatency)" />
                <Area type="monotone" dataKey="loss" name="Loss %" stroke="#EF4444" strokeWidth={1.5} fillOpacity={1} fill="url(#colorLoss)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* CPU & Interface Load Chart */}
        <div className="bg-[#1E293B]/45 border border-[#334155]/60 rounded-xl p-3 flex flex-col min-h-0">
          <div className="flex justify-between text-[10px] font-bold text-slate-400 mb-2 leading-none">
            <span>CPU Utilisation (%) & Load Rate</span>
            <span className="text-[#10B981] font-mono">Real-time</span>
          </div>
          <div className="flex-1 min-h-0 relative h-full w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData} margin={{ top: 5, right: 5, left: -25, bottom: 0 }}>
                <defs>
                  <linearGradient id="colorCpu" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#10B981" stopOpacity={0.2}/>
                    <stop offset="95%" stopColor="#10B981" stopOpacity={0}/>
                  </linearGradient>
                  <linearGradient id="colorTx" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#F59E0B" stopOpacity={0.2}/>
                    <stop offset="95%" stopColor="#F59E0B" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="#334155" strokeDasharray="3 3" opacity={0.3} />
                <XAxis dataKey="time" stroke="#64748b" fontSize={8} tickLine={false} />
                <YAxis stroke="#64748b" fontSize={8} tickLine={false} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', borderRadius: '8px', fontSize: '9px' }}
                />
                <Area type="monotone" dataKey="cpu" name="CPU %" stroke="#10B981" strokeWidth={1.5} fillOpacity={1} fill="url(#colorCpu)" />
                <Area type="monotone" dataKey="tx" name="Tx (MB/s)" stroke="#F59E0B" strokeWidth={1.5} fillOpacity={1} fill="url(#colorTx)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

      </div>
    </div>
  );
}
