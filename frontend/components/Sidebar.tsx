"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion } from "framer-motion";

const NAV = [
  { href: "/", label: "Overview", glyph: "◎" },
  { href: "/documents", label: "Documents", glyph: "▤" },
  { href: "/search", label: "Search", glyph: "⌕" },
];

function isActive(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}

function Brand() {
  return (
    <div className="flex items-center gap-3">
      <div className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-indigo-500 to-cyan-400 text-sm font-bold text-white shadow-lg shadow-indigo-900/50">
        DI
      </div>
      <div>
        <div className="text-sm font-semibold text-white">DocIntel</div>
        <div className="text-[11px] text-slate-500">Document Intelligence</div>
      </div>
    </div>
  );
}

export function Sidebar() {
  const pathname = usePathname();

  return (
    <>
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-white/[0.06] bg-black/25 px-4 py-6 backdrop-blur-xl md:flex">
        <Brand />
        <nav className="mt-10 space-y-1" aria-label="Main">
          {NAV.map((item) => {
            const active = isActive(pathname, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={`relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition ${
                  active ? "text-white" : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {active && (
                  <motion.span
                    layoutId="nav-active"
                    className="absolute inset-0 rounded-xl bg-white/[0.06] ring-1 ring-white/10"
                    transition={{ type: "spring", stiffness: 380, damping: 32 }}
                  />
                )}
                <span className="relative w-4 text-center text-base">{item.glyph}</span>
                <span className="relative">{item.label}</span>
              </Link>
            );
          })}
        </nav>
        <div className="mt-auto rounded-xl border border-white/[0.06] bg-white/[0.02] p-3 text-xs leading-relaxed text-slate-500">
          Runs fully local. SQLite storage, no external AI APIs, no GPU.
        </div>
      </aside>

      <header className="sticky top-0 z-20 border-b border-white/[0.06] bg-black/40 px-4 py-3 backdrop-blur-xl md:hidden">
        <div className="flex items-center justify-between gap-4">
          <Brand />
          <nav className="flex gap-1" aria-label="Main mobile">
            {NAV.map((item) => {
              const active = isActive(pathname, item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`rounded-lg px-2.5 py-1.5 text-xs ${
                    active ? "bg-white/10 text-white" : "text-slate-400"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>
      </header>
    </>
  );
}
