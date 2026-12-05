import { act, render, screen } from "@testing-library/react";
import { StrictMode } from "react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/lib/client";
import { LibraryProvider } from "@/lib/library";
import { SessionProvider } from "@/lib/session";
import type { Answer, Citation, DocumentInfo, Source } from "@/lib/types";
import { sse, streamOf } from "@/test/stream";

import { ReadingRoom } from "./reading-room";

// Drawing a page needs a real browser. The stand-in reports what it was asked to draw.
vi.mock("./page-view", () => ({
  PageView: (props: { page: number; marks: { number: number; tone: string }[] }) => (
    <div data-testid="page">
      page {props.page} marks{" "}
      {props.marks.map((m) => `${m.number}:${m.tone}`).join(",")}
    </div>
  ),
}));

const DOCUMENT: DocumentInfo = {
  id: 1,
  filename: "nist-ai-rmf-1.0.pdf",
  page_count: 48,
  chunk_count: 168,
  created_at: "2026-12-05T10:00:00Z",
};
const SOURCE: Source = {
  ref: 1,
  chunk_id: 11,
  document_id: 1,
  filename: DOCUMENT.filename,
  page: 12,
  text: "It does not prescribe risk tolerance.",
  score: 3.2,
};
const cite = (chunk_id: number, page: number, quote: string): Citation => ({
  ref: 1,
  chunk_id,
  document_id: 1,
  filename: DOCUMENT.filename,
  page,
  quote,
  highlight: { rects: [[1, 1, 2, 2]], page_width: 612, page_height: 792, exact: true },
});
const ANSWER: Answer = {
  statements: [
    { text: "No level is set.", supported: true, citations: [cite(11, 12, "does not prescribe")] },
    { text: "Tolerances change.", supported: true, citations: [cite(12, 14, "likely to change")] },
  ],
  rejected_citations: 0,
};

let streams: string[][];

/** jsdom has no layout, so a test says which side of the breakpoint it is on. */
function onNarrowScreen() {
  const screenSize = { narrow: true, listeners: new Set<() => void>() };
  vi.stubGlobal("matchMedia", (query: string) => ({
    get matches() {
      return screenSize.narrow;
    },
    media: query,
    addEventListener: (_: string, listener: () => void) => screenSize.listeners.add(listener),
    removeEventListener: (_: string, listener: () => void) => screenSize.listeners.delete(listener),
  }));
  return (narrow: boolean) =>
    act(() => {
      screenSize.narrow = narrow;
      screenSize.listeners.forEach((listener) => listener());
    });
}

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  vi.spyOn(client, "listDocuments").mockResolvedValue([DOCUMENT]);
  vi.spyOn(client, "getConfig").mockResolvedValue(client.LOCAL_CONFIG);
  streams = [];
  vi.stubGlobal("fetch", vi.fn(async () => new Response(streamOf(...streams.shift()!))));
});

function show() {
  return render(
    <LibraryProvider>
      <SessionProvider>
        <ReadingRoom />
      </SessionProvider>
    </LibraryProvider>,
  );
}

async function ask(question = "How much risk?") {
  await userEvent.type(screen.getByRole("textbox", { name: "Ask the library" }), question);
  await userEvent.click(screen.getByRole("button", { name: "Ask" }));
}

const answered = (answer: Answer) => [
  sse("sources", [SOURCE]),
  sse("token", { text: "No level" }),
  sse("answer", answer),
  sse("done", {}),
];

