# Design System (global, mandatory)

Single source for UI. Implement once as CSS variables in `frontend/src/styles/index.css` and map them in `tailwind.config.ts`.
**Never** use raw hex, arbitrary Tailwind values (`bg-[#..]`) or new fonts outside this file. Need a new token? Add it here first.

## Colors (light theme)
| Token | Hex | Use |
|---|---|---|
| `--color-brand-900` | `#0B2545` | Header, primary text on light |
| `--color-brand-600` | `#1D4ED8` | Primary buttons, links, focus ring |
| `--color-brand-100` | `#DBEAFE` | Selected rows, subtle highlights |
| `--color-accent-500` | `#0EA5A4` | Secondary actions, success accents |
| `--color-bg` | `#F8FAFC` | App background |
| `--color-surface` | `#FFFFFF` | Cards, modals |
| `--color-border` | `#E2E8F0` | Borders, dividers |
| `--color-text` | `#0F172A` | Body text |
| `--color-text-muted` | `#64748B` | Secondary text |
| `--color-success` | `#16A34A` | Confirmed, on-time |
| `--color-warning` | `#D97706` | Delayed |
| `--color-danger` | `#DC2626` | Errors, cancelled |

### Seat state colors (never reuse for other things)
| State | Token | Hex | Extra non-color cue |
|---|---|---|---|
| Available | `--seat-available` | `#BBF7D0` (border `#16A34A`) | empty |
| Locked by others | `--seat-locked` | `#FDE68A` (border `#D97706`) | clock icon, disabled |
| Selected by me | `--seat-mine` | `#1D4ED8` (text white) | check icon, countdown |
| Booked | `--seat-booked` | `#CBD5E1` (text `#64748B`) | ✕ icon, disabled |

Contrast ≥ 4.5:1 for text. Dark theme: out of scope.

## Typography
Font: `Inter, system-ui, sans-serif` (single family). Scale: 12 / 14 / 16 / 20 / 24 / 32 px.
Weights: 400 body, 500 labels, 600 headings. Numbers in dashboards: `tabular-nums`.

## Spacing, shape, elevation
- Spacing scale (Tailwind default 4 px grid): use `1,2,3,4,6,8,12`. Page padding `p-4 md:p-8`, max width `max-w-6xl`.
- Radius: `rounded-lg` (cards/inputs), `rounded-md` (seats, buttons), `rounded-full` (badges).
- Shadow: `shadow-sm` cards, `shadow-md` modals only.

## Components (build once in `src/components`, reuse everywhere)
`Button` (primary / secondary / ghost / danger, sizes sm/md), `Card`, `Badge` (success/warning/danger/neutral — flight status),
`Input`/`Select`/`DatePicker`, `Spinner`, `Skeleton`, `Toast`, `Modal`, `Stat` (dashboard metric), `Legend`.
Seat: 40×40 px (32 px on mobile), aisle gap 24 px, row label left, letters on top.

### Departed flight status
| Status | Badge treatment | Non-color cue | Label |
|---|---|---|---|
| `DEPARTED` | Neutral: `--color-text-muted` on `--color-border` | Plane icon, shown with the text | Ya salió |

The seat map departure banner uses the same neutral tokens. Keep the label visible so status is never conveyed by color alone.

## Layout & UX rules
- Pages: `/` search + results · `/flights/:id` seat map + sticky summary panel · `/checkout` · `/ticket/:code` · `/dashboard/:id`.
- Mobile-first, responsive breakpoints `sm/md/lg`. Seat map scrolls horizontally if needed.
- Every async view has loading (Skeleton), empty and error states. Texts in Spanish, short and neutral.
- Motion: ≤150 ms color/opacity transitions only; flash highlight (brand-100, 600 ms) on live updates.
- Live connection indicator (dot: green connected / amber reconnecting) in header.
