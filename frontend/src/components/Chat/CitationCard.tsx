import { useState } from "react";
import { ChevronDown, ChevronUp, FileText } from "lucide-react";
import type { Citation } from "../../types";

export default function CitationCard({ citation }: { citation: Citation }) {
  const [expanded, setExpanded] = useState(false);
  const location = [
    citation.page_number ? `p. ${citation.page_number}` : null,
    citation.section_header ? citation.section_header.replace(/^#+\s*/, "") : null,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <div className="rounded-lg border border-[#2a2b36] bg-[#12131d] hover:border-[#383a4c] transition-colors overflow-hidden">
      <button onClick={() => setExpanded(!expanded)} className="w-full p-2 flex items-center gap-2 text-left">
        <span className="px-1.5 py-0.5 rounded text-[10px] font-mono font-semibold bg-blue-500/10 text-blue-400 border border-blue-500/20 shrink-0">
          {citation.ref.replace(/[[\]]/g, "")}
        </span>
        <FileText className="w-3.5 h-3.5 text-[#8b8d93] shrink-0" />
        <span className="text-xs text-white truncate">{citation.filename ?? "Document"}</span>
        {location && <span className="text-[10px] text-[#8b8d93] truncate">{location}</span>}
        <span className="ml-auto text-[#8b8d93] shrink-0">
          {expanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </span>
      </button>
      {expanded && citation.snippet && (
        <p className="px-3 pb-3 pt-1 border-t border-[#232431] text-xs text-[#b8b9c2] italic leading-relaxed whitespace-pre-wrap">
          “{citation.snippet}…”
        </p>
      )}
    </div>
  );
}
