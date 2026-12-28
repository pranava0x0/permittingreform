# Agency actions: extraction contract (2026-12-01)

Source: the Senate-passed text of H.R. 2347 (SA 6883 as adopted Nov 18, 2026), one file per section in
`data/research/topics/agencies-2026-12-01/text/<section>.txt`. Line 4 onward is the section text, flattened
(printed lines joined by single spaces). Every `span` you write must be copied from that line
character for character, so the build can find it in the section exactly once. Pick a span of 6 to 40
words that is unique within the section. No ellipses or edits, and no text stitched from two places.

## What to extract

For each section, list the **actions** it gives to a federal actor: a duty ("shall issue", "shall
submit a report", "shall establish"), a new authority ("may"), a deadline, a program to run, a
consultation to hold, or a change to a decision the agency already makes (for example, a new limit on
how a permit is reviewed). Skip a definition, a findings or sense-of-Congress clause, and a
conforming edit, unless it moves a duty from one agency to another. A section with no federal action
(the tax section, say) gets `"actions": []` and a `none` sentence saying why.

Each action:

```json
{
  "id": "2103-1",                       // section number + running number
  "action": "Issue a rule requiring ...", // one plain sentence, imperative, what has to be done. No adjectives, no verdicts.
  "kind": "rule | report | decision | program | funding | deadline | consultation | study | data | staffing | other",
  "deadline": "not later than 180 days after the date of enactment of this Act",  // verbatim from the text; omit if none
  "lead": [ {"agency": "ferc", "span": "the Commission shall issue a final rule", "via": "..."} ],
  "support": [ {"agency": "doe", "role": "consulted", "span": "in consultation with the Secretary of Energy"} ],
  "equities": [ {"agency": "epa", "why": "One sentence: what this agency already does that this action touches."} ],
  "offices": [ {"agency": "ferc", "office": "Office of Energy Market Regulation", "why": "One sentence on why this office would likely take point."} ]
}
```

- **lead**: an agency the text itself directs or authorizes to take the action. The span must name
  the actor in the text ("the Commission shall", "the Secretary of Energy shall"). When the text says
  only "the Secretary" or "the Commission", resolve it from the section's own definitions, the
  statute being amended, or the subsection heading, and put a verbatim span that shows the resolution
  in `via` (for example a definitions clause in the same section). If the text leaves the actor to
  "the head of each Federal agency" or "each agency", use `all_agencies`.
- **support**: an agency the text names explicitly in a secondary role: consulted, concurring,
  coordinating, receiving a report, providing data, jointly issuing. `role` is one of
  `consulted, concurs, coordinates, jointly, receives, provides, reviews, other`. Span required,
  copied from the text. Congress or a committee receiving a report is `congress` with role `receives`.
- **equities**: agencies NOT named in the action whose programs, permits, data, budget or
  jurisdiction it touches. This is our reading, not the text; say why in one concrete sentence (which
  program, permit or authority). At most 4 per action; only real, specific stakes. Never list an
  agency already in lead or support.
- **offices**: for each lead (and support, where it matters) that is a department or a multi-office
  commission, the sub-bureau or office that would most likely take point, with one sentence of why
  (its current statutory role or program). Use only offices that exist; name the office as the agency
  itself names it. Our reading, so say "would likely" rather than "will". Omit when there is no
  real call to make (a one-office agency).

## Agency ids (use these; add a new id only if none fits, and list it in your final message)

Departments and agencies: `doi` Interior, `blm`, `boem`, `bsee`, `fws`, `nps`, `bia`, `usgs`, `bor`
(Reclamation), `osmre`, `doe` Energy, `ferc`, `epa`, `usace` (Army Corps / ASA(CW)), `usda`, `usfs`,
`doc` Commerce, `noaa`, `nmfs`, `dot`, `faa`, `phmsa`, `dod`, `dhs`, `nrc`, `ceq`, `omb`, `opm`,
`gsa`, `treasury`, `irs`, `fpisc` (Permitting Council and its Executive Director), `achp`,
`pmas` (power marketing administrations in general), `bpa`, `wapa`, `swpa`, `sepa`, `tva`, `eia`,
`ero` (NERC as the Electric Reliability Organization), `nfwf`, `all_agencies`, `congress`.
Non-federal actors (`states`, `tribes`, `courts`, `rtos`) may appear in support or equities, never lead.

## Output

Write `data/research/topics/agencies-2026-12-01/part-<X>.json`:

```json
{"part": "X", "sections": [ {"section": "2103", "heading": "...", "actions": [...], "none": "..."} ]}
```

Write incrementally: create the file with the first section, then add each further section as you
finish it (read the file first; if a section is already there, skip it). Plain UTF-8, no HTML
entities. Omit keys that would be empty. Your final message is parsed, not read: return the path, the
count of sections and actions, any new agency ids, and up to three things that surprised you. Say
plainly which sections you found hard to call and why.
