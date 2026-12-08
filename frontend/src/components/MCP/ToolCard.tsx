import React, { useState } from 'react';
import { ChevronDown, ChevronUp, ShieldAlert, Copy, Check, Terminal } from 'lucide-react';
import type { Tool } from '../../types';

interface ToolCardProps {
  tool: Tool;
  serverName?: string;
}

export default function ToolCard({ tool, serverName }: ToolCardProps) {
  const [expanded, setExpanded] = useState(false);
  const [copied, setCopied] = useState(false);

  const handleCopy = (e: React.MouseEvent) => {
    e.stopPropagation();
    navigator.clipboard.writeText(JSON.stringify(tool.input_schema, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="bg-[#1a1b26] border border-[#2a2b36] rounded-xl overflow-hidden hover:border-[#383a4c] transition-all duration-200">
      <div
        onClick={() => setExpanded(!expanded)}
        className="p-4 flex items-center justify-between cursor-pointer select-none"
      >
        <div className="flex items-center gap-3 min-w-0">
          <div className="p-2 rounded-lg bg-blue-500/10 text-blue-400 flex-shrink-0">
            <Terminal className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-semibold text-white font-mono text-sm">{tool.name}</span>
              {serverName && (
                <span className="px-2 py-0.5 rounded text-[11px] font-medium bg-[#2a2b36] text-[#8b8d93]">
                  {serverName}
                </span>
              )}
              {tool.requires_approval && (
                <span className="px-2 py-0.5 rounded text-[11px] font-medium bg-amber-500/10 border border-amber-500/20 text-amber-400 flex items-center gap-1">
                  <ShieldAlert className="w-3 h-3" />
                  Approval Required
                </span>
              )}
            </div>
            <p className="text-xs text-[#8b8d93] mt-1 truncate max-w-xl">
              {tool.description || 'No description provided.'}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 flex-shrink-0 ml-4">
          <button
            onClick={handleCopy}
            title="Copy JSON Schema"
            className="p-1.5 rounded-lg text-[#8b8d93] hover:text-white hover:bg-[#2a2b36] transition-colors"
          >
            {copied ? <Check className="w-4 h-4 text-emerald-400" /> : <Copy className="w-4 h-4" />}
          </button>
          <div className="p-1 text-[#8b8d93]">
            {expanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
          </div>
        </div>
      </div>

      {expanded && (
        <div className="px-4 pb-4 pt-1 border-t border-[#2a2b36]/60 bg-[#12131c]">
          <div className="mt-2">
            <div className="flex items-center justify-between text-xs text-[#8b8d93] mb-1.5 font-medium">
              <span>Input Parameters Schema (JSON Schema):</span>
            </div>
            <pre className="p-3 rounded-lg bg-[#0d0e15] border border-[#232431] text-xs font-mono text-emerald-400/90 overflow-x-auto leading-relaxed max-h-64">
              {JSON.stringify(tool.input_schema || {}, null, 2)}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
