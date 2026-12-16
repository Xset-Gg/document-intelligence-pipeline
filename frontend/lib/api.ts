import type { ListResponse, UploadResponse } from "./types";

export const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong";
}

function detailOf(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((item: { msg?: string; loc?: unknown[] }) => item.msg ?? "Invalid value").join("; ");
  }
  return `Request failed (HTTP ${status})`;
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { cache: "no-store", ...init });
  } catch {
    throw new ApiError(`Cannot reach the backend at ${API_BASE}. Is it running?`, 0);
  }
  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(detailOf(body, response.status), response.status);
  return body as T;
}

export function listDocuments(params: URLSearchParams): Promise<ListResponse> {
  return api<ListResponse>(`/api/documents?${params.toString()}`);
}

export async function uploadFiles(files: File[]): Promise<UploadResponse> {
  const form = new FormData();
  files.forEach((file) => form.append("files", file));
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/api/documents`, { method: "POST", body: form, cache: "no-store" });
  } catch {
    throw new ApiError(`Cannot reach the backend at ${API_BASE}. Is it running?`, 0);
  }
  const body = await response.json().catch(() => null);
  // 422 still carries per-file results (all rejected), so return the body rather than throwing.
  if (body && "accepted" in body) return body as UploadResponse;
  throw new ApiError(detailOf(body, response.status), response.status);
}

export function downloadUrl(id: string): string {
  return `${API_BASE}/api/documents/${id}/file`;
}
