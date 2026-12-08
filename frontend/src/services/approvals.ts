import api from "./api";
import type { ApprovalRequest } from "../types";

export async function getApprovals(status?: string): Promise<ApprovalRequest[]> {
  const params = status ? { status_filter: status } : {};
  const { data } = await api.get("/api/v1/approvals", { params });
  return data.items;
}

export async function getPendingApprovals(): Promise<ApprovalRequest[]> {
  return getApprovals("pending");
}

/** Approve or reject; the paused workflow resumes and its outcome is returned. */
export async function decideApproval(id: string, approved: boolean, reason?: string) {
  const { data } = await api.post(`/api/v1/approvals/${id}`, { approved, reason });
  return data as { approval: ApprovalRequest; outcome: any };
}

export const approveAction = (id: string, reason?: string) => decideApproval(id, true, reason);
export const rejectAction = (id: string, reason?: string) => decideApproval(id, false, reason);
