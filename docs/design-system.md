# Design system: Industrial clarity

Industrial clarity follows the high-performance HMI approach of ANSI/ISA-101: neutral grey surfaces keep a healthy plant visually quiet, and colour is reserved for abnormal states, so the few assets that need attention stand out in a long list. The people using it are reliability engineers, maintenance planners and instrument technicians who scan many assets at once in a control room or a maintenance office, often on a shared wall screen or a laptop beside a CMMS. They need to see what is wrong, why the system thinks so, and how much time is left, in that order.

The tokens live in code, not only in this document: CSS custom properties in `web/src/styles/tokens.css`, mirrored as a typed palette in `web/src/theme/tokens.ts`, and `web/src/theme/tokens.test.ts` checks that every palette colour is defined in CSS and that every text pairing meets WCAG AA.

## Colour

| Token | Hex | Role |
| --- | --- | --- |
| `--color-bg` | `#f4f5f7` | Page background, the quiet grey of a healthy plant |
| `--color-surface` | `#ffffff` | Cards, tiles, charts |
| `--color-surface-sunken` | `#eef0f3` | Inputs, segmented controls, bar tracks, stopped tiles |
| `--color-line` | `#d9dde3` | Hairlines, card borders, gridlines |
| `--color-line-strong` | `#b9c0ca` | Axes, button borders, the alert limit on sparklines |
| `--color-ink` | `#1b2430` | Text, live values, data lines, the navigation rail |
| `--color-muted` | `#5b6675` | Labels, units, axes, secondary text (5.3:1 on the background) |
| `--color-alarm` | `#d92d20` | Alarm only: act-now machine alerts; white text on it (4.8:1), or a red mark on white |
| `--color-warning` | `#f79009` | Warning only: developing anomalies; always a fill under ink text (6.7:1), never text on white |
| `--color-advisory` | `#2e90fa` | Advisory only: sensor and data-quality issues, kept apart from machine alerts; ink text on it (4.8:1) |
| `--color-alarm-soft`, `--color-warning-soft`, `--color-advisory-soft` | `#fef3f2`, `#fffaeb`, `#eff8ff` | Tints behind abnormal rows and chips |
| `--color-alarm-ink`, `--color-warning-ink`, `--color-advisory-ink` | `#b42318`, `#93370d`, `#175cd3` | Text on those tints |
| `--color-normal-band` | `#e6e9ee` | The learned-normal band behind sparklines and score charts, and signal envelopes |
| `--color-stopped` | `#f1f3f5` | Shading where a machine was stopped |
| `--color-regime-1` to `--color-regime-3` | `#c9cfd8`, `#a9b1bd`, `#8a94a3` | Load bands from low to high in the regime ribbon: magnitude in greys, never a hue |
| `--color-regime-transient` | `#e3e6eb` | Starts and load changes in the regime ribbon |
| `--color-selected` | `#e8ebef` | The selected row or list item |
| `--color-ink-hover` | `#2b3646` | Hover on ink-filled controls |
| `--color-on-alarm` | `#ffffff` | Text and marks on alarm red |

Normal states are grey. A healthy tile has a grey edge; a stopped tile sits on the sunken grey. Only alarm, warning and advisory states carry colour, and each colour always comes with a shape and a label.

## State shapes

| State | Shape | Label | Colour |
| --- | --- | --- | --- |
| Alarm | Triangle with an exclamation mark | Alarm | Red fill, white mark |
| Warning | Diamond | Warning | Amber fill, ink outline |
| Sensor check (advisory) | Circle with an i | Sensor check | Blue fill, ink mark |
| Normal | Grey ring | Normal | None |
| Stopped | Grey square | Stopped | None |
| No data | Dashed grey ring | No data | None |

The shapes are drawn in `web/src/components/state-icon.tsx` and chosen in `web/src/lib/tone.ts`, so a colour-blind reader, a greyscale print or a glare-washed wall screen still tells the states apart.

## Typography

Inter, bundled with `@fontsource/inter` (400, 500, 600, 700) so nothing loads from a font CDN on a plant network. Numbers that line up in columns or update in place (table cells, axis ticks, live values, ranges) use tabular numerals; the large KPI figures keep proportional figures. The scale is compact so a 24-asset plant fits on one screen: 11, 12, 13 (body), 14, 16, 20 (page titles) and 26 px (KPI figures). Weight, not colour, marks emphasis.

## Spacing, radii and elevation

- Spacing steps: 4, 8, 12, 16, 20, 24, 32 and 40 px (`--space-1` to `--space-8`)
- Radii: 4 px for controls, 6 px for cards and tiles, a full pill for badges and chips
- Elevation: a 1 px shadow on cards; a deeper shadow only on floating tooltips. Borders, not shadows, separate content

## Components

In-house React components on the tokens, with no UI library:

- **Asset tile**: tag, name, state badge, a 72-hour anomaly sparkline over the grey learned-normal band with the limit line, the current index, the remaining-life range and any sensor issues. Sparklines come first because a trend says more than a number
- **Score chart**: anomaly index per 30-minute window, the normal band, the alert limit (an ink line, because a limit is not an abnormal state) and the dashed clear level, values over the limit in amber and over twice the limit in red, stopped shading, a regime ribbon in greys and alert markers by shape; a crosshair links it to the signal charts and shows a tooltip with the window, regime, index and leading signal; a table view shows the same windows as rows
- **Signal small multiples**: one chart per signal with its bucket mean over a min-to-max envelope, stopped shading and an advisory-blue ribbon where that sensor had an issue
- **Contribution bars**: each signal's share of the anomaly, the leading one in ink
- **Remaining-life chart**: the health indicator since onset, the bootstrap P10 to P90 projection band with its median, the limit, the onset and now markers, and the spread of projected limit crossings
- **Alert inbox**: a table with a detail pane (evidence, timeline, verdict form) and a weekly precision chart
- **Sensor matrix**: every asset by every signal with its status and coverage

## Accessibility rules

- Colour never stands alone: every state has a shape and a word, and sensor issues are spelled out in chips
- Text pairs meet WCAG AA (4.5:1), checked by `tokens.test.ts`; amber is never used for text or as the only mark on white
- Every chart has a role and a label; values reachable by hover are also in a table view, a tile or a list
- Keyboard: every control is a native button, link or form field with a visible 2 px focus ring; the alert table's rows have a focusable button
- A skip link leads to the content, the navigation is a labelled `nav`, and loading and error states announce themselves (`role="status"`, `role="alert"`)
- The skeleton shimmer stops when the user prefers reduced motion
- Layout works from 390 px phones (single column, horizontal navigation) to 1440 px desktops (navigation rail, two-column detail pages)

## Why this fits

A plant runs hundreds of rotating assets, and nearly all of them are fine at any moment. A dashboard that paints every value green trains people to stop looking; a grey screen where only the abnormal is coloured makes the exception jump out, which is the point of ISA-101. Keeping sensor problems in their own colour (blue, routed to instrumentation) and machine problems in amber and red (routed to reliability) carries the product's main idea, that a dead transmitter should never page a mechanic, straight into the visual language.
