import { useState } from "react";
import { Check, Clock, Copy } from "lucide-react";
import type { ExecutionEvent } from "../../types";

const LABELS: Record<string, string> = {
  node_completed: "Node completed",
  approval_requested: "Paused for human approval",
  approval_decided: "Approval decided, resumed",
};

export default function TraceDetail({ event }: { event: ExecutionEvent | null }) {
  const [copied, setCopied] = useState(false);

  if (!event) {
    return (
      <div className="p-8 text-center text-[#8b8d93] text-sm bg-[#1a1b26] rounded-xl border border-[#2a2b36]">
        Select a step to inspect it.
      </div>
    );
  }

  const json = JSON.stringify(event.data ?? {}, null, 2);
  const copy = () => {
    navigator.clipboard.writeText(json);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="bg-[#1a1b26] rounded-xl border border-[#2a2b36] p-5 space-y-4">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white font-mono">{event.node_name ?? "event"}</h2>
          <p className="text-xs text-[#8b8d93] mt-1">{LABELS[event.event_type] ?? event.event_type}</p>
        </div>
        <div className="text-right text-xs text-[#8b8d93] space-y-1">
          {event.duration_ms != null && (
            <div className="flex items-center gap-1 justify-end font-mono">
              <Clock className="w-3.5 h-3.5" /> {Math.round(event.duration_ms)} ms
            </div>
          )}
          <div>{new Date(event.timestamp).toLocaleString()}</div>
        </div>
      </div>
      <div>
        <div className="flex items-center justify-between mb-1.5">
          <span className="text-xs font-semibold text-gray-300">Recorded data</span>
          <button onClick={copy} className="flex items-center gap-1 text-xs text-[#8b8d93] hover:text-white">
            {copied ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />} {copied ? "Copied" : "Copy"}
          </button>
        </div>
        <pre className="max-h-[28rem] overflow-auto rounded-lg bg-[#0d0e15] border border-[#232431] p-3 text-xs text-gray-300 font-mono whitespace-pre-wrap break-words">
          {json}
        </pre>
      </div>
    </div>
  );
}
