import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";
import { Shell } from "@/components/Shell";

export const metadata: Metadata = {
  title: "DocIntel · Enterprise Document Intelligence",
  description: "Upload contracts, extract fields and clauses with confidence scores, search and analyse your corpus.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-ink font-sans text-slate-200 antialiased">
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
