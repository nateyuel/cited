// Browser-side calls to the Cited API.

import type { DocumentInfo } from "./types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
export const MAX_UPLOAD_BYTES = 25 * 1024 * 1024;

export class ApiError extends Error {}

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
    response = await fetch(`${API_URL}${path}`, init);
  } catch (error) {
    if (init?.signal?.aborted) throw error;
    throw new ApiError(UNREACHABLE);
  }
  if (!response.ok) throw new ApiError(errorMessage(response.status, await response.text()));
  return response;
}

export async function listDocuments(signal?: AbortSignal): Promise<DocumentInfo[]> {
  return (await request("/documents", { signal })).json();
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
