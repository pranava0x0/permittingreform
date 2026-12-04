# Backlog

| Priority | Idea |
|---|---|
| high | S. 5848, a separate bill carrying the blocked managers' amendment (SA 7030), passed the Senate by unanimous consent on 2026-12-03 at Sen. Schatz's request; a timeline event (not a milestone) cites @SenatePress and Sen. Whitehouse. Reps. Harder and Cole introduced a House companion the same day (Siegel on X); no bill number seen yet. KOSU (Dec 3) says the Senate bill "still needs House approval"; no House step seen through the evening of Dec 3. Once the Dec 3 Record prints the text, check it against SA 7030 (CREC-2026-11-19-pt1-PgS5824: Sec. 2301 "predominant control" test for federally funded projects, Sec. 2302 Historic Preservation Fund $200M to $300M a year, Sec. 1403 permits made public, Sec. 2101 landowner notice and conduct, the four communications exclusions from "computational load site", six technical fixes). Then add it as its own vehicle: a row beside SA 7022/7030 in `data/amendments.json`, and the House vote when one is scheduled. Heinrich says the $100M goes to Tribal Historic Preservation Offices; in SA 7030 it raises the whole Fund, so quote him and point at the text. |
| high | The site still calls H.R. 2347 "the bill" in most places; it became law on 2026-12-03 (whitehouse.gov). Sweep headings, meta descriptions (`tools/build.py` page blurbs say "What S. 5653 would change"), llms.txt and Overview copy for tense and "bill" vs "law", and add the Public Law number once Congress.gov lists it. |
| medium | EPA's final rule "Updating the Water Quality Certification Regulations" (FR 2026-24610, public inspection 2026-12-03, publishes 2026-12-04) was written under the old CWA 401; section 1202 now puts several of the same subjects in the statute. Add it to the timeline and as an Implementation note on 1202 (see `data/research/doe-envlaws-2026-12-03/findings.json`, 1202 `related_rule`). |
| medium | DOE support notes for the NEPA, CWA, CAA and Section 106 provisions (`data/research/doe-envlaws-2026-12-03/`, 27 provisions) are research only. Decide whether they go on the Implementation tab or into `data/recommendations.json`. (Rows 1121-6/8 now credit PermitAI to the Office of Critical Minerals and Energy Innovation, matching this research.) |
| high | House amendments to the Senate amendment: the Rules Committee page (`rules.house.gov/bill/119/hr-2347`) listed 8 submitted on 2026-11-29 (Roy; Williams of Georgia; Huffman, Pallone and Larsen (2); Randall; Leger Fernández, Huffman and Larsen; Davids (2)), each with a PDF. Once the Nov 30 rule is reported, record which ones the rule makes in order, in `data/amendments.json` beside the Senate amendments. |
| medium | Disputed readings for lawsuit limits (section 1110 remand without vacatur) and transmission backstop siting, in the `data/positions.json` disputes shape. Tribal consultation shipped 2026-10-20; permit certainty and data center costs 2026-10-26. The certainty question on unlawful permits has no supporting reading yet. |
| high | Re-run the parser and re-read changed sections when the manager's amendment is posted (see REFRESH.md). |
| high | Enable GitHub Pages by running the `pages` workflow, then submit the sitemap. |
| medium | Add Reddit threads by hand; no tool could reach the site. |
| medium | A third comparison column for the amended Senate text, once it exists. |
| medium | An implementation calendar: every rulemaking and report the bill orders, with its deadline. |
| medium | Choose a license for the repository. |
| high | Media candidates still open from the 2026-10-02 X sweep: Canary Media and Utility Dive on transmission, the C2ES/Greenline modeling release, Grayson Flood's thread (his data-center image did not render in the browser), Siegel posts (Cramer "significant improvement"; White House support), Regunberg, Huffman, Pomerantz, Christian Fong's RMI chart on local transmission spending, Alex Mechanick's Artificial Weights explainer, and the Sierra Club reaction (needs a browser read). Heatmap, Green Tape, Mackenzie, Mathew and Hausfather were added. |
| low | Timeline: FERC's September 29 PJM backstop order is cited through trade press; add the eLibrary order once readable. |
| medium | People leads: Rob Gramlich (Grid Strategies), Devin Hartman (Lighthouse Energy Institute), Nathaniel Keohane (C2ES). |
| low | Per-section pages for search engines; the site is one page with hash routes. |
| low | Split `site/data/core.js` so the timeline, people and media load on demand. |
| low | Split the research schema's stance into "on this bill" and "on reform"; curation does this by hand now. |
| medium | House view: a filter by state or delegation, and a per-member line on the People page, once the House has voted and `data/votes.json` holds its roll call. |
| low | House rows for members whose only statement is a video; needs a transcript to quote. |
| high | House amendments: the eight submitted to the Rules Committee by November 29 (rules.house.gov/bill/119/hr-2347, each with a PDF) belong beside the Senate amendments, with sponsor, party, summary and the sections each touches, plus whether the rule makes it in order. A timeline row records the count for now. |
| low | NRDC's data center page (`nrdc.org/media/baaja-will-make-it-easier-and-faster-build-data-centers`) sits behind a bot check in every browser tried; add it if a reader can open it. |

