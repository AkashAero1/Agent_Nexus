import api from "./api";
import type { Execution, ExecutionEvent } from "../types";

export async function getExecutions(): Promise<Execution[]> {
  const { data } = await api.get("/api/v1/executions");
  return Array.isArray(data) ? data : data?.items || [];
}

export async function getExecution(id: string): Promise<Execution> {
  const { data } = await api.get(`/api/v1/executions/${id}`);
  return data;
}

export async function getExecutionEvents(id: string): Promise<ExecutionEvent[]> {
  const { data } = await api.get(`/api/v1/executions/${id}/events`);
  return data;
}
