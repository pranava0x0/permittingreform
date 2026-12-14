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
- Before any clock is shown, read the law's applicability clause: the limits may bind only reviews that start after a set date. Not checked yet.
- Before designing the project page, count how many Dashboard projects carry target dates and how many are open. Not counted yet.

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

As of 2026-12-13: research and plan committed on `jam/hungry-tereshkova-fc4886`, nothing pushed, no phase started. `.sessions/handoff.md` is rewritten by a hook each turn, so this section is the durable handoff.

Phases 0 and 1 touch different files and can start in either order. First command of phase 1, which answers one of the two unchecked questions:

    curl -sG "https://data.permits.performance.gov/resource/mcm3-xbid.json" --data-urlencode '$select=project_field_project_status,count(distinct project_id)' --data-urlencode '$group=project_field_project_status'

## Backlog from this research

- Licensing and authorizations beyond environmental review.
- CEQAnet and Massachusetts MEPA through a browser.
- Forest Service per-forest project pages.
- A list of state environmental review statutes: none was found.
- A scheduled run of `make projects` in CI.
