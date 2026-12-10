# Styling (`web/`)

How Quorum looks and how to keep it consistent. The source of truth is the guided-flow mockups (plan [#42](../plans/42-guided-flow-ui.md)); this file says how they are built. Conventions for code structure, data and tests are in [`web.md`](web.md).

Rule of thumb: **reuse a component from `web/components/ui/` first, then the patterns below, then plain Tailwind.** Never hard-code a hex colour in a component.

## Tokens

Defined once in [`web/app/globals.css`](../../web/app/globals.css) with Tailwind v4 `@theme`. Use them as normal Tailwind classes (`bg-brand-700`, `text-brand-800`, `bg-page`).

| Token | Value | Use for |
|---|---|---|
| `brand-50` | `#e8f3f1` | Selected filter chips, Input badges, "what happens next" boxes, selected rows |
| `brand-100` | `#d1e7e3` | Hover on light brand surfaces; secondary text on `brand-700` |
| `brand-300` | `#8cc2b8` | Current segment of the stage bar, evidence quote borders, disabled primary buttons |
| `brand-500` | `#2a8073` | Focus outlines only |
| `brand-700` | `#0f5c55` | Primary buttons, links, ticks, the current step, the resume card |
| `brand-800` / `900` | `#0b4a44` / `#083733` | Primary hover; text on `brand-50` |
| `page` | `#f4f5f7` | The page background (set on `<body>`) |

Everything else uses Tailwind's own palette: `gray-*` for text and borders, and `green`, `amber`, `red` for states (below). Don't add a token for a one-off; add one when a colour has a job on more than one screen.

**Font:** IBM Plex Sans via `next/font/google` in `layout.tsx`, exposed as `--font-sans` (so `font-sans` is the default), with system fonts as the fallback. Weights loaded: 400, 500, 600, 700.

## State colours

States always show their **exact name in text**; colour only supports it (rule 3, `web.md`). Use `<ClaimBadge state=…>` or `evidenceBadge(status)` rather than choosing colours by hand.

| State | Badge tone | Badge look | Elsewhere |
|---|---|---|---|
| Supported | `success` | green-50 / green-800 | bar `green-600`, number `green-700` |
| Partial | `warning` | amber-50 / amber-800 | bar `amber-500` |
| Conflict | `danger` | red-50 / red-800 | row `bg-red-50`, quote border `red-600` |
| Gap | `gap` | white, **dashed** gray-500 border | bar hatched (never a solid colour: "nothing here") |
| Uncertain (Meeting) | `warning` | as Partial | |
| Missing input | `brand` | brand-50 / brand-800 | bar `brand-300` |
| Neutral info, counts, tags | `neutral` | gray-100 / gray-700 | |

Other uses of the same tones: `danger` for "N open", `warning` for "N unclear", "N comments" and the Demo tag, `success` for "Done".

## Type

| Element | Classes |
|---|---|
| Page title (`h1`) | `text-3xl font-semibold` (editor title bar: `text-xl font-semibold`) |
| Lead paragraph under it | `mt-1`/`mt-2 text-gray-600`, `max-w-2xl` so lines stay readable |
| Card or section heading (`h2`) | `font-semibold` (`text-lg` for a page section such as "All projects") |
| Body and table text | `text-sm` |
| Secondary line (subtitle, note, source) | `text-xs text-gray-600` |
| Big number (stat cards, evidence summary) | `text-3xl font-semibold` |
| Labels | `text-sm font-semibold` |

Write sentence case ("Find our evidence", not "Find Our Evidence"). Buttons say what happens next.

## Layout

| Screen | Frame | Content width |
|---|---|---|
| Projects list | `AppHeader` (tabs) | `max-w-5xl` |
| Project overview | `AppHeader` (breadcrumbs), stepper in a `Card` | `max-w-6xl`, `grid lg:grid-cols-[1fr_20rem]` |
| Guided steps (Brief to Checklist) | `StepFrame`: header with "Save and exit", full-width stepper bar, sticky footer | `max-w-5xl`; forms `max-w-2xl` |
| Draft editor | `EditorHeader` + three columns | full width, `lg:grid-cols-[15rem_1fr_22rem]` |

- Page padding: `px-6 py-10` (editor `p-4`). Gaps between blocks: `space-y-6` or `gap-6`; inside a card `gap-3`/`gap-4`.
- Side panels sit right and are `20rem`–`22rem` wide; they stack under the content below `lg`.
- Desktop first: the demo runs on a laptop. Below 1024 px things stack, but nothing is tuned for phones.

## Components (`web/components/ui/`)

| Component | Use | Notes |
|---|---|---|
| `Button` | Every action button | `variant`: `primary` (one per area), `secondary` (the rest), `link`; `size`: `md`, `sm`. Defaults to `type="button"`. |
| `buttonClassName()` | A `<Link>` that looks like a button | Keeps it a link for the keyboard and screen readers. Never put a `<button>` inside a link. |
| `Badge`, `ClaimBadge` | States, counts, tags | `tone` from the table above; pill shape, `text-xs font-semibold`. |
| `Card` | Every white panel | `rounded-xl border border-gray-200 bg-white`; add padding (`p-4`/`p-5`) or `overflow-hidden` for tables. It is a `<section>`: give it `aria-labelledby`. |
| `Stepper` | The 8-step progress line | Done = filled `brand-700` circle with a tick (links back if it has a page); current = outlined and `aria-current="step"`; upcoming = gray. Build steps with `projectSteps()` or `stepPath()`. |
| `StageBar` | The small segmented bar in the projects table | Give it a `label` such as "Stage 6 of 8: Draft"; it's read out instead of the segments. |
| `AppHeader` | The top bar | Tabs on the list page; `breadcrumbs` everywhere else; `actions` on the right. |
| `Field`, `describedBy()`, `inputClassName()` | Form fields | Label above, hint and error below; the control sets `id`, `aria-describedby` and `aria-invalid`. Red border plus error text. |
| `DemoNotice` | Any screen that shows demo fixtures | Dashed amber box with a "Demo data" pill. Say what on the screen is demo and what isn't saved. Never hide it for a demo. |

Screen-level building blocks live next to their screens: `StepFrame` and `LoadMessage` in `web/app/projects/`, `EditorHeader` and `SidePanels` in the editor folder.

## Patterns

- **Primary action:** one per screen, bottom right of the `StepFrame` footer (or top right on list and overview pages). A short `hint` may sit to its left ("3 open items will show in the draft").
- **Tables:** inside a `Card` with `overflow-hidden`; header row `bg-gray-50 text-xs text-gray-600`, cells `px-4 py-3`, rows split by `divide-y divide-gray-100`. Use real `<table>`/`<th scope="col">` for data; a `<ul>` of grid rows is fine for editable lists.
- **Radio cards:** a `<label>` wrapping a real radio input; selected card `border-2 border-brand-700`, others `border-gray-200`; focus via `has-focus-visible:outline-2`.
- **Quotes from evidence:** `<figure>` with a `<blockquote>` (`border-l-2 pl-3`) and a `<figcaption>` "Source · page N" in `text-xs font-semibold text-brand-700`.
- **Attention rows:** unclear requirement `bg-amber-50`, conflict `bg-red-50`, selected `bg-brand-50`.
- **Notes and tips:** dashed `border-gray-300` box for "Need another kind of document?"-style tips; `bg-brand-50` box for "What happens next".
- **Loading, empty, error:** every fetch shows all three. Loading is plain text ("Loading the project…"); errors are `role="alert"` in `text-red-700` and never show a raw error; empty states say what to do next.
- **Decorative things** (sketches, icons, separators like `·` and `/`) get `aria-hidden="true"`.

## Accessibility

- Every interactive element is a real `<button>`, `<a>`/`<Link>` or form control, and keeps a visible focus ring: `focus-visible:outline-2 focus-visible:outline-brand-500` (already in `buttonClassName()`).
- Every input has a label. Toggles use `aria-pressed`; the current step and page use `aria-current`.
- Text never relies on colour alone: states have names, errors have text, the Gap state is dashed or hatched as well as gray.
- A visual order different from the markup order uses CSS (`flex-col-reverse`), not reordered markup. Example: a `<dl>` keeps `<dt>` before `<dd>`.
- Hidden helper text uses `sr-only` (e.g. "(done)" on finished steps, "Signed in as …").

## What the report rules mean for styling

| Rule | On screen |
|---|---|
| 3 claim states | Exact names (Supported, Partial, Conflict, Gap, Uncertain), never "Backed" or "Disagree". A Gap can't be ticked or styled as fine. |
| 4 missing input | Old values appear only as a quoted source; input boxes start empty with "Leave for the draft". |
| 5 drafts aren't evidence, 6 documents are data | Evidence screens say so; RFP text is shown as plain text, never as rendered HTML. |
| 9 humans decide | Suggestions and conflicts always need a visible person action (Insert, a choice, a tick); nothing is pre-selected for them except what the evidence supports. |

## Not done yet

- The editor panels' insides (Generate, Suggest, Inputs, Comments, History, Export) still have the pre-#42 look; restyle them with the components above.
- No dark mode and no phone layout.
- shadcn/ui ([ADR-0003](../adr/0003-library-defaults.md)) can replace the components in `components/ui/` later; keep their props so screens don't change.
