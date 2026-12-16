"use client";

import Link from "next/link";
import { motion } from "framer-motion";
import { useEffect, useState } from "react";
import { Highlight } from "@/components/Highlight";
import { Panel } from "@/components/Panel";
import { StatusBadge } from "@/components/StatusBadge";
import { api, errorMessage } from "@/lib/api";
import { docTypeLabel, formatDateTime } from "@/lib/format";
import type { SearchHit } from "@/lib/types";

export default function SearchPage() {
  const [input, setInput] = useState("");
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<SearchHit[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => setQuery(input.trim()), 350);
    return () => clearTimeout(timer);
  }, [input]);

  useEffect(() => {
    if (query.length < 2) {
      setHits([]);
      setError(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    api<{ items: SearchHit[] }>(`/api/search?q=${encodeURIComponent(query)}&limit=30`)
      .then((result) => {
        if (!cancelled) {
          setHits(result.items);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) setError(errorMessage(err));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [query]);

  return (
    <div className="space-y-6">
      <motion.header initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }}>
        <div className="eyebrow">Full-text index</div>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-white">Search</h1>
        <p className="mt-2 text-sm text-slate-400">
          Searches the extracted text of every completed document using SQLite FTS5 with prefix matching.
        </p>
      </motion.header>

      <Panel>
        <input
          className="input py-3 text-base"
          placeholder="Try “confidentiality”, “Delaware”, “landlord”…"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          aria-label="Search documents"
          autoFocus
        />
        <div className="mt-3 text-xs text-slate-500">
          {query.length < 2
            ? "Type at least two characters."
            : loading
              ? "Searching…"
              : `${hits.length} result${hits.length === 1 ? "" : "s"} for “${query}”`}
        </div>
      </Panel>

      {error && <div role="alert" className="rounded-2xl border border-red-400/30 bg-red-400/10 p-4 text-sm text-red-100">{error}</div>}

      <div className="space-y-3">
        {hits.map((hit, index) => (
          <motion.div key={hit.document_id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(index, 10) * 0.03 }}>
            <Link href={`/documents/${hit.document_id}`} className="panel block p-5 transition hover:-translate-y-0.5 hover:border-accent/40">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="truncate font-medium text-white">{hit.filename}</div>
                  <div className="mt-0.5 text-xs text-slate-500">
                    {docTypeLabel(hit.doc_type)} · <time suppressHydrationWarning>{formatDateTime(hit.created_at)}</time>
                  </div>
                </div>
                <StatusBadge status={hit.status} />
              </div>
              <p className="mt-3 text-sm leading-relaxed text-slate-400">
                <Highlight text={hit.snippet} />
              </p>
            </Link>
          </motion.div>
        ))}
      </div>

      {query.length >= 2 && !loading && hits.length === 0 && !error && (
        <p className="py-10 text-center text-sm text-slate-500">No documents contain that text yet.</p>
      )}
    </div>
  );
}
