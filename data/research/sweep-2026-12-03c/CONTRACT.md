# Contract: after the signing, December 3 to 4, 2026 (third sweep)

The bill: the Bipartisan American Affordability and Jobs Act of 2026 (BAAJA), S. 5653 (Capito, Lee, Whitehouse, Heinrich), carried on H.R. 2347. The Senate passed H.R. 2347 as amended 62 to 33 on November 19 (roll call 270). The House agreed to the Senate amendment 249 to 176 on December 1 (roll call 332). The President signed it into law on December 3, 2026. S. 5848, a separate bill carrying the blocked managers' amendment, passed the Senate by unanimous consent on December 3. The White House release "President Trump Signs Landmark Permitting Reform to Cut Energy Bills and Get America Building Again" is already being added; skip it.

Window: anything dated 2026-12-03 or 2026-12-04 that is not already held. Two earlier sweeps today took about 70 items; `held-urls.txt` lists everything already in the data.

Priority angles: (1) coverage of the signing ceremony and the new law: wire (AP, Reuters, Bloomberg), major outlets, trade press (E&E, Utility Dive, Heatmap, Canary Media, Latitude Media, RTO Insider, Power, Inside Climate News); (2) statements on the signing from members of Congress of both parties, governors, unions, industry groups (API, EEI, ACP, NRECA, APPA, Chamber, NAM, Data Center Coalition), environmental groups (Sierra Club, Earthjustice, NRDC, EDF, Clean Air Task Force) and tribes; (3) law-firm client alerts and think-tank pieces analyzing the enacted text or what agencies must do next (deadlines, rulemakings, CEQ, FERC); (4) any public law number, any FERC or CEQ statement on implementation, and the House schedule for S. 5848 or its House companion.

One output file in this directory: `web-proposed.json`.

`{"items": [...], "not_found": [{"what": "...", "why": "..."}], "status": {...}}`. Up to 30 items, ranked by weight: wire and major outlets, agency statements (FERC, CEQ, DOE, Interior), trade press, members' and committees' releases, organizations' statements, law-firm client alerts, think tanks. Same item shape as `x-example-item.json`:
{"date": "YYYY-MM-DD", "type": "...", "outlet": "...", "author": "...", "title": "verbatim headline", "url": "...", "summary": "one plain sentence on what it says, naming who", "stance": "...", "quote": {"text": "verbatim", "speaker": "who said it"}, "topics": ["..."], "sector": "...", "route": "direct" | "r.jina.ai",
 "sections": [{"n": "1110", "quote": "verbatim from the page where it discusses that provision"}],
 "claims": [{"text": "verbatim sentence or clause asserting what the law does", "speaker": "who asserts it", "about": "3-6 word topic", "sections_hint": ["1106"]}]}
`sections` uses numbers from `sections.txt`; give one only when the page names the provision or describes it so specifically that one section fits.

`status`: {"public_law": {"number": "...", "url": "...", "quote": "verbatim"} or null with "why", "s5848_house": verbatim + url about any House step on S. 5848 or its companion, or null, "implementation": [verbatim + url for any dated agency step announced]}. Never infer a date or number.

Rules:
1. Fetch the page and copy every quote, claim and title character for character from the fetched text. Never quote from a search-result snippet. Use WebSearch mode "extended" for recent items.
2. Skip any URL in `held-urls.txt` (already in the data); also check the title against held items, since a release can sit on two sites.
3. Never invent or paraphrase a quote, date, URL or headline. A page behind a robot check or paywall you cannot read goes in `not_found`; never bypass a CAPTCHA.
4. Write your output file after every item (read, append, write back), so nothing is lost if you stop.
5. Vocabulary is in `x-vocab.txt`. Plain UTF-8, no HTML entities. Omit keys you have no value for.
6. Stop at 30 items or when two consecutive search angles surface nothing new.
7. Your final message is parsed, not read: path, counts, the status object, what you could not find, and up to three surprises.
