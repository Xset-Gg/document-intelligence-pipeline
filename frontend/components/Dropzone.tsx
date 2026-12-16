"use client";

import { motion } from "framer-motion";
import { useRef, useState } from "react";

const ACCEPT = ".pdf,.docx,.txt,.csv";

export function Dropzone({
  onFiles,
  busy,
  maxMb,
}: {
  onFiles: (files: File[]) => void;
  busy: boolean;
  maxMb: number;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  function receive(list: FileList | null) {
    if (!list || list.length === 0 || busy) return;
    onFiles(Array.from(list));
  }

  return (
    <motion.div
      role="button"
      tabIndex={0}
      aria-disabled={busy}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") input.current?.click();
      }}
      onClick={() => !busy && input.current?.click()}
      onDragOver={(event) => {
        event.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault();
        setDragging(false);
        receive(event.dataTransfer.files);
      }}
      animate={{ scale: dragging ? 1.01 : 1 }}
      transition={{ type: "spring", stiffness: 300, damping: 25 }}
      className={`relative cursor-pointer overflow-hidden rounded-2xl border-2 border-dashed p-8 text-center transition ${
        dragging
          ? "border-cyan-300/70 bg-cyan-300/[0.06]"
          : "border-white/10 bg-white/[0.02] hover:border-indigo-400/50 hover:bg-indigo-500/[0.04]"
      } ${busy ? "cursor-wait" : ""}`}
    >
      <input
        ref={input}
        type="file"
        multiple
        accept={ACCEPT}
        className="hidden"
        onChange={(event) => {
          receive(event.target.files);
          event.target.value = "";
        }}
      />
      <div className="mx-auto mb-4 grid h-12 w-12 place-items-center rounded-2xl bg-gradient-to-br from-indigo-500/30 to-cyan-400/20 text-xl text-indigo-200">
        ⤒
      </div>
      <div className="text-sm font-medium text-white">
        {busy ? "Uploading…" : "Drop PDF, DOCX, TXT or CSV files here"}
      </div>
      <div className="mt-1 text-xs text-slate-500">
        or click to browse · up to {maxMb} MB per file · processed in the background
      </div>
      {busy && (
        <div className="pointer-events-none absolute inset-0 animate-shimmer bg-[linear-gradient(110deg,transparent_30%,rgba(34,211,238,0.12)_50%,transparent_70%)] bg-[length:200%_100%]" />
      )}
    </motion.div>
  );
}
