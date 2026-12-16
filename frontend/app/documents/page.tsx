"use client";

import Link from "next/link";
import { AnimatePresence, motion } from "framer-motion";
import { useCallback, useEffect, useState } from "react";
import { Dropzone } from "@/components/Dropzone";
import { Panel } from "@/components/Panel";
import { StatusBadge, ValidationBadge } from "@/components/StatusBadge";
import { errorMessage, listDocuments, uploadFiles } from "@/lib/api";
import { DOC_TYPE_LABELS, docTypeLabel, formatBytes, formatDateTime, plural } from "@/lib/format";
import type { DocumentSummary, UploadResponse } from "@/lib/types";

const PAGE_SIZE = 15;
const MAX_MB = 25;

type Notice = { tone: "ok" | "warn" | "error"; lines: string[] };

function summarizeUpload(result: UploadResponse): Notice {
  const lines: string[] = [];
  if (result.accepted.length) lines.push(`${result.accepted.length} file(s) queued for processing`);
  if (result.duplicates.length) lines.push(`${result.duplicates.length} duplicate(s) matched existing documents`);
  result.rejected.forEach((item) => lines.push(`${item.filename}: ${item.error}`));
  const tone = result.rejected.length === 0 ? "ok" : result.accepted.length || result.duplicates.length ? "warn" : "error";
  return { tone, lines };
}

