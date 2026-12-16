"use client";

import { motion } from "framer-motion";

export interface BarItem {
  label: string;
  value: number;
  hint?: string;
}

export function BarList({ items, emptyText = "No data yet" }: { items: BarItem[]; emptyText?: string }) {
  if (items.length === 0) {
    return <p className="py-6 text-center text-sm text-slate-500">{emptyText}</p>;
  }
  const max = Math.max(1, ...items.map((item) => item.value));
  return (
    <ul className="space-y-3">
      {items.map((item, index) => (
        <li key={item.label}>
          <div className="flex items-baseline justify-between gap-3 text-sm">
            <span className="truncate text-slate-300">{item.label}</span>
            <span className="shrink-0 tabular-nums text-slate-400">
              {item.value.toLocaleString()}
              {item.hint && <span className="ml-2 text-xs text-slate-500">{item.hint}</span>}
            </span>
          </div>
          <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-white/[0.05]">
            <motion.div
              className="h-full rounded-full bg-gradient-to-r from-accent to-accent-cyan"
              initial={{ width: 0 }}
              animate={{ width: `${(item.value / max) * 100}%` }}
              transition={{ duration: 0.8, delay: index * 0.05, ease: "easeOut" }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}
