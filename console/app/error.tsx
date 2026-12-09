"use client";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <div role="alert">
      <h1 className="text-[28px] leading-9 font-bold">Sorry, the console could not load this</h1>
      <p className="mt-2">AfterCall&apos;s service may be down. Handovers are not lost; try again in a moment.</p>
      <button
        type="button"
        onClick={reset}
        className="mt-4 h-11 rounded bg-brand px-4 font-semibold text-white hover:bg-brand-dark"
      >
        Try again
      </button>
    </div>
  );
}
