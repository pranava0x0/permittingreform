# Contract: signing day and S. 5848, December 3, 2026 (second sweep)

The bill: the Bipartisan American Affordability and Jobs Act of 2026 (BAAJA), S. 5653 (Capito, Lee, Whitehouse, Heinrich), carried on H.R. 2347. The Senate passed H.R. 2347 as amended 62 to 33 on November 19 (roll call 270). On December 1 the House agreed to the Senate amendment 249 to 176 (roll call 332). The bill goes to the President. The White House issued a Statement of Administration Policy before the House vote (already held).

Window: anything dated 2026-12-03 (or late 2026-12-02) that is not already held. An earlier sweep today already took 27 items; `held-urls.txt` lists them.

Priority angles today: (1) the signing: did the President sign H.R. 2347 on December 3 at the Interior Department; whitehouse.gov remarks, fact sheet or briefing; wire (AP, Reuters, Bloomberg) and major outlets on the ceremony; who attended and what they said. (2) S. 5848, a separate bill carrying the blocked managers' amendment (SA 7030), passed the Senate by unanimous consent on December 3 at Sen. Schatz's request; a House companion from Reps. Harder and Cole for the suspension calendar. Members' releases (Schatz, Murkowski, Heinrich, Capito, Whitehouse, Harder, Cole), tribal organizations (NCAI, NATHPO, USET), Bloomberg Government, E&E, Politico. For S. 5848 set `status.s5848` = {"passed_senate": verbatim + url, "house_companion": verbatim + url or null}. (3) Reactions to the signing from industry, environmental groups, tribes, think tanks, law firms.

One output file in this directory: `web-proposed.json`.

`{"items": [...], "not_found": [{"what": "...", "why": "..."}], "status": {...}}`. Up to 30 items, ranked by weight: whether the bill has been presented to or signed by the President (Congress.gov all-actions page for H.R. 2347, whitehouse.gov briefings and statements, wire), wire and major outlets, trade press, members' and committees' releases on passage, organizations' statements, law-firm client alerts analyzing the passed bill, think tanks. Same item shape as `x-example-item.json`:
{"date": "YYYY-MM-DD", "type": "...", "outlet": "...", "author": "...", "title": "verbatim headline", "url": "...", "summary": "one plain sentence on what it says, naming who", "stance": "...", "quote": {"text": "verbatim", "speaker": "who said it"}, "topics": ["..."], "sector": "...", "route": "direct" | "r.jina.ai",
 "sections": [{"n": "1110", "quote": "verbatim from the page where it discusses that provision"}],
 "claims": [{"text": "verbatim sentence or clause asserting what the bill does", "speaker": "who asserts it", "about": "3-6 word topic", "sections_hint": ["1106"]}]}
`sections` uses numbers from `sections.txt`; give one only when the page names the provision or describes it so specifically that one section fits.

`status`: {"congress_gov_latest_action": {"date": "...", "text": "verbatim from the all-actions page", "url": "..."} or null with "why", "signing": {"date": "...", "quote": "verbatim", "url": "..."} or null, "scheduled": any dated next step a primary source names (a signing ceremony with a date), verbatim, or null}. Never infer a date.

Rules:
1. Fetch the page and copy every quote, claim and title character for character from the fetched text. Never quote from a search-result snippet. Use WebSearch mode "extended" for recent items.
2. Skip any URL in `held-urls.txt` (already in the data).
3. Never invent or paraphrase a quote, date, URL or headline. A page behind a robot check or paywall you cannot read goes in `not_found`; never bypass a CAPTCHA.
4. Write your output file after every item (read, append, write back), so nothing is lost if you stop.
5. Vocabulary is in `x-vocab.txt`. Plain UTF-8, no HTML entities. Omit keys you have no value for.
6. Stop at 30 items or when two consecutive search angles surface nothing new.
7. Your final message is parsed, not read: path, counts, the status object, what you could not find, and up to three surprises.
