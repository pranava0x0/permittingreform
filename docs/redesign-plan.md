# Redesign plan: from the bill to how the law is carried out

Written 2026-12-13. Status: approved by the owner on 2026-12-13 with the four defaults under Decisions. No site code has changed yet.

H.R. 2347 became law on December 3, 2026. The site today explains the text. The redesign makes the site answer a different question: are agencies doing what the law orders, and how long is each project taking?

Scope is permitting and environmental review. Licensing and authorizations in general go to the backlog.

## What the research found

Five Sonnet agents ran on 2026-12-13. Their files are in `data/research/redesign-2026-12-13/`.

| File | Holds |
|---|---|
| `federal_cross_agency.json` | 13 government-wide sources, each route fetched that day |
| `federal_agency_systems.json` | 14 single-agency systems, with the walls |
| `state_local.json` | 12 enumerations, 7 notice systems, 6 dashboards, 13 state actions, 7 hooks in the federal law |
| `tools_survey.json` | 35 tools rated high (7), medium (9), low (15) or unknown (4) |
| `design_references.json` | Reference sites and named UI patterns |

### Routes a script can use today, no key

| Source | Route | Holds |
|---|---|---|
| Permitting Dashboard open data | `data.permits.performance.gov/resource/mcm3-xbid.json` (Socrata) | 24,467 milestone rows for 1,779 projects, with baseline, target and actual dates. 1,558 are DOT projects, 134 FAST-41 covered, 44 transparency, 43 other. Checked twice on 2026-12-13. |
| Federal Register API | `federalregister.gov/api/v1/documents.json` | Notices of intent, notices of availability, records of decision, rules. Phrase search only: the CFR filter returns nothing for NEPA. |
| EPA weekly notice of availability | Federal Register API, then the notice's full text | Every EIS filed that week with its EIS number, lead agency, state and comment deadline |
| EPA EIS database | CSV export from `cdxapps.epa.gov/cdx-enepa-II` | One row per EIS filing with the CEQ number. EISs only. Latin-1. |
| BLM National NEPA Register | `POST eplanning.blm.gov/searchresults/` | 309 EISs, 21,798 EAs, 37,530 CEs, 11,879 DNAs. Dates need a second request per project. |
| Army Corps permits | `permits.ops.usace.army.mil/orm-public-api/permits/search` | 111,368 permit actions with public notice and EIS dates. Ten rows per request. |
| FERC eLibrary | `POST elibrary.ferc.gov/eLibrarywebapi/api/Search/AdvancedSearch` | A docket's documents, which give the steps by date. Search by docket number as free text. |
| Permitting Council | `permitting.gov/newsroom/press-releases/feed` (RSS) | Press releases, including the federal-state agreements (15 as of December 10) |
| CEQ categorical exclusions | `ce.permitting.innovation.gov/data/exclusions.json` | Every exclusion in agency procedures (6.2 MB) |
| CEQ data standard | `github.com/GSA-TTS/pic-standards` | The government-wide schema (project, process, case event, document). Section 1121 makes it statutory. |
| Washington SEPA Register | `data.wa.gov/resource/mmcb-z6jf.json` | 192,363 rows, updated daily |
| New York DEC applications | `data.ny.gov/resource/mbk7-f2r2.json` | 497,573 rows with SEQR class |
| Virginia Permit Transparency | `POST /Permit/SearchDatatable` | 28,041 applications. Internal endpoint; can change. |
| Sabin Center restrictions | CSV export on `oppositionreport.org` | 897 state and local restrictions on renewables, 568 contested projects. The link carries a key the script must re-read from the page. |

### Walls

- `permits.performance.gov` returns 403 to scripts. Use the open-data host above.
- Forest Service SOPA was discontinued under the new USDA NEPA rule. Only per-forest HTML pages remain.
- NRC ADAMS and regulations.gov each need a free key that a person must register.
- CEQAnet and the Massachusetts MEPA monitor refuse scripts.
- FWS, NOAA Fisheries and ACHP publish no list of consultations a script can read.
- NEPAccess shut its public search in May 2024.
- `ferc.gov`, `nrc.gov` and `tva.com` pages return 403. FERC eLibrary's API does not.

### What the repo already holds

