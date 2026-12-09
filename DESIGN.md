# AfterCall Staff Console — Style Reference

Read this before changing any UI in `console/`. The console is a tool for GP practice staff (care navigators,
nurses, duty clinicians) to act on what the voice agent found. Every screen answers one question: **who needs a
human, and how soon?** Calm, dense, plain. NHS-familiar, but not NHS-branded: no NHS logo or lozenge (R-22).

Tokens live in `console/app/globals.css` as CSS custom properties and are exposed to Tailwind via `@theme`.
Use the Tailwind name (`bg-surface`, `text-muted`) — never a raw hex in a component.

## Tokens — Colors

| Role | Token | Value | Use |
|---|---|---|---|
| Page background | `--color-page` | `#f0f4f5` | Body background behind cards |
| Surface | `--color-surface` | `#ffffff` | Cards, tables, panels |
| Border | `--color-border` | `#d8dde0` | Card and table borders, dividers |
| Text | `--color-ink` | `#212b32` | Body text, headings |
| Muted text | `--color-muted` | `#4c6272` | Labels, metadata, timestamps (6.4:1 on white, 5.8:1 on page) |
| Brand | `--color-brand` | `#005eb8` | Links, primary buttons, selected nav |
| Brand dark | `--color-brand-dark` | `#003087` | Header bar, button hover |
| Focus | `--color-focus` | `#ffeb3b` | Focus ring fill; always paired with `--color-ink` underline/outline |
| P1 / emergency | `--color-p1` | `#d5281b` | P1 badge, emergency risk, overdue SLA |
| P2 / urgent | `--color-p2` | `#ed8b00` | P2 badge border and fill tint only — **never** as text on white (2.5:1) |
| P3 / routine | `--color-p3` | `#4c6272` | P3 badge |
| Success | `--color-ok` | `#007f3b` | Booked, resolved, verified |
| Agent bubble | `--color-agent` | `#e8f1fa` | Agent turns in a transcript |
| Patient bubble | `--color-patient` | `#ffffff` | Patient turns (with border) |

Priority is never shown by colour alone: every priority badge carries its text label (`P1 · 5 min`).

## Tokens — Typography

Family: `Arial, "Helvetica Neue", Helvetica, sans-serif` (`--font-sans`). Frutiger is the NHS face but needs a
licence; do not add it. Numbers in tables and timers use `font-variant-numeric: tabular-nums` (`tabular-nums`).

| Style | Size / line height | Weight | Use |
|---|---|---|---|
| Page title | 28 / 36 (`text-[28px]`) | 700 | One per page, `<h1>` |
| Section title | 20 / 28 (`text-xl`) | 700 | `<h2>` in cards |
| Body | 16 / 24 (`text-base`) | 400 | Default. Never smaller for content |
| Label | 14 / 20 (`text-sm`) | 600 | Table headers, field labels, badges |
| Meta | 14 / 20 (`text-sm`) | 400, muted | Timestamps, IDs |
| Stat | 36 / 40 (`text-4xl`) | 700, tabular | Overview numbers |

## Tokens — Spacing & Shapes

- Spacing steps: 4, 8, 12, 16, 24, 32, 48 (Tailwind 1, 2, 3, 4, 6, 8, 12). Card padding 24; gap between cards 24. Grid children that hold tables need `min-w-0` (Card has it).
- Radius: 4 px (`rounded`) on cards, buttons, inputs and badges. No pills, no large radii.
- Borders: 1 px `--color-border`. P1 cards add a 4 px left border in `--color-p1`.
- Shadow: none. Separation comes from borders and the page background.
- Focus: `outline: 3px solid var(--color-ink); outline-offset: 0; background: var(--color-focus)` on
  `:focus-visible` for links and buttons. Never remove focus styles.

## Components

- **Button** — primary: brand fill, white 600 text, 44 px min height (WCAG 2.5.8 target size), hover brand-dark.
  Secondary: white fill, brand border and text. One primary button per screen region. Disabled: 50% opacity,
  `aria-disabled`, still focusable only if it explains why.
- **PriorityBadge** — `P1 · 5 min`, `P2 · 60 min`, `P3 · 24 h`. P1 red fill white text; P2 amber 15% tint with
  ink text and amber border; P3 muted fill white text.
- **RiskTag** — risk name in plain words ("Emergency", "Mental health crisis"), same colour rules as priority.
- **SlaTimer** — "Due in 4 min" / "Overdue by 12 min" (P1 colour, bold). Absolute time in `<time datetime>`.
- **Card** — surface, border, radius 4, padding 24, `<section>` with an `<h2>`.
- **DataTable** — wrap in `relative overflow-x-auto` (the `relative` stops `sr-only` text escaping the scroller and widening the page at 320 px); real `<table>` with `<caption>` (can be visually hidden), `<th scope>`; rows 48 px; whole-row
  link via the first cell's link, not a clickable `<tr>`.
- **Transcript** — ordered list of turns; agent left on `--color-agent`, patient right on white with border.
  Each turn shows speaker as text ("AfterCall", "Patient"), not just alignment. Red-flag turns get a P1 left
  border and a "Red flag" label. Interrupted (barge-in) turns end with "— interrupted".
- **StatCard** — label (Label style), value (Stat style), one-line context in Meta.
- **EmptyState** — one sentence saying what will appear here and why it's empty ("No one is waiting for a human.").
- **Header** — brand-dark bar, product name "AfterCall" in white 700, nav links white, current page underlined
  and `aria-current="page"`. Skip link to `#main` is the first focusable element.

## Layout

- Max content width 1152 px (`max-w-6xl`), centred, 24 px side padding.
- Overview: stat cards in a 4-column grid ≥ 1024 px, 2 columns ≥ 640 px, 1 below.
- Detail pages: main column + 320 px side column ≥ 1024 px; stacked below.
- Breakpoints: Tailwind defaults (`sm` 640, `lg` 1024). Must work at 320 px wide and 400% zoom (WCAG 1.4.10).

## Do's and Don'ts

- Do sort queues by urgency (priority, then due time). The most urgent item is always first.
- Do quote the patient verbatim in handovers; label AI-written text as "Summary written by AfterCall".
- Do show synthetic-data and prototype status in the footer on every page.
- Don't show a patient's details on a list beyond name, NHS-number last 3 digits and reason.
- Don't use colour as the only signal, icons without text, toasts for anything that matters, or auto-refresh
  that moves the row under the cursor.
- Don't add new colours, sizes or radii; add a token here first.

## Agent Prompt Guide

You are editing a clinical staff tool. Use only the tokens and components above. Plain English, short labels,
sentence case. Every new view needs: an `<h1>`, a skip-link target, an empty state, keyboard access, and must pass
the axe check in `console/e2e`. If you need something not listed here, add it to this file first.

## Open questions

- Font: Arial vs licensed Frutiger — decide if the console will ship inside EMMA Hub (use its font then).
- EMMA Hub has its own design system; if the console is embedded there (ADR-007), these tokens should map to it.
- Dark mode is out of scope; clinical settings vary, revisit with user research.
