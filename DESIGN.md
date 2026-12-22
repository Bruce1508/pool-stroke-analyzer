# Design: The Practice Table

Selected by Bruce on 2026-12-20 (D44) from the three Phase 2A comps. Light scheme from Precision Lab, dark scheme from The Modern Pool Hall, with a sans title and solid "made" marks. The reference build is `web/comp/` with `?c=table`; it is not shipped. Production uses these tokens since Phase 2B (D45); they live on `:root` in `web/src/App.vue`.

The table is the organizing element: the real layout from the drill file, the call, the attempt strip and the next action. Show one task at a time, numbers with their unit and denominator, and a visible result of each saved action.

## Colour

The scheme follows `prefers-color-scheme`. Every pair below was computed against WCAG 2.2: text needs 4.5:1, large text and control boundaries 3:1.

| Role | Light | Dark | Checked pairs |
|---|---|---|---|
| `canvas` | `#F5F7F5` | `#0F1D17` | |
| `surface` | `#FFFFFF` | `#16362A` | |
| `ink` | `#14251F` | `#F1EEE4` | on canvas 14.8 / 15.0 |
| `muted` (secondary text, control outlines) | `#52635B` | `#B9C4B9` | on canvas 5.9 / 9.7, on surface 6.4 / 7.3 |
| `line` (dividers only) | `#D5DDD8` | `#2F5A48` | 1.4 / 1.7: never the only boundary of a control |
| `action` / `on-action` (primary button, links, pressed picks) | `#0F5132` / `#FFFFFF` | `#8CC3EE` / `#0B1A24` | 9.4 / 9.4; links on canvas 8.7 / 9.2 |
| `made` / `on-made` | `#14251F` / `#F2C54B` | `#F2C54B` / `#111111` | 9.8 / 11.6 |
| `miss` (outline, text) | `#852C30` | `#F0A29A` | on canvas 8.1 / 8.6 |
| `miss-bg` / `miss-ink` (error band) | `#F6E9E9` / `#5E1D20` | `#3B1D1C` / `#FFD9D4` | 10.6 / 11.7 |
| `focus` | `#135EAC` | `#FFD36B` | on canvas 6.1 / 12.2 |
| `rail` / `cloth` (diagram) | `#6B4426` / `#1D6B45` | same | rail on light canvas 7.9 |

Rules:
- Gold is the 1 ball and means "made". It is a fill with dark text, never small gold text on a light ground.
- A state never relies on colour alone: made is a filled mark with a word or number, missed is an outline with a word, the current attempt is an empty outlined mark.
- Colour goes on results and the one primary action, not on chrome.

## Type

System fonts only (`system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`); nothing to download, so the offline budget and CSP are unchanged. Tabular figures everywhere.

| Use | Size | Weight |
|---|---|---|
| Score | 48 px (3rem) | 750 |
| Screen title | 24 px | 750 |
| Section | 16 to 18 px | 700 |
| Body, instructions, buttons | 16 to 18 px | 400 / 700 |
| Metadata | 14 to 15 px | 400 |
| Diagram labels | 12 px on screen: on the flat table they are an HTML layer placed over the drawing, so the table keeps its exact geometry. Each label takes the first corner around its ball or zone that is clear of other labels, balls and the frame on a 320 px phone (`web/src/labels.ts`); one with no room is left out and "Positions in words" still lists it; the larger table draws them in the SVG at about 13 px |

Use `rem`, so text follows the browser's size setting.

## Space, shape, targets

- Spacing steps: 4, 8, 12, 16, 24, 40 px. Phone side gutter 16 px.
- Radius: 6 px for controls and cards, 3 px for attempt marks.
- Touch targets at least 44 × 44 CSS px; primary action 56 px tall; picks 52 px.

## Layout

- **Phone session:** bar, title, score with denominator and attempt number; on a points drill the call and the picks come next, so they fit the first screen with Save; then the attempt marks, the table with "Larger table" and "Positions in words", the rules. A dock pinned to the bottom holds the save error, the primary action (Save, or Made and Missed), and Clear, Undo, End. The dock keeps recovery in the first viewport and respects the bottom safe area. A polite live region announces each saved attempt.
- **Phone summary:** "Session saved", title, result with percentage and session length, the attempt marks in order, the caveat above the history it qualifies, then Repeat, History, All drills.
- **Home:** one suggested or last drill first (Start here, or Last time with Repeat), then all ten drills grouped by level with plain mode names: made or missed, points, ladder, best run.
- **Desktop (64rem and wider):** drill list on the left (17rem), the drill or home cards on the right. On a phone the list follows the home cards and is not repeated on a drill page.
- **Larger table:** a dialog with the drill title, the table turned upright with the head rail at the bottom and the left rail on the left, as seen from the head end. Escape or Close returns focus.
- **Progress line:** the share made or the share of possible points per session (ladders and best runs: score against the maximum), so a longer session with a higher count and a lower share does not rise.

## States

- Pressed pick: action-coloured outline and filled check box.
- Disabled: muted text and a dashed outline, not reduced opacity alone.
- Focus: 3 px `focus` outline, 2 px offset, never removed.
- Error: `miss-bg` band with a 4 px `miss` edge, in the dock above the action it concerns, saying what was not saved and that choices are kept.

## Motion

None in the comps. Phase 3 proposals (press 70 to 100 ms, confirmation 100 to 150 ms, setup change 220 to 300 ms) apply only with a `prefers-reduced-motion` alternative and never lock input.

Shipped: a ladder step settles the moved ball or zone into its new place in 260 ms (opacity and scale from 1.6, ease-out-quart), with a dashed chalk outline where it was (D46). Under `prefers-reduced-motion` it appears in place without motion; the outline and the line in words stay.

## Known gaps

- No real-device check yet for glare, VoiceOver, TalkBack or 200% text. Only Chromium was automated.
