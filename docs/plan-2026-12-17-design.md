# Design review and plan, December 17, 2026

Read against `main` at `68f3657` (PR #73), at 375×812 in dark mode, with the built pages served locally. Revised December 18 after checking each assumption against the data; the corrections are in the next section and win where they differ from the text below.

## Revised December 18: what the data said

| The plan said | The data says | What changes |
|---|---|---|
| 83 section pages "from data that already exists" | Obligations cover all 83 sections of the signed text (356 actions in 76 sections; 46 dated, in 28). Summaries, key points and quoted passages cover 71 sections of the September 30 draft: 13 signed sections have none (1134, 1309, 1501 to 1504, 1601, 1602, 2116 to 2118, 2261, 3001), draft 2243 is gone, and 120 of 546 quoted spans no longer locate in the signed text (backlog, approved 2026-12-11). | A section page is built from signed-text data only: obligations, S. 5848's change, what others said, the PDF page. The summary and passages stay on the September view, linked from the page, until the rebase in the backlog lands. A section page never prints a draft summary as the law. |
| A 12-month strip on Home | 33 of 46 deadlines fall by December 2027; 10 more in 2028; 3 run to 2032. | Home reuses the Agencies strip (December 2026 to December 2028, "3 more by 2032"). One chart, one function. |
| "In 22 days" is wrong on the live site | `pages.yml` rebuilds at 00:07 Washington time with `SITE_TODAY`. The stale number was the committed build, dated to the data. | Still computed in the browser, as a guard for a night the workflow doesn't run. Status pills stay build-time. |
| A section page under 3 screens | Section 1602 has 15 obligations and 1121 has 36 across its page; the median is 3. | Dated obligations show first; the rest sit in one fold whose summary gives the count. |
| "Latest" mixes floor actions, notices and releases | No lead exists until the collector has run and someone has read one. | "Latest" ships from `data/timeline.json` alone (three newest events). Confirmed agency actions join it through the same file. |

**Sources, probed again December 18.** Seven answer a script: the Permitting Council, GAO, NRC (`nrc.gov/public-involve/rss?feed=news`, which the first probe missed), DOE (`energy.gov/newsroom/rss.xml`), the Fish and Wildlife Service (`fws.gov/rss.xml`, the whole site's feed), the White House (`whitehouse.gov/news/feed/`) and the Federal Register API. Six need a browser: FERC, USDA and DOT (403), EPA (bot check), Interior and BLM (no feed found). The first run read 1,499 items and none names the law yet.

**Decisions taken** (the recommended answer to each of the five at the end): next deadline as hero; met count hidden until a deadline is due; votes, amendments and the timeline stay reachable from The law's landing page and move under More when `history.html` is built; downloads only for the full table, no desktop table page until someone asks; a release reaches the site only after it is read.

**Order, revised.** (1) Home. (2) Collector. (3) Section pages and deadline links into them. (4) Law landing page in the Signal design, with the old app kept at `reading.html`-style routes behind it. (5) History page and retiring `app.js` routes. Steps 4 and 5 wait for the section rebase, since the landing page's cards open section pages.

## What the pages do now

| Page at 375 px | Height | Words | What the first screen shows |
|---|---|---|---|
| Home | 1.8 screens | about 260 | "0 of 46 deadlines met" at 84 px, 46 dots, then tiles reading 0 late, 1 due soon, 45 not due |
| Agencies | 2.9 screens | 246 | Agency pills, a month chart, then deadlines by date |
| The law (overview) | 3.1 screens | 379 | The old design under the new header: green page, Open Sans, six tabs on two rows |
| The law, Implementation tab | 73 screens | 13,888 | Three rows of navigation, filters, then a three-column table squeezed to 375 px |

### Findings

1. **The hero says "failing" before anything could fail.** The law is two weeks old and its first date is January 2. "0 of 46 met" at 84 px reads as a scorecard of zero. The dots and the three tiles repeat it three ways: 46 dots, "0 late", "45 not due". Nothing on the screen is wrong, but the weight is on a number that cannot move for weeks.
2. **"In 22 days" is wrong today.** Home and Agencies print relative dates at build time (data as of December 11). On December 17 the next deadline is 16 days away. Any day without a rebuild makes every "in N days" stale.
3. **Home doesn't say what happened.** The law's signing, S. 5848's House vote and whatever an agency did last all sit on the law page. Home has deadlines and the Dashboard counts only.
4. **Two designs, one site.** `law.html` is the old single-page app inside the Signal header: a different page colour, typeface, link style and tab style. A reader who taps a deadline on Home lands in the old design (`law.html#/implementation/1108`).
5. **Navigation is stacked three deep on the law page.** Bottom bar, then six tabs on two rows, then three sub-tabs on Implementation. Content starts 205 px down; the first table row is near 500 px.
6. **Implementation duplicates Agencies.** Its "Deadlines" and "By agency" sub-tabs answer the questions the Agencies page already answers in the new design.
7. **The Implementation table doesn't fit a phone.** Three text columns at 375 px; 184 folds; 73 screens. It is a desktop spreadsheet; CSV and Excel exports already serve that reader.
8. **Some content is past tense now.** Votes, amendments, whip counts and the passage timeline are history since December 3. They still take four of six law tabs.

## 1. Home: lead with what's next, not with zero

**Proposal.** The hero becomes the next deadline, and the met count waits until something has come due.

```
┌──────────────────────────────────┐
│ Signed into law December 3.      │  one line, links to the law page
│                                  │
│ Next deadline                    │
│ Jan 2  · in 16 days              │  date at hero size; days computed in the browser
│ Every agency reports categorical │
│ exclusions to the Council        │
│ ───────────── strip ──────────── │  12-month strip: one tick per deadline,
│ D J F M A M J J A S O N D        │  today marked; replaces the 46-dot matrix
└──────────────────────────────────┘
  46 deadlines in the law · 0 due yet    one 15 px line, not a tile
```

- **The met and late counts appear only once a deadline has passed.** Before January 2 the line reads "46 deadlines in the law · 0 due yet". From January 3 it becomes "1 of 1 due met" or "0 of 1 due met, 1 late". The denominator is deadlines that have come due, not all 46. The count never grades a date that hasn't arrived.
- **The three tiles go.** Late and due-soon show as pills on the rows below; "45 not due" adds nothing. Tiles come back only when something is late (one red tile, "1 late").
- **"In N days" is computed in the browser** from the date in the markup, with the build-time text as the no-script fallback. The same fix applies on Agencies and agency pages.
- **A "Latest" block** below Coming due: three rows, newest first, mixing floor actions, Federal Register notices and agency releases (from part 3), each with date, source and one line. It replaces the need to open the law page to learn what happened.

Home stays at or under 2 screens at 375 px. Taps to the next deadline stay at 0; to the latest agency action, 0.

**Alternatives considered.** Keeping the count but shrinking it to 40 px still leads with zero. Hiding the hero entirely loses the one-glance answer. A countdown hero is the pattern Next Spaceflight uses for the same problem.

## 2. The law: one design, section pages, history to the side

**Proposal.** Replace the single-page app with generated pages in the Signal design, like Agencies.

| New page | Holds | Replaces |
|---|---|---|
| `law.html` (landing) | Status line (Public Law 119-155, signed Dec 3; S. 5848 status). Then the law's titles as cards: name, deadline count, next date. Search box. | Overview tab, Provisions tab |
| `law/1106.html` (one per section, 83) | Plain summary; **what agencies must do** (rows from `implementation.json`, with due date and status pill); the passage text with page and line; S. 5848's change if any; "What others said" as a fold with counts; a link to the PDF page | Implementation rows, Provisions entries, section pages, claims on that section |
| `agencies.html` (already built) | Deadlines by date and by agency | Implementation's Deadlines and By agency sub-tabs (redirect) |
| `history.html` (under More) | Passage timeline, votes, amendments, coverage | Timeline, Votes, Amendments, Coverage tabs |
| `issues.html` (under More, or a fold on each section) | Key issues and disputes | Key issues tab |

- **One navigation layer.** The bottom bar stays as the only bar. The six law tabs and three sub-tabs go. Inside a section page, the next and previous section sit at the foot.
- **The Implementation table becomes rows on section pages.** On a phone, each obligation is a card: date and status pill, agency, the action in two lines. The full table stays as the CSV and Excel downloads, plus a desktop-only table view at `law/all.html` for readers who want everything sorted and filtered.
- **Deadline links go to section pages** (`law/1108.html#d-1108-1`), so tapping a deadline on Home or Agencies stays in the new design.
- **Every old route redirects.** `tests/redirects.test.cjs` already covers the old hash routes; it grows to cover these.

Tap targets at 375 px:

| Question | Today | Planned |
|---|---|---|
| What must FERC do under section 2107, and by when? | Home → The law → Implementation → filter → find row: 4+ and a scroll through 73 screens | Home → The law → section card: 2 |
| What does section 1110 say about lawsuits? | Home → The law → Provisions → fold: 3 | Home → The law → section: 2 |
| What changed in S. 5848? | Home → The law → Amendments: 3 | Shown on each changed section; list on the landing page: 2 |
| How did the Senate vote? | Home → The law → Timeline or Votes: 3 | More → History: 2 |

Budget: the law landing page under 2.5 screens and a section page under 3 screens at 375 px. `tests/reader_paths.json` gets these paths, and the old ones are retired with a dated note.

**Order inside this part.** (a) Section pages, generated from data that already exists. (b) Landing page. (c) History under More. (d) Retire `app.js` routes behind redirects. Each step is a PR and keeps `make final` green.

## 3. Collecting agency releases and other trusted sources

Agencies will start acting on the law in January: notices, guidance, rules and press releases. Collection should be ready before then.

**What a script can read today** (probed December 17):

| Source | Route | Result |
|---|---|---|
| Permitting Council | `permitting.gov/newsroom/press-releases/feed` | RSS, 20 items |
| GAO | `gao.gov/rss/reports.xml` | RSS, 25 items |
| Federal Register | API, term search and agency filter | Works; 0 documents cite the law yet |
| FERC, NRC, USDA, DOT | their RSS paths | 403 to scripts |
| EPA | newsroom RSS | 202 bot challenge |
| DOE, Interior, BLM, FWS, White House | guessed RSS paths | 404: real feed paths still to find |

**Design.**

- `data/sources/registry.json`: one row per source (agency, kind `rss`/`api`/`html-list`/`browser`, URL, last probe result and date). `make probe-sources` rechecks every row and prints a table. A source that starts failing shows in the output rather than going quiet.
- `tools/sources/releases.py`: reads every scriptable source and keeps items that name the law, Public Law 119-155, H.R. 2347 or S. 5848, or a section number next to a permitting term. It writes leads to `data/research/releases/leads.jsonl` with the fetch date, the title and the matched phrase.
- **Leads are not coverage.** A lead reaches the site only through the existing path: someone reads the page, copies a verbatim quote, and `integrate_research.py` and `make quotes` take it from there. The site's quote rule doesn't change.
- **Walled sources** (FERC, NRC, USDA, DOT, EPA) go through the Federal Register API, which carries their formal actions, and through the logged-in Chrome tab during a refresh, the way X is read now. FERC's eLibrary API, which does answer scripts, covers FERC dockets.
- **Agency actions link to deadlines.** When a release or notice matches a deadline's section and agency, it becomes a candidate status row for `data/implementation.json`. A person confirms it before a deadline shows "Met".
- **The refresh skill calls it.** `permitting-refresh` gets a step: run `releases.py`, triage leads, integrate. The floor-watch routine can keep running daily through January with this step instead of floor checks.

## Order of work and size

| Step | Work | Size | Lands as |
|---|---|---|---|
| 1 | Home hero: next deadline, strip, "0 due yet" line, browser-computed days, tiles gated on late | about an hour | PR with before and after measurements |
| 2 | Source registry and probe, `releases.py`, leads file, tests with fixtures | about two hours | PR; prints counts per source |
| 3 | "Latest" block on Home from timeline and leads | about an hour | PR |
| 4 | Section pages (83) from existing data | two to three hours | PR; tap counts measured |
| 5 | Law landing page, History under More, redirects, retire old tabs | two to three hours | PR; `make final` green |

Steps 1 and 2 don't depend on each other. Step 3 needs step 2. Step 4 can start any time.

## Decisions for you

1. **The hero:** the next deadline (recommended), or a smaller version of today's count?
2. **The met count before January 2:** hide it until a deadline comes due (recommended), or show "0 of 46" in small type?
3. **History:** move votes, amendments and the timeline under More (recommended), or keep a History tab in the bottom bar?
4. **The Implementation table:** a desktop-only full table page plus downloads (recommended), or downloads only?
5. **Agency releases:** collect leads and publish only after a person reads them (recommended), or show unread leads on Home marked as unread?
