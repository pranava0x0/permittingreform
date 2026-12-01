# Contract: sweep, November 29 to 30, 2026 (evening), with House positions on the vote

The bill: the Bipartisan American Affordability and Jobs Act of 2026 (BAAJA), S. 5653 (Capito, Lee, Whitehouse, Heinrich), carried on H.R. 2347. The Senate adopted the sponsors' substitute SA 6883 on November 18 and passed H.R. 2347 as amended 62 to 33 on November 19 (roll call 270), without the managers' amendment (SA 7022, refiled as SA 7030). The House returned November 30. The House Rules Committee announced a meeting for November 30 at 4:00 p.m. on the "Senate amendment to H.R. 2347", and the House floor schedule for the week lists it among items that may be considered pursuant to a rule. The Rules Committee met November 30 at 4:00 p.m.; by that evening 111 amendments had been submitted to it, and no rule had been posted as reported. No House floor vote on the measure had taken place on November 30.

Window: anything dated 2026-11-29 or 2026-11-30 that is not already held (the earlier November 30 sweep ran before the Rules meeting): news, commentary, organizations' statements and letters, members' and committees' releases and floor or Rules testimony, Statements of Administration Policy, whip notices, key-vote notices, reporting on the Rules meeting and on when the House will vote.
Two output files.

## 1. `web-proposed.json`: coverage items

`{"items": [...], "not_found": [{"what": "...", "why": "..."}]}`

Item shape (see `x-example-item.json`):
{"date": "YYYY-MM-DD", "type": "...", "outlet": "...", "author": "...", "title": "verbatim headline", "url": "...", "summary": "one plain sentence on what it says, naming who", "stance": "...", "quote": {"text": "verbatim", "speaker": "who said it"}, "topics": ["..."], "sector": "...", "route": "direct" | "r.jina.ai" | "chrome",
 "sections": [{"n": "1110", "quote": "verbatim from the page where it discusses that provision"}],
 "claims": [{"text": "verbatim sentence or clause from the page asserting what the bill does", "speaker": "who asserts it", "about": "3-6 word topic", "sections_hint": ["1106"]}]}

`sections` uses numbers from `sections.txt`; give one only when the page names the provision or describes it so specifically that one section fits. `sections_hint` only if the page itself names a section. For any piece dated after November 17, check whether a detail describes the managers' amendment (SA 7022 / SA 7030), which did not pass, before mapping it.

## 2. `house-positions-proposed.json`: how House members say they will vote

`{"members": [...], "groups": [...], "counts": [...], "not_found": [...]}`

- `members`: one row per statement by a current House member about the vote on the Senate amendment to H.R. 2347.
  {"member": "full name", "party": "R|D", "state": "two-letter", "district": "number or AL", "position": "yes" | "no" | "undecided" | "conditional", "basis": "stated" | "reported", "quote": {"text": "verbatim", "speaker": "who said it"}, "condition": "what they say they need, in their words, if conditional", "url": "...", "outlet": "...", "date": "YYYY-MM-DD", "route": "..."}
  `position` comes from the member's own words (`stated`) or from a named outlet reporting how the member will vote (`reported`, quote the outlet's sentence). Never infer a vote from party, caucus, committee, a cosponsorship of another bill, or a general view of permitting reform. A member who praises or criticizes the bill without saying how they will vote is `undecided` only if they say so; otherwise leave them out and put the statement in `web-proposed.json`.
  Prefer statements dated after November 19 (Senate passage). A statement dated September 30 to November 19 counts only if it is about this bill by name.
- `groups`: caucuses, leadership offices, the White House and outside organizations that take a position on the House vote, including key-vote or scorecard notices.
  {"group": "...", "kind": "caucus" | "leadership" | "white_house" | "organization", "position": "yes" | "no" | "conditional" | "none", "key_vote": true | false, "members_claimed": number or omit, "quote": {"text": "verbatim", "speaker": "..."}, "url": "...", "date": "YYYY-MM-DD"}
- `counts`: any published whip count, vote tracker or for/against list (an outlet's or an organization's).
  {"publisher": "...", "title": "verbatim", "url": "...", "date": "YYYY-MM-DD", "what_it_counts": "one plain sentence", "numbers": {"yes": n, "no": n, "undecided": n} or omit, "quote": "verbatim sentence giving the count or the method", "live": true | false}

Rules:
1. Fetch the page and copy every quote, claim and title character for character from the fetched text. Never quote from a search-result snippet. If a page refuses scripts, try `https://r.jina.ai/<url>` and say so in `route`.
2. Skip any URL in `held-urls.txt` (already in the data).
3. Never invent or paraphrase a quote, claim, date, URL or headline. A page you could not read goes in `not_found` with the reason.
4. Write your output file after every item (read it, append, write it back), so nothing is lost if you stop.
5. Vocabulary is in `x-vocab.txt`. Sector is the speaker's sector.
6. Plain UTF-8, no HTML entities. Omit keys you have no value for rather than writing empty strings.
7. Do not record how or where an item was found. Only the item, its page and its quotes.
