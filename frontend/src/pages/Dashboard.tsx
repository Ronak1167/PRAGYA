import React, { useState, useEffect, useCallback } from 'react';
import {
  getTopology,
  getActivePredictions,
  getNodesHealth,
  getTelemetrySnapshot,
  PredictionAlert,
  NodeHealthInfo,
  TopologyData,
  TelemetrySnapshot,
} from '../api/client';
import NetworkGraph from '../components/topology/NetworkGraph';
import TelemetryPanel from '../components/topology/TelemetryPanel';
import PredictionPanel from '../components/topology/PredictionPanel';
import ChatPanel from '../components/copilot/ChatPanel';
import { Sparkles, MessageSquareCode } from 'lucide-react';

export default function Dashboard() {
  const [topology, setTopology] = useState<TopologyData | null>(null);
  const [alerts, setAlerts] = useState<PredictionAlert[]>([]);
  const [nodesHealth, setNodesHealth] = useState<NodeHealthInfo[]>([]);
  const [selectedNode, setSelectedNode] = useState<string | null>(null);
  const [activeAlertContext, setActiveAlertContext] = useState<PredictionAlert | null>(null);
  const [telemetry, setTelemetry] = useState<TelemetrySnapshot | null>(null);

  // Poll Active Predictions
  const fetchAlerts = useCallback(async () => {
    try {
      const data = await getActivePredictions();
      setAlerts(data);
      if (data.length > 0 && !selectedNode) {
        setSelectedNode(data[0].node);
      }
    } catch (err) {
      console.error('Failed to fetch predictions:', err);
    }
  }, [selectedNode]);

  useEffect(() => {
    fetchAlerts();
    const id = setInterval(fetchAlerts, 5000);
    return () => clearInterval(id);
  }, [fetchAlerts]);

  // Load Topology
  useEffect(() => {
    getTopology()
      .then(setTopology)
      .catch((e) => console.error('Failed to load topology:', e));
  }, []);

  // Poll Node Telemetry status list
  useEffect(() => {
    const fetchHealth = () =>
      getNodesHealth()
        .then((d) => setNodesHealth(d.nodes || []))
        .catch(() => {});
    fetchHealth();
    const id = setInterval(fetchHealth, 15000);
    return () => clearInterval(id);
  }, []);

  // Poll Telemetry snapshot trends for selected node
  useEffect(() => {
    if (!selectedNode) {
      setTelemetry(null);
      return;
    }
    const fetchTelemetry = () =>
      getTelemetrySnapshot(selectedNode, 60)
        .then(setTelemetry)
        .catch((e) => console.error('Failed to load snapshot telemetry:', e));
    fetchTelemetry();
    const id = setInterval(fetchTelemetry, 15000);
    return () => clearInterval(id);
  }, [selectedNode]);

  return (
    <div className="flex-1 flex flex-col min-h-0 bg-[#0F172A] overflow-hidden select-none">
      
      {/* Upper Grid Area: Left 70% topology map, Right 30% telemetry & prediction lists */}
      <div className="flex-1 flex min-h-0 p-4 gap-4 overflow-hidden">
        
        {/* Left 70%: Network Flow Graph */}
        <div className="w-[70%] flex flex-col min-h-0 h-full">
          <NetworkGraph
            topology={topology}
            alerts={alerts}
            nodesHealth={nodesHealth}
            selectedNode={selectedNode}
            onSelectNode={setSelectedNode}
          />
        </div>

        {/* Right 30%: Telemetry Overview & Active Predictions */}
        <div className="w-[30%] flex flex-col gap-4 min-h-0 h-full">
          {/* Live Telemetry Panel */}
          <div className="h-[45%] min-h-0">
            <TelemetryPanel
              nodeId={selectedNode}
              telemetry={telemetry}
            />
          </div>

          {/* Predictions Panel list */}
          <div className="h-[55%] min-h-0">
            <PredictionPanel
              alerts={alerts}
              selectedNode={selectedNode}
              onSelectNode={setSelectedNode}
              onAnalyzeAlert={setActiveAlertContext}
            />
          </div>
        </div>

      </div>

      {/* Bottom Area: Offline AI NOC Copilot chat */}
      <div className="h-[260px] shrink-0 border-t border-[#334155] bg-[#111827] flex flex-col min-h-0 overflow-hidden">
        {/* Copilot Header */}
        <div className="px-5 py-2.5 border-b border-[#334155] bg-slate-950/20 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-2">
            <MessageSquareCode className="w-4 h-4 text-[#2563EB]" />
            <h3 className="font-bold text-white text-[11px] uppercase tracking-wider">
              PRAGYA AI NOC Copilot
            </h3>
          </div>
          <div className="flex items-center gap-1">
            <span className="w-1.5 h-1.5 rounded-full bg-[#10B981] animate-pulse" />
            <span className="text-[8px] text-[#10B981] font-bold uppercase tracking-wider">
              Phi-3 Local
            </span>
          </div>
        </div>

        {/* Chat Workspace */}
        <div className="flex-1 min-h-0">
          <ChatPanel contextAlert={activeAlertContext} />
        </div>
      </div>

    </div>
  );
}
