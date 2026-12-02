# Contract: House passage, December 1, 2026

The bill: the Bipartisan American Affordability and Jobs Act of 2026 (BAAJA), S. 5653 (Capito, Lee, Whitehouse, Heinrich), carried on H.R. 2347. The Senate passed H.R. 2347 as amended 62 to 33 on November 19 (roll call 270). The House Rules Committee met November 30. On December 1, 2026 the House adopted the rule, H. Res. 1678 (roll calls 330 and 331), and at 5:53 p.m. agreed to the motion to concur in the Senate amendment to H.R. 2347, 249 to 176 (roll call 332: Republicans 202 yea, 11 nay; Democrats 46 yea, 165 nay; one Independent yea; 8 not voting). The bill now goes to the President.

Window: anything dated 2026-11-30 (after the Rules meeting) or 2026-12-01 that is not already held.

Two output files in this directory.

## 1. `web-proposed.json`: coverage items

`{"items": [...], "not_found": [{"what": "...", "why": "..."}]}`. Up to 30 items, ranked by weight: wire and major outlets on the House vote, trade press, the White House (a Statement of Administration Policy or a statement on passage), Speaker/leaders' and committee chairs' and ranking members' releases, organizations' statements on passage, law-firm alerts. Same item shape as `x-example-item.json`:
{"date": "YYYY-MM-DD", "type": "...", "outlet": "...", "author": "...", "title": "verbatim headline", "url": "...", "summary": "one plain sentence on what it says, naming who", "stance": "...", "quote": {"text": "verbatim", "speaker": "who said it"}, "topics": ["..."], "sector": "...", "route": "direct" | "r.jina.ai",
 "sections": [{"n": "1110", "quote": "verbatim from the page where it discusses that provision"}],
 "claims": [{"text": "verbatim sentence or clause asserting what the bill does", "speaker": "who asserts it", "about": "3-6 word topic", "sections_hint": ["1106"]}]}
`sections` uses numbers from `sections.txt`; give one only when the page names the provision or describes it so specifically that one section fits.

## 2. `house-vote-why.json`: what members said about their own vote on roll call 332

`{"members": [...], "not_found": [...]}`. Targets, in this order: every member in `roll332-targets.json` (Republicans who voted nay, Democrats who voted yea, the Independent, members not voting), then the leaders and the managers of the debate (Speaker Johnson, Leader Jeffries, Majority Leader Scalise, Whip Clark, Natural Resources chair Westerman and ranking member Huffman, Energy and Commerce chair Guthrie and ranking member Pallone, Transportation chair Graves and ranking member Larsen), then any other member's statement on the vote you meet along the way. Stop at 45 rows or when two consecutive search angles surface nothing new.

Row: {"member": "full name", "bioguide": "id from roll332-targets.json if listed there", "party": "R|D|I", "state": "XX", "vote": "Yea|Nay|Not Voting" (from the roll call), "basis": "stated" | "reported", "kind": "release" | "x_post" | "floor" | "interview" | "letter", "quote": {"text": "verbatim, the sentence(s) giving their reason for the vote or their view of the bill", "speaker": "..."}, "reason": "3-10 words naming what the quote says the reason is, in neutral terms (e.g. 'lower power bills', 'NEPA judicial review limits', 'no protection for offshore wind'), only what the quote says", "url": "...", "outlet": "...", "date": "YYYY-MM-DD", "route": "..."}

- Members' own releases (house.gov), their X posts as read on a fetchable page (x.com refuses scripts; try `https://r.jina.ai/https://x.com/...` or `https://publish.twitter.com/oembed?url=...`), floor remarks as posted by the member or a committee, or a named outlet quoting the member (`reported`, quote the outlet's sentence and name it in `outlet`).
- A statement dated before December 1 counts only if it says how the member will vote and why (for members not voting, a statement explaining the absence counts).
- A not-voting member: record only a stated reason for missing the vote or a stated position; never guess.
- If you find nothing for a target after two searches, add them to `not_found` with what you searched. That is a result; do not pad.

Rules:
1. Fetch the page and copy every quote, claim and title character for character from the fetched text. Never quote from a search-result snippet.
2. Skip any URL in `held-urls.txt` (already in the data) for `web-proposed.json`. For `house-vote-why.json`, a held URL is allowed only if the page is dated December 1.
3. Never invent or paraphrase a quote, date, URL or headline.
4. Write your output files after every item (read, append, write back), so nothing is lost if you stop.
5. Vocabulary is in `x-vocab.txt`. Plain UTF-8, no HTML entities. Omit keys you have no value for.
6. Your final message is parsed, not read: paths, counts, what you could not find, and up to three surprises.
