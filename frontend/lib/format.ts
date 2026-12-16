export const DOC_TYPE_LABELS: Record<string, string> = {
  nda: "Non-Disclosure Agreement",
  msa: "Master Services Agreement",
  employment: "Employment Agreement",
  lease: "Lease Agreement",
  software_license: "Software License",
  purchase: "Purchase Agreement",
  loan: "Loan Agreement",
  unclassified: "Unclassified",
};

export const FILE_TYPES = ["pdf", "docx", "txt", "csv"] as const;

export function docTypeLabel(key: string | null | undefined): string {
  if (!key) return "Pending";
  return DOC_TYPE_LABELS[key] ?? humanize(key);
}

const ACRONYMS: Record<string, string> = { ip: "IP", nda: "NDA", msa: "MSA", usd: "USD", id: "ID", sla: "SLA" };
const SMALL_WORDS = new Set(["of", "on", "for", "and", "to", "in", "or"]);

/** Turns snake_case labels into readable titles, keeping acronyms upper-case. */
export function humanize(key: string): string {
  return key
    .split(/[_\s]+/)
    .filter(Boolean)
    .map((word, index) => {
      const lower = word.toLowerCase();
      if (ACRONYMS[lower]) return ACRONYMS[lower];
      if (index > 0 && SMALL_WORDS.has(lower)) return lower;
      return lower.charAt(0).toUpperCase() + lower.slice(1);
    })
    .join(" ");
}

export function plural(count: number, singular: string, pluralForm = `${singular}s`): string {
  return `${count} ${count === 1 ? singular : pluralForm}`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

export function formatMs(ms: number | null | undefined): string {
  if (ms == null) return "—";
  return ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(2)} s`;
}

export function percent(value: number | null | undefined, digits = 0): string {
  if (value == null) return "—";
  return `${(value * 100).toFixed(digits)}%`;
}

export function confidenceTone(value: number): string {
  if (value >= 0.85) return "bg-success";
  if (value >= 0.6) return "bg-warning";
  return "bg-danger";
}
