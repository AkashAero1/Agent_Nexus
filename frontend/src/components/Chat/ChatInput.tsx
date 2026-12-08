import { useState, useRef, KeyboardEvent } from "react";
import { Send } from "lucide-react";

interface Props { onSend: (message: string) => void; disabled?: boolean; }

export default function ChatInput({ onSend, disabled }: Props) {
  const [text, setText] = useState("");
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const handleSubmit = () => {
    const trimmed = text.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setText("");
    inputRef.current?.focus();
  };

  const handleKeyDown = (e: KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSubmit(); }
  };

  return (
    <div className="border-t border-[#2d2e3f] bg-[#1a1b26] p-4">
      <div className="flex items-end gap-3 max-w-3xl mx-auto">
        <textarea ref={inputRef} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={handleKeyDown}
          placeholder="Ask Agent Nexus anything…" rows={1} disabled={disabled}
          className="flex-1 resize-none bg-[#24253a] border border-[#2d2e3f] rounded-xl px-4 py-3 text-sm text-gray-100 placeholder-gray-500 focus:outline-none focus:border-blue-500 transition-colors disabled:opacity-50"
          style={{ maxHeight: "150px" }}
          onInput={(e) => { const t = e.currentTarget; t.style.height = "auto"; t.style.height = t.scrollHeight + "px"; }} />
        <button onClick={handleSubmit} disabled={disabled || !text.trim()}
          className="p-3 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-30 disabled:cursor-not-allowed transition-colors">
          <Send className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}
