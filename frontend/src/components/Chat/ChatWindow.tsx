import { useEffect, useRef, useState } from "react";
import { Loader2 } from "lucide-react";
import type { AgentEvent, Message } from "../../types";
import { getConversation, streamChat } from "../../services/chat";
import { decideApproval } from "../../services/approvals";
import MessageBubble, { type UIMessage } from "./MessageBubble";
import ChatInput from "./ChatInput";

const SUGGESTIONS = [
  "How many leave days can I carry forward, and until when?",
  "What was our 2025 profit margin and revenue growth vs 2024?",
  "What is the average leave balance in each department? Show a table.",
  "Create a report summarising headcount by department.",
];

function fromStored(m: Message): UIMessage {
  const meta = (m.metadata ?? {}) as Record<string, any>;
  return {
    id: m.id,
    role: m.role === "user" ? "user" : "assistant",
    content: m.content,
    citations: meta.citations,
    toolsUsed: meta.tools_used,
    error: meta.status === "failed",
    approval: meta.approval ? { ...meta.approval, state: "pending" } : undefined,
  };
}

const POLL_MS = 3000;

interface Props {
  conversationId?: string;
  onConversationCreated?: (id: string) => void;
}

export default function ChatWindow({ conversationId, onConversationCreated }: Props) {
  const [messages, setMessages] = useState<UIMessage[]>([]);
  const [busy, setBusy] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(!!conversationId);
  const convId = useRef(conversationId);
  const bottomRef = useRef<HTMLDivElement>(null);

  // Load history once, for the conversation this window was mounted with. A chat that
  // gets its id mid-stream must not reload, or the in-flight reply would be replaced.
  // If the agent is still answering (the user left and came back), show it working and
  // poll until the answer is saved.
  useEffect(() => {
    const initialId = convId.current;
    if (!initialId) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const show = (c: { messages?: Message[]; running?: boolean }) => {
      const stored = (c.messages ?? []).map(fromStored);
      setMessages(c.running
        ? [...stored, { id: "pending-answer", role: "assistant", content: "", steps: [], running: true }]
        : stored);
      setBusy(!!c.running);
    };
    const load = () =>
      getConversation(initialId)
        .then((c) => {
          if (cancelled) return;
          show(c);
          if (c.running) timer = setTimeout(load, POLL_MS);
        })
        .catch(() => {
          if (!cancelled) setBusy(false);
        });

    load().finally(() => !cancelled && setLoadingHistory(false));
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const patch = (id: string, update: Partial<UIMessage> | ((m: UIMessage) => Partial<UIMessage>)) =>
    setMessages((all) => all.map((m) => (m.id === id ? { ...m, ...(typeof update === "function" ? update(m) : update) } : m)));

  const handleSend = async (text: string) => {
    const placeholderId = crypto.randomUUID();
    setMessages((m) => [
      ...m,
      { id: crypto.randomUUID(), role: "user", content: text },
      { id: placeholderId, role: "assistant", content: "", steps: [], running: true },
    ]);
    setBusy(true);

    const onEvent = (event: AgentEvent) => {
      switch (event.type) {
        case "start":
          if (!convId.current) {
            convId.current = event.conversation_id;
            onConversationCreated?.(event.conversation_id);
          }
          break;
        case "step":
          patch(placeholderId, (m) => ({ steps: [...(m.steps ?? []), event] }));
          break;
        case "final":
          patch(placeholderId, { running: false, content: event.content, citations: event.citations, toolsUsed: event.tools_used });
          break;
        case "approval_required":
          patch(placeholderId, { running: false, content: event.content, approval: { ...event.approval, state: "pending" } });
          break;
        case "error":
          patch(placeholderId, { running: false, error: true, content: `Something went wrong: ${event.message}` });
          break;
      }
    };

    try {
      await streamChat(text, convId.current, onEvent);
    } catch (err: any) {
      patch(placeholderId, { running: false, error: true, content: err?.message ?? "Request failed" });
    } finally {
      setBusy(false);
    }
  };

  const handleDecide = async (message: UIMessage, approved: boolean) => {
    const approval = message.approval!;
    patch(message.id, { approval: { ...approval, state: "deciding" } });
    setBusy(true);
    try {
      const { outcome } = await decideApproval(approval.approval_id, approved);
      patch(message.id, { approval: { ...approval, state: approved ? "approved" : "rejected" } });
      const next: UIMessage = {
        id: outcome.message_id ?? crypto.randomUUID(),
        role: "assistant",
        content: outcome.content ?? outcome.message ?? "",
        citations: outcome.citations,
        toolsUsed: outcome.tools_used,
        error: outcome.type === "error",
        approval: outcome.type === "approval_required" ? { ...outcome.approval, state: "pending" } : undefined,
      };
      setMessages((m) => [...m, next]);
    } catch (err: any) {
      const detail = err?.response?.data?.detail ?? "Decision failed";
      patch(message.id, { approval: { ...approval, state: "error", note: detail } });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col h-full">
      <div className="flex-1 overflow-auto space-y-4 py-4">
        {loadingHistory ? (
          <div className="flex justify-center pt-20">
            <Loader2 className="w-6 h-6 text-blue-500 animate-spin" />
          </div>
        ) : messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-gray-500 px-6">
            <p className="text-2xl font-semibold bg-gradient-to-r from-blue-400 to-purple-400 bg-clip-text text-transparent mb-2">
              Agent Nexus
            </p>
            <p className="text-sm mb-6">Ask about company documents, query business data, or have the agent write a report.</p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 max-w-2xl w-full">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => handleSend(s)}
                  className="text-left text-xs p-3 rounded-lg border border-[#2d2e3f] bg-[#1a1b26] hover:border-blue-500/50 hover:text-gray-200 transition-colors"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((m) => <MessageBubble key={m.id} message={m} onDecide={handleDecide} />)
        )}
        <div ref={bottomRef} />
      </div>
      <ChatInput onSend={handleSend} disabled={busy} />
    </div>
  );
}
