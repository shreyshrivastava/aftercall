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
      <body className="min-h-full lg:grid lg:grid-cols-[240px_minmax(0,1fr)]">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-10 focus:rounded focus:p-3"
        >
          Skip to main content
        </a>
        <header className="bg-sidebar text-white lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col">
          <div className="flex flex-wrap items-center gap-x-8 gap-y-2 px-6 py-4 lg:block lg:py-6">
            <p className="flex items-center gap-2 text-xl font-bold lg:mb-8">
              <span aria-hidden="true" className="grid size-8 place-items-center rounded-full bg-white text-sm text-sidebar">
                AC
              </span>
              AfterCall
            </p>
            <Suspense fallback={<NavLinks path="" />}>
              <Nav />
            </Suspense>
          </div>
          <p className="hidden px-6 py-6 text-sm text-white/80 lg:mt-auto lg:block">
            Proof of concept. Not for clinical use.
          </p>
        </header>
        <div className="flex min-h-full min-w-0 flex-col">
          <main id="main" tabIndex={-1} className="mx-auto w-full max-w-6xl flex-1 px-6 py-8 lg:px-10">
            {children}
          </main>
          <footer className="border-t border-border bg-surface lg:hidden">
            <p className="px-6 py-4 text-sm text-muted">Proof of concept. Not for clinical use.</p>
          </footer>
        </div>
      </body>
    </html>
  );
}
