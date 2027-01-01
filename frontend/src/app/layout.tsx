import type { Metadata, Viewport } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "MedRecon | Hospital Bill & Discharge Checker",
  description:
    "Check itemized hospital bills against discharge dates and public medicine price caps in minutes.",
  icons: {
    icon: "/favicon.png",
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen flex flex-col bg-surface-paper text-slate-900">
        <header className="no-print border-b border-slate-200 bg-white">
          <div className="mx-auto flex max-w-4xl items-center justify-between px-4 py-3.5 sm:px-6">
            <Link
              href="/"
              className="flex items-center gap-2.5 text-slate-900 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand rounded-md"
            >
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-brand text-white text-sm font-bold tracking-tight">
                MR
              </span>
              <span>
                <span className="block text-base font-semibold leading-tight">MedRecon</span>
                <span className="block text-xs text-slate-500">Hospital Bill Checker</span>
              </span>
            </Link>
            <span className="inline-flex items-center rounded-full bg-teal-50 px-3 py-1 text-xs font-medium text-teal-800 border border-teal-200">
              Private &amp; Auto-Deleted
            </span>
          </div>
        </header>

        <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-6 pb-24 sm:px-6 sm:pb-10">
          {children}
        </main>

        <footer className="no-print border-t border-slate-200 bg-white">
          <div className="mx-auto max-w-4xl px-4 py-4 text-xs leading-relaxed text-slate-500 sm:px-6">
            MedRecon prepares polite billing clarification questions by comparing the documents you
            upload. It does not provide medical, legal, or regulatory advice. Personal headers are
            hidden before analysis and your files auto-delete.
          </div>
        </footer>
      </body>
    </html>
  );
}
