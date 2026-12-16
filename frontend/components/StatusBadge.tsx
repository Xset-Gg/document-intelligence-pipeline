import type { DocStatus, Severity } from "@/lib/types";

const STATUS_STYLES: Record<DocStatus, { label: string; classes: string; dot: string }> = {
  queued: { label: "Queued", classes: "border-slate-500/30 bg-slate-500/10 text-slate-300", dot: "bg-slate-400" },
  processing: { label: "Processing", classes: "border-cyan-400/30 bg-cyan-400/10 text-cyan-200", dot: "bg-cyan-300 animate-pulse" },
  completed: { label: "Completed", classes: "border-emerald-400/30 bg-emerald-400/10 text-emerald-200", dot: "bg-emerald-300" },
  failed: { label: "Failed", classes: "border-red-400/30 bg-red-400/10 text-red-200", dot: "bg-red-400" },
};

export function StatusBadge({ status }: { status: DocStatus }) {
  const style = STATUS_STYLES[status];
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${style.classes}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} />
      {style.label}
    </span>
  );
}

const VALIDATION_STYLES: Record<string, string> = {
  passed: "border-emerald-400/30 bg-emerald-400/10 text-emerald-200",
  warnings: "border-amber-400/30 bg-amber-400/10 text-amber-200",
  failed: "border-red-400/30 bg-red-400/10 text-red-200",
  pending: "border-slate-500/30 bg-slate-500/10 text-slate-400",
};

export function ValidationBadge({ status }: { status: string | null }) {
  const key = status ?? "pending";
  return (
    <span className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${VALIDATION_STYLES[key] ?? VALIDATION_STYLES.pending}`}>
      {key}
    </span>
  );
}

export function SeverityDot({ severity, passed }: { severity: Severity; passed: boolean }) {
  if (passed) return <span className="h-2.5 w-2.5 rounded-full bg-emerald-400 shadow-[0_0_12px_rgba(52,211,153,0.6)]" />;
  const color = severity === "error" ? "bg-red-400 shadow-[0_0_12px_rgba(248,113,113,0.6)]" : "bg-amber-400 shadow-[0_0_12px_rgba(251,191,36,0.5)]";
  return <span className={`h-2.5 w-2.5 rounded-full ${color}`} />;
}
