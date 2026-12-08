import {
  Brain,
  ListOrdered,
  Search,
  Shield,
  ShieldAlert,
  Wrench,
  MessageSquare,
  FileText,
  Clock,
  CheckCircle2,
  XCircle,
  Loader2,
  AlertTriangle,
} from 'lucide-react';
import type { ExecutionEvent } from '../../types';

interface TraceTimelineProps {
  events: ExecutionEvent[];
  selectedEventId: string | null;
  onSelectEvent: (event: ExecutionEvent) => void;
}

export default function TraceTimeline({
  events,
  selectedEventId,
  onSelectEvent,
}: TraceTimelineProps) {
  const getNodeMeta = (nodeName: string) => {
    switch ((nodeName || '').toLowerCase()) {
      case 'supervisor':
        return { icon: Brain, color: 'text-purple-400', bg: 'bg-purple-500/10 border-purple-500/20' };
      case 'planner':
        return { icon: ListOrdered, color: 'text-blue-400', bg: 'bg-blue-500/10 border-blue-500/20' };
      case 'tool_discovery':
        return { icon: Search, color: 'text-cyan-400', bg: 'bg-cyan-500/10 border-cyan-500/20' };
      case 'retrieval':
        return { icon: Search, color: 'text-indigo-400', bg: 'bg-indigo-500/10 border-indigo-500/20' };
      case 'agent':
        return { icon: MessageSquare, color: 'text-blue-400', bg: 'bg-blue-500/10 border-blue-500/20' };
      case 'guard':
      case 'permissions':
        return { icon: Shield, color: 'text-amber-400', bg: 'bg-amber-500/10 border-amber-500/20' };
      case 'approval':
        return { icon: ShieldAlert, color: 'text-red-400', bg: 'bg-red-500/10 border-red-500/20' };
      case 'tools':
      case 'execution':
        return { icon: Wrench, color: 'text-emerald-400', bg: 'bg-emerald-500/10 border-emerald-500/20' };
      case 'response':
        return { icon: MessageSquare, color: 'text-teal-400', bg: 'bg-teal-500/10 border-teal-500/20' };
      case 'finalize':
      case 'citations':
        return { icon: FileText, color: 'text-pink-400', bg: 'bg-pink-500/10 border-pink-500/20' };
      default:
        return { icon: Clock, color: 'text-gray-400', bg: 'bg-gray-500/10 border-gray-500/20' };
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status.toLowerCase()) {
      case 'completed':
      case 'success':
        return <CheckCircle2 className="w-4 h-4 text-emerald-400" />;
      case 'failed':
      case 'error':
        return <XCircle className="w-4 h-4 text-red-400" />;
      case 'running':
        return <Loader2 className="w-4 h-4 text-blue-400 animate-spin" />;
      default:
        return <AlertTriangle className="w-4 h-4 text-amber-400" />;
    }
  };

  if (events.length === 0) {
    return (
      <div className="p-8 text-center text-[#8b8d93] text-sm bg-[#1a1b26] rounded-xl border border-[#2a2b36]">
        No execution events recorded for this trace.
      </div>
    );
  }

  return (
    <div className="relative pl-6 space-y-6 before:absolute before:left-3 before:top-3 before:bottom-3 before:w-0.5 before:bg-[#2a2b36]">
      {events.map((event, idx) => {
        const meta = getNodeMeta(event.node_name ?? '');
        const Icon = meta.icon;
        const isSelected = selectedEventId === event.id;

        return (
          <div key={event.id || idx} className="relative group">
            {/* Timeline dot */}
            <div
              className={`absolute -left-6 top-3 w-6 h-6 rounded-full border flex items-center justify-center transition-all bg-[#0f1117] ${
                isSelected
                  ? 'border-blue-500 shadow-lg shadow-blue-500/20 scale-110'
                  : 'border-[#2a2b36] group-hover:border-[#383a4c]'
              }`}
            >
              <div className="w-2 h-2 rounded-full bg-blue-500" />
            </div>

            {/* Event Card */}
            <div
              onClick={() => onSelectEvent(event)}
              className={`cursor-pointer rounded-xl border p-4 transition-all duration-200 ${
                isSelected
                  ? 'bg-[#1e2030] border-blue-500 shadow-md shadow-blue-500/10'
                  : 'bg-[#1a1b26] border-[#2a2b36] hover:border-[#383a4c] hover:bg-[#1a1b26]/80'
              }`}
            >
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-3 min-w-0">
                  <div className={`p-2 rounded-lg border ${meta.bg} ${meta.color} flex-shrink-0`}>
                    <Icon className="w-4 h-4" />
                  </div>
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-white text-sm font-mono truncate">
                        {event.node_name}
                      </span>
                      <span className="px-2 py-0.5 text-[10px] rounded font-semibold bg-[#2a2b36] text-[#8b8d93] uppercase">
                        Step {idx + 1}
                      </span>
                    </div>
                    <p className="text-xs text-[#8b8d93] mt-0.5">
                      {new Date(event.timestamp).toLocaleTimeString()}{event.duration_ms != null ? ` · ${Math.round(event.duration_ms)} ms` : ''}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-3 flex-shrink-0">
                  {event.duration_ms !== undefined && (
                    <span className="px-2 py-0.5 rounded text-xs font-mono bg-[#0f1117] border border-[#232431] text-[#8b8d93]">
                      {event.duration_ms} ms
                    </span>
                  )}
                  <div className="flex items-center">{getStatusIcon(event.event_type === 'approval_requested' ? 'pending' : 'completed')}</div>
                </div>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
