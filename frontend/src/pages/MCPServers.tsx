import { useState, useEffect } from 'react';
import { Server, Search, Loader2, Wifi, RefreshCw } from 'lucide-react';
import { getServers, getTools } from '../services/mcp';
import ServerList from '../components/MCP/ServerList';
import ToolCard from '../components/MCP/ToolCard';
import type { MCPServer, Tool } from '../types';

export default function MCPServers() {
  const [servers, setServers] = useState<MCPServer[]>([]);
  const [tools, setTools] = useState<Tool[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedServerId, setSelectedServerId] = useState<string | null>(null);
  const [toolSearch, setToolSearch] = useState('');

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    setLoading(true);
    try {
      const [serverData, toolData] = await Promise.all([getServers(), getTools()]);
      setServers(serverData);
      setTools(toolData);
    } catch (err) {
      console.error('Failed to load MCP data:', err);
    } finally {
      setLoading(false);
    }
  };

  const filteredTools = tools.filter((t) => {
    const matchesServer = !selectedServerId || t.server_id === selectedServerId;
    const matchesSearch = !toolSearch || t.name.toLowerCase().includes(toolSearch.toLowerCase()) || t.description?.toLowerCase().includes(toolSearch.toLowerCase());
    return matchesServer && matchesSearch;
  });

  const connectedCount = servers.filter((s) => s.is_active).length;

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <Loader2 className="w-8 h-8 text-blue-500 animate-spin" />
      </div>
    );
  }

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-blue-500/10">
            <Server className="w-6 h-6 text-blue-400" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-white">MCP Ecosystem</h1>
            <p className="text-sm text-[#8b8d93]">
              {connectedCount}/{servers.length} servers connected · {tools.length} tools available
            </p>
          </div>
        </div>
        <button
          onClick={loadData}
          className="p-2 rounded-lg hover:bg-[#1a1b26] text-[#8b8d93] hover:text-white transition-colors"
        >
          <RefreshCw className="w-5 h-5" />
        </button>
      </div>

      {/* Servers */}
      <ServerList
        servers={servers}
        selectedId={selectedServerId}
        onSelect={(id) => setSelectedServerId(id === selectedServerId ? null : id)}
      />

      {/* Tools Section */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-white">
            Tools
            {selectedServerId && (
              <button
                onClick={() => setSelectedServerId(null)}
                className="ml-2 text-sm text-blue-400 hover:text-blue-300 font-normal"
              >
                (show all)
              </button>
            )}
          </h2>
          <span className="text-sm text-[#8b8d93]">{filteredTools.length} tools</span>
        </div>

        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-[#8b8d93]" />
          <input
            type="text"
            value={toolSearch}
            onChange={(e) => setToolSearch(e.target.value)}
            placeholder="Search tools..."
            className="w-full pl-10 pr-4 py-2.5 bg-[#1a1b26] border border-[#2a2b36] rounded-lg text-white placeholder-[#8b8d93] focus:outline-none focus:border-blue-500 transition-colors"
          />
        </div>

        <div className="space-y-3">
          {filteredTools.length === 0 ? (
            <div className="text-center py-8 text-[#8b8d93]">
              <Wifi className="w-8 h-8 mx-auto mb-2 opacity-30" />
              <p>No tools found</p>
            </div>
          ) : (
            filteredTools.map((tool) => (
              <ToolCard key={tool.id} tool={tool} serverName={servers.find((s) => s.id === tool.server_id)?.name} />
            ))
          )}
        </div>
      </div>
    </div>
  );
}
