// Server-side calls to the Cited API.

const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";

export type Health = { status: string; database: string };

export async function getHealth(): Promise<Health | null> {
  try {
    const res = await fetch(`${BACKEND_URL}/health`, { cache: "no-store" });
    return (await res.json()) as Health;
  } catch {
    return null;
  }
}
