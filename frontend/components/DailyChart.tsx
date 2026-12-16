"use client";

import { motion } from "framer-motion";

export function DailyChart({ data }: { data: { day: string; count: number }[] }) {
  const max = Math.max(1, ...data.map((d) => d.count));
  if (data.length === 0) {
    return <p className="py-10 text-center text-sm text-slate-500">No uploads in the last two weeks</p>;
  }
  return (
    <div className="flex h-44 items-end gap-2">
      {data.map((point, index) => (
        <div key={point.day} className="group flex h-full flex-1 flex-col justify-end">
          <div className="relative mb-2 text-center text-[10px] tabular-nums text-slate-400 opacity-0 transition group-hover:opacity-100">
            {point.count}
          </div>
          <motion.div
            className="w-full rounded-t-lg bg-gradient-to-t from-accent/70 to-cyan-300/80"
            initial={{ height: 0 }}
            animate={{ height: `${Math.max(6, (point.count / max) * 100)}%` }}
            transition={{ duration: 0.7, delay: index * 0.04, ease: "easeOut" }}
            title={`${point.day}: ${point.count}`}
          />
          <div className="mt-2 truncate text-center text-[10px] text-slate-500">{point.day.slice(5)}</div>
        </div>
      ))}
    </div>
  );
}