describe("ReadingRoom", () => {
  it("offers the demo questions and asks one when clicked", async () => {
    streams.push(answered(ANSWER));
    show();

    await userEvent.click(
      await screen.findByRole("button", { name: /four functions of the AI RMF Core/ }),
    );

    expect(await screen.findByText("No level is set.")).toBeInTheDocument();
  });

  it("shows a verified answer with its receipt and the first cited page", async () => {
    streams.push(answered(ANSWER));
    show();
    await ask();

    expect(await screen.findByText(/2 sentences · 2 verified · 0 citations rejected/)).toBeVisible();
    expect(screen.getByTestId("page")).toHaveTextContent("page 12 marks 1:active");
    expect(screen.getByText("page 12 of 48")).toBeInTheDocument();
  });

  it("turns to the page of the citation the reader picks", async () => {
    streams.push(answered(ANSWER));
    show();
    await ask();

    await userEvent.click(await screen.findByRole("button", { name: /^\[2\] p/ }));
    expect(screen.getByTestId("page")).toHaveTextContent("page 14 marks 2:active");

    await userEvent.click(screen.getByRole("button", { name: "Next citation" }));
    expect(screen.getByTestId("page")).toHaveTextContent("page 12 marks 1:active");
  });

  it("shows the retrieved passages and draft text while writing", async () => {
    // The stream stays open: the answer has not been checked yet.
    const open = new ReadableStream({
      start(controller) {
        const text = sse("sources", [SOURCE]) + sse("token", { text: 'No level [c1: "does' });
        controller.enqueue(new TextEncoder().encode(text));
      },
    });
    vi.stubGlobal("fetch", vi.fn(async () => new Response(open)));
    show();
    await ask();

    expect(await screen.findByText("No level")).toBeInTheDocument();
    expect(screen.getByText("Reading 1 passage")).toBeInTheDocument();
    expect(screen.queryByText(/\[c1/)).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Stop" }));
    expect(screen.queryByText("No level")).not.toBeInTheDocument();
  });

  it("marks a sentence without a verified quote", async () => {
    streams.push(
      answered({
        statements: [...ANSWER.statements, { text: "Invented.", supported: false, citations: [] }],
        rejected_citations: 1,
      }),
    );
    show();
    await ask();

    expect(await screen.findByText("no verified quote")).toBeInTheDocument();
    expect(screen.getByText(/3 sentences · 2 verified · 1 citation rejected/)).toBeInTheDocument();
  });

  it("warns when nothing at all could be verified", async () => {
    streams.push(
      answered({
        statements: [{ text: "Invented.", supported: false, citations: [] }],
        rejected_citations: 1,
      }),
    );
    show();
    await ask();

    expect(await screen.findByRole("alert")).toHaveTextContent("None of these sentences");
    expect(screen.getByText("Nothing to highlight")).toBeInTheDocument();
  });

  it("presents a refusal with the closest passages, best first", async () => {
    const closest = [
      { ...SOURCE, ref: 1, score: -3 },
      { ...SOURCE, ref: 2, score: 1.26, page: 2 },
    ];
    streams.push([sse("refusal", { reason: "not_in_documents", closest }), sse("done", {})]);
    show();
    await ask("Which cloud provider?");

    expect(await screen.findByText("The library does not answer this.")).toBeInTheDocument();
    const scores = screen.getAllByText(/^relevance/).map((e) => e.textContent);
    expect(scores).toEqual(["relevance 1.26", "relevance -3.00"]);
  });

  it("explains a failure and asks again", async () => {
    streams.push(
      [sse("error", { code: "rate_limited", message: "Try again later." }), sse("done", {})],
      answered(ANSWER),
    );
    show();
    await ask();

    expect(await screen.findByRole("alert")).toHaveTextContent("The model is at its usage limit.");
    await userEvent.click(screen.getByRole("button", { name: "Ask again" }));

    expect(await screen.findByText("No level is set.")).toBeInTheDocument();
  });

  it("copies the answer with page references", async () => {
    streams.push(answered(ANSWER));
    const user = userEvent.setup();
    show();
    await ask();

    await user.click(await screen.findByRole("button", { name: "Copy with page references" }));

    expect(await navigator.clipboard.readText()).toContain("No level is set (nist-ai-rmf-1.0, p.12).");
    expect(screen.getByText("Copied")).toBeInTheDocument();
  });

  it("says when an answer was saved earlier, with the time it first took", async () => {
    streams.push([sse("saved", { seconds: 4.2 }), ...answered(ANSWER)]);
    show();
    await ask();

    expect(await screen.findByText(/saved answer, first written in 4\.2 s/)).toBeInTheDocument();
  });

  it("explains a refused question when a demo limit is reached", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        Response.json({ detail: "too many questions in a minute" }, { status: 429 }),
      ),
    );
    show();
    await ask();

    expect(await screen.findByRole("alert")).toHaveTextContent("The demo has reached a limit.");
    expect(screen.getByRole("alert")).toHaveTextContent("Too many questions in a minute");
  });

  it("sends the same visitor id with every request", async () => {
    const fetched = vi.fn(async () => new Response(streamOf(...answered(ANSWER))));
    vi.stubGlobal("fetch", fetched);
    show();
    await ask("One");
    await screen.findByText("No level is set.");
    await ask("Two");

    const ids = (fetched.mock.calls as unknown as [string, RequestInit][]).map(
      ([, init]) => (init.headers as Record<string, string>)["X-Visitor-Id"],
    );
    expect(ids).toHaveLength(2);
    expect(ids[0]).toMatch(/^[0-9a-f]{32}$/);
    expect(ids[1]).toBe(ids[0]);
  });

  it("keeps earlier questions, and brings them back after a reload", async () => {
    streams.push(answered(ANSWER), [
      sse("refusal", { reason: "low_relevance", closest: [] }),
      sse("done", {}),
    ]);
    const first = show();
    await ask("First question");
    await screen.findByText("No level is set.");
    await ask("Second question");
    await screen.findByText("The library does not answer this.");
    first.unmount();

    show();
    const [earlier] = await screen.findAllByRole("button", { name: "First question" });
    await userEvent.click(earlier);

    expect(screen.getByText("No level is set.")).toBeInTheDocument();
  });

  it("restores a saved session once, even when effects run twice", async () => {
    sessionStorage.setItem(
      "cited-session",
      JSON.stringify([
        {
          id: "saved",
          state: { status: "failed", question: "Saved question", error: { code: "x", message: "m" } },
        },
      ]),
    );
    render(
      <StrictMode>
        <LibraryProvider>
          <SessionProvider>
            <ReadingRoom />
          </SessionProvider>
        </LibraryProvider>
      </StrictMode>,
    );

    await screen.findAllByRole("button", { name: "Saved question" });
    // Once in the side rail and once in the collapsed list for narrow screens.
    expect(screen.getAllByRole("button", { name: "Saved question" })).toHaveLength(2);
  });

  describe("keyboard", () => {
    const TWO_QUOTES: Answer = {
      statements: [
        {
          text: "No level is set.",
          supported: true,
          citations: [cite(11, 12, "does not prescribe"), cite(12, 14, "likely to change")],
        },
        { text: "Invented.", supported: false, citations: [] },
        { text: "Context matters.", supported: true, citations: [cite(13, 20, "depend on context")] },
      ],
      rejected_citations: 0,
    };
    const note = (n: number) => screen.getByRole("button", { name: new RegExp(`^\\[${n}\\] p`) });

    async function answeredAndUnfocused() {
      streams.push(answered(TWO_QUOTES));
      const user = userEvent.setup();
      show();
      await ask();
      await screen.findByText("Context matters.");
      (document.activeElement as HTMLElement).blur();
      return user;
    }

    it("moves between cited sentences with j and k, skipping the rest", async () => {
      const user = await answeredAndUnfocused();

      await user.keyboard("j");
      expect(note(1)).toHaveFocus();
      await user.keyboard("j");
      expect(note(3)).toHaveFocus();
      expect(screen.getByTestId("page")).toHaveTextContent("page 20 marks 3:active");
      await user.keyboard("j");
      expect(note(3)).toHaveFocus();
      await user.keyboard("k");
      expect(note(1)).toHaveFocus();
    });

    it("steps through one sentence's quotes with the bracket keys", async () => {
      const user = await answeredAndUnfocused();

      await user.keyboard("]");
      expect(note(2)).toHaveFocus();
      expect(screen.getByTestId("page")).toHaveTextContent("page 14 marks 2:active");
      await user.keyboard("]");
      expect(note(1)).toHaveFocus();
      // "[[" is how user-event spells a literal "[".
      await user.keyboard("[[");
      expect(note(2)).toHaveFocus();
    });

    it("goes to the ask line with /, and types letters there as letters", async () => {
      const user = await answeredAndUnfocused();
      const input = screen.getByRole("textbox", { name: "Ask the library" });

      await user.keyboard("/");
      expect(input).toHaveFocus();
      await user.keyboard("jk/");
      expect(input).toHaveValue("jk/");
      await user.keyboard("{Escape}");
      expect(input).not.toHaveFocus();
    });

    it("does nothing once the reader turns shortcuts off", async () => {
      const user = await answeredAndUnfocused();

      await user.click(screen.getByRole("button", { name: "Turn shortcuts off" }));
      (document.activeElement as HTMLElement).blur();
      await user.keyboard("/");

      expect(screen.getByRole("textbox", { name: "Ask the library" })).not.toHaveFocus();
      expect(screen.getByRole("button", { name: "Turn keyboard shortcuts on" })).toBeInTheDocument();
    });
  });

  describe("on a narrow screen", () => {
    it("keeps the page away until a citation is picked, then shows it in a sheet", async () => {
      onNarrowScreen();
      streams.push(answered(ANSWER));
      show();
      await ask();
      await screen.findByText("No level is set.");
      expect(screen.queryByTestId("page")).not.toBeInTheDocument();

      await userEvent.click(screen.getByRole("button", { name: /^\[2\] p/ }));
      const sheet = screen.getByRole("dialog", { name: "Source" });
      expect(sheet).toHaveTextContent("page 14 of 48");
      expect(screen.getByTestId("page")).toHaveTextContent("page 14 marks 2:active");

      await userEvent.click(screen.getByRole("button", { name: "Close" }));
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });

    it("does not bring a sheet back after the screen widens and narrows again", async () => {
      const resize = onNarrowScreen();
      streams.push(answered(ANSWER));
      show();
      await ask();
      await userEvent.click(await screen.findByRole("button", { name: /^\[1\] p/ }));
      expect(screen.getByRole("dialog", { name: "Source" })).toBeInTheDocument();

      resize(false);
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
      expect(screen.getByTestId("page")).toBeInTheDocument();
      resize(true);

      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });

    it("keeps the sheet open when development mode runs effects twice", async () => {
      onNarrowScreen();
      streams.push(answered(ANSWER));
      render(
        <StrictMode>
          <LibraryProvider>
            <SessionProvider>
              <ReadingRoom />
            </SessionProvider>
          </LibraryProvider>
        </StrictMode>,
      );
      await ask();

      await userEvent.click(await screen.findByRole("button", { name: /^\[1\] p/ }));
      // The close event of the first pass is queued, as in a browser.
      await new Promise((resolve) => setTimeout(resolve, 20));

      expect(screen.getByRole("dialog", { name: "Source" })).toBeInTheDocument();
    });
  });
});