- `data/agencies.json`: 356 actions the law gives federal actors, 134 with deadlines. `tools/agencies.py` computes due dates.
- 42 deadlines count from enactment. The first is January 2, 2027 (categorical exclusion notices to the Council, section 1108). Ten fall on June 1, 2027. FERC leads 15, Interior 8, DOE 6.
- About 80 deadlines are per-project clocks: an EA within 1 year, an EIS within 2 years, a record of decision within 45 days, permits within 90 or 120 days (section 1106). A script can test each scraped project against them.
- `data/implementation.json` has no status rows yet. The research found no agency action under the law as of December 13.
- Section 1132 orders a federal Environmental Review and Permitting Tracker inside the Dashboard. Section 1121 orders an ePermit system by December 1, 2028.
- No other site tracking this law's implementation turned up in two searches.

## Site map

Five destinations, in a bottom bar on phones and a top bar from 768 px.

| Destination | First screen answers | Data |
|---|---|---|
| Home | How is it going: deadlines due, met and late; projects in review; share on time; newest notices | All of the below |
| Agencies | What each agency owes and by when. A calendar of deadlines, then one page per agency. | `data/agencies.json`, `data/implementation.json` |
| Projects | Every project in federal review: where it is, each step's planned and actual date, and whether it meets the law's clocks. Filters for agency, state, sector, status. One page per project. | New `data/projects/` |
| States | A grid of 50 tiles. Each state: its agreement with the Permitting Council, its own reform laws, its notice system, local restrictions, federal projects there. | New `data/states/` |
| The law | Everything the site holds today: sections, amendments, compare, votes, positions, timeline, coverage, communities, data centers, delays. | Unchanged data files |

Tools sits under More with Method. It is a directory of 35 entries with the rating, the evidence and a filter by maker.

No record is dropped. Every current hash route gets a redirect to its new address.

## Design direction

A status board: white page, one accent color, color only for status (on time, due soon, late, done), dates in tabular figures. Three row patterns carry every list: a status row (name left, status word right), a step log (dated steps down the page, planned beside actual) and a count tile that filters the list under it. Filters live in the URL so any view can be shared.

Sites to open first, from `design_references.json` (17 sites, 13 patterns; the agent read markup and could not see the pages):

