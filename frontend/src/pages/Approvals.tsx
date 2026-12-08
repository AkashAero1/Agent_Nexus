import { useState, useEffect } from 'react';
import { ShieldAlert, RefreshCw, Loader2, CheckCircle2, AlertCircle } from 'lucide-react';
import { getApprovals, approveAction, rejectAction } from '../services/approvals';
import ApprovalList from '../components/Approvals/ApprovalList';
import type { ApprovalRequest } from '../types';

export default function Approvals() {
  const [approvals, setApprovals] = useState<ApprovalRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<'pending' | 'all'>('pending');
  const [banner, setBanner] = useState<{ message: string; type: 'success' | 'error' } | null>(null);

  const fetchApprovals = async () => {
    setLoading(true);
    try {
      const data = await getApprovals(filter === 'pending' ? 'pending' : undefined);
      setApprovals(data);
    } catch (err: any) {
      console.error('Failed to fetch approvals:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchApprovals();
    const interval = setInterval(fetchApprovals, 15000);
    return () => clearInterval(interval);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filter]);

  const handleApprove = async (id: string) => {
    try {
      const { outcome } = await approveAction(id);
      fetchApprovals();
      setBanner({ message: outcome?.type === 'final' ? 'Approved. The workflow resumed and finished; see the answer in Chat.' : 'Approved. The workflow resumed.', type: 'success' });
      setTimeout(() => setBanner(null), 4000);
    } catch (err: any) {
      setBanner({ message: err?.response?.data?.detail || 'Failed to approve action', type: 'error' });
      setTimeout(() => setBanner(null), 4000);
    }
  };

  const handleReject = async (id: string, reason?: string) => {
    try {
      await rejectAction(id, reason);
      fetchApprovals();
      setBanner({ message: 'Rejected. The action did not run and the agent was told why.', type: 'success' });
      setTimeout(() => setBanner(null), 4000);
    } catch (err: any) {
      setBanner({ message: err?.response?.data?.detail || 'Failed to reject action', type: 'error' });
      setTimeout(() => setBanner(null), 4000);
    }
  };

  const pendingCount = approvals.filter((a) => a.status === 'pending').length;

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-red-500/10 border border-red-500/20 text-red-400">
            <ShieldAlert className="w-6 h-6" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-2xl font-bold text-white">Human In The Loop (HITL) Queue</h1>
              {pendingCount > 0 && (
                <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-red-500/20 text-red-400 border border-red-500/30">
                  {pendingCount} Pending
                </span>
              )}
            </div>
            <p className="text-sm text-[#8b8d93]">
              Review, verify cryptographic hashes, and approve bounded tool execution requests
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
        <div className="flex rounded-lg bg-[#1a1b26] border border-[#2a2b36] p-0.5 text-xs">
          {(['pending', 'all'] as const).map((f) => (
            <button key={f} onClick={() => setFilter(f)}
              className={`px-3 py-1.5 rounded-md capitalize ${filter === f ? 'bg-[#2a2b36] text-white' : 'text-[#8b8d93] hover:text-white'}`}>
              {f}
            </button>
          ))}
        </div>
        <button
          onClick={fetchApprovals}
          className="flex items-center gap-2 px-3 py-2 rounded-lg bg-[#1a1b26] border border-[#2a2b36] hover:border-[#383a4c] text-[#8b8d93] hover:text-white transition-colors text-xs font-medium"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
        </div>
      </div>

      {banner && (
        <div
          className={`p-3.5 rounded-lg flex items-center gap-2.5 text-xs font-medium border ${
            banner.type === 'success'
              ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400'
              : 'bg-red-500/10 border-red-500/20 text-red-400'
          }`}
        >
          {banner.type === 'success' ? (
            <CheckCircle2 className="w-4 h-4 flex-shrink-0" />
          ) : (
            <AlertCircle className="w-4 h-4 flex-shrink-0" />
          )}
          <span>{banner.message}</span>
        </div>
      )}

      {loading && approvals.length === 0 ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="w-8 h-8 text-blue-500 animate-spin" />
        </div>
      ) : (
        <ApprovalList
          approvals={approvals}
          onApprove={handleApprove}
          onReject={handleReject}
        />
      )}
    </div>
  );
}
