import type { Metadata } from "next";
import { Suspense } from "react";
import { Nav, NavLinks } from "@/components/nav";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "AfterCall staff console", template: "%s · AfterCall" },
  description: "Act on what AfterCall's follow-up calls found.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en-GB" className="h-full">
      <body className="flex min-h-full flex-col">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-10 focus:rounded focus:p-3"
        >
          Skip to main content
        </a>
        <header className="bg-brand-dark text-white">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-8 gap-y-2 px-6 py-4">
            <p className="text-xl font-bold">AfterCall</p>
            <Suspense fallback={<NavLinks path="" />}>
              <Nav />
            </Suspense>
          </div>
        </header>
        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-6xl flex-1 px-6 py-8">
          {children}
        </main>
        <footer className="border-t border-border bg-surface">
          <p className="mx-auto max-w-6xl px-6 py-4 text-sm text-muted">
            Prototype. All patients and calls are synthetic. Not for clinical use.
          </p>
        </footer>
      </body>
    </html>
  );
}
