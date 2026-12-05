// A random id for this browser. The public demo uses it to keep one visitor's uploads
// out of another's view; it is not a login.

const STORAGE_KEY = "cited-visitor";

let remembered: string | undefined;

function create(): string {
  // randomUUID needs a secure context; getRandomValues works everywhere.
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

export function visitorId(): string {
  if (remembered) return remembered;
  try {
    remembered = localStorage.getItem(STORAGE_KEY) ?? undefined;
    if (!remembered) {
      remembered = create();
      localStorage.setItem(STORAGE_KEY, remembered);
    }
  } catch {
    // Storage refused: the id then lasts until the page is closed.
    remembered ??= create();
  }
  return remembered;
}

export function visitorHeaders(): Record<string, string> {
  return { "X-Visitor-Id": visitorId() };
}
