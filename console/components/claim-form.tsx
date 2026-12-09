"use client";

import { useActionState, useId } from "react";
import { claimHandover, type ClaimState } from "@/app/actions";

export function ClaimForm({ callId, patient }: { callId: string; patient: string }) {
  const [state, action, pending] = useActionState<ClaimState, FormData>(claimHandover, {});
  const id = useId();
  return (
    <form action={action} className="flex flex-wrap items-end gap-2">
      <input type="hidden" name="call_id" value={callId} />
      <div>
        <label htmlFor={`${id}-name`} className="block text-sm font-semibold">
          Your name
        </label>
        <input
          id={`${id}-name`}
          name="staff_name"
          required
          maxLength={80}
          autoComplete="name"
          aria-invalid={state.error ? true : undefined}
          aria-describedby={state.error ? `${id}-err` : undefined}
          className="mt-1 h-11 w-40 rounded border-2 border-ink px-2"
        />
      </div>
      <button
        type="submit"
        disabled={pending}
        className="h-11 rounded bg-brand px-4 font-semibold text-white hover:bg-brand-dark disabled:opacity-50"
      >
        {pending ? "Claiming…" : "Claim"}
        <span className="sr-only"> handover for {patient}</span>
      </button>
      {state.error && (
        <p id={`${id}-err`} role="alert" className="w-full text-sm font-semibold text-p1">
          {state.error}
        </p>
      )}
    </form>
  );
}
