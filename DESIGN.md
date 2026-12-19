# Permitting Reform design

Signal: an indigo block with one large number, white rounded cards on a tinted page, a tinted pill for every status. `docs/mockups/signal/` is the reference, `docs/mockups/make.py` writes it, and `docs/mockups/_src/signal.css` holds every value here. This is an independent tracker, not a government website.

## Tokens

| Token | Light | Dark | Use |
|---|---|---|---|
| `--bg` | `#f3f4fb` | `#0c0d16` | Page |
| `--surface` | `#ffffff` | `#171928` | Cards, bottom bar |
| `--ink` | `#14152b` | `#f1f1fa` | Text |
| `--muted` | `#575a75` | `#a6a9c4` | Second lines, input borders |
| `--rule` | `#e1e3f0` | `#2b2e45` | Hairlines inside a card |
| `--accent` | `#3a2fe0` | `#aaa3ff` | Links, current tab, tile numbers |
| `--accent-bg` | `#e8e6ff` | `#25224f` | Tiles, current tab, buttons |
| `--hero` | `#3a2fe0` | `#2c25ad` | Hero, next-step card |
| `--hero-ink` | `#ffffff` | `#ffffff` | Text on the hero |
| `--hero-soft` | `#dddaff` | `#dddaff` | Second line on the hero |
| `--ok`, `--ok-bg` | `#0a6a3e`, `#e0f5e9` | `#6fdca6`, `#12301f` | Met, on schedule, done |
| `--soon`, `--soon-bg` | `#8a5200`, `#fff0d1` | `#f5c165`, `#3a2a08` | Due soon |
| `--late`, `--late-bg` | `#b3261e`, `#fde4e1` | `#ff9a8f`, `#3d1512` | Late, overdue |
| `--idle`, `--idle-bg` | `#575a75`, `#eaecf6` | `#a6a9c4`, `#23253a` | Not due, paused, planned |

Each token is one `light-dark()` value. One shadow: `0 1px 2px rgb(20 21 43 / .06), 0 4px 14px rgb(20 21 43 / .05)`. Green, amber and red are for status only.

## Type

`ui-rounded, "SF Pro Rounded", system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", sans-serif`. No web fonts. Body is 16px/1.5 with tabular figures.

| Element | Size | Weight |
|---|---|---|
| Page title | 28px, 40px from 768 | 800 |
| Section heading | 20px | 800 |
| Row title | 17px | 800 |
| Row text | 15px | 400, dates 800 |
| Second line, source | 13px | 400 |
| Pill | 12px | 700 |

## Hero

Home opens with it, and a page has at most one. On phones it runs edge to edge with 28px bottom corners; from 768 it is a 28px card in two columns. It holds the next deadline as the page title at 24px ("Due Jan 2, 2027, in 15 days"; 32px from 768), the action and agency as a link, and the month strip with one dot per deadline. The owner's rule, 2026-12-18: the date is not a poster, and the hero ends by 320px on a phone.

Met and late counts wait for a deadline to come due. One line under the hero reads "46 deadlines in the law · 0 due yet", then "1 of 2 due so far met": met is counted against deadlines already due. A red tile shows only while something is late. "In 15 days" is worded on the build day and again in the browser (`site/shell.js`), so a missed nightly build does not leave it stale.

The project page's next-step card uses the same indigo at 22px radius: the step name as its heading, "Due January 14, 2027" with how far off, then the agency.

## Cards and rows

A card is `--surface` at 16px radius with the shadow and no border; 20px when it holds a chart. Rows inside a fold drop the card and take a hairline.

- Deadline row: date and how far off, agency, the action clamped to two lines, pill.
- Project row: name, pill, state and lead agency, next step and its date.
- Agency row: short name, full name, "15 deadlines, next March 3, 2027".
- Count tile: a number over one or two words on `--accent-bg`, linked to the filtered list. A count in the hero is not repeated in a tile.
- Fold: a `details` with a chevron. Its summary says enough to skip opening it ("4 of 7 done · next January 14, 2027").
- Fact table: label column 124px, value at weight 600.

