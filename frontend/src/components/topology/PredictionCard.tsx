import React from 'react';
import { motion } from 'framer-motion';
import { Clock, ArrowRight, ShieldAlert, AlertTriangle, Cpu } from 'lucide-react';
import { formatDistanceToNow } from 'date-fns';
import { PredictionAlert } from '../../api/client';

interface PredictionCardProps {
  alert: PredictionAlert;
  isSelected: boolean;
  onSelect: () => void;
  onAnalyze: () => void;
}

export default function PredictionCard({
  alert,
  isSelected,
  onSelect,
  onAnalyze,
}: PredictionCardProps) {
  const isCritical = alert.risk_score >= 0.8;
  const isWarn = alert.risk_score >= 0.6;

  // Custom visual borders/glowing states based on severity levels
  const borderColor = isCritical ? 'border-[#EF4444]/45' : isWarn ? 'border-[#F59E0B]/35' : 'border-[#2563EB]/35';
  const glowShadow = isSelected 
    ? (isCritical ? 'shadow-[0_0_20px_rgba(239,68,68,0.2)]' : 'shadow-[0_0_20px_rgba(245,158,11,0.15)]') 
    : '';

  const badgeColor = isCritical 
    ? 'bg-[#EF4444]/10 border-[#EF4444]/30 text-[#EF4444]' 
    : 'bg-[#F59E0B]/10 border-[#F59E0B]/20 text-[#F59E0B]';

  const timeAgo = formatDistanceToNow(new Date(alert.created_at), { addSuffix: true });
  const ttiFmt = alert.time_to_impact_seconds
    ? `${Math.floor(alert.time_to_impact_seconds / 60)}m ${alert.time_to_impact_seconds % 60}s`
    : '3m 0s';

  // Dynamic recommendations matching prediction alerts
  const recommendedActions: Record<string, string> = {
    bgp_instability: 'Verify BGP session state and apply routing dampers.',
    mpls_congestion: 'Apply traffic shaping QoS rules and route backup logs via PE3.',
    link_failure: 'Pre-configure local fallback interfaces to ce-branch1.',
  };

  const currentRecommendation = recommendedActions[alert.fault_type.toLowerCase()] || 
    'Analyze telemetry metrics and load diagnostics checkbook.';

  const indicators = alert.top_features && alert.top_features.length > 0
    ? alert.top_features.map(f => {
        const isUp = ['increasing', 'spiked', 'elevated'].includes(f.direction);
        return {
          label: f.label || f.feature.replace(/_/g, ' '),
          val: `${isUp ? '↑' : '↓'} ${f.direction}`,
          cls: isUp ? 'text-[#EF4444] font-bold' : 'text-[#2563EB] font-bold'
        };
      })
    : alert.fault_type.toLowerCase().includes('congestion')
    ? [
        { label: 'Interface Utilization', val: '92% ↑', cls: 'text-[#EF4444] font-bold' },
        { label: 'Latency (ms)', val: '120 ↑', cls: 'text-[#EF4444] font-bold' },
        { label: 'Packet Loss (%)', val: '5.5% ↑', cls: 'text-[#EF4444] font-bold' },
      ]
    : [
        { label: 'BGP Flaps (5 min)', val: '8', cls: 'text-[#F59E0B] font-bold' },
        { label: 'Route changes', val: '24', cls: 'text-[#F59E0B] font-bold' },
        { label: 'Link Loss %', val: '12.5% ↑', cls: 'text-[#EF4444] font-bold' },
      ];

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ y: -2 }}
      onClick={onSelect}
      className={`bg-[#1E293B] rounded-xl p-4 border cursor-pointer select-none transition-all duration-200 ${
        isSelected ? 'ring-2 ring-[#2563EB]/80 border-transparent ' + glowShadow : borderColor
      }`}
    >
      {/* Card Header Title and Badge */}
      <div className="flex justify-between items-start mb-1">
        <div className="flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-[#EF4444] animate-pulse" />
          <h4 className="font-bold text-white text-xs uppercase tracking-wider font-mono">
            {alert.fault_type.replace(/_/g, ' ')} Predicted
          </h4>
        </div>
        <span className={`text-[8px] font-bold uppercase border px-2 py-0.5 rounded ${badgeColor}`}>
          {isCritical ? 'High Risk' : 'Medium Risk'}
        </span>
      </div>

      {/* Target Affected Device IP Node */}
      <div className="text-[10px] text-slate-500 font-medium font-mono mb-3">
        Affected Device: <span className="text-slate-300 font-semibold">{alert.node.toUpperCase()}</span>
      </div>

      {/* Metric Values Grid columns */}
      <div className="grid grid-cols-2 gap-4 border-b border-[#334155]/60 pb-3 mb-3">
        {/* Risk Score indicator bar */}
        <div className="space-y-1">
          <span className="text-[9px] text-slate-500 uppercase tracking-wider font-bold">Risk Score</span>
          <div className="font-mono text-base font-bold text-white leading-none">
            {(alert.risk_score * 100).toFixed(0)}%
          </div>
          <div className="w-full h-1 bg-slate-900 rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full ${isCritical ? 'bg-[#EF4444]' : 'bg-[#F59E0B]'}`}
              style={{ width: `${alert.risk_score * 100}%` }}
            />
          </div>
        </div>

        {/* Estimation Time to Impact */}
        <div className="space-y-1">
          <span className="text-[9px] text-slate-500 uppercase tracking-wider font-bold flex items-center gap-1">
            <Clock className="w-3 h-3 text-slate-500" /> TTI (Impact)
          </span>
          <div className="font-mono text-base font-bold text-[#F8FAFC]">
            {ttiFmt}
          </div>
        </div>
      </div>

      {/* Key Anomaly Signals (SHAP indicators) */}
      <div className="space-y-1.5 mb-3.5">
        <div className="text-[9px] text-slate-500 uppercase tracking-wider font-bold">Anomaly Indicators</div>
        <div className="space-y-1 text-[9px] font-mono">
          {indicators.map((ind, idx) => (
            <div key={idx} className="flex justify-between bg-slate-950/40 rounded px-2 py-1 border border-[#334155]/30">
              <span className="text-slate-400">{ind.label}</span>
              <span className={ind.cls}>{ind.val}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Recommended Remediation Action */}
      <div className="bg-slate-950/20 border border-[#334155]/40 rounded-lg p-2 mb-3.5 text-[9px] text-slate-400 font-sans italic leading-normal">
        <strong className="text-slate-300 not-italic block font-bold uppercase tracking-wider text-[8px] mb-0.5">Remediation</strong>
        "{currentRecommendation}"
      </div>

      {/* Footer and trigger analyze buttons */}
      <div className="flex justify-between items-center border-t border-[#334155]/40 pt-2.5">
        <span className="text-[8px] text-slate-500 font-semibold font-mono">
          Predicted {timeAgo}
        </span>
        <button
          onClick={(e) => {
            e.stopPropagation();
            onAnalyze();
          }}
          className="flex items-center gap-1.5 text-[9px] font-bold bg-[#2563EB] hover:bg-[#2563EB]/85 text-white px-3 py-1.5 rounded-lg border border-[#2563EB]/25 transition-all shadow-[0_2px_8px_rgba(37,99,235,0.25)]"
        >
          Analyze with Copilot <ArrowRight className="w-2.5 h-2.5" />
        </button>
      </div>
    </motion.div>
  );
}
