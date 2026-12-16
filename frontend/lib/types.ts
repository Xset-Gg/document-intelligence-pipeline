export type DocStatus = "queued" | "processing" | "completed" | "failed";
export type Severity = "info" | "warning" | "error";
export type Category = "field" | "entity" | "clause";

export interface DocumentSummary {
  id: string;
  filename: string;
  file_type: string;
  size_bytes: number;
  sha256: string;
  status: DocStatus;
  stage: string | null;
  progress: number;
  error: string | null;
  doc_type: string | null;
  doc_type_confidence: number | null;
  page_count: number | null;
  word_count: number | null;
  char_count: number | null;
  validation_status: string | null;
  created_at: string;
  updated_at: string;
  processed_at: string | null;
  processing_ms: number | null;
  field_count?: number;
  entity_count?: number;
  clause_count?: number;
}

export interface ListResponse {
  items: DocumentSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface UploadResponse {
  accepted: DocumentSummary[];
  duplicates: DocumentSummary[];
  rejected: { filename: string; error: string }[];
}

export interface Extraction {
  id: number;
  category: Category;
  label: string;
  value: string;
  confidence: number;
  snippet: string | null;
  char_start: number | null;
  char_end: number | null;
}

export interface ValidationRow {
  id: number;
  rule: string;
  severity: Severity;
  passed: boolean;
  message: string;
}

export interface LogRow {
  id: number;
  created_at: string;
  level: "info" | "warning" | "error";
  stage: string | null;
  message: string;
}

export interface SearchHit {
  document_id: string;
  filename: string;
  doc_type: string | null;
  status: DocStatus;
  created_at: string;
  snippet: string;
}

export interface Analytics {
  totals: {
    documents: number;
    total_bytes: number;
    total_words: number;
    avg_processing_ms: number;
  };
  status: { queued: number; processing: number; completed: number; failed: number };
  success_rate: number | null;
  document_types: { doc_type: string; count: number; avg_confidence: number | null }[];
  file_types: { file_type: string; count: number }[];
  validation: { status: string; count: number }[];
  top_clauses: { label: string; documents: number; occurrences: number; avg_confidence: number }[];
  entities: { label: string; count: number; avg_confidence: number }[];
  confidence_by_category: { category: string; count: number; avg_confidence: number }[];
  daily_uploads: { day: string; count: number }[];
  recent_failures: { id: string; filename: string; error: string | null; updated_at: string }[];
  queue_depth: number;
}