## Status

A pill at 999px radius: the word in the status colour on its tint, with a 7px mark before it. The mark is filled for met, due soon and late, and a ring for the rest. The word always shows.

| | Words |
|---|---|
| Deadlines | Met, Due soon, Late, Not due |
| Projects | On schedule, Step overdue, Paused, Planned |
| Steps | Done, Due soon, Overdue, Scheduled, Paused |

## Planned against actual

A step that kept its date shows one date. A step that moved shows the planned date struck through, the actual or current date, and the gap in words ("3 months late"). Under them sits a 12px track scaled to the review's first and last dates: a ring at the planned date, a solid dot at the actual one, a line between them, red when the step is late. Screen readers hear "Planned", "done" or "now due" before each date.

The time limit is a 14px meter filled to the share used, with "441 of 730 days used" and a pill.

## Navigation

Home, Agencies, Projects, States, The law. On phones they sit in a bar fixed to the bottom: five equal items 58px tall, an icon over an 11px label, the current one in `--accent` on a tinted icon. From 768 the same links move into the 64px top bar as 44px pills without icons. More holds Tools, Method and the theme switch. The page column is 720px, 1160px from 1100.

Filters and sort order live in the URL (`?status=late`, `?by=agency`).

## Copy

The owner's rule, 2026-12-13: little text, no over-explaining, no eyebrow labels.

1. No label above a value. A word the value needs goes in its sentence: "Due January 14, 2027", "15 deadlines, next March 3, 2027". Fact tables keep their labels.
2. The screen says what happened and when. How a number is worked out goes on Method.
3. No paragraph under a page title, and no sentence about the page or its controls.
4. A row holds what a phone reader needs to choose whether to tap it. The rest goes on the page it opens.
5. A count appears once per screen.
6. A filter count shows only while a filter is on.
7. Spans of a year or more are in years: "in 1.5 years".
8. Footer and source lines are one line: "Source: Permitting Dashboard, December 12, 2026".

`make prose` passing does not settle it; count the words.

## Checks

`python3 docs/mockups/measure.py` loads every page at 375×812, 768×1024 and 1280×800, light and dark, and fails on:

- sideways scroll, or a container that clips its content
- a touch target under 44px
- text contrast under 4.5:1 (axe-core)
- a first answer that ends below the first phone screen, above the bottom bar

It also prints visible words and page height in screens. Every UI change reports both at 375px, before and after, with the taps to the answer.

| Page at 375px | Words | Screens | Taps from Home | First answer |
|---|---|---|---|---|
| Home | 159 | 1.9 | 0 | Next deadline and what is due (2026-12-18) |
| Agencies | 188 | 1.9 | 1 | Next deadlines by date |
| Projects | 194 | 2.4 | 1 | Each project's next step |
| Project | 255 | 2.9 | 2 | Next step and its date |
| The law, by section | 60 | 1.6 | 2 | Titles, each with its deadline count (2026-12-18) |
| Section | 47 to 418 | 1.0 to 2.3 | 1 from a deadline row | What agencies must do, dated first (2026-12-18) |

Measured 2026-12-14. A page that grows past its row needs a reason in the commit.

## The law pages

These carry the bill content from the earlier site, and its rules hold:

- Proposed changes are described as proposals. Dates, triggers, exceptions and affected parties stay explicit.
- A vote reference names the body, the measure and the decision.
- Write "authorized" for funding a law permits and "appropriated" only once Congress has provided it. A deadline says when an agency must decide; the answer can be no.
- BAAJA is the September 30, 2026 draft, SPEED Act is House-passed H.R. 4776, EPRA 2024 is reported S. 4753.
- AI-assisted summaries are labeled. Quoted text uses the source's words.
- Vote tables use no party colours and no green or red for yea and nay.

The earlier design and its dated decisions are in `LEDGER.md` under 2026-12-14.
