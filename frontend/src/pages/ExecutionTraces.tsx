import { useState, useEffect } from 'react';
import { Activity, RefreshCw, Loader2, Search } from 'lucide-react';
import { getExecutions, getExecutionEvents } from '../services/executions';
import TraceTimeline from '../components/Execution/TraceTimeline';
import TraceDetail from '../components/Execution/TraceDetail';
import type { Execution, ExecutionEvent } from '../types';

export default function ExecutionTraces() {
  const [executions, setExecutions] = useState<Execution[]>([]);
  const [selectedExecution, setSelectedExecution] = useState<Execution | null>(null);
  const [events, setEvents] = useState<ExecutionEvent[]>([]);
  const [selectedEvent, setSelectedEvent] = useState<ExecutionEvent | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingEvents, setLoadingEvents] = useState(false);
  const [search, setSearch] = useState('');

  const fetchExecutions = async () => {
    setLoading(true);
    try {
      const data = await getExecutions();
      setExecutions(data);
      if (data.length > 0 && !selectedExecution) {
        selectExecution(data[0]);
      }
    } catch (err) {
      console.error('Failed to load executions:', err);
    } finally {
      setLoading(false);
    }
  };

  const selectExecution = async (exec: Execution) => {
    setSelectedExecution(exec);
    setLoadingEvents(true);
    try {
      const evs = await getExecutionEvents(exec.id);
      setEvents(evs);
      setSelectedEvent(evs.length > 0 ? evs[0] : null);
    } catch (err) {
      console.error('Failed to load execution events:', err);
      setEvents([]);
      setSelectedEvent(null);
    } finally {
      setLoadingEvents(false);
    }
  };

  useEffect(() => {
    fetchExecutions();
  }, []);

  const filteredExecutions = executions.filter(
    (e) =>
      e.id.toLowerCase().includes(search.toLowerCase()) ||
      e.input_query.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-blue-500/10 border border-blue-500/20 text-blue-400">
            <Activity className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-white">Execution Telemetry & Traces</h1>
            <p className="text-sm text-[#8b8d93]">
              Step-by-step LangGraph node execution flow, latencies, state mutations, and tool outputs
            </p>
          </div>
        </div>

        <button
          onClick={fetchExecutions}
          className="flex items-center gap-2 px-3 py-2 rounded-lg bg-[#1a1b26] border border-[#2a2b36] hover:border-[#383a4c] text-[#8b8d93] hover:text-white transition-colors text-xs font-medium"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {/* Main 3-column / Split view */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 min-h-[640px]">
        {/* Left column: Execution List */}
        <div className="lg:col-span-4 bg-[#1a1b26] border border-[#2a2b36] rounded-xl p-4 flex flex-col space-y-3">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-[#8b8d93]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search traces..."
              className="w-full pl-9 pr-3 py-2 bg-[#0f1117] border border-[#2a2b36] rounded-lg text-white text-xs placeholder-[#8b8d93] focus:outline-none focus:border-blue-500"
            />
          </div>

          <div className="flex-1 overflow-y-auto space-y-2 pr-1">
            {loading ? (
              <div className="flex items-center justify-center py-12">
                <Loader2 className="w-6 h-6 text-blue-500 animate-spin" />
              </div>
            ) : filteredExecutions.length === 0 ? (
              <div className="text-center py-12 text-[#8b8d93] text-xs">
                No executions recorded yet.
              </div>
            ) : (
              filteredExecutions.map((exec) => {
                const isSelected = selectedExecution?.id === exec.id;
                const isSuccess = exec.status === 'completed';

                return (
                  <div
                    key={exec.id}
                    onClick={() => selectExecution(exec)}
                    className={`p-3.5 rounded-lg border cursor-pointer transition-all ${
                      isSelected
                        ? 'bg-[#1e2030] border-blue-500 shadow-sm'
                        : 'bg-[#12131d] border-[#252634] hover:border-[#383a4c]'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-xs font-semibold text-white truncate max-w-[140px]">
                            {exec.id.substring(0, 8)}...
                          </span>
                          <span
                            className={`px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase ${
                              isSuccess
                                ? 'bg-emerald-500/10 text-emerald-400'
                                : 'bg-red-500/10 text-red-400'
                            }`}
                          >
                            {exec.status}
                          </span>
                        </div>
                        <p className="text-[11px] text-[#8b8d93] mt-1 font-mono truncate">
                          {exec.input_query}
                        </p>
                      </div>

                      <div className="text-right flex-shrink-0">
                        <span className="text-xs font-mono text-[#8b8d93]">
                          {exec.completed_at ? `${((new Date(exec.completed_at).getTime() - new Date(exec.started_at).getTime()) / 1000).toFixed(1)} s` : '—'}
                        </span>
                        <p className="text-[10px] text-[#8b8d93] mt-0.5">
                          {exec.completed_steps} steps
                        </p>
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Middle column: Interactive Timeline */}
        <div className="lg:col-span-4 bg-[#1a1b26] border border-[#2a2b36] rounded-xl p-5 overflow-y-auto">
          <div className="flex items-center justify-between pb-3 mb-4 border-b border-[#2a2b36]">
            <h2 className="text-sm font-semibold text-white uppercase tracking-wider">
              Execution Graph Flow
            </h2>
            <span className="text-xs font-mono text-blue-400">
              {events.length} Steps
            </span>
          </div>

          {loadingEvents ? (
            <div className="flex items-center justify-center py-20">
              <Loader2 className="w-6 h-6 text-blue-500 animate-spin" />
            </div>
          ) : (
            <TraceTimeline
              events={events}
              selectedEventId={selectedEvent?.id || null}
              onSelectEvent={(ev) => setSelectedEvent(ev)}
            />
          )}
        </div>

        {/* Right column: Trace Detail View */}
        <div className="lg:col-span-4">
          <TraceDetail event={selectedEvent} />
        </div>
      </div>
    </div>
  );
}
