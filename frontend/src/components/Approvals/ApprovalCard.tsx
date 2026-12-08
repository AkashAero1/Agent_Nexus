import { useState } from 'react';
import { ShieldAlert, Check, X, Clock, Terminal, ChevronDown, ChevronUp, AlertTriangle } from 'lucide-react';
import type { ApprovalRequest } from '../../types';

interface ApprovalCardProps {
  request: ApprovalRequest;
  onApprove: (id: string) => Promise<void>;
  onReject: (id: string, reason?: string) => Promise<void>;
}

export default function ApprovalCard({ request, onApprove, onReject }: ApprovalCardProps) {
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState('');
  const [processing, setProcessing] = useState(false);
  const [showArgs, setShowArgs] = useState(true);

  const riskBadge = {
    low: { bg: 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400', label: 'LOW' },
    medium: { bg: 'bg-amber-500/10 border-amber-500/20 text-amber-400', label: 'MEDIUM' },
    high: { bg: 'bg-orange-500/10 border-orange-500/20 text-orange-400', label: 'HIGH' },
    critical: { bg: 'bg-red-500/15 border-red-500/30 text-red-400 animate-pulse', label: 'CRITICAL' },
  }[request.risk as 'low' | 'medium' | 'high' | 'critical'] || {
    bg: 'bg-blue-500/10 border-blue-500/20 text-blue-400',
    label: request.risk || 'UNKNOWN',
  };

  const handleApprove = async () => {
    setProcessing(true);
    try {
      await onApprove(request.id);
    } finally {
      setProcessing(false);
    }
  };

  const handleReject = async () => {
    setProcessing(true);
    try {
      await onReject(request.id, reason);
      setRejecting(false);
    } finally {
      setProcessing(false);
    }
  };

  const isPending = request.status === 'pending';

  return (
    <div
      className={`rounded-xl border transition-all duration-200 overflow-hidden bg-[#1a1b26] ${
        request.risk === 'critical'
          ? 'border-red-500/40 shadow-lg shadow-red-500/5'
          : 'border-[#2a2b36] hover:border-[#383a4c]'
      }`}
    >
      <div className="p-5">
        <div className="flex items-start justify-between gap-4 mb-4">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-lg bg-red-500/10 text-red-400">
              <ShieldAlert className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="font-semibold text-white text-base font-mono">{request.tool_name}</h3>
                <span className={`px-2 py-0.5 rounded text-[11px] font-bold border ${riskBadge.bg}`}>
                  {riskBadge.label} RISK
                </span>
                <span
                  className={`px-2 py-0.5 rounded text-[11px] font-medium uppercase ${
                    request.status === 'pending'
                      ? 'bg-amber-500/10 text-amber-400 border border-amber-500/20'
                      : request.status === 'approved'
                      ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                      : 'bg-red-500/10 text-red-400 border border-red-500/20'
                  }`}
                >
                  {request.status}
                </span>
              </div>
              <p className="text-xs text-[#8b8d93] mt-1 flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5" />
                Execution ID: <span className="font-mono text-[#e1e2e6]">{request.execution_id}</span>
                <span className="mx-1">·</span>
                {new Date(request.created_at).toLocaleString()}
              </p>
            </div>
          </div>

          {isPending && (
            <div className="flex items-center gap-2">
              <button
                onClick={handleApprove}
                disabled={processing}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-white text-xs font-medium transition-colors disabled:opacity-50"
              >
                <Check className="w-3.5 h-3.5" />
                Approve
              </button>
              <button
                onClick={() => setRejecting(!rejecting)}
                disabled={processing}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 hover:bg-red-500/20 text-xs font-medium transition-colors disabled:opacity-50"
              >
                <X className="w-3.5 h-3.5" />
                Reject
              </button>
            </div>
          )}
        </div>

        {/* Arguments toggle & JSON view */}
        <div className="mt-3">
          <button
            onClick={() => setShowArgs(!showArgs)}
            className="flex items-center gap-1 text-xs text-[#8b8d93] hover:text-white font-medium mb-1.5"
          >
            <Terminal className="w-3.5 h-3.5 text-blue-400" />
            <span>Target Invocation Arguments</span>
            {showArgs ? <ChevronUp className="w-3 h-3 ml-1" /> : <ChevronDown className="w-3 h-3 ml-1" />}
          </button>
          {showArgs && (
            <pre className="p-3 rounded-lg bg-[#0f1117] border border-[#232431] text-xs font-mono text-emerald-400/90 overflow-x-auto max-h-48 leading-relaxed">
              {JSON.stringify(request.tool_arguments, null, 2)}
            </pre>
          )}
        </div>

        {/* Rejection reason prompt */}
        {rejecting && isPending && (
          <div className="mt-4 p-4 rounded-lg bg-[#0f1117] border border-red-500/20">
            <div className="flex items-center gap-1.5 text-xs text-red-400 font-semibold mb-2">
              <AlertTriangle className="w-4 h-4" />
              Provide reason for rejecting this tool invocation:
            </div>
            <textarea
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="e.g., Unsafe SQL query pattern or invalid scope parameter"
              rows={2}
              className="w-full p-2.5 rounded-md bg-[#1a1b26] border border-[#2a2b36] text-white text-xs placeholder-[#8b8d93] focus:outline-none focus:border-red-500 resize-none"
            />
            <div className="flex justify-end gap-2 mt-2">
              <button
                onClick={() => setRejecting(false)}
                className="px-3 py-1 text-xs text-[#8b8d93] hover:text-white"
              >
                Cancel
              </button>
              <button
                onClick={handleReject}
                disabled={processing}
                className="px-3 py-1 bg-red-500 hover:bg-red-600 text-white rounded text-xs font-medium transition-colors"
              >
                Confirm Rejection
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