export default function DocumentsPage() {
  const [items, setItems] = useState<DocumentSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [uploading, setUploading] = useState(false);

  const [queryInput, setQueryInput] = useState("");
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [docType, setDocType] = useState("");
  const [sort, setSort] = useState<"newest" | "oldest" | "name">("newest");
  const [offset, setOffset] = useState(0);

  useEffect(() => {
    const timer = setTimeout(() => {
      setQuery(queryInput.trim());
      setOffset(0);
    }, 300);
    return () => clearTimeout(timer);
  }, [queryInput]);

  const load = useCallback(async () => {
    const params = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(offset), sort });
    if (query) params.set("q", query);
    if (status) params.set("status", status);
    if (docType) params.set("doc_type", docType);
    try {
      const result = await listDocuments(params);
      setItems(result.items);
      setTotal(result.total);
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [offset, sort, query, status, docType]);

  useEffect(() => {
    load();
  }, [load]);

  const hasActive = items.some((item) => item.status === "queued" || item.status === "processing");
  useEffect(() => {
    if (!hasActive) return;
    const timer = setInterval(load, 1500);
    return () => clearInterval(timer);
  }, [hasActive, load]);

  async function handleFiles(files: File[]) {
    setUploading(true);
    setNotice(null);
    try {
      const result = await uploadFiles(files);
      setNotice(summarizeUpload(result));
      setOffset(0);
      await load();
    } catch (err) {
      setNotice({ tone: "error", lines: [errorMessage(err)] });
    } finally {
      setUploading(false);
    }
  }

  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const page = Math.floor(offset / PAGE_SIZE) + 1;

  return (
    <div className="space-y-6">
      <motion.header initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }}>
        <div className="eyebrow">Corpus</div>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-white">Documents</h1>
        <p className="mt-2 text-sm text-slate-400">
          Upload contracts in PDF, DOCX, TXT or CSV. Processing runs in the background and the table updates live.
        </p>
      </motion.header>

      <Dropzone onFiles={handleFiles} busy={uploading} maxMb={MAX_MB} />

      <AnimatePresence>
        {notice && (
          <motion.div
            key={notice.lines.join("|")}
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            role="status"
            className={`overflow-hidden rounded-2xl border p-4 text-sm ${
              notice.tone === "ok"
                ? "border-emerald-400/30 bg-emerald-400/10 text-emerald-100"
                : notice.tone === "warn"
                  ? "border-amber-400/30 bg-amber-400/10 text-amber-100"
                  : "border-red-400/30 bg-red-400/10 text-red-100"
            }`}
          >
            <div className="flex items-start justify-between gap-4">
              <ul className="space-y-1">
                {notice.lines.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
              <button className="text-xs opacity-70 hover:opacity-100" onClick={() => setNotice(null)}>
                Dismiss
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <Panel>
        <div className="mb-4 grid gap-3 md:grid-cols-[1fr_auto_auto_auto]">
          <input
            className="input"
            placeholder="Filter by file name or content…"
            value={queryInput}
            onChange={(event) => setQueryInput(event.target.value)}
            aria-label="Filter documents"
          />
          <select className="input md:w-44" value={status} onChange={(e) => { setStatus(e.target.value); setOffset(0); }} aria-label="Status">
            <option value="">All statuses</option>
            <option value="queued">Queued</option>
            <option value="processing">Processing</option>
            <option value="completed">Completed</option>
            <option value="failed">Failed</option>
          </select>
          <select className="input md:w-56" value={docType} onChange={(e) => { setDocType(e.target.value); setOffset(0); }} aria-label="Contract type">
            <option value="">All contract types</option>
            {Object.entries(DOC_TYPE_LABELS).map(([key, label]) => (
              <option key={key} value={key}>{label}</option>
            ))}
          </select>
          <select className="input md:w-36" value={sort} onChange={(e) => setSort(e.target.value as typeof sort)} aria-label="Sort">
            <option value="newest">Newest</option>
            <option value="oldest">Oldest</option>
            <option value="name">Name</option>
          </select>
        </div>

        {error && <div role="alert" className="mb-4 rounded-xl bg-red-400/10 p-3 text-sm text-red-200">{error}</div>}

        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] text-left text-sm">
            <thead className="text-xs uppercase tracking-wider text-slate-500">
              <tr className="border-b border-white/[0.06]">
                <th className="py-3 pr-4 font-medium">Document</th>
                <th className="py-3 pr-4 font-medium">Status</th>
                <th className="py-3 pr-4 font-medium">Contract type</th>
                <th className="py-3 pr-4 font-medium">Extracted</th>
                <th className="py-3 pr-4 font-medium">Validation</th>
                <th className="py-3 font-medium">Uploaded</th>
              </tr>
            </thead>
            <tbody>
              {loading && Array.from({ length: 4 }).map((_, index) => (
                <tr key={index}><td colSpan={6} className="py-3"><div className="skeleton h-8" /></td></tr>
              ))}
              {!loading && items.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-slate-500">
                    {query || status || docType ? "No documents match these filters." : "No documents yet. Drop a file above to start."}
                  </td>
                </tr>
              )}
              {items.map((doc, index) => (
                <motion.tr
                  key={doc.id}
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ delay: index * 0.02 }}
                  className="group border-b border-white/[0.04] transition hover:bg-white/[0.03]"
                >
                  <td className="py-3 pr-4">
                    <Link href={`/documents/${doc.id}`} className="font-medium text-white group-hover:text-accent-soft">
                      {doc.filename}
                    </Link>
                    <div className="mt-0.5 text-xs text-slate-500">
                      {doc.file_type.toUpperCase()} · {formatBytes(doc.size_bytes)}
                      {doc.page_count ? ` · ${plural(doc.page_count, "page")}` : ""}
                    </div>
                  </td>
                  <td className="py-3 pr-4">
                    <StatusBadge status={doc.status} />
                    {(doc.status === "processing" || doc.status === "queued") && (
                      <div className="mt-2 h-1 w-28 overflow-hidden rounded-full bg-white/[0.06]">
                        <motion.div
                          className="h-full rounded-full bg-gradient-to-r from-accent to-cyan-300"
                          animate={{ width: `${Math.max(4, doc.progress * 100)}%` }}
                          transition={{ duration: 0.5 }}
                        />
                      </div>
                    )}
                    {doc.stage && doc.status === "processing" && (
                      <div className="mt-1 text-[11px] text-slate-500">{doc.stage.replace(/_/g, " ")}</div>
                    )}
                  </td>
                  <td className="py-3 pr-4 text-slate-300">
                    {doc.status === "completed" ? docTypeLabel(doc.doc_type) : <span className="text-slate-500">—</span>}
                    {doc.status === "completed" && doc.doc_type_confidence != null && (
                      <div className="text-xs text-slate-500">{Math.round(doc.doc_type_confidence * 100)}% confidence</div>
                    )}
                  </td>
                  <td className="py-3 pr-4 text-xs text-slate-400">
                    {doc.status === "completed" ? (
                      <div className="flex gap-2">
                        <span className="chip">{doc.field_count ?? 0} fields</span>
                        <span className="chip">{doc.clause_count ?? 0} clauses</span>
                      </div>
                    ) : "—"}
                  </td>
                  <td className="py-3 pr-4">
                    {doc.status === "failed" ? (
                      <span className="text-xs text-red-300" title={doc.error ?? ""}>Failed</span>
                    ) : (
                      <ValidationBadge status={doc.validation_status} />
                    )}
                  </td>
                  <td className="py-3 text-xs text-slate-500">
                    <time suppressHydrationWarning>{formatDateTime(doc.created_at)}</time>
                  </td>
                </motion.tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="mt-4 flex items-center justify-between text-sm text-slate-500">
          <span>
            {total.toLocaleString()} document(s) · page {page} of {pageCount}
          </span>
          <div className="flex gap-2">
            <button className="btn-ghost" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>
              Previous
            </button>
            <button className="btn-ghost" disabled={offset + PAGE_SIZE >= total} onClick={() => setOffset(offset + PAGE_SIZE)}>
              Next
            </button>
          </div>
        </div>
      </Panel>
    </div>
  );
}
