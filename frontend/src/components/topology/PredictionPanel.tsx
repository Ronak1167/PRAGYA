import React from 'react';
import { ShieldAlert } from 'lucide-react';
import { PredictionAlert } from '../../api/client';
import PredictionCard from './PredictionCard';

interface PredictionPanelProps {
  alerts: PredictionAlert[];
  selectedNode: string | null;
  onSelectNode: (nodeId: string | null) => void;
  onAnalyzeAlert: (alert: PredictionAlert) => void;
}

export default function PredictionPanel({
  alerts,
  selectedNode,
  onSelectNode,
  onAnalyzeAlert,
}: PredictionPanelProps) {
  return (
    <div className="bg-[#111827] border border-[#334155] rounded-2xl p-4 flex flex-col h-full min-h-0 select-none">
      {/* Header */}
      <div className="flex items-center justify-between shrink-0 mb-3.5 border-b border-[#334155]/60 pb-2">
        <div className="flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-[#EF4444]" />
          <h2 className="text-xs uppercase tracking-wider font-bold text-[#F8FAFC]">
            Active Predictions
          </h2>
          <span className="bg-[#EF4444]/15 border border-[#EF4444]/30 text-[#EF4444] text-[9px] font-bold px-1.5 py-0.2 rounded-full leading-none">
            {alerts.length}
          </span>
        </div>
        <a
          href="#"
          onClick={(e) => e.preventDefault()}
          className="text-[9px] text-[#2563EB] hover:underline font-bold uppercase tracking-wider"
        >
          View History
        </a>
      </div>

      {/* Scrollable Prediction Cards List */}
      <div className="flex-1 overflow-y-auto pr-1 space-y-3 min-h-0">
        {alerts.length > 0 ? (
          alerts
            .slice()
            .sort((a, b) => b.risk_score - a.risk_score)
            .map((alert) => (
              <PredictionCard
                key={alert.id}
                alert={alert}
                isSelected={selectedNode === alert.node}
                onSelect={() => onSelectNode(alert.node)}
                onAnalyze={() => onAnalyzeAlert(alert)}
              />
            ))
        ) : (
          <div className="flex flex-col items-center justify-center h-full text-center p-6 border border-[#334155]/40 rounded-xl bg-slate-950/20">
            <div className="w-10 h-10 rounded-full bg-[#10B981]/10 border border-[#10B981]/30 flex items-center justify-center mb-2.5">
              <span className="text-base text-[#10B981]">✓</span>
            </div>
            <p className="text-xs font-bold text-gray-200">No Failures Predicted</p>
            <p className="text-[10px] text-slate-500 mt-1 leading-normal">
              Network anomalies are within baseline tolerances.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
