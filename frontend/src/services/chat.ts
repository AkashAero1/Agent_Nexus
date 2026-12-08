import api, { refreshAccessToken } from "./api";
import type { AgentEvent, Conversation } from "../types";

export async function getConversations(): Promise<Conversation[]> {
  const { data } = await api.get("/api/v1/conversations");
  return data.items;
}

export async function getConversation(id: string): Promise<Conversation> {
  const { data } = await api.get(`/api/v1/conversations/${id}`);
  return data;
}

export async function deleteConversation(id: string): Promise<void> {
  await api.delete(`/api/v1/conversations/${id}`);
}

async function openStream(body: object): Promise<Response> {
  const send = () =>
    fetch("/api/v1/chat/stream", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${localStorage.getItem("access_token") ?? ""}`,
      },
      body: JSON.stringify(body),
    });
  let res = await send();
  if (res.status === 401 && (await refreshAccessToken())) res = await send();
  if (!res.ok || !res.body) {
    // Prefer the API's own explanation (e.g. the demo's usage limits).
    const detail = await res.json().then((d) => d?.detail).catch(() => null);
    throw new Error(typeof detail === "string" ? detail : `Chat request failed (${res.status})`);
  }
  return res;
}

/** Send a message and receive the agent's progress as it happens (Server-Sent Events). */
export async function streamChat(
  message: string,
  conversationId: string | undefined,
  onEvent: (event: AgentEvent) => void
): Promise<void> {
  const res = await openStream({ message, conversation_id: conversationId });
  const reader = res.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
    let boundary;
    while ((boundary = buffer.indexOf("\n\n")) !== -1) {
      const frame = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const data = frame
        .split("\n")
        .filter((line) => line.startsWith("data:"))
        .map((line) => line.slice(5).trimStart())
        .join("\n");
      if (data) onEvent(JSON.parse(data));
    }
  }
}
