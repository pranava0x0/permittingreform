# Which review limit applies

## Do the section 1106 limits bind reviews already under way?

Read in the passed text (`data/bill/passed_sections.json`) and the current code (`data/current_law/usc42-4336a.txt`).

1. Section 1106 carries no applicability or effective-date clause for its rewrite of NEPA section 107(g). Other sections do: 1134(b) (page 107, lines 3-7), 1204(a)(2) (page 129, lines 6-10) and 1501(c) (page 200, lines 22-25) each say which pending matters they reach. Section 1106 is silent, so its amendments take effect on enactment, December 3, 2026.
2. The 1-year EA and 2-year EIS limits are not new. NEPA 107(g)(1) has set them since the Fiscal Responsibility Act of 2023 (June 3, 2023), counted from "the sooner of" the determination, the right-of-way application being complete, and the notice of intent. Section 1106 (page 48, line 16 to page 51, line 13) replaces that paragraph: the same two limits now run from "the earlier of" the determination and the date the lead agency "notifies the project sponsor that the application for the proposed agency action is complete" (page 49, lines 1-12; page 51, lines 1-13). The notice of intent is no longer a starting point. Paragraph (2), which lets the lead agency extend a deadline in consultation with the applicant, is not struck.
3. New in section 1106: a record of decision "Not later than 45 days after the date on which the lead agency publishes an environmental impact statement" (page 51, lines 15-20); authorizations within 90 days (participating agencies, page 51 line 23 to page 52 line 7) or 120 days (agencies not participating, page 52, lines 8-19); a FONSI within 7 days of a final EA (page 49, lines 16-21).
4. The new report clause treats older documents as their own class: each lead agency reports each document "the preparation of which commenced before the date of enactment of the Fiscal Responsibility Act of 2023" and is not complete (page 61, line 22 to page 62, line 3).

How the clock uses this:

- `law_2026`: the 2026 limits apply where the starting event is on or after 2026-12-03 (a review started, or an EIS or EA published, after enactment).
- `law_2023`: for an EA or EIS started from 2023-06-03 to 2026-12-02, the clock reports the 2023 version of the same limit, counted from the notice of intent (EIS) or the determination (EA). It is labelled as the 2023 text, not this law.
- Started before 2023-06-03, or with no starting date: no statutory clock. The clock reports elapsed days against the agency's own target.
- Whether the 2026 starting points reach back to reviews already under way is not settled by the text. The tracker does not score them against the 2026 limits.
