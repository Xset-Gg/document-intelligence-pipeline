"use client";

import Link from "next/link";
import { motion } from "framer-motion";
import { useEffect, useState } from "react";
import { AnimatedNumber } from "@/components/AnimatedNumber";
import { BarList } from "@/components/BarList";
import { DailyChart } from "@/components/DailyChart";
import { Panel, PanelHeader } from "@/components/Panel";
import { StatusBadge, ValidationBadge } from "@/components/StatusBadge";
import { api, errorMessage } from "@/lib/api";
import { docTypeLabel, formatBytes, formatDateTime, formatMs, humanize, percent } from "@/lib/format";
import type { Analytics } from "@/lib/types";

const POLL_MS = 4000;

function Kpi({ label, value, suffix, decimals, delay }: {
  label: string;
  value: number;
  suffix?: string;
  decimals?: number;
  delay: number;
}) {
  return (
    <Panel delay={delay} className="!p-4">
      <div className="eyebrow">{label}</div>
      <div className="mt-2 text-2xl font-semibold text-white">
        <AnimatedNumber value={value} suffix={suffix} decimals={decimals} />
      </div>
    </Panel>
  );
}

export default function DashboardPage() {
  const [data, setData] = useState<Analytics | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const result = await api<Analytics>("/api/analytics/overview");
        if (!cancelled) {
          setData(result);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) setError(errorMessage(err));
      }
    };
    load();
    const timer = setInterval(load, POLL_MS);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, []);

  return (
    <div className="space-y-6">
      <motion.header
        initial={{ opacity: 0, y: -8 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between"
      >
        <div>
          <div className="eyebrow">Live analytics · computed from the database</div>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-white md:text-4xl">
            Document <span className="text-gradient">Intelligence</span>
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-slate-400">
            Every number on this page is an aggregate over documents stored in SQLite and refreshes every few seconds.
          </p>
        </div>
        <Link href="/documents" className="btn-primary self-start md:self-auto">
          Upload documents →
        </Link>
      </motion.header>

      {error && (
        <div role="alert" className="rounded-2xl border border-red-400/30 bg-red-400/10 p-4 text-sm text-red-200">
          {error}
        </div>
      )}

      {!data && !error && (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
          {Array.from({ length: 6 }).map((_, index) => (
            <div key={index} className="panel h-24 skeleton" />
          ))}
        </div>
      )}

      {data && (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
            <Kpi label="Documents" value={data.totals.documents} delay={0} />
            <Kpi label="Completed" value={data.status.completed} delay={0.04} />
            <Kpi label="In queue" value={data.queue_depth} delay={0.08} />
            <Kpi label="Success rate" value={(data.success_rate ?? 0) * 100} suffix="%" delay={0.12} />
            <Kpi label="Avg processing" value={data.totals.avg_processing_ms} suffix=" ms" delay={0.16} />
            <Kpi label="Words analysed" value={data.totals.total_words} delay={0.2} />
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <Panel delay={0.1} className="lg:col-span-2">
              <PanelHeader eyebrow="Uploads" title="Last 14 days" />
              <DailyChart data={data.daily_uploads} />
            </Panel>
            <Panel delay={0.15}>
              <PanelHeader eyebrow="Validation" title="Outcome mix" />
              {data.validation.length === 0 ? (
                <p className="py-6 text-center text-sm text-slate-500">No documents yet</p>
              ) : (
                <ul className="space-y-3">
                  {data.validation.map((row) => (
                    <li key={row.status} className="flex items-center justify-between">
                      <ValidationBadge status={row.status} />
                      <span className="tabular-nums text-slate-300">{row.count}</span>
                    </li>
                  ))}
                </ul>
              )}
              <div className="mt-6 space-y-2 border-t border-white/[0.06] pt-4 text-xs text-slate-500">
                <div className="flex justify-between"><span>Total stored</span><span>{formatBytes(data.totals.total_bytes)}</span></div>
                <div className="flex justify-between"><span>Queued / processing</span><span>{data.status.queued} / {data.status.processing}</span></div>
                <div className="flex justify-between"><span>Failed</span><span>{data.status.failed}</span></div>
              </div>
            </Panel>
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <Panel delay={0.2}>
              <PanelHeader eyebrow="Classification" title="Contract types" />
              <BarList
                items={data.document_types.map((row) => ({
                  label: docTypeLabel(row.doc_type),
                  value: row.count,
                  hint: row.avg_confidence != null ? `${percent(row.avg_confidence)} conf.` : undefined,
                }))}
                emptyText="Upload a contract to see classifications"
              />
            </Panel>
            <Panel delay={0.25}>
              <PanelHeader eyebrow="CUAD-style clauses" title="Most frequent clauses" />
              <BarList
                items={data.top_clauses.map((row) => ({
                  label: humanize(row.label),
                  value: row.documents,
                  hint: `${percent(row.avg_confidence)} conf.`,
                }))}
                emptyText="No clauses detected yet"
              />
            </Panel>
            <Panel delay={0.3}>
              <PanelHeader eyebrow="Entities" title="Extracted entities" />
              <BarList
                items={data.entities.map((row) => ({
                  label: humanize(row.label),
                  value: row.count,
                  hint: `${percent(row.avg_confidence)} conf.`,
                }))}
                emptyText="No entities extracted yet"
              />
            </Panel>
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <Panel delay={0.35}>
              <PanelHeader eyebrow="Formats" title="File types" />
              <BarList items={data.file_types.map((row) => ({ label: row.file_type.toUpperCase(), value: row.count }))} />
            </Panel>
            <Panel delay={0.4} className="lg:col-span-2">
              <PanelHeader eyebrow="Attention" title="Recent failures" />
              {data.recent_failures.length === 0 ? (
                <p className="py-6 text-center text-sm text-slate-500">No failures. Nice.</p>
              ) : (
                <ul className="divide-y divide-white/[0.06]">
                  {data.recent_failures.map((failure) => (
                    <li key={failure.id} className="flex flex-col gap-1 py-3 md:flex-row md:items-center md:justify-between">
                      <Link href={`/documents/${failure.id}`} className="truncate text-sm font-medium text-white hover:text-accent-soft">
                        {failure.filename}
                      </Link>
                      <span className="text-xs text-red-300/90">{failure.error ?? "Unknown error"}</span>
                      <span className="text-xs text-slate-500">{formatDateTime(failure.updated_at)}</span>
                    </li>
                  ))}
                </ul>
              )}
              <div className="mt-4 flex flex-wrap gap-2 text-xs text-slate-500">
                <StatusBadge status="completed" />
                <span>Average processing time: {formatMs(data.totals.avg_processing_ms)}</span>
              </div>
            </Panel>
          </div>
        </>
      )}
    </div>
  );
}
