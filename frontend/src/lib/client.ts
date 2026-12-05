// Browser-side calls to the Cited API.

import type { AppConfig, DocumentInfo } from "./types";
import { visitorHeaders } from "./visitor";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    message: string,
    /** The HTTP status, when the server answered at all. */
    readonly status?: number,
  ) {
    super(message);
  }
}

const UNREACHABLE = "Cannot reach the Cited server. Check that it is running, then try again.";

/** The server's own explanation if it sent one, otherwise a plain fallback. */
export function errorMessage(status: number, body: string): string {
  try {
    const detail = (JSON.parse(body) as { detail?: unknown }).detail;
    if (typeof detail === "string") return detail.charAt(0).toUpperCase() + detail.slice(1);
  } catch {
    // Not JSON, for example a proxy's error page.
  }
  return `The server could not complete the request (status ${status}).`;
}

export async function request(path: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { ...visitorHeaders(), ...(init?.headers as Record<string, string> | undefined) },
    });
  } catch (error) {
    if (init?.signal?.aborted) throw error;
    throw new ApiError(UNREACHABLE);
  }
  if (!response.ok) {
    throw new ApiError(errorMessage(response.status, await response.text()), response.status);
  }
  return response;
}

export async function listDocuments(signal?: AbortSignal): Promise<DocumentInfo[]> {
  return (await request("/documents", { signal })).json();
}

/** What holds when the server cannot be asked how it is set up. */
export const LOCAL_CONFIG: AppConfig = { demo: false, max_upload_mb: 25 };

export async function getConfig(signal?: AbortSignal): Promise<AppConfig> {
  return (await request("/config", { signal })).json();
}

export async function deleteDocument(id: number): Promise<void> {
  await request(`/documents/${id}`, { method: "DELETE" });
}

export function pdfUrl(id: number): string {
  return `${API_URL}/documents/${id}/pdf`;
}

/**
 * Upload one PDF. XMLHttpRequest rather than fetch because it reports when the bytes
 * have been sent, which separates "uploading" from "the server is reading it".
 */
export function uploadDocument(file: File, onSent: () => void): Promise<DocumentInfo> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_URL}/documents`);
    for (const [name, value] of Object.entries(visitorHeaders())) xhr.setRequestHeader(name, value);
    xhr.upload.onload = onSent;
    xhr.onload = () => {
      if (xhr.status === 201) resolve(JSON.parse(xhr.responseText) as DocumentInfo);
      else reject(new ApiError(errorMessage(xhr.status, xhr.responseText)));
    };
    xhr.onerror = () => reject(new ApiError(UNREACHABLE));
    const body = new FormData();
    body.append("file", file);
    xhr.send(body);
  });
}
