# Permitting Reform

A static site that indexes the Bipartisan American Affordability and Jobs Act of 2026, the 417-page permitting bill four senators released on September 30, 2026.

- **BAAJA.** All 71 substantive sections: a summary, key points, verbatim quotes, and the full text. Each passage carries its page and line in the printed bill and links to that page of the PDF.
- **Overview.** What the bill is, who introduced it and the next vote, then one tap each to the November 7 changes, positions on the bill, reactions to the substitute and the comparison with other bills.
- **Amendments.** Key changes first, then the sponsors' November 7 substitute against the September 30 text: for each section, what changed, cited to the page and line in both PDFs, a word-level redline, the sponsors' own description, the bill each added section came from and who introduced it, and who has said they support or oppose the substitute. The [text edition](site/amendments.html) works without JavaScript.
- **Compare.** Each BAAJA cell notes whether the November 7 substitute changed the sections it cites. Current law, the 2024 Senate bill (S. 4753), the House-passed SPEED Act (H.R. 4776) and the 2026 Senate text, subject against subject.
- **Data center bills.** BAAJA sections 2107 and 2114 beside current policy, the Ratepayer Protection Act (H.R. 9340), the GRID Savings Act, the Power for the People Act and the GRID Act, on Compare.
- **Data center disclosure and digital permitting.** Compare siting proposals H.R. 10119, H.R. 10465 and S. 5658 with BAAJA section 1102; compare S. 5640, S. 4213 and S. 5645 with BAAJA section 2114; compare current E-NEPA law and the House and Senate ePermit proposals with section 1121. The [text edition](site/comparisons.html) works without JavaScript.
- **Communities.** What BAAJA changes about who can comment, be consulted, take part in planning or go to court: the public, tribes, states, local governments, landowners and consulting parties.
- **Key issues → Topics.** Data centers, project delays and effects on communities.
- **Key issues → Debate.** Positions on the bill, letters, and the people and groups involved.
- **Timeline.** Dated events, with sources.
- **Coverage.** News, analysis and public statements about permitting reform.

## Run it

```bash
python3 tools/build.py
python3 -m http.server 8766 --bind 127.0.0.1 --directory site
```

Open http://127.0.0.1:8766. The site has no backend and loads nothing from another origin.

## Layout

