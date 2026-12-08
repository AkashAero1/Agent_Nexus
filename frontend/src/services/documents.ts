import api from "./api";
import type { Document } from "../types";

export async function uploadDocument(file: File, metadata?: Record<string, unknown>): Promise<Document> {
  const form = new FormData();
  form.append("file", file);
  if (metadata) {
    form.append("metadata", JSON.stringify(metadata));
  }
  const { data } = await api.post("/api/v1/documents/upload", form);
  return data;
}

export async function getDocuments(): Promise<Document[]> {
  const { data } = await api.get("/api/v1/documents");
  return Array.isArray(data) ? data : data?.items || [];
}

export async function deleteDocument(id: string): Promise<void> {
  await api.delete(`/api/v1/documents/${id}`);
}