## Release follow-up

- Finish `make infer` after the Sonnet session limit resets. At handoff: 401 supported, 12 flagged and 127 unchecked out of 540 statements. Review flags against sources; do not relabel them to make the gate pass.
- Extend semantic checking to current-law comparison cells, per-section prior-version notes and overview/research paraphrases. These are outside the current model check.
| medium | Read the Heatmap pieces the sweep skipped for budget: trump-wind-energy-prices (6/17), pjm-interconnection-reforms (7/28), trump-gas-plant-permits (8/21), the transmission costs Q&A (9/4). |
| low | Make Playwright part of the documented setup so `tests/uat.cjs` and `tests/clicks.cjs` run on every UI change; on 2026-10-26 it had to be installed in a scratch directory. |
| medium | Speed page: add the McKinsey, NRDC and PNAS studies the 2026-10-26 research run could not fetch, and a reading for the local and state siting cause, which no section addresses. |

| medium | Asset URLs carry a hand-bumped `?v=N`; a CSS or JS change without a bump serves stale files to returning readers (found 2026-10-02 at v=4). Stamp a content hash in `tools/build.py` instead. |
| medium | Outside readings still missing for specific provisions as of 2026-10-05: utilities (EEI, NRECA and APPA posted holding statements only), hyperscalers and data-center groups, tribal governments (Section 106 and ESA), labor, and anything on section 1121 (eNEPA) or the offshore sections. |
| medium | Media candidates from the 2026-10-05 sweep: the WSJ editorial "Permitting Reform at Last, Really?" (CAPTCHA wall), Forbes (Broughel, October 5), Inside Climate News (October 2), CleanTechnica (October 2), Washington Examiner's Daily on Energy on data centers, mgrid.org, EPIC's AI analysis of the bill, Third Way's interview with Josh Freed, and the Central Air podcast with Jane Flegal. David Roberts records a Volts episode with Daniel Palken on October 7. |
| low | Beveridge & Diamond's reading that Section 106 consultation could end without an agreement has no bill passage attached; find the clause in section 2301. |
| low | `infer_check.py --all` packs units into batches in order, so one early edit shifts every later batch and misses the cache. Pack by a stable key (one batch per bill title). The default incremental run avoids most of the cost. |
| high | Run `python3 tools/infer_check.py` once the `claude` CLI is logged in again (its OAuth session expired on 2026-10-06). 18 claims carry verified passages but no review verdict: 16 reworded or newly split sentences and 2 the model skipped (2241.s1, 2251 as renumbered). The Method page reports them as unchecked. |
- Walled items from the 2026-10-18 sweep still unread: Punchbowl Oct 5 letter story (premium preview only), Punchbowl "Key House boost" Westerman story (404 at the guessed URL), Axios Oct 1, 5 and 8 Future of Energy items (403), Law.com Oct 14, National Review shot-clock piece. Priority: low.
- Null results worth re-checking after the Nov 9 vote: CPC, CHC, CBC, Problem Solvers, New Dems (Sept 30 only), Schumer and Jeffries statements, Statement of Administration Policy on S. 5653, IBEW endorsement (Heatmap Oct 7 says still pending), Data Center Coalition position (Axios Oct 8 says reviewing), EEI/NRECA/APPA on the transmission backstop. Priority: medium.
- USET tribal joint letter PDF (Oct 9) 404s at the guessed URL; NARF's summary page is the only copy. Find the letter on usetinc.org or narf.org and quote it. Priority: medium.
| high | Reader gap (docs/reader-questions.md, 2026-10-21): will it pass. Count declared senators against the 60 needed for cloture and say what the House would do with a Senate bill; cite whip counts and statements, not predictions. |
| medium | Reader gap: electricity prices. Readers ask whether the bill lowers household bills; cite published modeling (for example the C2ES/Greenline release) with its assumptions, beyond the data center cost section. |
| medium | Reader gap: emissions. Cite the published emissions modeling and the arguments on each side (Flegal, Roberts threads in the X notes). |
| medium | Reader gap: time saved. Link Columbia CGEP's time-saved tool (posted October 21) and the transmission-vs-gas permitting durations it reports, once the numbers are read from the tool itself. |
| low | Reader paths into Compare are long at 375px: the SPEED Act lawsuit deadline takes 4 taps (Bill, Compare, SPEED Act chip, the row) and who pays for transmission takes 3 taps and 3.1 screens. Links from the Lawsuit limits and Transmission siting provisions to their open comparison rows would make each 2. |

