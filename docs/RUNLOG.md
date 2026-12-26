# Run log

## October 1, 2026: interrupted-session recovery

Purpose: recover Claude's unfinished tracker; review code and evidence before initial GitHub sync. Tools: local Python/Node, saved research and review artifacts, official PDF fetch, Chrome/Playwright, GitHub CLI. No new subagents. Main-session token cost is not separately available.

Recovered six findings from the completed Python review; fixed them and added regressions. Inline frontend review fixed structured-point search and delayed navigation. Recovered 159 key-point citations. Updated BAAJA labels, overview qualifications and the design documentation. Strict quote, data, prose, contrast and browser checks passed.

Sonnet inference and a small availability probe were blocked by the subscription limit. No new inference verdicts were created. Cached verdict reconciliation exposes the unfinished coverage. Verdict: recovery and inline review were useful; further calls during the limit would add no evidence.

- 2026-10-02: PR 1 code/source review and follow-up agent access. Tools: git/gh, GitHub review API, primary-source web reads, browser source images/threads, Python checks, Node search tests and Playwright UAT. Tokens: not exposed by this session. No subagents. Useful: three inline defects corrected during concurrent merge; all sections now retrievable without JavaScript. Evidence: docs/reviews/pr-1.md.

## 2026-10-02 — PR 3 review and remediation

- Why: requested PR comments, fixes, data-center evaluation, full Claude parent transcript review and less phone scrolling.
- Tools: git/gh, local JSONL and source reads, three primary-source URL probes, cached quote checker, unittest, Node tests, bundled Playwright/Chrome. No dependency install, subagents or inference model calls.
- Tokens: not separately metered.
- Result: corrected data-center scope and quote totals; preserved comparison state across version changes and resizing; folded sections and added batches of 12. 74 Python + 13 Node tests; 60 browser states; quotes 158 bill + 282 web.
- Worth it: yes; browser checks reproduced defects the prior green offline run missed.

## 2026-10-04 — Data centers viewer tab, transmission speed provisions, and past bill comparisons

- Why: user request for web scrape ingest, dedicated data centers & speed viewer tab (`#/datacenters`), expanded transmission carrot/stick rows in past bill comparison, and statutory grounding across §§ 2102, 2107, 2108, 2109, 2110, 2111 without PII.
- Tools: git/gh, Python test/build suite, Node test suite, webfetch, local browser quote checker. No subagents spawned.
- Tokens: minimal interactive inline turns.
- Result: created `data/datacenters.json` (15 provisions with verbatim bill quotes); added `#/datacenters` tab in `site/index.html` and `site/app.js`; added 4 new rows (`non-firm`, `queue-speed`, `att-reconductoring`, `btm-power`) to `compare.bills`; enriched statutory points in `data/bill/analysis.json` and `data/bill/point_cites.json`; updated `tools/build.py`, `tools/check_quotes.py`, `tools/check_data.py`, `tests/test_build.py`. 78 Python unit tests + 14 Node search tests passing; quotes 173 bill verbatim + 290 web verified/browser.
- Worth it: yes; satisfies feature and comparison requirements while passing all test, quote, and slop gates.


## 2026-10-21 — Reader-question research for PR 9

- Why: requested research into what readers ask about the bill, to score whether the site answers each question and how many taps it takes at 375px (`docs/reader-questions.md`).
- Tools: one Haiku subagent, 2026-10-22 03:27–03:38 UTC (38 web searches, 49 page fetches, 23 shell calls, counted by tool-call id; no sub-agents), plus the main session reading X in the user's Chrome. Reddit was blocked in the browser tool and Bluesky search needs a login.
- Tokens: the subagent made 25 requests: 353K cache-write (5 min), 3.77M cache-read and 96K output tokens (deduplicated by request id, largest output per request), about 1.30M weighted. The main session's share is not separately metered.
- Result: 361 questions. 354 name a source URL across 110 pages; 14 of those were "same URL" placeholders matched to the page the raw log records. 203 come from the 41 pages the agent fetched and are the only ones counted. 151 come from search summaries whose page was never opened, so they are listed as unverified and left out of the counts. 7 name an outlet but no page and are listed as unchecked leads. Codex review found placeholder sources in the first draft (no URL, "same URL", a PBS link labelled King & Spalding); link text is now the URL's domain.
- Worth it: yes, with a caveat. The gaps (vote count, electricity prices, emissions, time saved, amendments) and the slow Compare paths came straight from it. But 151 of the 354 linked entries rest on search summaries and are not counted, so the counts cover 41 pages and show which topics come up most, not how many people asked.

## November 3, 2026: news and floor schedule

Read the November 2 Senate floor log and seven news or organization pages. Added seven media entries and three timeline events. Compared every existing record with the prior release; the comparison caught one House vote missing from the refresh inputs. Restored it and added research integration to CI. Used local Python, Chrome, the web reader and GitHub. No subagents; token cost was not separately metered.

All 174 bill quotes matched. The source checker found no missing quotes; eight older quotes remained unreachable to the checker. The Claude CLI was signed out, so there was no new inference review.

## November 3, 2026: vote wording and navigation

Read the Senate floor order and the September 30 roll call. Audited vote references in the tracker’s narrative fields, keeping quoted source text intact. Regrouped the masthead using the reader questions and checked the same 24 phone paths before and after. Used local Python, Playwright, Chrome and GitHub; no subagents or separately metered token figure.

## November 3, 2026: Timeline and bill guides

Promoted Timeline to the masthead and grouped the three subject guides with the bill they explain. Measured 25 phone reader paths in Chrome: Timeline and Coverage each take one tap. A 320px check caught the Communities label outgrowing its link; the layout now reserves enough space for each word. Used local Playwright, Python and GitHub. No subagents; token cost was not separately metered.


## November 3, 2026: issue navigation and text editions

Grouped Topics, Debate and People and groups under Key issues; kept Timeline and Coverage directly accessible. Built HTML editions from the existing cited records and linked them from the masthead, sitemap and llms.txt. Verified all five entry points with JavaScript disabled and checked the interactive pages on phone and desktop. Used Python, Playwright, Chrome, Google Search Central's JavaScript guidance, the llms.txt specification and GitHub; no subagents or separate token measurement.

## November 3, 2026: related bill comparisons

Read the official texts of six data center bills, both ePermit bills and the E-NEPA statute. Compared the two ePermit versions directly, then checked their implementation dates and contracting clauses against section 1121. Matched the three BAAJA baselines to printed passages. Added version-specific source links to the interactive and static comparisons and the agent exports. Tools: GovInfo, Python, Playwright, Chrome and GitHub. No subagents or separately metered token count.

## November 18, 2026: managers' amendment, filed amendments, coverage through November 18

Read the Senate floor log for November 17 and 18 and the Congressional Record's Text of Amendments for November 10 to 17. Added SA 7022 (the sponsors' managers' amendment), SA 6882 (Schiff, striking the historic preservation title), the Merkley budget point of order, and a list of all 172 filed amendments with links to their text.

Added 30 coverage items and one timeline event, and moved the next step to the November 18 votes, which had not happened when the data was cut (8:30 a.m.). Gave the no-JavaScript pages descriptions, Open Graph tags and WebPage records.

UAT found the Overview's "Senate EPW release" link pointing at a roll call (also on main); fixed. Tools: two Sonnet research agents (452K tokens together), Chrome, govinfo, Python and Playwright.

## November 18, 2026: the afternoon votes

Added roll calls 266 to 268 from the Senate's XML: the Senate waived Merkley's budget point of order 70 to 26, adopted the substitute 69 to 27 and ended debate on the bill 65 to 31. Updated the amendment statuses, the Overview, the timeline and the next step (the passage vote, time not yet set).

UAT found the Positions page over its phone scroll budget, since each roll call adds a row, and the stated-position table about to show three columns all headed "Nov 18 vote". The votes moved off Debate to their own Votes page under Bill (`#/votes`, with a `votes.html` text edition), and each column now names its roll call. `#/positions/votes` redirects. Tools: Python, the Senate floor log and roll-call XML, Playwright. No subagents.

## November 19, 2026: the November 18 Record

Read the Congressional Record for November 18 on govinfo and the Senate floor log for November 19. SA 7022 had not been acted on; the Senate tabled SA 6884 and SA 6886 by voice vote, and SA 6885 and SA 6887 fell with them. Added the four amendments filed November 18 (SA 7024 to 7027; 176 in all) and moved the next step to the November 19 session, where votes were expected but not yet scheduled at 9 a.m.

Mapped SA 7022's 14 edit instructions to sections of the substitute, with all three readings for each section it revises (`data/research/sa-7022-map.md`). Added five coverage items. Tools: two Sonnet research agents (map, 198K tokens; news, 170K tokens), govinfo, the Senate floor log, Python and Playwright.

## November 21, 2026: Senate passage

