# Recommended supporting agencies (2026-12-03)

Input: `todo.json` in this folder lists 103 actions from the Senate-passed text of H.R. 2347 that have no
recommended supporting agency yet. Each has its id, section, the action, its kind, the agencies the text names
to lead it (`lead`) and in support (`named_support`). The section text is in
`data/research/topics/agencies-2026-12-01/text/<section>.txt`. Agency keys are the keys of
`data/agency_registry.json` (use only those keys; `acting_agency`, `lead_agency` and `all_agencies` are
placeholders, never recommend them).

For each action, recommend the agencies the text does NOT name that an implementer should bring in to
support it: 0 to 3, most useful first, each with one plain sentence on what that agency would contribute,
grounded in what it does today under current law. Do not repeat an agency in `lead` or `named_support`.
An empty list is a fine answer when no other agency has real work to do; give a one-sentence `none_why`.

If you recommend DOE or a DOE bureau (`doe`, `eia`, `pmas`, `bpa`, `wapa`, `swpa`, `sepa`), also give
`doe_lead_office` and optional `doe_support_offices`, chosen only from this list (names on DOE's
November 20, 2025 organization chart or energy.gov):
Office of Electricity; Office of NEPA Policy and Compliance; Office of Energy Dominance Financing;
Office of Nuclear Energy; Office of Environment, Health, Safety and Security; Office of Critical Minerals and
Energy Innovation; Office of Environmental Management; Office of the Under Secretary of Energy;
Energy Information Administration; Bonneville Power Administration; Western Area Power Administration;
Southwestern Power Administration; Southeastern Power Administration.

Write `recommend.json` in this folder, incrementally (rewrite the file after every 20 actions):

```
{"actions": {"<id>": {"supporting": [{"agency": "<key>", "why": "<sentence>"}],
                      "none_why": "<sentence, only when supporting is empty>",
                      "doe_lead_office": "<only when DOE recommended>", "doe_support_offices": []}}}
```

Rules: neutral, plain sentences; no "would likely" stacking; no claims about what the bill does beyond its text.
Cover every id in todo.json.
