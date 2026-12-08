import api from "./api";
import type { MCPServer, MCPTool } from "../types";

export async function getServers(): Promise<MCPServer[]> {
  const { data } = await api.get("/api/v1/mcp/servers");
  return Array.isArray(data) ? data : data?.items || [];
}

export async function getTools(serverId?: string): Promise<MCPTool[]> {
  const params = serverId ? { server_id: serverId } : {};
  const { data } = await api.get("/api/v1/mcp/tools", { params });
  return Array.isArray(data) ? data : data?.items || [];
}
