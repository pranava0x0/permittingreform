# Contract: December 10 and 11, 2026, plus items found and left on December 10

The bill: the Bipartisan American Affordability and Jobs Act of 2026 (BAAJA), Public Law 119-155, signed December 3, 2026 (H.R. 2347; Senate 62 to 33, roll call 270; House 249 to 176, roll call 332). S. 5848, a separate bill amending the new law (landowner notice and land restoration for FERC transmission permits, the communications exclusion from "computational load site", which federally funded projects get historic preservation review, the Historic Preservation Fund raised to $300 million a year, permits made public, technical fixes), passed the Senate by unanimous consent December 3 and the House by voice vote December 9. It has not been presented to the President as of December 11.

Window: anything dated 2026-12-09 to 2026-12-11 that is not already held, plus these items found on December 10 and not yet read: Bloomberg on a challenge to gas plants for a Meta data center and on agency staffing, a Bloomberg Law opinion piece, Inside Climate News, client alerts from Jones Day, Gibson Dunn and Husch Blackwell, the Competitive Enterprise Institute's piece, Rep. Scott Peters's FAQ page on the law, a Utility Dive story updated December 4, a Smart Cities Dive piece of December 2, an Ashurst Perkins Coie alert updated December 9, and a Lighthouse Energy Institute analysis dated November 5. `held-urls.txt` lists everything already in the data.

Priority angles: (1) implementation: any agency step under the new law (FERC, CEQ, DOE, Interior, EPA, Army Corps, ACHP, DOT): notices, guidance, staffing, requests for comment, Federal Register entries, speeches by agency heads on what they will do first; (2) S. 5848: presentment, signature, or statements about it; (3) analysis of what specific provisions do and what agencies must do next: law-firm client alerts, think tanks, trade press (E&E, Utility Dive, Heatmap, Canary Media, Latitude Media, RTO Insider, Power, Inside Climate News); (4) wire and major outlets.

One output file in this directory: `web-proposed.json`.

`{"items": [...], "not_found": [{"what": "...", "why": "..."}], "status": {...}}`. Up to 30 items, ranked by weight: wire and major outlets, agency statements (FERC, CEQ, DOE, Interior), trade press, members' and committees' releases, organizations' statements, law-firm client alerts, think tanks. Same item shape as `x-example-item.json`:
{"date": "YYYY-MM-DD", "type": "...", "outlet": "...", "author": "...", "title": "verbatim headline", "url": "...", "summary": "one plain sentence on what it says, naming who", "stance": "...", "quote": {"text": "verbatim", "speaker": "who said it"}, "topics": ["..."], "sector": "...", "route": "direct" | "r.jina.ai",
 "sections": [{"n": "1110", "quote": "verbatim from the page where it discusses that provision"}],
 "claims": [{"text": "verbatim sentence or clause asserting what the law does", "speaker": "who asserts it", "about": "3-6 word topic", "sections_hint": ["1106"]}]}
`sections` uses numbers from `sections.txt`; give one only when the page names the provision or describes it so specifically that one section fits.

`status`: {"s5848": verbatim + url for presentment or signature of S. 5848, or null, "implementation": [verbatim + url for any dated agency step announced]}. Never infer a date or number.

Rules:
1. Fetch the page and copy every quote, claim and title character for character from the fetched text. Never quote from a search-result snippet. Use WebSearch mode "extended" for recent items.
2. Skip any URL in `held-urls.txt` (already in the data); also check the title against held items, since a release can sit on two sites.
3. Never invent or paraphrase a quote, date, URL or headline. A page behind a robot check or paywall you cannot read goes in `not_found`; never bypass a CAPTCHA.
4. Write your output file after every item (read, append, write back), so nothing is lost if you stop.
5. Vocabulary is in `x-vocab.txt`. Plain UTF-8, no HTML entities. Omit keys you have no value for.
6. Stop at 30 items or when two consecutive search angles surface nothing new.
7. Your final message is parsed, not read: path, counts, the status object, what you could not find, and up to three surprises.
