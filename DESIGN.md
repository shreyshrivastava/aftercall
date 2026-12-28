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
| P1 tint | `--color-p1-tint` | `#fbeae8` | Background of unclaimed P1 rows and red-flag turns (ink 13:1, muted 5.6:1, brand link 5.9:1) |
| Sidebar | `--color-sidebar` | `#002a6e` | Navigation sidebar and voice page header (white 14:1) |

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
- Radius: 8 px (`rounded-card`) on cards, stat tiles and transcript bubbles; 4 px (`rounded`) on buttons, inputs and badges. Avatars are circles. No pills.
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
- **Card** — surface, border, radius 8, padding 24, `<section>` with an `<h2>`.
- **Avatar** — initials in a 36 px circle (patient: brand-dark on agent tint; AfterCall: white on brand). Always
  `aria-hidden`: the name is written next to it and is never inside the link text.
- **DataTable** — wrap in `relative overflow-x-auto` (the `relative` stops `sr-only` text escaping the scroller and widening the page at 320 px); real `<table>` with `<caption>` (can be visually hidden), `<th scope>`; rows 48 px; whole-row
  link via the first cell's link, not a clickable `<tr>`.
- **Transcript** — chat bubbles with avatars; agent left on `--color-agent`, patient right on white with border,
  the corner nearest the avatar square. Each turn shows speaker as text ("AfterCall", "Patient"), not just
  alignment. Red-flag turns get a 2 px P1 border on P1 tint and a white-on-red "Red flag" label. Interrupted (barge-in) turns end with "— interrupted".
- **StatCard** — label (Label style), value (Stat style), one-line context in Meta.
- **EmptyState** — one sentence saying what will appear here and why it's empty ("No one is waiting for a human.").
- **Sidebar** — `--color-sidebar`, 240 px, sticky, ≥ 1024 px; collapses to a top bar below. "AC" mark +
  "AfterCall" in white 700; nav as a vertical list, current page white/15 fill, bold and `aria-current="page"`;
  proof of concept notice at the bottom. Skip link to `#main` is the first focusable element.
- **Handover row** — 4 px left rail in the priority colour (transparent once claimed); unclaimed P1 rows on P1 tint;
  claimed rows muted.
- **Waiting summary** — the overview leads with one number (people waiting for a human) and P1/P2/P3 tiles
  counted from the unclaimed queue, each with its colour rail and a written response time.

## Layout

- Max content width 1152 px (`max-w-6xl`), centred, 24 px side padding.
- Overview: waiting summary first, then 3 stat cards (3 columns ≥ 640 px), then the latest calls, then the most urgent handovers.
- Lists refresh every 3 seconds, but wait while the mouse is on a row or someone is typing.
- Detail pages: main column + 320 px side column ≥ 1024 px; stacked below.
- Breakpoints: Tailwind defaults (`sm` 640, `lg` 1024). Must work at 320 px wide and 400% zoom (WCAG 1.4.10).

## Do's and Don'ts

- Do sort queues by urgency (priority, then due time). The most urgent item is always first.
- Do quote the patient verbatim in handovers; label AI-written text as "Summary written by AfterCall".
- Do show synthetic-data and proof of concept status in the footer on every page.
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
