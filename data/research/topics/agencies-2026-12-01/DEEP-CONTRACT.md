# Closer reading: DOE, FERC and Interior (2026-12-01)

Input: `data/agencies.json` (run `python3 tools/agencies.py merge` first; it merges part-A..D.json), the
section texts in `text/`, and `data/agency_registry.json`. Bureaus roll up: Interior is `doi` plus `blm`,
`boem`, `bsee`, `fws`, `nps`, `bia`, `usgs`, `bor`, `osmre`; DOE is `doe` plus `eia`, `pmas`, `bpa`, `wapa`,
`swpa`, `sepa`; FERC is `ferc`.

For each of the three, take every action where it (or a bureau) is lead, support or equity, and decide which
office inside it would most likely take point. Ground each call in what that office does today under current
law and its current delegations, not in its name alone. Examples of the real offices to consider:
- DOE: Grid Deployment Office, Office of Electricity, Office of Nuclear Energy, Loan Programs Office, Office of
  Policy, Energy Information Administration, Office of the General Counsel, Office of Cybersecurity, Energy
  Security, and Emergency Response, the power marketing administrations (Bonneville, Western, Southwestern,
  Southeastern), Office of Energy Efficiency and Renewable Energy (geothermal, hydropower and water power
  programs), Office of Environmental Management, Office of NEPA Policy and Compliance.
- FERC: Office of Energy Market Regulation, Office of Energy Projects (and its Division of Hydropower
  Licensing, Division of Dam Safety and Inspections, gas pipeline certificates), Office of Electric
  Reliability, Office of Energy Infrastructure Security, Office of Enforcement, Office of the General
  Counsel, Office of Public Participation, Office of the Executive Director, Office of Administrative
  Litigation, Office of Administrative Law Judges.
- Interior: BLM (Renewable Energy Coordination Offices, Division of Lands and Realty, minerals and geothermal
  programs), BOEM (Office of Renewable Energy Programs), BSEE, Bureau of Indian Affairs (Division of Real
  Estate Services), Office of the Assistant Secretary - Indian Affairs, Fish and Wildlife Service (Ecological
  Services), National Park Service, USGS, Bureau of Reclamation, Office of Natural Resources Revenue, Office of
  the Solicitor, Office of Environmental Policy and Compliance, Office of Policy Analysis.

Use only offices that exist under these names. When two offices would share an action, name the one that
would sign or own it and say who supports in the sentence.

Also check the first pass: for each action you touch, is the lead/support right for this agency, and is any
equity missing or wrong? Record what you would change in `corrections` (do not edit agencies.json).

Write `data/research/topics/agencies-2026-12-01/deep.json`:

```json
{"agencies": {
   "doe": {"overview": "2 to 4 plain sentences: what the bill asks of DOE overall, which offices carry most of it.",
           "offices": [{"office": "Grid Deployment Office", "what": "One or two sentences: what this office would take on and why it is the natural owner.", "actions": ["2103-2", "2106-4"]}],
           "gaps": ["One sentence each: an action that is hard to place, and why."]},
   "ferc": {...}, "doi": {...}},
 "action_offices": {"2103-2": [{"agency": "doe", "office": "Grid Deployment Office", "why": "One sentence, concrete: the program or authority it runs today."}]},
 "corrections": [{"action": "2103-2", "field": "lead|support|equities", "change": "what to change", "why": "..."}]}
```

`action_offices` covers every action touching the three (one entry per agency or bureau involved); its
`agency` is the most specific id (`blm`, not `doi`, when BLM acts). Say "would likely", never "will". Plain
UTF-8, no HTML entities. Write the file incrementally (DOE first, then FERC, then Interior, saving after
each), reading it first so a rerun resumes. Final message: path, counts per agency, corrections count, and
up to three surprises.
