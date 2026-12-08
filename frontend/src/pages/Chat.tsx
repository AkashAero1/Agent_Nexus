import { useEffect, useState } from "react";
import { MessageSquare, Plus, Trash2 } from "lucide-react";
import clsx from "clsx";
import { formatDistanceToNow } from "date-fns";
import { deleteConversation, getConversations } from "../services/chat";
import ChatWindow from "../components/Chat/ChatWindow";
import type { Conversation } from "../types";

export default function Chat() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  // Changing the key mounts a fresh ChatWindow; a new chat keeps its key once created.
  const [windowKey, setWindowKey] = useState("new");

  const refresh = () => getConversations().then(setConversations).catch(() => undefined);
  useEffect(() => {
    refresh();
  }, []);

  const open = (id: string | null) => {
    setActiveId(id);
    setWindowKey(id ?? `new-${Date.now()}`);
  };

  const remove = async (id: string) => {
    await deleteConversation(id);
    if (id === activeId) open(null);
    refresh();
  };

  return (
    <div className="flex h-full">
      <div className="w-72 border-r border-[#2a2b36] bg-[#0f1117] flex flex-col">
        <div className="p-4 border-b border-[#2a2b36]">
          <button
            onClick={() => open(null)}
            className="w-full flex items-center justify-center gap-2 py-2.5 px-4 bg-gradient-to-r from-blue-500 to-purple-600 text-white font-medium rounded-lg hover:from-blue-600 hover:to-purple-700 transition-all"
          >
            <Plus className="w-4 h-4" /> New chat
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {conversations.length === 0 && (
            <div className="p-6 text-center text-[#8b8d93] text-sm">
              <MessageSquare className="w-8 h-8 mx-auto mb-2 opacity-50" />
              No conversations yet
            </div>
          )}
          {conversations.map((c) => (
            <div
              key={c.id}
              className={clsx(
                "group flex items-start gap-2 p-3 rounded-lg cursor-pointer transition-colors",
                activeId === c.id ? "bg-[#1a1b26] border border-[#2a2b36]" : "hover:bg-[#1a1b26]/50"
              )}
              onClick={() => open(c.id)}
            >
              <MessageSquare className={clsx("w-4 h-4 mt-0.5 shrink-0", activeId === c.id ? "text-blue-400" : "text-[#8b8d93]")} />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium truncate text-[#e1e2e6]">{c.title || "New conversation"}</p>
                <p className="text-xs text-[#8b8d93] mt-0.5">
                  {formatDistanceToNow(new Date(c.updated_at), { addSuffix: true })}
                </p>
              </div>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  remove(c.id);
                }}
                className="opacity-0 group-hover:opacity-100 text-[#8b8d93] hover:text-red-400 transition-opacity"
                title="Delete conversation"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          ))}
        </div>
      </div>

      <div className="flex-1 flex flex-col min-w-0">
        <ChatWindow
          key={windowKey}
          conversationId={activeId ?? undefined}
          onConversationCreated={(id) => {
            setActiveId(id);
            refresh();
          }}
        />
      </div>
    </div>
  );
}
