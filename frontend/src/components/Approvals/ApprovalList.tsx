import { Inbox } from 'lucide-react';
import ApprovalCard from './ApprovalCard';
import type { ApprovalRequest } from '../../types';

interface ApprovalListProps {
  approvals: ApprovalRequest[];
  onApprove: (id: string) => Promise<void>;
  onReject: (id: string, reason?: string) => Promise<void>;
}

export default function ApprovalList({ approvals, onApprove, onReject }: ApprovalListProps) {
  if (approvals.length === 0) {
    return (
      <div className="bg-[#1a1b26] border border-[#2a2b36] rounded-xl p-12 text-center">
        <Inbox className="w-12 h-12 mx-auto text-[#8b8d93] opacity-30 mb-3" />
        <h3 className="text-white font-medium text-base">No Approvals In Queue</h3>
        <p className="text-xs text-[#8b8d93] mt-1 max-w-sm mx-auto">
          When the LangGraph supervisor or policy engine intercepts high-risk tool invocations, they will surface here for human-in-the-loop review.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {approvals.map((req) => (
        <ApprovalCard
          key={req.id}
          request={req}
          onApprove={onApprove}
          onReject={onReject}
        />
      ))}
    </div>
  );
}
