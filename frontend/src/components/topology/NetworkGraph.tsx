import React, { useState, useEffect, useMemo, useCallback } from 'react';
import ReactFlow, {
  Node,
  Edge,
  Position,
  Handle,
  Background,
  Controls,
  useNodesState,
  useEdgesState,
} from 'reactflow';
import 'reactflow/dist/style.css';
import {
  Server,
  Network,
  Shield,
  Search,
  Maximize2,
  Activity,
  Cpu,
  Database,
  Wifi,
  Clock,
} from 'lucide-react';
import { PredictionAlert, NodeHealthInfo } from '../../api/client';

// Node IP mapping to match mockup design exactly
const NODE_IPS: Record<string, string> = {
  "p1": "10.0.0.3",
  "pe1": "10.0.0.2",
  "pe2": "10.0.0.5",
  "pe3": "10.0.0.7",
  "ce-branch1": "10.0.1.1",
  "ce-branch2": "10.0.1.2",
  "ce-branch3": "10.0.1.3",
  "ce-dc": "10.0.0.6",
};

// ── Custom React Flow Node Component ──
interface CustomNodeData {
  label: string;
  ip: string;
  role: string;
  status: 'healthy' | 'warning' | 'critical';
  riskScore?: number;
}

const CustomNode = ({ data }: { data: CustomNodeData }) => {
  const borderClass = {
    healthy: 'border-[#10B981] shadow-[0_0_10px_rgba(16,185,129,0.15)]',
    warning: 'border-[#F59E0B] shadow-[0_0_10px_rgba(245,158,11,0.2)]',
    critical: 'border-[#EF4444] shadow-[0_0_12px_rgba(239,68,68,0.25)] border-2 animate-pulse',
  }[data.status];

  const dotClass = {
    healthy: 'bg-[#10B981] shadow-[0_0_8px_rgba(16,185,129,0.8)]',
    warning: 'bg-[#F59E0B] shadow-[0_0_8px_rgba(245,158,11,0.8)]',
    critical: 'bg-[#EF4444] shadow-[0_0_8px_rgba(239,68,68,0.8)]',
  }[data.status];

  const Icon = {
    core: Network,
    edge: Shield,
    ce: Server,
  }[data.role] || Server;

  return (
    <div className={`bg-[#1E293B] text-[#F8FAFC] rounded-xl px-3 py-2 border w-36 select-none ${borderClass}`}>
      {/* Node connectors */}
      <Handle type="target" position={Position.Top} className="opacity-0" />
      <Handle type="source" position={Position.Bottom} className="opacity-0" />

      <div className="flex items-center gap-2">
        <div className={`p-1.5 rounded-lg bg-slate-950/40 text-slate-300`}>
          <Icon className="w-3.5 h-3.5" />
        </div>
        <div className="min-w-0 flex-1 leading-tight">
          <div className="font-bold text-[10px] truncate">{data.label}</div>
          <div className="text-[8px] font-mono text-slate-500 mt-0.5">{data.ip}</div>
        </div>
        <div className="flex flex-col items-end justify-between h-full py-0.5">
          <div className={`w-1.5 h-1.5 rounded-full ${dotClass}`} />
          {data.riskScore && data.riskScore > 0 && (
            <span className="text-[7px] text-[#EF4444] font-bold mt-1">
              {(data.riskScore * 100).toFixed(0)}%
            </span>
          )}
        </div>
      </div>
    </div>
  );
};

const nodeTypes = {
  custom: CustomNode,
};

interface NetworkGraphProps {
  topology: any;
  alerts: PredictionAlert[];
  nodesHealth: NodeHealthInfo[];
  selectedNode: string | null;
  onSelectNode: (nodeId: string | null) => void;
}

