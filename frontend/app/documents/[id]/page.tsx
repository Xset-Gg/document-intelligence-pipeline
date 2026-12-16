"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ConfidenceBar } from "@/components/ConfidenceBar";
import { Panel, PanelHeader } from "@/components/Panel";
import { SeverityDot, StatusBadge, ValidationBadge } from "@/components/StatusBadge";
import { api, downloadUrl, errorMessage } from "@/lib/api";
import { docTypeLabel, formatBytes, formatDateTime, formatMs, humanize, percent } from "@/lib/format";
import type { DocumentSummary, Extraction, LogRow, ValidationRow } from "@/lib/types";

type Tab = "fields" | "entities" | "clauses" | "validation" | "logs" | "text";
const TABS: { key: Tab; label: string }[] = [
  { key: "fields", label: "Fields" },
  { key: "entities", label: "Entities" },
  { key: "clauses", label: "Clauses" },
  { key: "validation", label: "Validation" },
  { key: "logs", label: "Processing logs" },
  { key: "text", label: "Extracted text" },
];

const LEVEL_TONE: Record<string, string> = {
  info: "text-slate-300",
  warning: "text-amber-300",
  error: "text-red-300",
};

export default function DocumentDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const id = params.id;

  const [doc, setDoc] = useState<DocumentSummary | null>(null);
  const [extractions, setExtractions] = useState<Extraction[]>([]);
  const [validation, setValidation] = useState<ValidationRow[]>([]);
  const [logs, setLogs] = useState<LogRow[]>([]);
  const [text, setText] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("fields");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [expanded, setExpanded] = useState<number | null>(null);

  const load = useCallback(async () => {
    try {
      const current = await api<DocumentSummary>(`/api/documents/${id}`);
      setDoc(current);
      setError(null);
      if (current.status === "completed" || current.status === "failed") {
        const [ext, val, log] = await Promise.all([
          api<{ items: Extraction[] }>(`/api/documents/${id}/extractions`),
          api<{ items: ValidationRow[] }>(`/api/documents/${id}/validation`),
          api<{ items: LogRow[] }>(`/api/documents/${id}/logs`),
        ]);
        setExtractions(ext.items);
        setValidation(val.items);
        setLogs(log.items);
      } else {
        const log = await api<{ items: LogRow[] }>(`/api/documents/${id}/logs`);
        setLogs(log.items);
      }
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const active = doc?.status === "queued" || doc?.status === "processing";
  useEffect(() => {
    if (!active) return;
    const timer = setInterval(load, 1200);
    return () => clearInterval(timer);
  }, [active, load]);

  useEffect(() => {
    if (tab === "text" && text === null && doc?.status === "completed") {
      api<{ text: string }>(`/api/documents/${id}/text`)
        .then((result) => setText(result.text))
        .catch((err) => setText(`Could not load text: ${errorMessage(err)}`));
    }
  }, [tab, text, doc?.status, id]);

  useEffect(() => {
    setText(null);
  }, [doc?.status, doc?.processed_at]);

  const fields = useMemo(() => extractions.filter((e) => e.category === "field"), [extractions]);
  const entities = useMemo(() => extractions.filter((e) => e.category === "entity"), [extractions]);
  const clauses = useMemo(() => extractions.filter((e) => e.category === "clause"), [extractions]);
  const entityGroups = useMemo(() => {
    const groups = new Map<string, Extraction[]>();
    entities.forEach((entity) => {
      groups.set(entity.label, [...(groups.get(entity.label) ?? []), entity]);
    });
    return Array.from(groups.entries());
  }, [entities]);

  async function reprocess() {
    setBusy(true);
    try {
      await api(`/api/documents/${id}/reprocess`, { method: "POST" });
      setText(null);
      await load();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!window.confirm("Delete this document, its extractions and its logs? This cannot be undone.")) return;
    setBusy(true);
    try {
      await api(`/api/documents/${id}`, { method: "DELETE" });
      router.push("/documents");
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  if (error && !doc) {
    return (
      <div className="space-y-4">
        <Link href="/documents" className="text-sm text-accent-soft">← Back to documents</Link>
        <div role="alert" className="rounded-2xl border border-red-400/30 bg-red-400/10 p-6 text-red-100">{error}</div>
      </div>
    );
  }

  if (!doc) {
    return <div className="panel h-64 skeleton" />;
  }

  return (
    <div className="space-y-6">
      <Link href="/documents" className="text-sm text-slate-400 hover:text-white">← All documents</Link>

      <motion.header initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} className="panel p-6">
        <div className="flex flex-col gap-5 md:flex-row md:items-start md:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={doc.status} />
              {doc.status === "completed" && <ValidationBadge status={doc.validation_status} />}
              <span className="chip">{doc.file_type.toUpperCase()}</span>
            </div>
            <h1 className="mt-3 break-words text-2xl font-semibold text-white">{doc.filename}</h1>
            <p className="mt-1 text-sm text-slate-400">
              {doc.status === "completed" ? docTypeLabel(doc.doc_type) : "Classification pending"}
              {doc.doc_type_confidence != null && doc.status === "completed" && (
                <span className="text-slate-500"> · {percent(doc.doc_type_confidence)} confidence</span>
              )}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <a className="btn-ghost" href={downloadUrl(doc.id)}>Download original</a>
            <button className="btn-ghost" onClick={reprocess} disabled={busy || active}>Reprocess</button>
            <button className="btn-danger" onClick={remove} disabled={busy}>Delete</button>
          </div>
        </div>

        {(doc.status === "queued" || doc.status === "processing") && (
          <div className="mt-6">
            <div className="mb-2 flex justify-between text-xs text-slate-400">
              <span className="capitalize">{(doc.stage ?? doc.status).replace(/_/g, " ")}…</span>
              <span className="tabular-nums">{Math.round(doc.progress * 100)}%</span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-white/[0.06]">
              <motion.div
                className="h-full rounded-full bg-gradient-to-r from-accent via-violet-300 to-cyan-300"
                animate={{ width: `${Math.max(3, doc.progress * 100)}%` }}
                transition={{ duration: 0.5 }}
              />
            </div>
          </div>
        )}

        {doc.status === "failed" && (
          <div role="alert" className="mt-5 rounded-xl border border-red-400/30 bg-red-400/10 p-4 text-sm text-red-100">
            <strong className="font-semibold">Processing failed.</strong> {doc.error}
          </div>
        )}

        <dl className="mt-6 grid grid-cols-2 gap-4 text-sm md:grid-cols-5">
          <div><dt className="eyebrow">Size</dt><dd className="mt-1 text-slate-200">{formatBytes(doc.size_bytes)}</dd></div>
          <div><dt className="eyebrow">Pages</dt><dd className="mt-1 text-slate-200">{doc.page_count ?? "—"}</dd></div>
          <div><dt className="eyebrow">Words</dt><dd className="mt-1 text-slate-200">{doc.word_count?.toLocaleString() ?? "—"}</dd></div>
          <div><dt className="eyebrow">Processing</dt><dd className="mt-1 text-slate-200">{formatMs(doc.processing_ms)}</dd></div>
          <div><dt className="eyebrow">Uploaded</dt><dd className="mt-1 text-slate-200"><time suppressHydrationWarning>{formatDateTime(doc.created_at)}</time></dd></div>
        </dl>
      </motion.header>

      <nav className="flex gap-1 overflow-x-auto overflow-y-hidden border-b border-white/[0.06]" aria-label="Sections">
        {TABS.map((item) => {
          const count =
            item.key === "fields" ? fields.length :
            item.key === "entities" ? entities.length :
            item.key === "clauses" ? clauses.length :
            item.key === "validation" ? validation.length :
            item.key === "logs" ? logs.length : null;
          const selected = tab === item.key;
          return (
            <button
              key={item.key}
              onClick={() => setTab(item.key)}
              className={`relative whitespace-nowrap px-4 py-3 text-sm transition ${selected ? "text-white" : "text-slate-500 hover:text-slate-300"}`}
              aria-pressed={selected}
            >
              {item.label}
              {count !== null && <span className="ml-2 text-xs text-slate-500">{count}</span>}
              {selected && (
                <motion.span layoutId="detail-tab" className="absolute inset-x-2 bottom-0 h-0.5 rounded-full bg-gradient-to-r from-accent to-cyan-300" />
              )}
            </button>
          );
        })}
      </nav>

      <AnimatePresence mode="wait">
        <motion.div
          key={tab}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -8 }}
          transition={{ duration: 0.2 }}
        >
          {tab === "fields" && (
            <Panel>
              <PanelHeader eyebrow="CUAD-inspired" title="Contract fields" />
              {fields.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-500">No standard fields were found in this document.</p>
              ) : (
                <ul className="divide-y divide-white/[0.06]">
                  {fields.map((field) => (
                    <li key={field.id} className="py-3">
                      <button className="grid w-full gap-3 text-left md:grid-cols-[12rem_1fr_12rem]" onClick={() => setExpanded(expanded === field.id ? null : field.id)}>
                        <span className="text-xs uppercase tracking-wider text-slate-500">{humanize(field.label)}</span>
                        <span className="text-slate-100">{field.value}</span>
                        <ConfidenceBar value={field.confidence} />
                      </button>
                      <AnimatePresence>
                        {expanded === field.id && field.snippet && (
                          <motion.p initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0, height: 0 }} className="mt-2 overflow-hidden rounded-lg bg-black/30 p-3 text-xs leading-relaxed text-slate-400">
                            …{field.snippet}…
                          </motion.p>
                        )}
                      </AnimatePresence>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          )}

          {tab === "entities" && (
            <Panel>
              <PanelHeader eyebrow="Named entities" title="Entities by type" />
              {entityGroups.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-500">No entities were extracted.</p>
              ) : (
                <div className="grid gap-5 md:grid-cols-2">
                  {entityGroups.map(([label, list]) => (
                    <div key={label}>
                      <div className="mb-2 text-sm font-medium text-slate-300">{humanize(label)} <span className="text-slate-500">({list.length})</span></div>
                      <div className="flex flex-wrap gap-2">
                        {list.map((entity) => (
                          <span key={entity.id} className="chip gap-2" title={`Confidence ${percent(entity.confidence)}`}>
                            {entity.value}
                            <span className="text-[10px] tabular-nums text-slate-500">{percent(entity.confidence)}</span>
                          </span>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Panel>
          )}

          {tab === "clauses" && (
            <Panel>
              <PanelHeader eyebrow="Clause detection" title="Clauses found in the text" />
              {clauses.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-500">No clauses matched the rule set.</p>
              ) : (
                <div className="space-y-3">
                  {clauses.map((clause, index) => (
                    <motion.div
                      key={clause.id}
                      initial={{ opacity: 0, x: -8 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: index * 0.03 }}
                      className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-4"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <span className="chip text-accent-soft">{humanize(clause.label)}</span>
                        <div className="w-48"><ConfidenceBar value={clause.confidence} /></div>
                      </div>
                      <p className="mt-3 text-sm leading-relaxed text-slate-300">{clause.value}</p>
                    </motion.div>
                  ))}
                </div>
              )}
            </Panel>
          )}

          {tab === "validation" && (
            <Panel>
              <PanelHeader eyebrow="Rule checks" title="Validation results" action={<ValidationBadge status={doc.validation_status} />} />
              {validation.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-500">Validation runs when processing completes.</p>
              ) : (
                <ul className="divide-y divide-white/[0.06]">
                  {validation.map((row) => (
                    <li key={row.id} className="flex items-start gap-3 py-3">
                      <div className="mt-1.5"><SeverityDot severity={row.severity} passed={row.passed} /></div>
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2 text-sm">
                          <span className="font-medium text-white">{humanize(row.rule)}</span>
                          <span className="text-xs uppercase tracking-wider text-slate-500">{row.severity}</span>
                          <span className={`text-xs ${row.passed ? "text-emerald-300" : "text-amber-300"}`}>{row.passed ? "passed" : "needs review"}</span>
                        </div>
                        <p className="mt-0.5 text-sm text-slate-400">{row.message}</p>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          )}

          {tab === "logs" && (
            <Panel>
              <PanelHeader eyebrow="Audit trail" title="Processing log" />
              {logs.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-500">No log entries yet.</p>
              ) : (
                <ol className="relative space-y-4 border-l border-white/10 pl-6">
                  {logs.map((log) => (
                    <li key={log.id} className="relative">
                      <span className={`absolute -left-[1.85rem] top-1.5 h-2.5 w-2.5 rounded-full ${log.level === "error" ? "bg-red-400" : log.level === "warning" ? "bg-amber-400" : "bg-cyan-300"}`} />
                      <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
                        <time suppressHydrationWarning>{formatDateTime(log.created_at)}</time>
                        {log.stage && <span className="chip py-0">{log.stage.replace(/_/g, " ")}</span>}
                        <span className={`uppercase ${LEVEL_TONE[log.level]}`}>{log.level}</span>
                      </div>
                      <p className={`mt-1 text-sm ${LEVEL_TONE[log.level]}`}>{log.message}</p>
                    </li>
                  ))}
                </ol>
              )}
            </Panel>
          )}

          {tab === "text" && (
            <Panel>
              <PanelHeader eyebrow="Extraction output" title="Extracted text" />
              {doc.status !== "completed" ? (
                <p className="py-8 text-center text-sm text-slate-500">Text appears once processing completes.</p>
              ) : text === null ? (
                <div className="skeleton h-40" />
              ) : (
                <pre className="max-h-[32rem] overflow-auto whitespace-pre-wrap rounded-xl bg-black/35 p-4 font-mono text-xs leading-relaxed text-slate-300">
                  {text || "No text was extracted from this document."}
                </pre>
              )}
            </Panel>
          )}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
