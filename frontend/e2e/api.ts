// A stand-in for the Cited API, so these tests need no server, database or model.
// The PDF is real and drawn by PDF.js; the answers are recorded event streams.
import { readFileSync } from "node:fs";
import path from "node:path";

import type { Page, Route } from "@playwright/test";

import type { Answer, Citation, DocumentInfo, Refusal, Source } from "../src/lib/types";

export const PDF_PATH = path.join(__dirname, "fixtures", "handbook.pdf");

export const HANDBOOK: DocumentInfo = {
  id: 1,
  filename: "handbook.pdf",
  page_count: 2,
  chunk_count: 2,
  created_at: "2026-12-05T10:00:00Z",
};

const source = (ref: number, page: number, text: string): Source => ({
  ref,
  chunk_id: ref,
  document_id: HANDBOOK.id,
  filename: HANDBOOK.filename,
  page,
  text,
  score: 4 - ref,
});

const SOURCES = [
  source(1, 1, "Visitors must sign the register at the front desk."),
  source(2, 2, "The reading room opens at nine on weekdays."),
];

// Rectangles are where PyMuPDF finds each quote in the fixture, in page points.
function citation(from: Source, quote: string, rect: [number, number, number, number]): Citation {
  const { ref, chunk_id, document_id, filename, page } = from;
  const highlight = { rects: [rect], page_width: 612, page_height: 792, exact: true };
  return { ref, chunk_id, document_id, filename, page, quote, highlight };
}

export const ANSWER: Answer = {
  statements: [
    {
      text: "Visitors sign in when they arrive.",
      supported: true,
      citations: [
        citation(SOURCES[0], "sign the register at the front desk", [150, 142, 339.3, 159.9]),
      ],
    },
    {
      text: "The room opens at nine.",
      supported: true,
      citations: [citation(SOURCES[1], "opens at nine on weekdays", [178.2, 114, 335.7, 131.9])],
    },
    { text: "Parking is free.", supported: false, citations: [] },
  ],
  rejected_citations: 1,
};

export const REFUSAL: Refusal = { reason: "low_relevance", closest: SOURCES };

const events = (...list: [string, unknown][]) =>
  list.map(([event, data]) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`).join("");

const CORS = { "Access-Control-Allow-Origin": "*" };

export async function mockApi(page: Page, { documents = [HANDBOOK] } = {}) {
  let library = [...documents];
  const json = (route: Route, body: unknown, status = 200) =>
    route.fulfill({ status, headers: CORS, json: body });

  await page.route("http://localhost:8000/**", async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());

    if (pathname === "/config") return json(route, { demo: false, max_upload_mb: 25 });
    if (pathname === "/documents" && request.method() === "GET") return json(route, library);
    if (pathname === "/documents" && request.method() === "POST") {
      library = [HANDBOOK];
      return json(route, HANDBOOK, 201);
    }
    if (pathname === "/documents/1/pdf") {
      return route.fulfill({
        headers: { ...CORS, "Content-Type": "application/pdf" },
        body: readFileSync(PDF_PATH),
      });
    }
    if (pathname === "/ask") {
      const { question } = request.postDataJSON() as { question: string };
      const body = /parking permit/i.test(question)
        ? events(["refusal", REFUSAL], ["done", {}])
        : events(["sources", SOURCES], ["answer", ANSWER], ["done", {}]);
      return route.fulfill({ headers: { ...CORS, "Content-Type": "text/event-stream" }, body });
    }
    // Anything unexpected fails loudly and never reaches a real server.
    return route.abort();
  });
}

export async function ask(page: Page, question: string) {
  await page.getByRole("textbox", { name: "Ask the library" }).fill(question);
  await page.getByRole("button", { name: "Ask", exact: true }).click();
}
