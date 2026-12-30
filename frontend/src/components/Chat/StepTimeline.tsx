import { useState } from "react";
import { Brain, ChevronDown, ChevronRight, FileSearch, Flag, Loader2, Shield, Sparkles, Wrench } from "lucide-react";
import clsx from "clsx";
import type { AgentStep } from "../../types";

const NODE_META: Record<string, { label: string; icon: typeof Brain; color: string }> = {
  supervisor: { label: "Supervisor", icon: Brain, color: "text-purple-400" },
  retrieval: { label: "Hybrid retrieval", icon: FileSearch, color: "text-cyan-400" },
  agent: { label: "Agent (LLM)", icon: Sparkles, color: "text-blue-400" },
  guard: { label: "Policy guard", icon: Shield, color: "text-amber-400" },
  tools: { label: "MCP tools", icon: Wrench, color: "text-emerald-400" },
  finalize: { label: "Citations & grounding check", icon: Flag, color: "text-gray-400" },
};

function describe(step: AgentStep): string {
  const s = step.summary || {};
  switch (step.node) {
    case "supervisor":
      if (s.intent === "blocked") return "guardrail: request blocked";
      return `intent: ${s.intent}${s.plan?.length ? ` · plan: ${s.plan.join(" → ")}` : ""}`;
    case "retrieval":
      if (!s.passages) return "no matching passages";
      return `${s.passages} passages from ${(s.files || []).join(", ")}${s.guardrail ? ` · guardrail: ${s.guardrail}` : ""}`;
    case "agent":
      return s.action === "call_tools"
        ? `wants to call ${s.tools.map((t: any) => t.name).join(", ")}`
        : "wrote the answer";
    case "guard":
      return (s.verdicts || []).map((v: any) => `${v.tool}: ${v.status}`).join(", ");
    case "tools":
      return (s.results || []).map((r: any) => `${r.tool} ${r.status} (${Math.round(r.duration_ms ?? 0)} ms)`).join(", ");
    case "finalize":
      return `${s.citations} verified citation${s.citations === 1 ? "" : "s"}${
        s.unsupported_claims ? ` · ${s.unsupported_claims} unsupported claim${s.unsupported_claims === 1 ? "" : "s"}` : ""}`;
    default:
      return "";
  }
}

export default function StepTimeline({ steps, running }: { steps: AgentStep[]; running?: boolean }) {
  const [open, setOpen] = useState(false);
  if (!steps.length && !running) return null;
  const total = steps.reduce((sum, s) => sum + (s.duration_ms || 0), 0);
  const expanded = open || running;

  return (
    <div className="mb-2 text-xs">
      <button
        onClick={() => setOpen(!open)}
        className="flex items-center gap-1.5 text-[#8b8d93] hover:text-gray-300 transition-colors"
      >
        {expanded ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
        {running ? (
          <span className="flex items-center gap-1.5 text-blue-400">
            <Loader2 className="w-3.5 h-3.5 animate-spin" /> Working… {steps.length} steps
          </span>
        ) : (
          <span>
            {steps.length} steps · {(total / 1000).toFixed(1)} s
          </span>
        )}
      </button>
      {expanded && (
        <ol className="mt-2 ml-1.5 border-l border-[#2d2e3f] pl-3 space-y-1.5">
          {steps.map((step, i) => {
            const meta = NODE_META[step.node] ?? NODE_META.finalize;
            const Icon = meta.icon;
            return (
              <li key={i} className="flex items-start gap-2">
                <Icon className={clsx("w-3.5 h-3.5 mt-0.5 shrink-0", meta.color)} />
                <span className="text-gray-300 font-medium shrink-0">{meta.label}</span>
                <span className="text-[#8b8d93] truncate">{describe(step)}</span>
                <span className="ml-auto text-[#5c5e66] font-mono shrink-0">{Math.round(step.duration_ms)} ms</span>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}
