# Design: The warm workshop

Chosen by Bruce on 2026-12-22 (D49), replacing The Practice Table (D44). The style follows a public style reference for Airtable's site: a cream page, onyx buttons, heavy headlines and one saturated colour per chapter. Only the style is adopted, never that site's name, logo, copy, images or font files. Tokens live on `:root` in `web/src/App.vue`.

The table is still the organizing element: the real layout from the drill file, the call, the attempt strip and the next action. Show one task at a time, numbers with their unit and denominator, and a visible result of each saved action.

## Colour

The scheme follows `prefers-color-scheme`. Every pair below was computed against WCAG 2.2: text needs 4.5:1, large text and control boundaries 3:1.

| Role | Light | Dark | Checked pairs (light / dark) |
|---|---|---|---|
| `canvas` | `#FAF5E8` cream | `#181D26` onyx | |
| `surface` (cards, header, buttons) | `#FFFFFF` | `#232A35` | |
| `ink` | `#181D26` | `#FAF5E8` | on canvas 15.5 / 15.5 |
| `display` (headlines) | `#040E20` | `#FAF5E8` | on canvas 17.7 / 15.5 |
| `muted` (secondary text, pick outlines) | `#525965` | `#B8BDC6` | on canvas 6.5 / 9.0, on surface 7.1 / 7.7 |
| `line` (dividers only) | `#E0E2E6` | `#3A4250` | never the only boundary of a control |
| `action` / `on-action` (primary button, pressed picks) | `#181D26` / `#FFFFFF` | `#FAF5E8` / `#181D26` | 16.9 / 15.5 |
| `link` | `#1B61C9` | `#9CC3F5` | on canvas 5.4 / 9.3, on surface 5.8 / 7.9 |
| `made` / `on-made` | `#FCB42A` / `#181D26` | same | 9.4 |
| `miss` (outline, text) | `#AA2D00` | `#FCAB79` | on canvas 6.3 / 9.1 |
| `miss-bg` / `miss-ink` (error band) | `#FBE4D8` / `#6E2210` | `#3A2119` / `#FFDCC8` | 9.1 / 11.6 |
| `focus` | `#1B61C9` | `#FCB42A` | on canvas 5.4 / 9.4 |
| `frame` (dark frame around the table) | `#181D26` | `#0E1117` | |
| Chapters: `beginner` / `intermediate` / `advanced` | `#0A2E0E` / `#254FAD` / `#AA2D00` | `#1A4A22` / `#1C3A80` / `#7A2100`, deeper so no field glares on onyx and all three sit at the same weight (1.6:1 to the canvas) | white heading 14.9 / 7.5 / 6.8, dark 10.3 / 10.7 / 10.3 |
| Mode tags (onyx text) | made or missed `#C7E5F2`, score points `#FCB42A`, climb levels `#FA91E0`, longest run `#FCAB79` | same | 12.8 / 9.4 / 8.2 / 9.1 |
| `rail` / `cloth` (diagram) | `#6B4426` / `#1D6B45` | same | |

Rules:
- Gold means "made": a marigold fill with onyx text and edge, never small gold text on a light ground.
- A state never relies on colour alone: made is a filled mark with a word or number, missed is an outline with a word, the current attempt is an empty outlined mark.
- Saturated chapter colours are section-sized surfaces only, never body text or small controls.
- Buttons are onyx (cream in dark), never a chapter colour.

## Type

Inter 4 (SIL OFL 1.1), self-hosted from `@fontsource-variable/inter`: one Latin woff2 with weight and optical-size axes, precached for offline. It stands in for the reference's commercial Haas faces, which cannot be copied (D49). Fallback: `system-ui`. Tabular figures only on scores, marks, counts and step numbers; Inter's tabular set widens hyphens in titles.

| Use | Size | Weight |
|---|---|---|
| Display: home pitch, drill, result and data titles | `clamp(1.75rem, 1rem + 3.6vw, 3rem)`: two lines for the pitch at 390 px, 48 px on desktop | 900, no tracking |
| Score | 40 px, 900; the session's running score 32 px, 800; the detail sits on its own line below | |
| Screen and card titles | 24 px | 800 |
| Section headings (Your progress, Back up, chapters) | 20 px | 800; white on a chapter colour |
| Body, instructions | 16 to 18 px | 400 / 500 |
| Buttons | 16 to 18 px | 600 |
| Metadata, tags | 13 to 15 px | 400 / 500 |
| Diagram labels | 12 px on screen: on the flat table they are an HTML layer placed over the drawing, so the table keeps its exact geometry (`web/src/labels.ts`); one with no room is left out and "Positions in words" still lists it; the larger table draws them in the SVG at about 13 px |

Body text carries 0.006em of tracking. Use `rem`, so text follows the browser's size setting.

## Space, shape, targets

- 8 px grid: 8, 16, 24, 32, 40, 64. Phone side gutter 16 px; desktop content up to 75rem (1200 px).
- Radius: buttons, picks and banners 12 px; cards, the steps panel, header and table frame 16 px; chapters 24 px; tags 32 px pills; attempt marks 8 px.
- Touch targets at least 44 × 44 CSS px; primary action 56 px tall; picks 48 px.
- No shadows: surfaces separate by a tone step (white on cream, slate on onyx). The reference's button lift and header glow were dropped as decoration at rest.

## Layout

- **Header:** a white rounded bar, the app name left, Your data right.
- **Home:** the display pitch, the three steps as one ordered list in a white panel on a first visit, the privacy line, then one card (Try this first with the table in its dark frame, or Last time with Repeat and a ghost "See this result"), then "All 10 drills" as three chapter cards by level.
- **Desktop (64rem and wider):** the chapters on the left (21rem), the content on the right (up to 48rem). Beside a drill the list is navigation: no colour fields, muted level names, the white panels only. On a phone the chapters follow the home content and are not repeated on a drill page.
- **Drill rows:** the name and its mode tag share the first line (the name's 5rem flex basis); at large text the tag wraps under the name.
- **Phone session:** title, score with denominator and attempt number; on a points drill the call and the picks come next, so they fit the first screen with Save; then the attempt marks, the framed table with "Larger table" and "Positions in words", the rules. A white dock pinned to the bottom (a tone step, no rule) holds the save error, the primary action (Save, or Made and Missed), and Clear, Undo, End. A polite live region announces each saved attempt.
- **Phone summary:** "Session saved", the display title, the result with percentage and session length, the attempt marks in order, the caveat above the history it qualifies, then Repeat, History, All drills.
- **Larger table:** a dialog with the drill title, the table turned upright with the head rail at the bottom and the left rail on the left. Escape or Close returns focus.
- **Progress line:** the share made or the share of possible points per session (ladders and best runs: score against the maximum).

## States

- Pressed pick: 2 px action outline and a filled check box.
- Disabled: muted text and a dashed muted outline, not reduced opacity alone.
- Focus: 3 px `focus` outline, 2 px offset, never removed.
- Error: `miss-bg` band with a 4 px `miss` edge, in the dock above the action it concerns, saying what was not saved and that choices are kept.
- Current drill in the chapter list: bold title, underlined.

## Motion

A ladder step settles the moved ball or zone into its new place in 260 ms (opacity and scale from 1.6, ease-out-quart), with a dashed chalk outline where it was (D46). Under `prefers-reduced-motion` it appears in place without motion; the outline and the line in words stay. Nothing else moves.

## Known gaps

- No real-device check yet for glare, VoiceOver, TalkBack or 200% text.
- The dark table frame is close to the dark canvas (1.1:1); the rail defines the table there.
