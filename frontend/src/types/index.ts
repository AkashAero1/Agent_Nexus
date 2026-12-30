export interface User {
  id: string;
  email: string;
  username: string;
  full_name: string | null;
  role: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Conversation {
  id: string;
  user_id: string;
  title: string | null;
  created_at: string;
  updated_at: string;
  messages?: Message[];
  /** True while the agent is still writing an answer in this conversation. */
  running?: boolean;
}

export interface Message {
  id: string;
  conversation_id: string;
  role: "user" | "assistant" | "system" | "tool";
  content: string;
  metadata?: Record<string, unknown>;
  created_at: string;
}

export interface Document {
  id: string;
  uploaded_by: string;
  filename: string;
  file_type: string;
  file_size_bytes: number;
  title: string | null;
  author: string | null;
  page_count: number | null;
  chunk_count: number;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface MCPServer {
  id: string;
  name: string;
  url: string;
  server_type: string;
  is_active: boolean;
  last_connected_at: string | null;
  created_at: string;
  tool_count: number;
}

export interface MCPTool {
  id: string;
  server_id: string;
  name: string;
  description: string | null;
  input_schema: Record<string, unknown> | null;
  is_enabled: boolean;
  permission_level: string;
  requires_approval: boolean;
  discovered_at: string;
}

export interface Execution {
  id: string;
  user_id: string;
  conversation_id: string | null;
  status: string;
  input_query: string;
  task_plan: Record<string, unknown> | null;
  result: string | null;
  error_message: string | null;
  total_steps: number;
  completed_steps: number;
  started_at: string;
  completed_at: string | null;
  events?: ExecutionEvent[];
}

export interface ExecutionEvent {
  id: string;
  execution_id: string;
  event_type: string;
  node_name: string | null;
  data: Record<string, unknown> | null;
  duration_ms: number | null;
  timestamp: string;
}

export interface ApprovalRequest {
  id: string;
  execution_id: string;
  user_id: string;
  tool_name: string;
  tool_arguments: Record<string, unknown>;
  action_hash: string;
  risk: string;
  status: string;
  reason: string | null;
  decided_at: string | null;
  created_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
}

export interface Citation {
  ref: string;
  filename?: string | null;
  page_number?: number | null;
  section_header?: string | null;
  snippet?: string;
  score?: number | null;
}

export interface ApprovalPayload {
  approval_id: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  risk: string;
}

export interface AgentStep {
  node: string;
  summary: Record<string, any>;
  duration_ms: number;
}

/** Events streamed by POST /api/v1/chat/stream */
export type AgentEvent =
  | { type: "start"; execution_id: string; conversation_id: string }
  | ({ type: "step" } & AgentStep)
  | {
      type: "approval_required";
      execution_id: string;
      conversation_id: string;
      message_id: string;
      content: string;
      approval: ApprovalPayload;
    }
  | {
      type: "final";
      execution_id: string;
      conversation_id: string;
      message_id: string;
      content: string;
      citations: Citation[];
      tools_used: string[];
      intent: string;
    }
  | { type: "error"; execution_id?: string; message: string };

export type Tool = MCPTool;
