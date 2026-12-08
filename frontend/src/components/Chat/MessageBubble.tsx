import { Bot, Check, Loader2, ShieldAlert, User, Wrench, X } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import clsx from "clsx";
import type { AgentStep, ApprovalPayload, Citation } from "../../types";
import CitationCard from "./CitationCard";
import StepTimeline from "./StepTimeline";

export interface UIMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  steps?: AgentStep[];
  citations?: Citation[];
  toolsUsed?: string[];
  approval?: ApprovalPayload & { state: "pending" | "deciding" | "approved" | "rejected" | "error"; note?: string };
  running?: boolean;
  error?: boolean;
}

interface Props {
  message: UIMessage;
  onDecide?: (message: UIMessage, approved: boolean) => void;
}

function ApprovalPanel({ message, onDecide }: Props) {
  const a = message.approval!;
  return (
    <div className="mt-3 rounded-lg border border-amber-500/30 bg-amber-500/5 p-3">
      <div className="flex items-center gap-2 text-amber-300 text-xs font-semibold">
        <ShieldAlert className="w-4 h-4" /> Human approval required · risk {a.risk}
      </div>
      <div className="mt-2 text-xs text-gray-300">
        Tool <code className="text-amber-200">{a.tool_name}</code> with arguments:
      </div>
      <pre className="mt-1 max-h-40 overflow-auto rounded bg-[#0d0e15] p-2 text-[11px] text-gray-300 whitespace-pre-wrap">
        {JSON.stringify(a.arguments, null, 2)}
      </pre>
      {a.state === "pending" || a.state === "deciding" ? (
        <div className="mt-3 flex gap-2">
          <button
            disabled={a.state === "deciding"}
            onClick={() => onDecide?.(message, true)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-medium disabled:opacity-50"
          >
            {a.state === "deciding" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Check className="w-3.5 h-3.5" />}
            Approve & run
          </button>
          <button
            disabled={a.state === "deciding"}
            onClick={() => onDecide?.(message, false)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-[#2a2b36] hover:bg-red-600/80 text-gray-200 text-xs font-medium disabled:opacity-50"
          >
            <X className="w-3.5 h-3.5" /> Reject
          </button>
        </div>
      ) : (
        <div className={clsx("mt-2 text-xs font-medium", a.state === "approved" ? "text-emerald-400" : "text-red-400")}>
          {a.note ?? (a.state === "approved" ? "Approved" : "Rejected")}
        </div>
      )}
    </div>
  );
}

export default function MessageBubble({ message, onDecide }: Props) {
  const isUser = message.role === "user";

  return (
    <div className={clsx("flex gap-3 px-4", isUser ? "justify-end" : "justify-start")}>
      {!isUser && (
        <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-600 to-purple-600 flex items-center justify-center shrink-0 mt-1">
          <Bot className="w-4 h-4 text-white" />
        </div>
      )}
      <div
        className={clsx(
          "rounded-2xl px-4 py-3 text-sm",
          isUser
            ? "max-w-[70%] bg-blue-600 text-white rounded-br-md"
            : "max-w-[80%] min-w-[14rem] bg-[#1a1b26] border border-[#2d2e3f] text-gray-200 rounded-bl-md",
          message.error && "border-red-500/40"
        )}
      >
        {isUser ? (
          <p className="whitespace-pre-wrap">{message.content}</p>
        ) : (
          <>
            <StepTimeline steps={message.steps ?? []} running={message.running} />
            {message.content && (
              <div className="markdown-content max-w-none">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
              </div>
            )}
            {message.approval && <ApprovalPanel message={message} onDecide={onDecide} />}
            {!!message.toolsUsed?.length && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {message.toolsUsed.map((t) => (
                  <span key={t} className="flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 text-[10px] font-mono">
                    <Wrench className="w-3 h-3" /> {t}
                  </span>
                ))}
              </div>
            )}
            {!!message.citations?.length && (
              <div className="mt-3 space-y-1.5">
                {message.citations.map((c) => (
                  <CitationCard key={c.ref} citation={c} />
                ))}
              </div>
            )}
          </>
        )}
      </div>
      {isUser && (
        <div className="w-8 h-8 rounded-lg bg-[#24253a] flex items-center justify-center shrink-0 mt-1">
          <User className="w-4 h-4 text-gray-400" />
        </div>
      )}
    </div>
  );
}
