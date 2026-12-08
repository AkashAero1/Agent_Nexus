import { Server, Activity, Cpu } from 'lucide-react';
import type { MCPServer } from '../../types';

interface ServerListProps {
  servers: MCPServer[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

export default function ServerList({ servers, selectedId, onSelect }: ServerListProps) {
  if (servers.length === 0) {
    return (
      <div className="bg-[#1a1b26] border border-[#2a2b36] rounded-xl p-8 text-center text-[#8b8d93]">
        No MCP servers registered yet.
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
      {servers.map((server) => {
        const isSelected = selectedId === server.id;
        const isConnected = server.is_active;

        return (
          <div
            key={server.id}
            onClick={() => onSelect(server.id)}
            className={`cursor-pointer rounded-xl p-5 border transition-all duration-200 relative overflow-hidden ${
              isSelected
                ? 'bg-[#1e2030] border-blue-500 shadow-lg shadow-blue-500/10'
                : 'bg-[#1a1b26] border-[#2a2b36] hover:border-[#3b3d4f] hover:bg-[#1d1f2c]'
            }`}
          >
            <div className="flex items-start justify-between mb-3">
              <div className="p-2.5 rounded-lg bg-blue-500/10 border border-blue-500/20 text-blue-400">
                <Server className="w-5 h-5" />
              </div>
              <div className="flex items-center gap-1.5">
                <span
                  className={`w-2 h-2 rounded-full ${
                    isConnected ? 'bg-emerald-400 animate-pulse' : 'bg-red-400'
                  }`}
                />
                <span
                  className={`text-xs font-medium uppercase tracking-wider ${
                    isConnected ? 'text-emerald-400' : 'text-red-400'
                  }`}
                >
                  {isConnected ? 'connected' : 'offline'}
                </span>
              </div>
            </div>

            <h3 className="font-semibold text-white text-base truncate mb-1" title={server.name}>
              {server.name}
            </h3>
            <p className="text-xs text-[#8b8d93] font-mono truncate mb-4" title={server.url}>
              {server.url}
            </p>

            <div className="pt-3 border-t border-[#2a2b36] flex items-center justify-between text-xs text-[#8b8d93]">
              <div className="flex items-center gap-1">
                <Cpu className="w-3.5 h-3.5 text-purple-400" />
                <span>{server.url.startsWith('inprocess') ? 'in-process MCP' : 'streamable-http'}</span>
              </div>
              <div className="flex items-center gap-1">
                <Activity className="w-3.5 h-3.5 text-blue-400" />
                <span className="font-semibold text-[#e1e2e6]">{server.tool_count}</span> tools
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
