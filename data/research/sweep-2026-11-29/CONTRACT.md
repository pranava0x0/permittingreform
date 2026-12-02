# Contract: sweep, November 21 to 29, 2026, with claims about what the bill does

The bill: the Bipartisan American Affordability and Jobs Act of 2026 (BAAJA), S. 5653 (Capito, Lee, Whitehouse, Heinrich), carried on H.R. 2347. The Senate adopted the sponsors' substitute SA 6883 on November 18 and passed H.R. 2347 as amended 62 to 33 on November 19 (roll call 270). Merkley objected to votes on the managers' amendment (SA 7022, refiled as SA 7030) and on 19 other amendments, so neither came up. The House returns November 30 and must act on the Senate amendment. On November 25 the House floor schedule listed the "Senate amendment to H.R. 2347" for the week of November 30 under "Items that may be considered pursuant to a rule", and the House Rules Committee announced a meeting on it for Monday, November 30 at 4:00 p.m. Members have submitted amendments to the Rules Committee (Roy, Williams of Georgia, Huffman/Pallone/Larsen, Randall, Leger Fernandez, Davids).

Window: X posts, news, articles, analyses, op-eds, explainers, law-firm alerts, members' and committees' releases and organizations' statements dated 2026-11-21 through 2026-11-29 that are not already held. Most wanted: reporting on how and when the House will take up the Senate amendment (rule vs. suspension, whip counts, House Freedom Caucus or Democratic positions, the Rules Committee amendments, ties to the December 11 funding deadline), and House members' statements. Authoritative sources only: wire services, major outlets, Heatmap, E&E News, Utility Dive, Canary Media, POLITICO, Punchbowl, Axios, Bloomberg, members' and committees' own pages, named organizations' own statements. No personal Substacks, aggregators or partisan blogs.

What we want most: items that make a CLAIM about what the bill (as passed) would do or not do — e.g. "it guts the Endangered Species Act", "it lets data centers skip NEPA", "it caps lawsuits at 150 days", "it protects tribal consultation", "it raises ratepayer costs". For each such claim copy the exact sentence from the fetched page into `claims` (see shape). Do not judge whether a claim is true. Also keep straight news and statements of position, as before.

Rules:
1. Fetch the page and copy every quote, claim and title character for character from the fetched text. Never quote from a search-result snippet. If a page refuses scripts, try `https://r.jina.ai/<url>` and say so in `route`.
2. Skip any URL in `held-urls.txt` (already in the data) and any X status id in `x-held-ids.txt`.
3. Never invent or paraphrase a quote, claim, date, URL or headline. A page you could not read goes in `not_found` with the reason.
4. Write your output file after every item (read it, append, write it back), so nothing is lost if you stop.
5. Vocabulary is in `x-vocab.txt`. `stance` is the item's stance on this bill (use `reporting` for straight news). Sector is the speaker's sector.
6. Plain UTF-8, no HTML entities. Omit keys you have no value for rather than writing empty strings.
7. Dates: X post dates come from the status id in America/New_York: ms = (id >> 22) + 1288834974657.

Media item shape (see `x-example-item.json`):
{"date": "YYYY-MM-DD", "type": "...", "outlet": "...", "author": "...", "title": "verbatim headline or first sentence of the post", "url": "...", "summary": "one plain sentence on what it says, naming who", "stance": "...", "quote": {"text": "verbatim", "speaker": "who said it"}, "topics": ["..."], "sector": "...", "route": "direct" | "r.jina.ai" | "chrome",
 "claims": [{"text": "verbatim sentence or clause from the page asserting what the bill does", "speaker": "who asserts it", "about": "3-6 word topic, e.g. 'ESA consultation deadlines'", "sections_hint": ["1106"] }]}
`sections_hint` is optional: give it only if the page itself names a section or provision; never guess.

Output file: `{"items": [...], "not_found": [{"what": "...", "why": "..."}]}`.
