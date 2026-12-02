import { connection } from "next/server";
import { Suspense } from "react";

import { getHealth } from "@/lib/api";

// The API status is read per request; the rest of the page is prerendered.
async function ApiStatus() {
  await connection();
  const health = await getHealth();
  const ok = health?.status === "ok";
  return (
    <StatusPill ok={ok} label={ok ? "API and database ready" : "API unavailable"} />
  );
}

function StatusPill({ ok, label }: { ok: boolean | null; label: string }) {
  const dot = ok === null ? "bg-zinc-300" : ok ? "bg-emerald-500" : "bg-red-500";
  return (
    <span className="inline-flex items-center gap-2 rounded-full border border-zinc-200 bg-white px-3 py-1 text-sm text-zinc-600">
      <span className={`h-2 w-2 rounded-full ${dot}`} aria-hidden />
      {label}
    </span>
  );
}

export default function Home() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-6 px-6 font-sans">
      <h1 className="text-5xl font-semibold tracking-tight text-zinc-900">Cited</h1>
      <p className="max-w-md text-center text-lg text-zinc-600">
        Ask your documents questions. Every answer cites the exact page it came from.
      </p>
      <Suspense fallback={<StatusPill ok={null} label="Checking API" />}>
        <ApiStatus />
      </Suspense>
    </main>
  );
}