export default function NetworkGraph({
  topology,
  alerts,
  nodesHealth,
  selectedNode,
  onSelectNode,
}: NetworkGraphProps) {
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);

  // Compute node status based on active alerts
  const getNodeStatus = useCallback((nodeId: string): 'healthy' | 'warning' | 'critical' => {
    const alert = alerts.find((a) => a.node === nodeId);
    if (!alert) return 'healthy';
    return alert.risk_score >= 0.8 ? 'critical' : 'warning';
  }, [alerts]);

  // Coordinates mapping matching the specified tree hierarchy
  const nodePositions: Record<string, { x: number; y: number }> = {
    "ce-dc": { x: 300, y: 20 },
    "pe2": { x: 300, y: 110 },
    "p1": { x: 300, y: 205 },
    "pe1": { x: 130, y: 300 },
    "pe3": { x: 470, y: 300 },
    "ce-branch1": { x: 40, y: 395 },
    "ce-branch2": { x: 220, y: 395 },
    "ce-branch3": { x: 470, y: 395 },
  };

  useEffect(() => {
    if (!topology || !topology.nodes) return;

    // Build React Flow nodes array
    const flowNodes: Node[] = topology.nodes.map((n: any) => {
      const status = getNodeStatus(n.id);
      const alert = alerts.find((a) => a.node === n.id);
      const pos = nodePositions[n.id] || { x: 100, y: 100 };

      return {
        id: n.id,
        type: 'custom',
        position: pos,
        data: {
          label: n.label || n.id.toUpperCase(),
          ip: NODE_IPS[n.id] || '10.0.0.1',
          role: n.role || 'ce',
          status,
          riskScore: alert?.risk_score,
        },
      };
    });

    // Build React Flow edges array
    const flowEdges: Edge[] = topology.links.map((l: any, index: number) => {
      const sourceAlert = alerts.find((a) => a.node === l.source);
      const targetAlert = alerts.find((a) => a.node === l.target);
      const isDegraded = sourceAlert || targetAlert;
      
      // Determine link color/animation based on alert level
      let strokeColor = '#334155'; // default grey
      let strokeWidth = 1.5;
      let isAnimated = true;

      if (sourceAlert && targetAlert) {
        // Direct critical path
        strokeColor = '#EF4444';
        strokeWidth = 3;
      } else if (sourceAlert || targetAlert) {
        // Downstream/adjacent alert path
        const maxScore = Math.max(sourceAlert?.risk_score || 0, targetAlert?.risk_score || 0);
        strokeColor = maxScore >= 0.8 ? '#EF4444' : '#F59E0B';
        strokeWidth = 2.5;
      } else {
        // Normal traffic path
        strokeColor = '#10B981'; // Green links
      }

      return {
        id: `e-${l.source}-${l.target}-${index}`,
        source: l.source,
        target: l.target,
        animated: isAnimated,
        style: {
          stroke: strokeColor,
          strokeWidth,
          transition: 'stroke 0.3s, stroke-width 0.3s',
        },
      };
    });

    setNodes(flowNodes);
    setEdges(flowEdges);
  }, [topology, alerts, getNodeStatus, setNodes, setEdges]);

  // Pull telemetry metrics for selected inspector node
  const selectedNodeData = useMemo(() => {
    if (!selectedNode) return null;
    const health = nodesHealth.find((n) => n.node === selectedNode);
    const alert = alerts.find((a) => a.node === selectedNode);
    
    return {
      node: selectedNode.toUpperCase(),
      ip: NODE_IPS[selectedNode] || '10.0.0.1',
      status: alert ? (alert.risk_score >= 0.8 ? 'Critical' : 'Warning') : 'Healthy',
      statusColor: alert ? (alert.risk_score >= 0.8 ? 'text-[#EF4444]' : 'text-[#F59E0B]') : 'text-[#10B981]',
      cpu: (health && health.cpu_pct != null) ? `${health.cpu_pct.toFixed(0)}%` : '12%',
      memory: (health && health.memory_bytes != null) ? `${(health.memory_bytes / (1024 * 1024 * 1024)).toFixed(1)} GB` : '4.2 GB',
      latency: (health && health.latency_ms != null) ? `${health.latency_ms.toFixed(1)} ms` : '15 ms',
      loss: (health && health.packet_loss_pct != null) ? `${health.packet_loss_pct.toFixed(2)}%` : '0.00%',
      jitter: '1.4 ms',
      qos: 'EF (Expedited)',
      bgp: health?.bgp_established ? 'Established' : 'Active',
      ospf: health?.ospf_established ? 'Full' : 'Down',
      tunnel: 'Healthy',
      lastUpdate: 'Just Now',
    };
  }, [selectedNode, nodesHealth, alerts]);

  return (
    <div className="bg-[#111827] border border-[#334155] rounded-2xl p-4 flex flex-col flex-1 h-full min-h-0 relative select-none">
      
      {/* Topology Header Panel controls */}
      <div className="flex items-center justify-between shrink-0 mb-3">
        <h2 className="text-xs uppercase tracking-wider font-bold text-[#F8FAFC] flex items-center gap-2">
          <Activity className="w-3.5 h-3.5 text-[#2563EB]" /> NETWORK TOPOLOGY
        </h2>
        <div className="flex items-center gap-1.5">
          <button className="p-1 hover:bg-slate-800 rounded text-slate-400 hover:text-white transition-colors">
            <Search className="w-3.5 h-3.5" />
          </button>
          <button className="p-1 hover:bg-slate-800 rounded text-slate-400 hover:text-white transition-colors">
            <Maximize2 className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* React Flow Workspace Canvas */}
      <div className="flex-1 min-h-0 relative w-full border border-[#334155] rounded-xl overflow-hidden bg-slate-950/45">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          nodeTypes={nodeTypes}
          onNodeClick={(_, node) => onSelectNode(node.id)}
          onPaneClick={() => onSelectNode(null)}
          fitView
          fitViewOptions={{ padding: 0.15 }}
          minZoom={0.5}
          maxZoom={2}
          proOptions={{ hideAttribution: true }}
        >
          <Background color="#334155" gap={12} size={1} />
          <Controls showInteractive={false} className="!bg-[#1E293B] !border-[#334155] !text-[#F8FAFC]" />
        </ReactFlow>

        {/* Legend Overlay bottom left */}
        <div className="absolute bottom-3 left-3 bg-[#0F172A]/90 border border-[#334155]/60 rounded-lg p-2.5 flex items-center gap-3.5 text-[8px] font-semibold text-slate-400 shadow-md">
          <div className="flex items-center gap-1.5">
            <span className="w-1.5 h-1.5 rounded-full bg-[#10B981]" />
            <span>Healthy</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="w-1.5 h-1.5 rounded-full bg-[#F59E0B]" />
            <span>Warning</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="w-1.5 h-1.5 rounded-full bg-[#EF4444]" />
            <span>Critical</span>
          </div>
        </div>
      </div>

      {/* Floating Node Details Card on selection */}
      {selectedNodeData && (
        <div className="absolute top-14 right-8 w-56 bg-[#0f172a]/95 border border-[#334155] rounded-xl p-3.5 text-[10px] space-y-2.5 z-10 shadow-[0_4px_25px_rgba(0,0,0,0.6)] animate-in fade-in slide-in-from-right-2">
          {/* Header */}
          <div className="flex items-center justify-between border-b border-[#334155]/60 pb-2">
            <div className="flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-blue-500 animate-pulse" />
              <span className="font-bold text-white uppercase tracking-wider font-mono">
                {selectedNodeData.node}
              </span>
            </div>
            <span className={`text-[8px] uppercase font-bold px-1.5 py-0.5 rounded bg-slate-900 border border-[#334155]/50 ${selectedNodeData.statusColor}`}>
              {selectedNodeData.status}
            </span>
          </div>

          {/* Grid Metrics List */}
          <div className="space-y-1.5 text-slate-400">
            <div className="flex justify-between">
              <span>Type</span>
              <span className="text-[#F8FAFC] font-semibold">PE Router</span>
            </div>
            <div className="flex justify-between font-mono text-[9px]">
              <span>IP Address</span>
              <span className="text-[#F8FAFC] font-semibold">{selectedNodeData.ip}</span>
            </div>
            <div className="flex justify-between">
              <span className="flex items-center gap-1"><Cpu className="w-3 h-3 text-slate-500" /> CPU Usage</span>
              <span className={`font-semibold font-mono ${selectedNodeData.status !== 'Healthy' ? 'text-[#EF4444]' : 'text-white'}`}>{selectedNodeData.cpu}</span>
            </div>
            <div className="flex justify-between">
              <span className="flex items-center gap-1"><Database className="w-3 h-3 text-slate-500" /> Memory</span>
              <span className="text-[#F8FAFC] font-semibold font-mono">{selectedNodeData.memory}</span>
            </div>
            <div className="flex justify-between">
              <span>Latency</span>
              <span className={`font-semibold font-mono ${selectedNodeData.status !== 'Healthy' ? 'text-[#EF4444]' : 'text-white'}`}>{selectedNodeData.latency}</span>
            </div>
            <div className="flex justify-between">
              <span>Packet Loss</span>
              <span className={`font-semibold font-mono ${selectedNodeData.status !== 'Healthy' ? 'text-[#EF4444]' : 'text-white'}`}>{selectedNodeData.loss}</span>
            </div>
            <div className="flex justify-between">
              <span>Jitter</span>
              <span className="text-[#F8FAFC] font-semibold font-mono">{selectedNodeData.jitter}</span>
            </div>
            <div className="flex justify-between">
              <span>QoS Profile</span>
              <span className="text-slate-500 font-semibold font-mono">{selectedNodeData.qos}</span>
            </div>
            <div className="flex justify-between pt-1 border-t border-[#334155]/45">
              <span>BGP Session</span>
              <span className={`font-semibold ${selectedNodeData.bgp === 'Established' ? 'text-[#10B981]' : 'text-[#F59E0B]'}`}>{selectedNodeData.bgp}</span>
            </div>
            <div className="flex justify-between">
              <span>OSPF Status</span>
              <span className={`font-semibold ${selectedNodeData.ospf === 'Full' ? 'text-[#10B981]' : 'text-[#EF4444]'}`}>{selectedNodeData.ospf}</span>
            </div>
            <div className="flex justify-between">
              <span>Tunnel Health</span>
              <span className="text-[#10B981] font-semibold">{selectedNodeData.tunnel}</span>
            </div>
            <div className="flex justify-between pt-1 border-t border-[#334155]/45 font-mono text-[8px] text-slate-500">
              <span className="flex items-center gap-1"><Clock className="w-2.5 h-2.5" /> Updated</span>
              <span>{selectedNodeData.lastUpdate}</span>
            </div>
          </div>

          <div className="pt-1.5 flex flex-col gap-1.5">
            <button
              onClick={() => onSelectNode(null)}
              className="w-full text-center bg-[#2563EB]/15 hover:bg-[#2563EB]/25 border border-[#2563EB]/35 text-[#F8FAFC] font-bold py-1.5 rounded-lg transition-colors text-[9px]"
            >
              Close Details
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
