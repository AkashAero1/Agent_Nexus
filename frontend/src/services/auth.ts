import api from "./api";
import type { User } from "../types";

export async function login(username_or_email: string, password: string) {
  const { data } = await api.post("/api/v1/auth/login", { username_or_email, password });
  localStorage.setItem("access_token", data.access_token);
  localStorage.setItem("refresh_token", data.refresh_token);
  return data;
}

export async function register(email: string, username: string, password: string, full_name?: string) {
  const { data } = await api.post("/api/v1/auth/register", { email, username, password, full_name });
  return data;
}

export async function getMe(): Promise<User> {
  const { data } = await api.get("/api/v1/auth/me");
  return data;
}

export function clearTokens() {
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
}

export interface DemoAccount {
  username: string;
  role: string;
  full_name: string;
  title: string;
  blurb: string;
}

export interface DemoInfo {
  enabled: boolean;
  default: string | null;
  accounts: DemoAccount[];
  registration?: boolean;
}

export async function getDemoInfo(): Promise<DemoInfo> {
  const { data } = await api.get("/api/v1/auth/demo");
  return data;
}

/** One-click sign-in as a seeded demo account (only works when the API runs with DEMO_MODE). */
export async function demoLogin(username: string) {
  const { data } = await api.post(`/api/v1/auth/demo/${encodeURIComponent(username)}`);
  localStorage.setItem("access_token", data.access_token);
  localStorage.setItem("refresh_token", data.refresh_token);
  return data;
}