| Path | Holds |
|---|---|
| `site/` | The published site. `site/data/*.js` and `site/llms.txt` are generated; do not edit them. |
| `site/bill.pdf` | The bill as posted by Senate EPW. Page cites link into it. |
| `data/bill/sections.json` | The parsed bill: every printed line with its page and line number. |
| `data/bill/analysis.json` | Summaries, key points, quotes and notes on earlier versions, by section. |
| `data/bill/point_cites.json` | The passage that backs each key point. |
| `site/substitute.pdf`, `data/bill/substitute_sections.json` | The November 7 substitute (KAT26764) and its parse, from `tools/parse_bill.py --version substitute`. |
| `data/bill/substitute_diff.json` | Section matching and word-level hunks, from `tools/diff_bill.py`. |
| `tools/section_details.py` | The folds on each section page of the law (`site/law/<n>.html`): the passages of the U.S. Code the section changes with struck and inserted words (from `data/statute_as_amended.json`), the summary and key text (from `data/bill/analysis.json` where the section's words never changed after the draft, otherwise from `data/bill/signed_summaries.json`, read against the signed text), and how the text changed in Congress. |
| `data/bill/substitute_notes.json` | One or more change notes per changed section, each with a verbatim span from the text it describes. The build locates every span. |
| `data/amendments.json` | The substitute's sponsors and links, the sponsors' staff summary mapped to sections, source bills for added sections, other amendments, reactions with verbatim quotes, and the next vote. |
| `data/compare.json`, `data/overview.json` | The comparison tables (including `bills`, the data center bills table) and the overview page. |
| `data/votes.json` | Senate roll calls on the bill: the question, the threshold, the tally and each senator's vote, from the Senate's roll-call XML. The build fails if the names do not add up to the printed tally. |
| `data/votes/` | The Senate's roll-call XML for each vote, as fetched by `tools/roll_call.py`. The build re-reads each file and fails if the tally, the result or any senator's vote in `data/votes.json` differs from it. |
| `data/house.json` | What House members, caucuses and groups have said about the Senate-passed bill, one quoted sentence per row, with outside tallies described and not adopted. The build takes each member's name, party and district from `data/house/roster.json` and fails on a row it cannot stand behind (unknown id, missing quote, a reported row with no outlet named). |
| `data/house/roster.json` | The Clerk of the House's member list, as fetched by `tools/house_roster.py`. The count of members with nothing on record comes from it. |
| `data/house/MemberData.xml` | The Clerk's XML as fetched, kept as the evidence for the roster. A test parses it again and compares the result with `roster.json`. |
| `data/estimates.json` | Published estimates of what the bill would do, by measure. Each row names its publisher, the scenario and the sentence the figure comes from. A figure without a fetched source sentence is not added. |
| `data/speed.json` | The Speed page: research on what slows energy projects, one row per cause, each with sourced findings, the bill passages aimed at that cause (located by the build) and outside readings from `data/takes.json`. |
| `data/communities.json` | The Communities view: one row per change to comment, consultation, planning or court rights, with a quoted passage the build checks. |
| `data/research/` | Everything collected or studied, kept together. Files at the top (`media_extra.json`, `timeline_extra.json`, `people.json`, `floor_state.json` and the rest) are what `tools/integrate_research.py` and the refresh read and add to. |
| `data/research/sweeps/<date>/` | What each search run returned, unedited: its instructions (`CONTRACT.md`) and `*-proposed.json`. A second run on one day takes a letter, such as `2026-12-03b`. |
| `data/research/topics/` | One-off studies: agency duties by section, DOE support, government data sources, the SA 7022 map, opposition records. |
| `data/research/sources/` | `registry.json`, the agency newsrooms and feeds the release collector reads, and `data-sources.md`, which sources answer a script. |
| `data/research/releases/` | Agency release leads, the stored responses behind them, and which were read or dismissed. |
| `data/nexus/` | The federal project list, before and after signing: `projects.csv` (one row a project, its records in the last column), `coverage.json` (what each source covers, and the sources not read), `same_project.json` (records joined by hand), `summary.json`, and the responses under `raw/`. `make nexus` rebuilds it; `tools/federal_projects.py` makes the page and `site/data/federal/`. |
| `data/curation.json` | Edits to the research, each with a reason. |
| `data/timeline.json`, `people.json`, `media.json` | Research after curation. The build reads these. |
| `data/checks/` | Results of the last link, quote and inference checks. |
| `tools/` | Parser, build, validators. Standard library, plus the two pinned packages in `requirements-dev.txt`: `pypdf` to re-read the bill PDF and `pymupdf` for the quote check's PDF text (`python3 -m pip install --user -r requirements-dev.txt`). `make check` needs neither. |
| `tools/x_collect.js` | Collects X posts from a browser tab: text, links, quoted posts and image alt text, no video. Usage is in the file header and REFRESH.md. |
| `tests/` | `unittest` and `node --test` suites. |
| `docs/review-clocks.md` | Which statutory limit applies to a review, and why. |

## Checks

```bash
make check     # tests, data, bill quotes, prose and design gates; no network
make links     # every link on the site
make quotes    # every quote against its source page
make infer     # a second AI reading of each summary against the bill text
make final     # browser checks in order: load cost, reader paths, UAT, click crawl (needs Playwright)
make progress  # where a `make final` run is, and whether it stalled or died
make browser-quotes   # read in Chrome the pages `make quotes` could not fetch
```

| Script | Proves |
|---|---|
| `tools/check_quotes.py` | Each bill quote appears word for word in the section it cites. Each web quote appears on the page it cites. |
| `tools/check_links.py` | Each link answers. Sites that refuse scripts are listed as blocked. |
| `tools/check_data.py` | Each record has its required fields, a known vocabulary value and a source. Each key point cites a passage. |
| `tools/infer_check.py` | A Sonnet model judges whether each summary sentence is supported by the section text. The script confirms the model's evidence is in the text. |
| `tools/roll_call.py` | Fetches a Senate roll call's XML into `data/votes/` and prints its record for `data/votes.json`. `--offline` re-reads the committed file. |
| `tools/house_roster.py` | Fetches the Clerk's member list, saves the XML as `data/house/MemberData.xml` and writes `data/house/roster.json` from it. Pass a saved XML file to run offline. |
| `tools/final_checks.py` | Runs `tools/perf_audit.cjs`, `tools/reader_paths.cjs`, `tests/uat.cjs` and `tests/clicks.cjs` against its own server. Writes each step's log and state to `.test-artifacts/final/`. `--status` reads that state from another terminal. |
| `tools/browser_quotes.py` | Opens each unreachable page in a scripted Chrome and applies the quote gate's own match. `--write` records found quotes in `data/checks/browser.json`. A page behind a sign-in or a human check is listed for a hand read. |

The build refuses a changed PDF, an unverifiable bill quote or a stored key-point passage that no longer matches. The data gate also requires a citation for every key point.

## Update it

When the sponsors post a new text, or to bring the timeline and coverage current, follow [REFRESH.md](REFRESH.md).

## Publish

Every push to `main` runs the `pages` workflow, which runs `make check` and deploys `site/` to GitHub Pages. Run it by hand to re-deploy without a new commit.

## Browser checks

Run browser checks with an existing Playwright installation and Google Chrome: `node tests/uat.cjs` while `make serve` runs. It checks all views in both themes at three widths, then exercises search, filters, load-more, source passages, comparison switching, viewport transitions, keyboard navigation and a delayed-load regression.

`node tests/clicks.cjs` loads every view and all 71 sections at 375 and 1280 pixels, then clicks every control on the main views from a fresh load, opening folded parents first. It fails on page errors, sideways overflow, controls that do nothing or are covered, a milestone symbol that opens the wrong event, and any load or click over 20 seconds. Results go to `.test-artifacts/clicks.json`. A full run takes about 34 minutes (5,188 controls on November 15, 2026). It prints a line per route and writes `.test-artifacts/clicks-progress.json` every two seconds. `CLICK_ROUTES=people,method` and `CLICK_WIDTHS=375` limit a run.

## Agent and text access

`make build` generates `site/llms.txt`, the section index at `site/reading.html`, `site/llms-full.txt`, and `site/sections/{number}.md`. Each section file carries full bill text, summary, key points and page-line citations. `site/data/core.json` and `site/data/bill.json` expose the browser data without executing JavaScript. The JSON keys match `PR_DATA` and `PR_BILL`.

Use the official PDF for legal claims. Exports show the draft version, source URLs and saved review coverage, including stale results and unchecked statements. The masthead links to standalone HTML editions for bill sections, key issues and debate, timeline events, and coverage. Each has a canonical URL and is listed in the sitemap and llms.txt. Hash routes need a browser; the text and JSON files are ordinary HTTP resources. `site/sitemap.xml` lists the site and static section index. Search accepts section numbers, printed pages, quoted phrases and hyphenated terms such as data-center.