| Site | Borrow |
|---|---|
| [Just Security litigation tracker](https://www.justsecurity.org/107087/tracker-litigation-legal-challenges-trump-administration/) | Count tiles above the list that act as filters; rows that open in place |
| [IRA Tracker](https://iratracker.org/actions/) | Obligations grouped by agency with a count each: the nearest model for Agencies |
| [GitHub Status](https://www.githubstatus.com/) | One status sentence, then a row per item with a strip of history |
| [GOV.UK task list](https://design-system.service.gov.uk/patterns/complete-multiple-tasks/) | Name on the left, status word on the right, red only for trouble |
| [interconnection.fyi](https://www.interconnection.fyi/projects) | Status counts over a long project table |
| [State Climate Policy Dashboard](https://www.climatepolicydashboard.org/) | A four-word status legend with a definition each; state pages plus a compare page |
| [Next Spaceflight](https://nextspaceflight.com/launches/) | Countdown cards with "today" and "tomorrow" before calendar dates: a model for deadlines |
| [Clean Investment Monitor](https://www.cleaninvestmentmonitor.org/us) | Two headline numbers, then sections |

No live example was found for a planned-against-actual bar or a tile-grid state map; both get drawn in phase 0.

## Architecture: three options

1. Keep the single page and add routes. Least work. `site/app.js` is 178 KB and `news.js` is 2 MB already; 24,467 milestone rows will not fit that model.
2. Generate real pages from `tools/build.py` (recommended). Each destination and each project, agency and state gets its own URL. One shared stylesheet, a small script per page, JSON loaded when a page needs it. Standard library only. Links can be shared, search engines can read them, and pages work without JavaScript.
3. Adopt a site framework. Rejected: the repo has no dependencies to maintain and the build is already Python.

## Data model for projects

Names follow CEQ's data standard so the files map onto agency data when agencies publish in it.

- `project`: id, title, sponsor, lead agency, bureau, state, sector, status, and the ids each source uses (Dashboard id, EIS number, Federal Register numbers, BLM NEPA number, Corps file number, FERC docket).
- `event`: project id, type (notice of intent, draft EIS, final EIS, record of decision, EA, FONSI, permit decision), baseline, target and actual dates, source, URL, fetched date.
- `clock`: computed by the build. For each review, the law's limit, the days used and the result. The agency's own target is shown beside it.

Rules:

- Sources join on exact ids only. A title match goes into a crosswalk file a person confirms.
- Each fetched response is cached. A re-run parses the cache and downloads nothing.
- Every fetcher prints how many records it examined and fails on zero.
- Before any clock is shown, read the law's applicability clause: the limits may bind only reviews that start after a set date. Answered below.
- Before designing the project page, count how many Dashboard projects carry target dates and how many are open. Answered below.

### What the Dashboard holds (queried 2026-12-13)

Queried `mcm3-xbid.json` with `$select`, `$where` and `$group` as separate parameters.

| Question | Plan assumed | Data said |
|---|---|---|
| Rows, projects | 24,467 rows, 1,779 projects | Same. 4,866 actions. |
| Project status | Not counted | 1,009 Complete, 464 In Progress, 130 Cancelled, 99 Paused, 58 Class of Action Changed, 19 Planned |
| Rows with a target date | Not counted | `completion_target` on 15,484 rows (1,709 projects); `baseline_target` on 14,344 rows (1,705); `completion_actual` on 11,528 rows (1,693) |
| Rows with no date at all | Not counted | 8,916 rows on 1,773 projects. Each action carries its whole milestone template; 8,668 rows are marked `action_milestone_na`. |
| Open projects still waiting on a dated step | Not counted | 481 projects (In Progress, Paused or Planned with a target and no actual) |
| Action types | 1,359 EA, 1,121 Section 106, 558 ESA-FWS, 393 Sec 404, 364 EIS | Same, by distinct `action_id`. 61 types in all; 49 rows carry no action. |
| EA and EIS actions by status | Not counted | 1,219 Complete, 227 In Progress, 112 Cancelled, 100 Paused, 65 Class of Action Changed, 20 Planned |
| Dates | Not checked | Actual dates run from year 0204 (a typo) to 2027-10-01 (an "actual" in the future). The normalizer flags both. |

The EIS milestone template has no "determination to prepare an EIS" step; the earliest EIS step is the notice of intent. The EA template does have "Determination to prepare an EA".

### Do the section 1106 limits bind reviews already under way?

Read in the passed text (`data/bill/passed_sections.json`) and the current code (`data/current_law/usc42-4336a.txt`).

1. Section 1106 carries no applicability or effective-date clause for its rewrite of NEPA section 107(g). Other sections do: 1134(b) (page 107, lines 3-7), 1204(a)(2) (page 129, lines 6-10) and 1501(c) (page 200, lines 22-25) each say which pending matters they reach. Section 1106 is silent, so its amendments take effect on enactment, December 3, 2026.
2. The 1-year EA and 2-year EIS limits are not new. NEPA 107(g)(1) has set them since the Fiscal Responsibility Act of 2023 (June 3, 2023), counted from "the sooner of" the determination, the right-of-way application being complete, and the notice of intent. Section 1106 (page 48, line 16 to page 51, line 13) replaces that paragraph: the same two limits now run from "the earlier of" the determination and the date the lead agency "notifies the project sponsor that the application for the proposed agency action is complete" (page 49, lines 1-12; page 51, lines 1-13). The notice of intent is no longer a starting point. Paragraph (2), which lets the lead agency extend a deadline in consultation with the applicant, is not struck.
3. New in section 1106: a record of decision "Not later than 45 days after the date on which the lead agency publishes an environmental impact statement" (page 51, lines 15-20); authorizations within 90 days (participating agencies, page 51 line 23 to page 52 line 7) or 120 days (agencies not participating, page 52, lines 8-19); a FONSI within 7 days of a final EA (page 49, lines 16-21).
4. The new report clause treats older documents as their own class: each lead agency reports each document "the preparation of which commenced before the date of enactment of the Fiscal Responsibility Act of 2023" and is not complete (page 61, line 22 to page 62, line 3).

How the clock uses this:

- `law_2026`: the 2026 limits apply where the starting event is on or after 2026-12-03 (a review started, or an EIS or EA published, after enactment).
- `law_2023`: for an EA or EIS started from 2023-06-03 to 2026-12-02, the clock reports the 2023 version of the same limit, counted from the notice of intent (EIS) or the determination (EA). It is labelled as the 2023 text, not this law.
- Started before 2023-06-03, or with no starting date: no statutory clock. The clock reports elapsed days against the agency's own target.
- Whether the 2026 starting points reach back to reviews already under way is not settled by the text. The tracker does not score them against the 2026 limits.

## Scripts and skills

One fetcher per source under `tools/sources/`, all through the existing `tools/govfetch.py` rate limit and cache. Each has a known-good and a known-bad fixture.

```
make projects            # fetch all sources, normalize, compute clocks
make projects SOURCE=dashboard
make projects-status     # progress of a long run, readable from another terminal
make watch               # Federal Register and Council feeds: candidate implementation actions
```

`make watch` proposes status rows for `data/implementation.json`. A person confirms each with the source sentence, as the file's rules require.

`REFRESH.md` gets a section per source. `.claude/skills/permitting-refresh` gains the project and implementation steps, so one command sequence brings the whole site current.

## Order of work

Data comes before screens, because the page design depends on what the data holds. Each phase is about an hour and ends in a reviewable commit.

| Phase | Model | Work | Done when |
|---|---|---|---|
| 0. Design direction | Fable | Two or three mock screens (Home, a project, an agency) at 375, 768 and 1280 px. Pick one. Rewrite `DESIGN.md`. | You have chosen a direction |
| 1. Project data | Opus | Dashboard and Federal Register fetchers, the project files, the clocks, tests, `make projects` | 1,779 projects with events, counts printed, tests pass |
| 2. New shell | Opus | Page generator, navigation, Home, Agencies with the deadline calendar, redirects for old routes | Old content reachable at new URLs, checks pass |
| 3. Projects | Opus | Project list with filters, project page with the step timeline | Tap counts measured at 375 px |
| 4. More federal sources | Opus | EPA EIS database, weekly notices, BLM; crosswalk; `make watch` | Each source's count printed and tested |
| 5. States | Sonnet to verify, Opus to build | Tile grid, state pages, Washington, New York, Virginia and Sabin feeds | 13 state actions verified against their sources |
| 6. Tools | Sonnet to verify, Opus to build | Directory from `tools_survey.json` | Entries marked unverified are confirmed or dropped |
| 7. Long tail | Opus | Army Corps, FERC, new UAT and tap budgets, performance check | `make final` passes |

Research entries marked `unverified` are leads. None ships before its source page is fetched and the quote matched.

## Decisions (made 2026-12-13)

1. Architecture: generated pages (option 2).
2. First release of Projects: Dashboard plus Federal Register notices. Other sources follow in phases 4 and 7.
3. Keys: NRC ADAMS and regulations.gov are deferred.
4. Pull requests: one long-lived redesign branch, `jam/hungry-tereshkova-fc4886`, with a single pull request.

## Where it stands

As of 2026-12-14: phases 0, 1 and 2 are merged to `main` (PR 71, `e50b3af`) and live. A review pass after the merge (Home 1.8 screens at 375 px, 2 taps to an agency's deadline, a lighter research bundle) is in `uat.md`. `.sessions/handoff.md` is rewritten by a hook each turn, so this section is the durable handoff.

Phase 2 output (`3f08ac3` and the commit after it):

- `tools/pages.py`, called by `tools/build.py`, writes Home (`site/index.html`), Agencies and 9 agency pages (each agency that leads a dated deadline). The old single page is `site/law.html` under the shared header. Home sends every old `#/route` to its new place; `tests/redirects.test.cjs` checks them all.
- The law has 46 dated deadlines, not 42: 42 count from enactment and 4 carry a calendar date in the text (1121-8, 1602-10/11/12).
- `tools/measure_pages.py` checks 24 views (4 pages, 3 widths, 2 themes) and both reader paths: 0 failures after the 44 px target fix. At 375 px Home is 2.2 screens, Agencies 2.8, an agency page 1.7. The next deadline takes 0 taps; an agency's next deadline 3 (2 at 1280 px). Details and the page-weight baseline are in `uat.md`.
- The brand stays "Permitting Reform"; the mockups said "Permitting Tracker". The owner has not chosen.

Phase 1 output, from `make projects` (Dashboard data as of 2026-12-12, Federal Register to 2026-12-14):

- 1,779 projects, 5,562 processes, 16,290 dated events, 841 classified Federal Register notices, 696 EIS filings from EPA's weekly lists.
- 1,743 Dashboard EA and EIS reviews; 306 are open.
- 458 reviews carry the 2023 limit (met 198, missed 76, overdue 90, running 77, ended 17). None carries the 2026 limit yet, because no Dashboard review started on or after 2026-12-03. The other 1,285 are reported against the agency's own target.
- 102 title matches between Dashboard EIS projects and Federal Register records wait in `crosswalk.json` for a person to confirm; 48 of them are exact title matches.

Where the data disagreed with this plan:

1. Order of work said "1,779 projects with events". 1,709 have a dated event; 70 projects have no dated milestone at all.
2. No Dashboard reference field holds a Federal Register document number inside the window, so the exact-id join joins 0 notices. Until people confirm crosswalk rows, Federal Register records stand alone.
3. The Federal Register phrase searches return 2,260 documents, and 653 of them classify as nothing by title (mostly the broad "record of decision" phrase). Only 235 are notices of intent by title, against 706 hits for the notice-of-intent search.
4. No record-of-decision clock binds yet: the 45-day ROD limit is new in section 1106 and applies only to reviews started under it.
5. The EIS template has no determination step, so an EIS clock starts at the notice of intent.

Committed size: `data/projects/` is 7.6 MB, written one record per line so a refresh shows which records changed. The rest of `data/` already commits 23 MB. Event names that repeat the milestone template, empty date fields and per-record source labels are left out to keep it there.

Phase 0 output:

- The owner chose the Signal direction on 2026-12-13. `DESIGN.md` describes it; the earlier design text is in `LEDGER.md`. The mockups are in `docs/mockups/` (`make.py` builds them, `measure.py` checks 72 views).
- Copy rule from the owner: little text, no explanations of the interface, no small labels over headings.
- Signal at 375 px after the copy pass: Home 2.7 screens, Agencies 1.9, Projects 2.4, a project page 2.9.

Open items:

1. Open: a project is open when its Dashboard status is In Progress, Paused or Planned (`OPEN_STATUSES` in `tools/projects.py`; 582 in `data/projects/summary.json`). The 306 above counts open EA and EIS reviews, a different unit; phase 3 pages show projects.
2. Done: the two State dates from sections 1202 and 2108 show on Agencies.
3. Done: 46 short titles, checked by `tools/agencies.py`.
4. Section 1102 takes some projects out of NEPA review (for example transportation projects with $10M or less in DOT funding). A review that drops out should not show as late; the clocks do not handle this.
5. A cold `make projects` run has not been compared with a warm one; a Federal Register 429 stopped the second download. The partial cache is `data/cache/sources.cold-partial`.
6. The web quote check gets HTTP 403 for 5 quotes on three sites (armstrong.senate.gov, bloomberg.com, westernlaw.org). The scripted browser (`tools/browser_quotes.py`) got a 403 or a human check on all three; they need a hand read in the logged-in browser, then `make quotes`. The 2026-12-14 check results are committed as they came out, so the site says 5 quotes sit on pages that would not open.

Phase 3 output (2026-12-19): `site/projects.html`, written by `tools/project_list.py` through `tools/pages.py`. One page, not one per project, as the 2026-12-14 review recommended.

- The 582 open projects are rows that open in place to their reviews, dated steps and the 2023 clock.
- The steps load from `site/data/projects-open.json` (519 KB) on the first open, so the page stays 406 KB of HTML, about 42 KB gzipped.
- Status is read on the Dashboard data date: 152 with a step overdue, 206 on schedule, 106 with no dated step ahead, 99 paused, 19 planned.
- 282 projects carry a 2023 clock. A project shows one clock: its open review first.
- Filters (status, lead agency, state, 2023 time limit, search) live in the URL, and `#p-<id>` opens one project.
- At 375 px the first row sits above the fold, and a project's steps are 2 taps from Home (`tools/measure_pages.py`).

Next: phase 4 (more federal sources). Confirming crosswalk rows can happen any time; set `status` to `confirmed` or `rejected` and rerun `make projects`.

## Backlog from this research

- Licensing and authorizations beyond environmental review.
- CEQAnet and Massachusetts MEPA through a browser.
- Forest Service per-forest project pages.
- A list of state environmental review statutes: none was found.
- A scheduled run of `make projects` in CI.
- Dates the law sets for states. `data/agencies.json` lists federal actors' actions, so it leaves out two dates the State Support Center's state guide (December 11) tables: a certifying authority may add 401 application requirements by written notice until December 31, 2027, and only by regulation after (1202), and the 2108 market-access rules take effect 18 months after enactment. Both are in the passed text, and the guide is on those section pages as coverage. A state view would need its own list.
- Section 1132's public tracker of major reviews, once it exists, as a project source; and the 1121 data standards (due February 1, 2027), which may replace the pic-standards names `data/projects/` uses.