- (medium, 2026-11-09) Coverage and Debate were not swept for November 4 to 9 beyond reactions to the substitute. Items seen but not added: the November 6 Chamber of Commerce coalition letter, Rep. Jeffries' November 6 statement, the October 27 letter from Sens. Duckworth, Markey, Merkley and Wyden.
- (medium, 2026-11-09) If the Senate adopts the substitute, rebase the Bill pages on it: follow REFRESH.md "A new bill text" with `site/substitute.pdf`, then re-run `make infer`.
- (low, 2026-11-09) Change notes for 2101 (the struck "or a State" in FPA 216(e)(1)), 2107 (subsection (c) open-season and state-rate edits) and 2301 (new appellate venue; the dropped Council-in-lieu provision) leave those edits to the redline. Write notes for them.
- (low, 2026-11-09) media.2026-10-26-thomashochman-x-survey-scope: the cited X post (status 2114712948929413206) returns 404 as of the November 9 link check. Find a copy or drop the item.
- (low, 2026-11-09) amend.js (78 KB gzipped) carries every hunk and the new sections' text; split an index payload from per-section detail if first load on phones matters.
- (low, 2026-11-09) tests/test_amendments.py checks inserted words appear in the new section but not their position; record word offsets in hunks to test placement.
| high | Record the vote on ending debate on the substitute, SA 6883 (scheduled for about 5:30 p.m. November 16), and any vote on passage, in `data/votes.json`. |
| medium | No Congressional Budget Office estimate of S. 5653 or H.R. 2347 was found through November 15. Search again at each refresh and add it to `data/estimates.json` first if it appears. |
| medium | The Senate Lobbying Disclosure API answered 503 on November 15; the filings sweep for registrants naming S. 5653 is not done. |
| low | Drop `reviewed_as` from renamed position labels after the next `make infer`. |
| low | Sweep items left unread behind paywalls (E&E, POLITICO Pro, Punchbowl) are listed under `unread` in `data/research/sweep-2026-11-15/`. |
- (medium) Bill section pages: put a "Read the text" jump at the top, or fold the readings, so the statutory text is not 6.3 phone screens down (UAT 2026-11-16).
