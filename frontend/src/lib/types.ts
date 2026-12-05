// Shapes returned by the Cited API.

export type DocumentInfo = {
  id: number;
  filename: string;
  page_count: number;
  chunk_count: number;
  created_at: string;
  /** Demo mode: part of the library, which cannot be deleted. */
  protected?: boolean;
  /** Demo mode: when this upload will be removed. */
  expires_at?: string | null;
};

export type AppConfig = {
  demo: boolean;
  max_upload_mb: number;
  max_pages?: number | null;
  max_documents?: number | null;
  upload_ttl_hours?: number | null;
};

export type Source = {
  ref: number;
  chunk_id: number;
  document_id: number;
  filename: string;
  page: number;
  text: string;
  score: number;
};

export type Highlight = {
  rects: [number, number, number, number][];
  page_width: number;
  page_height: number;
  exact: boolean;
};

export type Citation = Omit<Source, "text" | "score"> & {
  quote: string;
  highlight: Highlight | null;
};

export type Statement = {
  text: string;
  supported: boolean;
  citations: Citation[];
};

export type Answer = { statements: Statement[]; rejected_citations: number };

export type Refusal = { reason: "low_relevance" | "not_in_documents"; closest: Source[] };

export type AskError = { code: string; message: string };

export type AskEvent =
  | { event: "saved"; data: { seconds: number } }
  | { event: "sources"; data: Source[] }
  | { event: "token"; data: { text: string } }
  | { event: "answer"; data: Answer }
  | { event: "refusal"; data: Refusal }
  | { event: "error"; data: AskError }
  | { event: "done"; data: Record<string, never> };
