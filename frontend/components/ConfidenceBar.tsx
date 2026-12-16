"use client";

import { motion } from "framer-motion";
import { confidenceTone, percent } from "@/lib/format";

export function ConfidenceBar({ value, compact = false }: { value: number; compact?: boolean }) {
  return (
    <div className={`flex items-center gap-2 ${compact ? "" : "min-w-[9rem]"}`}>
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-white/[0.06]">
        <motion.div
          className={`h-full rounded-full ${confidenceTone(value)}`}
          initial={{ width: 0 }}
          animate={{ width: `${Math.round(value * 100)}%` }}
          transition={{ duration: 0.7, ease: "easeOut" }}
        />
      </div>
      <span className="w-10 text-right text-xs tabular-nums text-slate-400">{percent(value)}</span>
    </div>
  );
}