- Senate roll call 270 (Nov 19): H.R. 2347 passed, 62 to 33 (47 R and 15 in the Democratic caucus yea). Roll calls 269 and 271 to 279 were on other business.
- Merkley objected to consent requests to vote on a list of 19 amendments and on SA 7030, the sponsors' refiled managers' amendment; the bill passed without either. SA 7022 and SA 7030 are marked blocked. SA 7030 adds the communications exclusion to the data center definition at pages 289, 339 and 341 and narrows it to cable and telecommunications service.
- 177 amendments filed Nov 10 to 19 (SA 7030 added). The House is on a district work period through Nov 29; the Senate is adjourned to Nov 30.
- News: 21 items dated Nov 19 to 20, each quote checked against the fetched page; one summary corrected (API's release names S. 5653, the Senate passed H.R. 2347).
- Gates: make check, make quotes (1,042 verified, 0 missing), make links, make final.

## November 21, 2026 (afternoon): claims and where to check them

- Coverage: 72 new items. 48 X posts dated Nov 17 to 21 (collected with `tools/x_collect.js` from 47 handles and 6 searches), 23 articles, statements and releases dated Nov 10 to 20, and Rep. Stansbury's Nov 19 House floor speech from the Record (PgH6300-3). Substacks, an aggregator, two partisan blogs and two duplicates were left out.
- Claims to check: `data/claims.json` ties 54 claims in 30 items to 148 passages in 25 sections of the Senate-passed text (SA 6883 as adopted). Each passage was found word for word, and each has a subsection label and a page-and-line cite in `substitute.pdf`. 27 collected claims were skipped with a reason (forecasts, motives, how the bill was written). The Coverage page shows the passages under each item, behind a "Claims to check" filter. The site does not rate claims.
- Tools: `tools/claims.py` and `tools/claim_sections.py` (suggest, pending, draft, check; `make claims` is part of `make check`), `tools/refresh_status.py` (floor status from roll-call XML, the Record, the House schedule and the Senate floor log), a reader-path baseline gate (`tests/reader_paths.json`), and the project skill `.claude/skills/permitting-refresh/SKILL.md`.
- Floor: no new roll calls on the bill. The Nov 20 Record has the Senate's order for pro forma sessions on Nov 24 and 27, returning 3 p.m. Nov 30.
- Gates: make check, make quotes (1,211 checked: 1,114 by script, 97 in a browser, 0 missing), make links, make final.
- Agents: Claude Sonnet (X sweep, 186K tokens; article sweep, 307K tokens) and Claude Opus (passage mapping, 246K tokens); the main session (Claude Opus) chose items, reviewed the mapping and wrote the code.

## November 22, 2026: sections discussed in commentary, grouped by position

- Floor: no new roll calls or Record entries on the bill (`refresh_status.py`, exit 0). The House is out until Nov 30.
- Sections discussed: `data/section_refs.json` names the sections of the passed text each commentary, statement, report or government release discusses, each with the item's own words about it. 78 items have refs and 50 are in `none` (they discuss the bill only as a whole). 4 could not be read: two Breakthrough Institute pages behind Cloudflare, a BPC Action page that is gone, and a paywalled Washington Post editorial. With the sections already linked through claims and readings, every commentary item dated after Sept 30 has links, a `none` row or an `unread` row, and the build enforces that.
- Coverage page: rows show the sections they discuss as links. With More open, each section shows the item's words about it. A Commentary chip (analysis plus statements) folds the list into Supports the bill, Opposes the bill, Mixed, Explains, and Before the text was public.
- Stances: six changed after re-reading the pages (National Trust to mixed; C2ES and AEI to supports; Canary Media, a Heatmap analysis and the Nov 10 Record to reporting).
- New coverage: 8 commentary items dated Nov 9 to 20 (UCS, the Senate Western Caucus, Steve Vladeck, Judge David Tatel in Bloomberg Law, Wilderness Watch in CounterPunch, FSEEE, the Farm Bureau, Rhodium's state bill report). Two personal Substacks were left out. Their 24 claims: 19 mapped to passages, 5 skipped with reasons.
- Agents: Claude Sonnet (section refs, 280K and 308K tokens; commentary sweep, 205K tokens). The main session (Claude Opus) reviewed each mapping, wrote the code and chose the claim passages.

## November 23, 2026: commentary since passage, leaf checks on the Commentary view

- Floor: no new roll calls or Record entries on the bill. The House returns Nov 30.
- Coverage: 14 commentary items dated Nov 19 to 23: Rep. Casten, Sens. Husted and Whitehouse, the National Trust, Defenders of Wildlife, UCS, the Center for Western Priorities, Friends of the Earth, the Sierra Club (as carried by CleanTechnica), American Action Forum, a LIUNA leader in the Boston Globe, two law-firm alerts (Brownstein, Liskow) and Bommarito's House tracker. Five cite sections (1110, 1401, 1402, 2107, 2215, 2301); nine discuss the bill as a whole. Heinrich's committee copy of his Nov 19 release was left out as a duplicate.
- Claims: 27 collected; 15 tied to passages of the passed text and 12 skipped (verdicts on the whole bill, modeled estimates, and one statement about laws the bill leaves alone).
- Leaf checks on the Commentary folds at 375, 768 and 1280 px: tap to first item 27 to 45 ms, fold rows 48 px, chips and More 44 px on touch screens, no sideways scroll. Section lines and claim blocks ran past the 75-character measure at 768 px and up; they now share the paragraphs' cap, and `tests/uat.cjs` checks it.
- Agents: Claude Sonnet (commentary sweep, 282K tokens). The main session (Claude Opus) chose items, mapped claims, ran the leaf audit and wrote the fix.

## November 29, 2026: the House schedules the Senate amendment

- Floor: the House floor schedule for the week of Nov 30 (posted Nov 25) lists the "Senate amendment to H.R. 2347" under "Items that may be considered pursuant to a rule", not under suspension. The House Rules Committee meets on it Monday, Nov 30 at 4:00 p.m. in H-313; its bill page listed 8 submitted amendments on Nov 29 (Roy; Williams of Georgia; Huffman, Pallone and Larsen, two; Randall; Leger Fernández, Huffman and Larsen; Davids, two). No new House or Senate roll calls on the bill and no Record entries since Nov 21. The Senate returns 3 p.m. Nov 30 with one vote, on a district judge nomination.
- Overview: `next` (Nov 30) now names the Rules meeting and the listing under a rule, sourced to the Rules Committee notice.
- Tool: `refresh_status.py` had reported no mention of the bill because `Default.aspx?date=` serves the current week to scripts; it now reads the week's XML, checks its week, and reports each item's category. Three fixture tests added.
- Coverage: 62 items dated Nov 21 to 29: 20 articles, releases, letters and alerts (Roll Call, The Hill, NPR, Bloomberg Law, Heatmap, Holland & Knight, NCAI, the LCV-led letter of 12 groups, the seven ranking members' Dear Colleague, Reps. Huffman, Levin and Jayapal, and others) and 42 X posts (whip notes from reporters, senators' and members' statements, NATHPO). Left out: the Rules page (the source for `next`), a call-in alert, a repost of the Roll Call story, and an Energy-Storage.News story whose quotes all sat behind its paywall in a browser. One X item carried text from a different post (Heinrich, Nov 25); it now quotes the post's own text.
- Claims: 58 collected; 45 tied to passages of the passed text, 13 skipped (cost estimates, forecasts, verdicts on the whole bill). 9 commentary items got section refs (8 with sections, 1 none).
- Fixes: govinfo moved the Nov 10 Record pages for SA 6884 to 6890 (`PgS5520-*` to `PgS5471-*`); the seven links in `data/amendments.json` now point at the new pages, each checked for its amendment number and quote. Three summaries reworded for the register lint.
- Agents: Claude Sonnet (article sweep, 272K tokens; X sweep with `tools/x_collect.js`, 187K tokens), Claude Opus (claim passages and section refs, 220K tokens). The main session (Claude Opus) found the schedule, fixed the tool, chose items, reviewed summaries and mappings.
## November 30, 2026: House statements, the Rules Committee meeting, coverage since November 23

- Floor: no new roll calls. The House Rules Committee meets November 30 at 4:00 p.m. on the Senate amendment to H.R. 2347; eight amendments were submitted. The House floor schedule lists the measure under items that may be considered under a rule.
- New view: the Votes page opens with what House members have said. 54 of 433 voting members have a row (5 will vote yes, 24 for it, 12 not as written, 7 against it, 6 will vote no); 12 caucuses and groups; three outside tallies described with their methods. Senate roll calls follow on the same page at `#/votes/senate`.
- Coverage: 52 items dated November 20 to 30, among them four members' releases, the Rules Committee's notice and page, letters from legal scholars, environmental groups, historic preservation organizations and public power, two Institute for Progress memos, and Grid Strategies' estimate of what data centers would pay.
- Section links: 16 items tied to sections of the passed text; 4 marked as naming no provision.
- Claims: 13 tied to passages of the passed text (court remedies, the 150-day deadline, permit certainty, data center costs, Section 106 deadlines, State water certification).
- Reader paths at 375 px: House count 1 tap and 0.75 screens; a member's quoted words 2 taps and 1.47 screens. Senate roll calls moved from 0.63 to 1.92 screens down the page because the House block now sits above them; the link from the Overview and the Amendments page still lands on them.
- Sources that moved or went away: GPO renumbered the November 10 Record pages for SA 6884 to SA 6890 (S5520 became S5471); the links now point at the new pages. Two X posts and the Senate Press Gallery's November 16 page return 404; the two posts and one claim that rested on them were dropped, and the timeline row keeps its roll call source. Two pages rewrote the sentence the site quoted, and the quotes now match the pages.
- Later on November 30: four more commentary items (Revolving Door Project, The American Prospect, Native News Online, and an Analog Notes post), two of them tied to sections 2301 and 2107, with two claims. A timeline row records the eight amendments submitted to the House Rules Committee by November 29. A Tribal Radio page turned out to repost a Boise State Public Radio story already listed. NRDC's data center page stayed behind a bot check.
- Later still on November 30: nine items from the Federation of American Scientists, Clean Air Task Force and Stanford Law School (David J. Hayes, Part II), each linked to the passed-text sections it discusses (1102, 1106, 1109, 1110, 1121, 1133, 1202, 1302, 1304, 1401 to 1403, 1504, 2103, 2106, 2241, 2301). Twenty-four claims point at passages and one is skipped (the "functionally equivalent" review exemption, which no passage of the passed text names). Hayes Part I, CATF's offshore wind tracker and its timelines analysis were left out: none discusses a provision.
- Gate repairs on November 30: BPC Action moved its statement to a /resource/ address; the IFP Tribal consultation PDF is gone, so its three takes cite the Wayback copy from October 13. NRDC changed a semicolon to a comma in its November 9 release, and NACo's hub now asks counties to contact their House member; both quotes follow the pages. Bommarito's tracker counts a rolling ten-day window (now 1 for, 15 against), so the coverage row quotes its method instead of a date. Breakthrough Institute pages answer scripts with 403; four were read in Chrome and recorded.
- Gates: `make check`, `make quotes`, `make links` and `make final SKIP=clicks`.
- Evening of November 30: the Rules Committee met at 4:00 p.m. Its page now lists 111 amendments (93 from Democrats, 15 from Republicans, 3 from both parties), all in `data/house.json`; by evening it had not reported a rule. Press reports put the rule vote on December 1 with final passage that afternoon; the site states only the floor week, from the House schedule. No roll call touched the bill (House rolls 328 and 329 were suspensions).
- House rows: Rep. Tonko now says he will vote no. Five new rows (Pfluger and Auchincloss yes, Guthrie and Norman for, Ross not as written), three of them reported by a named reporter. Now 59 members (7 yes, 26 for, 13 not as written, 6 against, 7 no) and 17 groups, with Club for Growth, LCV, the Confederated Tribes of Coos, Lower Umpqua and Siuslaw Indians, NAM and AXPC added. Leader Jeffries asked members to vote against the rule, not the bill, so he has a coverage item and no row.
- Coverage: 45 items dated November 29 and 30 (18 articles, statements and releases; 27 X posts), with 9 claims tied to existing passages (1110, 1202, 1301, 1401, 1402, 2107, 2301) and section links for five items. Two duplicate X posts were left out.
- Gate repairs: Bommarito's tracker now reads 4 for and 16 against, and More Than Just Parks reworded its method line; both quotes follow the pages. A Reuters copy carries word-joiner characters (U+2060) between words, which the quote gate now folds like the zero-width spaces it already folded. Three X posts past the oEmbed cut and The Well News were read in Chrome and recorded. Sen. Armstrong's November 10 release answered "Access Denied" to both scripts and Chrome on the evening of November 30 and has no archive copy; it passed the gate on November 30's earlier run, so its two quotes stay and show as unreachable until the site answers again.
- Agents: Claude Sonnet (web sweep, 210K tokens; X sweep, 170K tokens). The main session (Claude Opus) chose items, mapped claims and sections and wrote the House rows.
- Later on the evening of November 30: the Rules Committee reported the rule by a record vote of 8 to 5. It allows one motion to concur in the Senate amendment, with one hour of debate, and makes none of the now 112 submitted amendments in order (Higgins added #112; 16 others gained cosponsors). The House has not voted on the rule or the bill.

## December 1 to 2, 2026: House passage, members' words on their vote, the Agencies tab

- Floor: the House adopted the rule, H. Res. 1678 (roll calls 330, 214-211, and 331, 213-210), then agreed to the Senate amendment to H.R. 2347, 249 to 176 (roll call 332, 5:53 p.m. Dec 1: Republicans 202-11, Democrats 46-165, one Independent yea, 8 not voting). The bill goes to the President; no `next` line until a source gives a date.
- Votes page: House passage first, with each member's vote from the Clerk's XML (`tools/house_roll_call.py`, files under `data/votes/house/`) and their own words: 40 statements after the vote (`house.json` `after_vote`), else the statement before it. Zinke's post said he would support the bill and Letlow was quoted saying she voted for it; the Clerk records Nay and Not Voting, and the page shows the Clerk's vote beside their words. Senate table now quotes each senator's statement.
- Agencies tab (new, top level): 353 actions in 83 sections of the passed text, each with the agency named to lead and those named in support (verbatim spans, checked once each in the section), agencies with a stake and the office likely to take point, and a closer reading of DOE, FERC and Interior with 17 first-pass corrections applied or set aside.
- Merged the Nov 29 refresh that never reached main (45 coverage items, the floor-schedule XML reader) and the included-bills measurement (now on Compare).
- Coverage: 29 items dated Dec 1 (Bloomberg dropped: its page shows a robot check to scripts and browsers). 14 claims mapped; 12 section refs or none rows.
- Fixes: `refresh_status.py` printed the first party's subtotal as the House count; four cached pages in this worktree were weeks older than main's and failed the quote gate until refetched; the Guardian updated a live story ("this will" to "it will").
- Later the same day: the tab became Implementation and tracks 151 one-time duties (clock from enactment, set date or cycle; status with a source); closer readings for 16 more agencies (EPA, Defense and the Army Corps, USDA, Commerce and NOAA, NRC, CEQ, the Permitting Council, ACHP, OMB, GSA, OPM, Treasury, DOJ, DOT, GAO, NFWF) and for duties given to every agency; two actions the first pass missed (2101-9, 2212-7); a CSV of every row (site/data/implementation.csv); the prose lint now reads all agency text. Codex found three issues over two rounds (generator rows the validator rejects, shared duties missing from static exports, office-only rows with no target); all fixed.
- Not done: no X sweep in the logged-in Chrome tab this run (members' posts came through the article sweep and Bluesky), and 26 of the 66 House crossover and not-voting members have no statement found.
- Agents: Claude Sonnet 5.5 (Dec 1 coverage and member-statement sweep, 376K tokens; agency extraction in four parts, ~190-235K each; Senate roll call 270 statements), Claude Opus 5.5 (DOE/FERC/Interior closer reading, 245K tokens; two more closer readings, ~220-256K each; main session: merge, code, data, review).

## December 2, 2026: the official passed text

- Pulled the GPO print of the Senate amendment as engrossed November 19 (BILLS-119hr2347eas), the text the House agreed to on December 1, and parsed it (488 pages, 83 sections). It differs from the November 7 substitute in seven places: Sec. 2241 is rewritten as a FERC employee pay plan, and 2101, 2102, 2104, 2107, 2242 and 2301 change wording.
- Claims, the Implementation map and section checks now read the official print; claim cites link to `passed.pdf`. Two anchors moved: a FAS claim about the old 2241 now points at the pay plan, and one Section 106 span gained "the". The Implementation entries for 2241 and 2242 were rewritten from the passed text.
- The Amendments page lists the seven changes, and each affected section page shows its change and the passed-text pages.
- Not done: the Bill pages still read the September 30 text.
- Agents: none. Claude Opus 5.5 (main session).

## December 3, 2026: before the signing

- Floor: no roll call touched the bill (Senate 283 to 287, House 334 to 338 were other measures). Congress.gov's newest action is still December 1; it lists no presentment or signature yet.
- Next step: a White House official told reporters on December 2 that the President is expected to sign the bill December 3 at the Interior Department (POWER, Transport Topics); the Overview's next line says so with POWER as the source.
- Also removed the likely-office calls from the Implementation map (PR #48) and rebalanced the table's columns.
- Coverage: 27 items dated December 2 and 3 (wire, trade press, three law-firm alerts, the American Gas Association, Rep. Smucker, NCAI via Native News Online, two Substack analyses). Seven carry section links; the AGA statement names none.
- Claims: 38 tied to passages of the passed text, most reusing passages already checked (150-day filing window, remand without vacatur, the permit-revocation bar, data center cost allocation, the 1- and 2-year review deadlines); new passages for nuclear licensing without a hearing (1501) and the tax provision (3001).
- Gate repair: Yahoo's copy of The Hill's November 30 story now prints "Jan. 2nd" where it read "January 2nd"; the Jeffries quote follows the page.
- Not done: no X sweep in the logged-in Chrome tab. Pages from The Hill, Energy-Storage.News, Renewable Energy World, PV Tech and US News answered 403 or timed out, and Sheppard Mullin answered 429.
- Agents: Claude Sonnet 5.5 (article sweep, 271K tokens). Claude Opus 5.5 (main session: integration, claim passages, gates).

## December 3, 2026 (afternoon): signed into law, S. 5848, DOE and the environmental laws

- Floor: no roll call touched the bill (Senate 288 to 290, House 339 were other measures). The White House says the President signed H.R. 2347 into law on December 3; a timeline milestone and the Overview's first status line cite its "Signed into Law" notice. The stale "Signing expected" line is gone. Congress.gov's newest action is still December 1.
- The Senate passed S. 5848 by unanimous consent on December 3, a separate bill with the managers' amendment Sen. Merkley blocked on November 19; it is a timeline event, not a milestone, citing @SenatePress and Sen. Whitehouse. Its text is not published; the backlog says what to check against SA 7030.
- Coverage: 29 articles and 39 X posts dated December 2 and 3 (the first X sweep in the logged-in Chrome tab since November 30). Claims: 31 tied to passages of the passed text, 10 skipped, 3 of those because they describe S. 5848 rather than the signed text.
- DOE research: 27 provisions of the NEPA, Clean Water Act, Clean Air Act and Section 106 sections, each with what DOE must do and where existing DOE programs could help (`data/research/doe-envlaws-2026-12-03/`). EPA's new 401 rule went on Federal Register public inspection the same day.
- Fixes: the page reader now decodes a gzip body sent without a Content-Encoding header (atr.org), and a `</script >` close tag no longer swallows the rest of the page (capito.senate.gov). Each has a test that fails without the fix.
- Agents: Claude Sonnet 5.5 (article sweep, 198K tokens; X sweep in Chrome, 190K tokens), Claude Opus 5.5 (DOE research, 288K tokens; main session: integration, claim passages, gates).

## December 3, 2026 (evening): the White House signing release and reactions

- Floor: no roll call touched the bill (Senate 292 and 293 were other measures). The status check flagged a Senate floor log line about "H.R. 2347, Northern Nevada Economic Development and Conservation Act", which is a different bill under a misprinted number.
- The White House release "President Trump Signs Landmark Permitting Reform to Cut Energy Bills and Get America Building Again" is a coverage item and a second source on the signing milestone. It collects statements from the administration, 57 members of Congress and industry groups. Seven of its claims are tied to passages of the signed text; its household-savings forecast is skipped.
- Coverage: 25 articles and 17 X posts dated December 2 to 4, plus the release. Two articles the agent proposed were already held under other URLs (Deseret News, SEIA) and were dropped. Claims: 37 tied to passages, 5 skipped (forecasts, a count of FERC rules, effective dates, S. 5848).
- KOSU, Jenner & Block and Axios refuse scripts; all 11 quotes from them were confirmed in Chrome and recorded in `data/checks/browser.json`. Jenner & Block and Axios keep most of their text out of `innerText`, so the check read `textContent`.
- Agents: Claude Sonnet 5.5 (article sweep, 319K tokens), Claude Opus 5.5 (main session: X collection in Chrome, the White House release, integration, claim passages, gates).

## December 4, 2026: S. 5848's text in the Record

- Floor: no roll call since Senate 293 and House 339 touched the bill. The Senate is adjourned until December 7; the House floor schedule for the week of December 7 lists nothing on H.R. 2347 or S. 5848.
- The December 3 Record prints S. 5848 (S5932-S5934): the changes SA 7030 proposed, written as amendments to the enacted law. It is now a row in `data/amendments.json` with a new status, "Passed the Senate", and the December 3 timeline event cites the Record. SA 7030's row says its changes passed as S. 5848.
- Congress.gov's API now lists "Presented to President" and "Signed by President" for December 3; it gives no Public Law number yet, and govinfo's public-law feed has none.
- Coverage: 8 items dated December 3 and 4 (Common Dreams, Heatmap, Latitude Media, Scientific American, Covington, Sens. Hoeven and Barrasso, TC Energy). Two proposed items were dropped: a FreightWaves copy already held under another URL, and a small site with no named editor. Claims: 5 tied to passages of the signed text (permit revocation, the 90-day FERC pricing deadline, the 60-day completeness deadline, data center costs).
- Gate repair: six held pages changed since the last run. Greenberg Traurig's October 9 alert URL now serves its December 1 alert, so the item and its ten section quotes point at the October 21 Wayback capture (all quotes found there). Fox News ("would also codify" became "also codifies"), Rigzone (a longer quote of the Congress.gov summary; the claim's 1106 deadline passage dropped, since the new sentence names no deadline), NRDC, NACo (rewritten after House passage) and the Revolving Door Project (updated December 3) now quote the current page.
- Dropped: Thomas Hochman's October 19 X thread on Section 106 now answers 404 and has no archived copy, so its coverage item, his profile (which rested only on it) and three takes that quoted it are removed, and a fourth post from the thread is no longer a source on the October 19 NCAI timeline event, each with a reason in `data/curation.json` or this entry. Five other pages that refuse scripts were restored from the cache of the run that merged PR #52.
- Not done: no X sweep in the logged-in Chrome tab. The Washington Post and Akin Gump answered 403; RTO Insider served only a teaser.
- Agents: Claude Sonnet 5.5 (article sweep, 137K tokens). Claude Opus 5.5 (main session: floor and Record checks, S. 5848, integration, claim passages, gates).

## December 7, 2026: Public Law 119-155 and the week's reactions

- Floor: no roll call since Senate 293 and House 339 touched the bill. The Senate reconvenes December 7 at 3 p.m.; the House schedule for the week of December 7 (updated December 4) lists nothing on H.R. 2347 or S. 5848, though two X posts say S. 5848 is on the suspension list.
- The National Archives lists the act as Public Law 119-155, 140 Stat. 1142; the signing milestone's summary says so and cites the list.
- Coverage: 12 articles (Sidley Austin, Troutman Pepper Locke, CNBC, The Salt Lake Tribune, Living on Earth, Spectrum News, Daily Caller, Native News Online, Tribal Business News, K&L Gates, Cogent Law Group, Newsmax) and 13 X posts dated December 4 to 6. Five proposed articles were dropped (small sites with no named editor, a partisan aggregator) and 26 X posts (unaffiliated accounts and relays). Seven section links went into `data/section_refs.json`. Claims: 5 tied to passages of the signed text, 3 skipped (forecasts; a claim about another group's analysis).
- Gate repair: the Rules Committee, Guardian, Revolving Door Project and NACo pages had stale cached copies; a fresh read found every quote. Grow America's Infrastructure Now (via Signal News) and NRDC answered 403 to scripts; both quotes were confirmed in a browser and recorded in `data/checks/browser.json`. More Than Just Parks reworded its seat legend ("our lean from past votes"), and the House row quotes the current text.
- Fix (from Codex review): integration silently dropped topic tags not in `data/topics.json`, so 11 of the 12 new articles and about 200 older tags never reached a topic filter. Synonyms now map to canonical topics, tags with no topic are dropped by name, and an unmapped tag stops integration; a test fails without the check.
- Agents: Claude Sonnet 5.5 (article sweep, 154K tokens; X sweep in Chrome, 182K tokens, stopped by a bot-check page before the member handles ran), Claude Opus 5.5 (main session: floor checks, quote verification, integration, claim passages, gates).

## December 7, 2026 (second run): the road to the law, July 2024 to September 2026

- Why: the data held about 950 items from October to December 2026 and about 115 from the twenty months before, when the law's pieces were fought over as separate bills, hearings, rules and court cases. This run used a wider keyword list (the precursor bills by name, each provision of the law, and the hearings and voices around them) and went back to the Manchin-Barrasso markup of July 2024. The contract is `data/research/sweep-2026-12-07-back/CONTRACT.md`.
- Coverage: 80 items dated 2024-07-23 to 2026-09-29, in three windows (29, 28 and 23). They cover the Manchin-Barrasso bill and its collapse, the CEQ rescission and the court rulings behind it, Seven County, the SPEED, PERMIT, FREEDOM and CERTAIN Acts, the Senate talks breaking off and restarting, the offshore wind stop-work orders and the Pentagon wind queue, the FERC large-load orders, the Ratepayer Protection Act and GRID Savings Act, the ACHP's Section 106 rulemaking, and the last week before the text came out.
- Dropped: BPC's explainer on the 2024 bill and two Orrick alerts, because the pages show no publication day (the agent had dated one from the bill's introduction); an ITIF piece already held under its title. An AP story the agent cited through a repost site now cites the AP copy on WTOP; a CRS sidebar that congress.gov refuses to scripts cites EveryCRSReport.
- No section links or claims: every item predates the September 30 text, and a piece on the SPEED Act's 150-day deadline is not commentary on Sec. 1110 of the law. This matches how the data has always treated items before the text.
- Quotes: 74 of 80 read by script; six confirmed in Chrome (Inside Climate News twice, Akin Gump twice, Axios, Beveridge & Diamond) and recorded in `data/checks/browser.json`. Six quotes were trimmed to the page's exact text (a period where the page has a comma).
- Not done: X. The first search in the logged-in Chrome tab stopped at x.com's security check (`x.com/account/access`), which did not clear on its own.
- Agents: Claude Sonnet 5.5 (three web sweeps: 280K, 222K and 243K tokens), Claude Opus 5.5 (main session: keyword list and contract, quote and date checks, Chrome reads, integration, gates).

## December 7, 2026 (evening): S. 5848 on the House suspension list

- Floor: neither chamber acted on H.R. 2347 (now Public Law 119-155) or S. 5848. The Senate's one roll call (294) was on S. Res. 979. The House last met December 4 and next meets December 8 at noon, so it held no votes; its last roll call is still 339.
- Next step: at 6:11 p.m. the House added S. 5848, the Senate-passed technical changes to the law, to the bills it may consider this week under suspension of the rules. The Overview shows it as the next step through December 11 with no day set, and the status list has a new first point. Reporters' posts say it had been listed on December 4 and pulled that morning.
- Tool fix: `refresh_status.py` looked for H.R. 2347 alone on the House schedule and reported nothing; it now also matches S. 5848, with a test that fails without the change.
- Coverage: 2 articles (The Washington Post on the administration citing the law in the East Potomac Golf Links case, read in Chrome; Vox on data centers) and 14 X posts dated December 4 to 7 from 3 searches and 47 handles (the member handles the morning sweep could not reach). 34 other posts were left out: unaffiliated accounts, replies with no claim about the law, and posts on the Fix Our Forests Act. Claims: 4 tied to passages of the signed text (court remedies in 1110, data center costs and State rates in 2107, pipeline work in 2102 and 1202), 1 skipped (a savings forecast).
- Gate repair: More Than Just Parks rebuilt its tracker page around the final vote and dropped the seat legend, so the House count row now quotes its line on its own estimate. White & Case began answering 403 to scripts; its nine quotes were confirmed in Chrome and recorded in `data/checks/browser.json`. Sen. Armstrong's November release answered "Access Denied" to scripts and to Chrome and has no Wayback capture; the quote was checked against the copy cached by the November 30 run.
- Gates: the first-screen check failed twice on the length of the next step; it is now one line ("House may vote on S. 5848.") and the status point carries the rest. The click crawl passed on the build before that wording change and was not rerun.
- Not read: CBO's list of suspension bills and a December 4 New York Times opinion piece answered 403 to scripts. The Record for December 7 posts the next morning.
- Agents: none. Claude Fable 5.2 (main session: floor and schedule checks, X collection in Chrome, article reads, integration, claim passages, gates).

## December 8, 2026: the House does not reach S. 5848

- Floor: neither chamber acted on the law or on S. 5848. Senate roll calls 295 to 298 were two judicial nominations and S.J. Res. 221. The House voted on two other suspension bills (roll calls 340 and 341), received the Senate's message that it had passed S. 5848 at 2:06 p.m., and adjourned at 7:50 p.m. until December 9 at 10 a.m. S. 5848 is still on the week's suspension list (updated 7:23 p.m.); the week of December 14 lists nothing on either bill.
- Overview: a new first status point says so and cites the House floor log for the day. The next step is unchanged ("House may vote on S. 5848.", through December 11).
- The Record: the December 7 Daily Digest lists H.R. 2347 among new public laws as Public Law 119-155. It is a fourth source on the signing milestone.
- Coverage: 7 articles and 12 X posts. CNN on the Justice Department citing the law at the December 8 East Potomac Park hearing; Heatmap on the law's change to the offshore leasing statute; Rigzone with Wood Mackenzie's statement; the Columbia Energy Exchange podcast; client alerts from BakerHostetler, Brownstein and Manatt dated December 3 and 4 that earlier sweeps had not found. X posts dated December 7 and 8 from Sens. Whitehouse and Lee, Rep. Peters, Joshua Siegel, NATHPO, Save East Potomac, the American Petroleum Institute and four analysts. 95 other posts that named the law were left out: unaffiliated accounts, relays of articles, and posts on the Fix Our Forests Act.
- Claims: 16 tied to passages of the signed text (court remedies and preliminary injunctions in 1110 and 2301, permit certainty in 1401, data center costs in 2107, backstop siting in 2101, deadlines in 1103, 1106 and 2110, the offshore leasing wording in 2251, Historic Preservation Fund money in 2302, DOT funding in 1102), 1 skipped (tax-credit deadlines in another law). Two alerts give different dates for which permits section 1401 protects; each row points at the date in the text.
- Not read: Axios on the golf course case (refuses scripts), NBC News on the same hearing (no URL found), McGuireWoods and Akin Gump alerts and CBO's suspension list (403 or a robot check). A Lighthouse Energy Institute analysis dated November 5 was found and left for a backfill run.
- Agents: none. Claude Fable 5.2 (main session: floor and Record checks, X collection in Chrome, article reads, integration, claim passages, gates).


## December 9, 2026: the House passes S. 5848 by voice vote

- Floor: the House took up S. 5848 under suspension of the rules at 6:26 p.m. on Rep. Bilirakis's motion, debated it, and passed it by voice vote at 6:39 p.m. The Senate passed the same bill on December 3, so it goes to the President. No roll call touched the law or S. 5848: House roll calls 342 to 346 and Senate roll calls 299 and 300 were other measures. The week of December 14 lists nothing on either bill.
- Recorded: a timeline event citing the House floor log for the day, a new first status point, and the next step ("S. 5848 goes to the President."). The event is not marked a milestone, as the Senate's passage of S. 5848 was not, so the Overview's latest line is still the signing of H.R. 2347. S. 5848's row on the Amendments page has a new status, "Passed both chambers".
- The next step has no date: the bill has not been presented, and Reuters and the Washington Examiner report that the White House did not say whether the President would sign it. Its `until` of December 24 is a display bound, not a deadline in any source.
- The Record: the December 8 issue names S. 5848 only in the message from the Senate (H6557) and the Daily Digest's House page, both already recorded from the floor log on December 8. The December 9 issue posts the next morning and will carry the House debate.
- Coverage: 7 articles and 14 X posts. Reuters (through WHTC), The Hill and the Washington Examiner on the House vote; Buffalo's Fire on tribal organizations' view of S. 5848; Food & Water Watch's release on a coalition letter against it; Rep. Harder's December 3 release on the House companion; DLA Piper's December 4 client alert. X posts dated December 8 and 9 from Reps. Pallone and Peters, Sen. Whitehouse, the House Press Gallery, Joshua Siegel, Nico Portuondo, NATHPO, NCAI, the American Petroleum Institute and Third Way. 66 other posts that named the law were left out: unaffiliated accounts, relays of articles, and replies with no claim about the law.
- Claims: 6 tied to passages of the signed text (which projects get historic preservation review and the 30-day response step in 2301, Historic Preservation Fund money in 2302, issued permits in 1401, data center costs in 2107), 8 skipped (6 describe S. 5848, which is not law; 2 are forecasts).
- Tool fix: `refresh_status.py` read roll calls and the week's schedule, and a voice vote appears in neither. It now reads the House floor log for each day since the last check and lists every action on H.R. 2347 or S. 5848, with tests.
- Not read: reuters.com answers 401 to scripts, so the Reuters story cites the copy on WHTC. The Hill and DLA Piper refuse scripts; their six quotes were confirmed in Chrome and recorded in `data/checks/browser.json`. A Smart Cities Dive piece of December 2 and an Ashurst Perkins Coie alert updated December 9 were found and left for a later run.
- Gates: the first-screen check failed on the next step's source label ("House floor proceedings" wrapped the line at 375px); the label is now "House" and the status point carries the full name. The click crawl passed on the build before that label change and was not rerun. Sen. Armstrong's November release still answers 403, and the Reuters copy on the Lufkin Daily News answered 429; both were checked against the copies cached by the December 8 run.
- Agents: none. Claude Fable 5.2 (main session: floor and Record checks, X collection in Chrome, article reads, integration, claim passages, tool fix, gates).


## December 10, 2026: the Record prints the House debate on S. 5848

- Floor: neither chamber acted on the law or on S. 5848. Senate roll calls 301 and 302 were a judicial nomination and a motion to discharge S. Res. 932. House roll calls 347 to 354 were a motion to adjourn, three rules and H. Con. Res. 126. The week of December 14 lists nothing on either bill.
- S. 5848: Congress.gov lists no action after the House's voice vote on December 9, so the bill has not been presented to the President, and the White House lists no signing. A new first status point says so; the next step is unchanged ("S. 5848 goes to the President.").
- The Record: the December 9 issue prints the House debate (pages H6688 to H6691) with the bill's text. Reps. Bilirakis and Latta spoke for the bill; Rep. Pallone supported it and said he still opposes the law; Rep. Stansbury said she supports some of its changes and that it does not fix the law. It is a coverage item and a second source on the December 9 timeline event. The Daily Digest (D1116) lists the bill among measures passed under suspension.
- Coverage: 5 items and 18 X posts dated December 9 and 10. The Record debate; releases from the House Energy and Commerce chairman and Rep. Fletcher; a Pillsbury client alert on S. 5848; WCPO's report on the law's data center cost provisions, with an interview of Rep. Landsman. X posts from Sens. Capito and Whitehouse, Reps. Tlaib, Peters and Stansbury, Joshua Siegel, NATHPO, the American Petroleum Institute, the Ohio Farm Bureau, Third Way, the Cato Institute, the Competitive Enterprise Institute, Bloomberg's climate and environment desks, Jones Day and Husch Blackwell. 130 other posts that named the law were left out: unaffiliated accounts, relays of articles, and replies with no claim about the law.
- House: Rep. Landsman's account of his no vote on roll call 332 is a new row under what members said after the vote.
- Claims: 12 tied to passages of the signed text (issued permits in 1401, which projects get historic preservation review and the Department of Transportation threshold in 2301, the coastal fund in 1308, data center costs in 2107, three environmental laws in 1102, 1202 and 1303), 9 skipped (7 describe S. 5848, which is not law; 1 is an account of how the bill was written; 1 names no provision).
- Found and left for a later run: articles the X posts link to (Bloomberg on a challenge to gas plants for a Meta data center and on agency staffing, a Bloomberg Law opinion piece, Inside Climate News, client alerts from Jones Day, Gibson Dunn and Husch Blackwell, the Competitive Enterprise Institute's piece, Rep. Peters's FAQ page) and a Utility Dive story updated December 4. The Hill's newsletter and an Akin Gump alert answered 403 to scripts; a POLITICO Pro story is behind a paywall.
- Agents: none. Claude Fable 5.2 (main session: floor and Record checks, X collection in Chrome, article reads, integration, claim passages, gates).

## December 11, 2026: S. 5848's text on the law's section pages

- Floor: neither chamber acted on the law or on S. 5848. Senate roll call 303 and House roll call 355 were other measures. Congress.gov (read in a browser; the API's shared key was over its limit) lists the House's December 9 vote as the newest action on S. 5848, so the bill has not been presented, and the White House lists no signing. A new first status point says so.
- S. 5848: govinfo posted the engrossed text (`BILLS-119s5848es`). `tools/s5848.py` splits its section 1 into 13 changes, ties each to the section of the law it amends (1110, 1304, 1202, 1401, 1402, 1403, 2101, 2107 twice, 2114, 2117, 2301, 2302), and checks every phrase it strikes against the passed text. Each of those section pages, and its markdown export, now shows the change, its text and a one-sentence AI-written note. A tag on the Implementation table was tried and dropped: it marked 38 rows, most of which S. 5848 does not touch.
- Fix: the Overview footer, llms.txt, the section markdown and the no-JavaScript reading page still said the bill was not law. They now say it was signed December 3 and that the section pages read the September 30 draft.
- Coverage: 17 articles dated November 5 to December 11. News: Utility Dive on FERC's new powers and staffing, Bloomberg on the challenge to the Meta project in Louisiana, Data Center Frontier. Podcasts: Heatmap's Shift Key and Volts. Opinion: the Deseret News editorial and Clive Crook. Analysis: Gibson Dunn, Baker Botts, Mintz, Ashurst Perkins Coie and the Competitive Enterprise Institute. Statements: The Wildlife Society, and NCAI through Native News Online. Three were found earlier and left: Utility Dive (December 4), Smart Cities Dive (December 2, updated December 7) and the Lighthouse Energy Institute (November 5). Dropped: a Jones Day alert and Rep. Peters's FAQ page, which show no publication day.
- Claims: 23 tied to passages of the signed text, 4 skipped (three counts of FERC actions, one describing S. 5848). The passages: court of appeals jurisdiction and remand without vacatur (1110, 2301); the 150-day window and standing (1110); data center costs and the 90-day FERC deadline (2107). Also the loan and grant exclusions (1102), state ESA consultation (1304), prescribed fires (1601), enrichment construction (1502), the 180-day NEPA procedures deadline (1103) and the regional planning rule (2103).
- No X sweep this run.
- Agents: Claude Sonnet 5.5 (article sweep, 254K tokens). Claude Opus 5.5 (main session: floor checks, S. 5848 parser, integration, claim passages, gates).

## December 13, 2026: redesign phase 1, project data

Built the Dashboard and Federal Register fetchers (`tools/sources/`), `tools/projects.py`, `tools/project_clock.py`, `make projects` and `make projects-status`, with fixtures and 29 tests. Answered the plan's two open questions: Dashboard distributions, and whether the section 1106 limits reach reviews already under way (the section has no applicability clause; recorded with page and line in the plan).

- Cold run: 6 minutes 17 seconds, 183 downloads (6 Dashboard pages, 177 Federal Register). Warm runs: 0 downloads, byte-identical output.
- Output: 1,779 projects, 5,562 processes, 16,290 events, 841 notices, 696 EIS filings, 102 crosswalk proposals. 306 of 1,743 reviews open; 458 carry the 2023 limit, none the 2026 limit.
- Agents: Claude Opus 5.5 (main session, no subagents). A usage-limit stop mid-session; resumed after the reset. Worth it: the clock rule now rests on the text, and the data contradicted the plan in five places, listed under "Where it stands".

## December 18, 2026: the Speaker signs the enrolled S. 5848; agencies take first steps

- Floor: neither chamber acted on the law or on S. 5848. Senate roll calls 304 to 324 and House roll calls 356 to 380 were other measures (the continuing resolution H.R. 1520, H.R. 11270, the override of the veto of H.R. 185, nominations, suspension bills). The House schedule for the weeks of December 14 and 21 lists nothing on either bill, and the House did not meet on December 18.
- S. 5848: the December 17 Record's messages from the House (S6692 to S6694) list it among the enrolled bills the Speaker has signed. The Congress.gov API still gives the House's December 9 vote as the newest action, the Record's "Bills Presented to the President" notices through December 17 do not name it, and the White House lists no signing or veto. A new first status point says so; the next step is unchanged ("S. 5848 goes to the President.").
- The Record: Sen. Shaheen's vote explanation (December 17, S6686) says she would have voted yes on roll call 258, the November 10 motion to proceed, where she is recorded as not voting. It is a coverage item. The December 16 and 17 Daily Digests list H.R. 1520 and H.R. 185 as new public laws and nothing on S. 5848.
- Agencies: the FCC opened a public notice on the law's historic preservation changes (December 15); FERC named an adviser to lead its work under the law and set a January 22 technical conference on hydropower market barriers (December 17); NATHPO reports that the Advisory Council on Historic Preservation posted a page on the law and Section 106 (December 16). All are coverage items. `data/implementation.json` still has no status rows; see the backlog.
- Coverage: 12 articles and 19 X posts dated December 11 to 18, plus the Record item. Articles: Reuters (through KFGO) on the West Virginia highway suit, Semafor (through Yahoo News) and Legal Planet on the East Potomac ruling, The Seattle Times on the Lummi Nation case, Deseret News on the Western governors' meeting, DTN on farm groups and S. 5848, the FCC's release, and client alerts from Holland & Knight (two), Venable and Morgan Lewis. X posts from FERC, Sens. Capito and Whitehouse, NATHPO, the Climate Justice Alliance, the Institute for Policy Studies, Third Way, the American Public Transportation Association, the Consumer Energy Alliance, Ben Schifman, David Pomerantz, Joshua Siegel and Jeff St. John. The collector kept 305 posts from 4 searches and 56 handles; 168 named the law, and 149 of those were left out: unaffiliated accounts, relays of articles, and posts on the Fix Our Forests Act.
- Claims: 18 tied to passages of the signed text, 3 skipped (two describe S. 5848, one is an account of rule drafting). New passages: which claims section 1110 covers (filed on or after enactment), when a court may issue a preliminary injunction (1110), deference to the agency (1110, 2301), the bar on payments without a final judgment (1401), broadband on a previously analyzed right-of-way (1102), the 18-month dates in 2106 and 2108, and FERC's jurisdiction over Transmission Organization governance (2116).
- Not read: FERC's own releases (ferc.gov answers 403 to scripts; its X posts are cited instead), WWL-TV on the Louisiana vote on the Meta plants, The Washington Post and The Hill on the East Potomac ruling, RTO Insider, Inside EPA and POLITICO (paywalls). Found and left for a later run: The Verge on the Meta data center (December 17), WyoFile through the Casper Star-Tribune (December 16), Shawn Regan's National Review essay and a Breakthrough Institute piece on forests.
- DTN's story says the House passed S. 5848 on a Thursday; the House floor log has it on Wednesday, December 9. The summary follows the floor log.
- Gate repair on older rows: three X posts by Aidan Mackenzie (October 22, November 17 and 18) are deleted (404 from x.com and the oEmbed endpoint); they are dropped through `data/curation.json` with the two claim rows that rested on one of them. The Institute for Progress moved its explainer to `ifp.org/how-the-permitting-deal-works/`; five readings and one coverage item point there now, and all five quotes verify on the new page. Sixteen pages that began answering 403, 429 or 502 to scripts since December 11 (U.S. Chamber, the American Public Power Association, Sens. Husted and Armstrong, Bloomberg, the Reuters copy on the Lufkin Daily News, the Western Environmental Law Center) were checked against the copies the December 11 run cached; a scripted Chrome was refused by all of them.
- Gates: `make check` green; `make quotes` 2,698 verified, 193 browser reads, 0 missing, 0 unreachable; `make links` 0 dead.
- Agents: Claude Sonnet 5.5 (article sweep, 192K tokens, 12 items; every quote, claim, title and date was checked again by the main session). Claude Fable 5.2 (main session: floor and Record checks, X collection in Chrome, selection, integration, claim passages, gate repair, gates).
- `make final`: perf, reader paths, UAT and the click crawl all passed (the crawl in 20 minutes). One summary was reworded after the crawl (Semafor's account of the golf course ruling), and the crawl was not rerun.
- Review: CI passed. The Codex review did not run; its comment on the pull request says the account reached its usage limit for code reviews. The main session read the diff twice (primary pages for the status point and the Record item; each article summary against its page), and the pull request was left open for a review.

## December 21, 2026: S. 5848 is presented to the President

- Floor: neither chamber acted on the law or on S. 5848. Senate roll calls 325 to 340 (December 18 to 20) were nominations, S. 4668, S. 1353 and the defense authorization (S. 4784). The House held no roll call after 380 (December 17) and did not meet December 18 to 20; on December 21 it met and recessed with nothing on either bill. The week of December 21 lists neither bill. The Senate stands adjourned, with pro forma sessions only, until the 120th Congress convenes January 3.
- S. 5848: the Secretary of the Senate presented it to the President on December 18 (Record, S6745, "Enrolled Bills Presented"; Congress.gov "Presented to President."). The White House's briefings page lists no signing through December 20. New first status point, a timeline event, and the next step "S. 5848 is with the President." (`until` December 31, a display bound, not a deadline in any source). The Amendments row says it was presented.
- PR #78 (December 18) conflicted with main after #76, #77 and #79; main was merged into its branch, generated pages taken from main and rebuilt, and today's run went on the same branch.
- Coverage: 21 X posts dated December 18 to 21. Sens. Whitehouse (two) and Thune; Joshua Siegel (four, on Reps. Westerman and Peters, Sen. Merkley and Sen. King); Josh Freed and Ted Nordhaus on Sen. Merkley; Punchbowl News, POLITICO, Grist, Fox News Opinion, the Honolulu Star-Advertiser, Factor This and Cherokee 411; Holland & Knight, Industrial Info Resources, the Indiana Chamber, the Bipartisan Policy Center and GNO, Inc. 112 other posts that named the law were left out: unaffiliated accounts, relays of articles, and replies with no claim about the law. Every quote was read on the post in Chrome and recorded in `data/checks/browser.json`.
- Claims: 3 tied to passages of the signed text (data center costs in 2107, twice; deadlines, NEPA triggers, standing and issued permits in 1106, 1102, 1110 and 1401), 0 skipped.
- Copy: page titles say "BAAJA (Public Law 119-155)" instead of "(S. 5653)", and the Key issues, Implementation and Coverage descriptions speak of the law.
- Tool fix: `tools/x_collect.js` reads X's new markup (no `data-testid`, no `<time>`); posts are dated from their status ids.
- Not done: no article sweep. Scripts could not reach news sites from this session, and Chrome asked for a per-site permission nobody was there to grant. Found and left for a later run: The Guardian on Sen. Whitehouse (December 21), Grist's reader questions, POLITICO on FERC's new powers, The Verge on the Meta data center in Louisiana (December 18), Canary Media on virtual power plants, Punchbowl News on housing, the Star-Advertiser and nola.com columns, Fox News Opinion's column, and FERC's release naming a BAAJA implementation adviser. `make quotes` and `make links` could not run (every source host refused); the quote counts on the site are PR #78's.
- Agents: Claude Sonnet 5.5 (article sweep, 94K tokens, 0 items: every host refused). Claude Opus 5.5 (main session: floor and Record checks in Chrome, X collection and collector fix, selection, integration, claim passages, copy, gates).

## December 22, 2026: FERC sets the first conference the law requires

- Floor: neither chamber acted on the law or on S. 5848. House roll calls 381 to 383 (December 21) were S. 2440, S. 6088 and H.R. 6504. No Senate roll call after 340. The week of December 21 lists neither bill, and the week of December 28 is not posted. The House next meets December 24.
- S. 5848: Congress.gov's newest action is still "Presented to President" (December 18), and the White House's briefings page lists no signing or veto; its newest entry is dated December 21. The first S. 5848 status point now says December 22.
- The Record for December 20 and 21 was not posted this morning, so `floor_state.json` stays at December 20 and the next run reads both days. The December 19 Record names neither bill.
- Agencies: the release collector examined 1,513 items and found one, FERC's notice in the December 22 Federal Register of a January 22, 2027 technical conference on hydropower market barriers. Section 2231(b) requires the conference before the report to Congress. It is a coverage item, the first row in `data/implementation.json` `status` (action 2231-1, in progress) and a new status point.
- Coverage: 14 items dated December 10 to 22, each quote, claim and title checked against the page. News from The Guardian, Grist, Inside Climate News, Heatmap, Oil & Gas Journal and Canary Media. Analysis from the Bipartisan Policy Center (two), Tribal Business News, and commentaries in POWER and Townhall. Also Energy In Depth, the FERC notice, and the PJM states' complaint to FERC, which cites section 2116.
- Claims: 18 tied to passages of the signed text, 0 skipped.
- Not read: X (needs a signed-in browser); ferc.gov, congress.gov's report page, The Hill, Utility Dive, Akin and Lexology (refuse scripts); RTO Insider (subscription); The Verge on the Meta data center (only copies on aggregator sites). The newsrooms of USDA, DOT, EPA, Interior and BLM need a browser and were not checked. Projects data is refreshed on Mondays only.
- Test fix: four unit tests on made-up agency maps read the committed statuses; they no longer do.
- Gates: `make check` green; perf, reader paths and UAT passed (the click crawl was not run); `make links` 0 dead of 1,671. `make quotes` did not pass: 2,680 verified, 142 browser reads, 11 missing, 118 unreachable. All 36 quotes on the day's items verified. The 129 failures are on 69 older pages that passed on December 19 and now refuse scripts, serve a page without the article, or reset the connection. One was a real defect: Ben Schifman's quote on People had a comma where Punchbowl News has a dash, and it is fixed. The other 128 need a run from the Mac. The counts printed on the site stay those of December 19.
- Main (PR #80, shorter pages) was merged in and the generated pages rebuilt.
- Agents: Claude Opus 5.6 (whole run, no subagents).

## December 23, 2026: no action on S. 5848; coverage December 14 to 23

- Floor: neither chamber acted on the law or on S. 5848. No House roll call after 383 and no Senate roll call after 340. The House next meets December 24 at 11 a.m. The week of December 28 is not posted.
- Record: the December 21 issue names S. 5848 twice, both times in lists of enrolled bills the Speaker signed on December 17, a step the site already has. December 20 has no issue (December 19 is No. 195 and December 21 is No. 196). December 22 was not posted, so the next run starts there.
- S. 5848: govinfo's bill status still ends at "Presented to President" (December 18). The White House pages list no signing or veto; their newest entry is dated December 21. The status point now says December 23.
- Agencies: the release collector examined 1,245 items and found nothing new. The NRC feed answered with no items, so that source failed; the NRC's own news list shows nothing after November 30.
- Coverage: 8 items dated December 14 to 23, each quote, claim and title checked against the page. News from Grist, ICT, WyoFile, the Anchorage Daily News and Natural Gas Intelligence (free part only). Analysis from WilmerHale and Renewable Energy World, and a Roll Call column by former Rep. Greg Walden.
- Claims: 13 tied to passages of the signed text, 1 skipped because it describes S. 5848.
- Corrections: the Bipartisan Policy Center rewrote its explainer on December 17, so five quotes were copied again and one count changed (15 exclusions, was 14). Sen. Cantwell's November 17 release moved, and its link now points at the new address.
- Not read: X (needs a signed-in browser); POLITICO, Utility Dive, RBN Energy, CourtListener, ferc.gov, congress.gov and The Hill (refuse scripts). The newsrooms of USDA, DOT, EPA, Interior and BLM need a browser and were not checked. Projects data is refreshed on Mondays only.
- Gates: `make check` green; perf, reader paths and UAT passed (the click crawl was not run); `make links` 0 dead of 1,679. `make quotes` did not pass: 2,720 verified, 137 browser reads, 10 missing, 105 unreachable. All quotes on the day's items verified. The 115 failures are on older pages that refuse scripts from the cloud; the 10 missing are all Washington Examiner pages, which serve only menus. They need a run from the Mac, so the PR stays a draft and the quote counts on the site stay those of December 19.
- Agents: Claude Opus 5.6 (whole run, no subagents).

## December 24, 2026: the historic preservation council's interim advice; coverage December 4 to 23

- Floor: neither chamber acted on the law or on S. 5848. No House roll call after 383 and no Senate roll call after 340. The House posted no floor log for December 22 to 24 by this morning, and the week of December 28 is not posted.
- Record: December 22 and 23 are not posted, so `floor_state.json` stays at December 22 and the next run reads both days.
- S. 5848: Congress.gov's newest action is still "Presented to President" (December 18). The White House pages, with entries through December 23, list no signing or veto of it. The status point now says December 24.
- Agencies: the release collector examined 1,374 items and found nothing new; all seven sources answered. It does not read the Advisory Council on Historic Preservation, which posted a statement on December 4 and interim advice on Section 106 reviews on December 16. Both are now coverage items, and the advice is a new status point. No row was added to `data/implementation.json`: the advice says it is not formal guidance, and the law sets no deadline that it meets.
- Coverage: 10 items dated December 4 to 23, each quote, claim and title checked against the page. The two council pages; news from Vox, Truthout, WV MetroNews, Bisnow and Source New Mexico; analysis from DeWitt, Carter Ledyard & Milburn, and Morrison Foerster.
- Claims: 18 tied to passages of the signed text, 0 skipped.
- Not read: X (needs a signed-in browser); POLITICO, Utility Dive, The Hill, ferc.gov and congress.gov's report page (refuse scripts). The newsrooms of USDA, DOT and the Army Corps refuse scripts, and EPA's release feed returned nothing. Projects data is refreshed on Mondays only.
- Left out: passing mentions in Roll Call, Washington Monthly, Heatmap, Semafor and Canary Media; Mother Jones reprints; the Breakthrough Institute's December 7 explainer, for a backfill.
- Gates: `make check` green; perf, reader paths and UAT passed (the click crawl was not run); `make links` 0 dead of 1,689. `make quotes` did not pass: 2,739 verified, 137 browser reads, 10 missing, 115 unreachable. All quotes on the day's items verified. The 125 failures are on older pages: the 10 missing are all on the Washington Examiner, which serves only menus here, and the rest refuse scripts from the cloud. They need a run from the Mac, so the PR stays a draft and the quote counts on the site stay those of December 19.
- Agents: Claude Opus 5.6 (whole run, no subagents).

## December 24, 2026, second batch: sources that refuse scripts, read on the Mac

- Why: Pranava asked for the sources the daily run lists as not read. They were read in a browser on the Mac mini.
- Coverage: 12 items dated December 15 to 22. FERC's page asking for ideas on how to prioritize its work under the law (due January 15, 2027) and its advisor announcement; two Permitting Council releases; two stories from The Hill; three news stories and three opinion pieces from Utility Dive. FERC's request is a new status point. No row was added to `data/implementation.json`: none of these steps meets a deadline in the law.
- Claims: 15 tied to passages of the signed text, 0 skipped.
- Correction: Rep. Budzinski's December 1 statement moved, and its link now points at the new address. The quote is unchanged there.
- Read and nothing to add: Congress.gov's action list for S. 5848 (newest action still December 18), CRS, and the newsrooms of USDA, DOT, EPA, Interior, BLM and the Army Corps.
- Not read: X (needs a signed-in browser); four POLITICO stories (December 9, 13, 18 and 21), because the site blocks scripted browsers; a FERC newsletter of December 22 that is a PDF download.
- Quotes: the recheck on the Mac read 3,001 quotes on 1,583 pages: 2,799 verified, 185 browser reads, 0 missing, 17 unreachable. The 17 sit on six pages that show a robot check or refuse access, or had moved. The site shows these counts. They predate this batch, whose 27 quotes were read on their pages the same day and are recorded in `data/checks/browser.json`.
- Gates: a cloud run of `make quotes` with this batch in place checked 3,029 quotes: 2,743 verified, 205 browser reads, 10 missing, 71 unreachable, none of them on the new items or the moved page. The Mac had read 68 of those 81 the same day. `make links` 0 dead of 1,701. `make check` green; perf, reader paths and UAT passed (the click crawl was not run).
- Agents: Claude Opus 5.6 (no subagents).

## December 25, 2026: no action on S. 5848; coverage December 15 to 24

- Floor: neither chamber acted on the law or on S. 5848. No House roll call after 383 and no Senate roll call after 340. The House met on December 24 and next meets December 28 at 10:30 a.m. The week of December 28 is not posted.
- Record: the December 24 issue is read and does not name either bill. December 22 and 23 have no issue (December 21 is No. 196 and December 24 is No. 197). The next run starts at December 25.
- S. 5848: Congress.gov's newest action is still "Presented to President" (December 18). The White House pages, with entries through December 24, list no signing or veto of it. The status point now says December 25.
- Agencies: the release collector examined 1,446 items and found nothing new; all seven sources answered. The historic preservation council's news page shows nothing on the law after December 16, and its advice page still carries the held quotes. No row was added to `data/implementation.json`.
- Coverage: 11 items dated December 15 to 24, each quote, claim and title checked against the page. News from NPR and KUNC, WMRA, the Charleston Gazette-Mail and the Watauga Democrat. A Congressional Research Service report on the data center provisions. Analysis from Holland & Hart, Troutman Pepper Locke, Beveridge & Diamond, the State Support Center and the Federation of American Scientists, and an opinion column in The American Prospect.
- Claims: 20 tied to passages of the signed text, 0 skipped.
- Not read: X (needs a signed-in browser); POLITICO, Punchbowl News, Utility Dive, The Hill, RTO Insider, National Indigenous Times, ferc.gov and congress.gov's pages (refuse scripts or need a subscription); the newsrooms of USDA, DOT, EPA, BLM and the Army Corps. A Council on Foreign Relations explainer of December 24 was listed by Google News, but its address was not found. Projects data is refreshed on Mondays only.
- Quotes: a cloud run checked 3,060 quotes: 2,776 verified, 203 browser reads, 10 missing, 71 unreachable. All 31 quotes on the day's items verified. The 81 failures were all on main before this run, on pages that answer 403, reset the connection, or (the Washington Examiner's 10) serve only menus. The older-quotes exception applies, so the site keeps the counts from the last full run on the Mac, December 24.
- Gates: `make check` green; `make links` 0 dead of 1,712; perf, reader paths and UAT passed (the click crawl was not run).
- Agents: Claude Opus 5.6 (whole run, no subagents).
## December 25, 2026: bounded project-clock review

Reviewed current upstream adfe0a4 in an isolated worktree; the original checkout was 46 commits behind and had untracked session files. Found 13 saved decision associations predating the final statement they were paired with. Required the decision date to be on or after that statement. The regression fails against upstream and passes with the fix, including selection of a later valid decision. Rebuilt from committed snapshots without downloads; statutory results are unchanged. Project tests: 47 passed. Browser: Projects loaded 582 rows and opened an in-scope project's steps at 375 and 1280px. No agents, policy research, paid inference, push or publication; tokens not separately metered.

Full validation: `make check PY=python3.12` passed (403 Python tests plus Node tests and all build, data, quote, provenance and style gates). Staged secret-pattern scan and sensitive-data review passed. The 3.9 default interpreter cannot parse current upstream syntax; used the installed CI-matching 3.12 without installing dependencies.

## December 25, 2026: issued-permits overview correction

Verified the specific section 1401 clauses in official enrolled H.R. 2347. Corrected the current-law overview's eligibility date and separated ordinary relief, enhanced bad-faith recovery and the payment judgment requirement. Added passed-version evidence to the existing sentence citation pipeline and enrolled-text links in interactive and no-JavaScript views, avoiding draft-page links for these sentences. Historical draft analysis and S. 5848 status remain unchanged. Browser verification opened Issued permits with and without JavaScript; both show the corrected date and conditions. No agents, paid inference or publication; tokens not separately metered.

Validation: `make check PY=python3.12` passed (404 Python tests, Node tests and all gates); the overview regression fails with the old wording. Final rebuild and targeted regression passed. The signed-law evidence is checked against the saved passed section, with the specific clauses independently read in the official enrolled text. Local-only correction.

## December 25, 2026: Astra review before shipping

The user authorized push, review, merge and deployment. Astra reviewed the two local fixes and found two gaps: the saved excerpts did not include every material condition in the summary, and a cancelled review could retain a running decision clock.

Expanded the four excerpts to complete passed-text clauses, checked their material phrases in the regression, and stopped decision clocks for cancelled or reclassified reviews without a valid decision. A dated valid decision still determines the result.

Astra rechecked both fixes: 19 focused tests and 12 independent clock cases passed, with no further findings. Tools were local reads and tests; no paid API call or nested agents. Token use was not separately metered. The review was useful because it tested the saved evidence and terminal state together with the chronology fix.


## December 25, 2026: timeline evidence coverage

Replayed the six committed Dashboard responses without downloads and verified hashes and byte sizes. All 24,467 source rows now map to dated events or explicit exclusions, retaining project IDs, parent action IDs and raw date fields. The exclusion file separates 8,364 source-marked not-applicable template rows, 503 unknown-date rows and 49 rows lacking an action. Open-project details show that evidence outside the scored sequence and keep the source category visible.

Astra identified an overlapping-flag count edge case and a prior loss of the not-applicable flag on 304 dated rows. Fixed both. Original date fields and event IDs are preserved; source-marked not-applicable dates do not supply completion, target or clock evidence. This removes 48 false late steps across 47 open projects. Six clock records change, while statutory result classifications remain unchanged. The audit records source coverage and snapshot limitations in docs/timeline-evidence-audit.md. No policy research, new source requests, paid inference or new worktree. Token use was not separately metered.

Validation passed: 409 Python tests, Node tests and all `make check PY=python3.12` gates; 41 checks tests; browser at 375 and 1280px; no-JavaScript evidence counts; source-text escaping. The browser counted 582 project rows before opening evidence. The audit explicitly retains the December 12 data-date limitation. Astra rechecked the evidence mapping and all scored steps with no unresolved findings.


## December 26, 2026: no action on S. 5848; coverage December 3 to 24

- Floor: neither chamber acted on the law or on S. 5848. No House roll call after 383 and no Senate roll call after 340. Neither chamber met on December 25. The House next meets December 28 at 10:30 a.m. The week of December 28 is not posted.
- Record: the December 25 issue is not posted, so the next run starts at December 25 again.
- S. 5848: the White House pages, with entries through December 25, list no signing or veto of it. The status point now says December 26. Congress.gov's newest action is still "Presented to President" (December 18), read through its public API.
- Agencies: the release collector examined 1,331 items and found nothing new; all seven sources answered. The historic preservation council's news page shows nothing on the law after December 16. The Permitting Council's release page answered and shows nothing new on the law. No row was added to `data/implementation.json`.
- Coverage: 13 items dated December 3 to 24, each quote, claim and title checked against the page. News from KSJD, KUNC, Punchbowl News and the Latin Times. A Council on Foreign Relations panel, which the December 25 run could not find. A letter from Sen. Ricketts and Rep. Flood on housing reviews. Analysis from Holland & Knight, Winstead, Van Ness Feldman, OilPrice.com and POWER (two), and an opinion piece by Julian Brave NoiseCat in Heatmap News.
- Claims: 18 tied to passages of the signed text, 0 skipped.
- Not read: X (needs a signed-in browser); POLITICO, Utility Dive, The Hill, RTO Insider, Planetizen, Enverus, Marcellus Drilling News, National Indigenous Times, ferc.gov and congress.gov's pages (refuse scripts or need a subscription); a Washington Examiner story of December 24, which shows two paragraphs to readers without a subscription. Projects data is refreshed on Mondays only.
- Quotes: a cloud run checked 3,110 quotes: 2,821 verified, 205 browser reads, 10 missing, 74 unreachable. All 50 quotes on the day's items verified. The 84 failures were all on main before this run. The 74 sit on pages that answer 403 or reset the connection. The 10 are on five Washington Examiner pages that show this address the first two paragraphs and a subscription notice; the Mac read all of that outlet's quotes on December 24. The older-quotes exception applies, so the site keeps the counts from the last full run on the Mac, December 24.
- Gates: `make check` green; `make links` 0 dead of 1,725; perf, reader paths and UAT passed (the click crawl was not run).
- Pull requests: PR 85, open and finished at the start, was merged first.
- Agents: Claude Opus 5.6 (whole run, no subagents).
