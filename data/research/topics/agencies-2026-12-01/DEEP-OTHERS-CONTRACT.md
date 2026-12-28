# Closer reading: every other agency the text names (2026-12-02)

Same task, method, rules and output shape as DEEP-CONTRACT.md (read it first; deep.json is the worked
example for DOE, FERC and Interior). Differences:

- Your agencies are listed in your prompt. Bureaus roll up to their parent per data/agency_registry.json
  (`usace` -> `dod`, `usfs` -> `usda`, `noaa` and `nmfs` -> `doc`, `irs` -> `treasury`, `faa` and `phmsa` -> `dot`).
- Cover every action where one of your agencies (or a bureau of it) is lead or support, and every action where
  it is an equity with a concrete stake. For an agency with only one or two offices that could act (GAO, NFWF,
  the Permitting Council), say so plainly in one short overview and list the one office; do not invent depth.
- Real offices only, under their current names (check a current org chart with WebSearch/WebFetch when unsure;
  at most ~10 fetches). Examples to consider: EPA Office of Water (Office of Wastewater Management, Office of
  Science and Technology), Office of Air and Radiation, Office of Land and Emergency Management (brownfields),
  Office of General Counsel, Office of Federal Activities (NEPA review); Army Corps Headquarters Regulatory
  Program, ASA(CW), district regulatory offices; Forest Service Lands and Realty Management, Ecosystem
  Management Coordination; NOAA Fisheries Office of Protected Resources, Office of Habitat Conservation, NOAA
  Office of National Marine Sanctuaries; NRC Office of Nuclear Reactor Regulation, Office of Nuclear Material
  Safety and Safeguards, Atomic Safety and Licensing Board Panel, Office of the Chief Human Capital Officer;
  CEQ's NEPA office and General Counsel; the Permitting Council's Executive Director's office; ACHP Office of
  Federal Agency Programs; OMB Office of Information and Regulatory Affairs, Resource Management Offices;
  OPM; GSA Technology Transformation Services; Treasury Bureau of the Fiscal Service (Judgment Fund), IRS;
  DOJ Environment and Natural Resources Division; DOT Infrastructure Permitting Improvement Center.
- `corrections` as before, for any lead/support/equity on your agencies that the text or current practice
  contradicts.

Write `data/research/topics/agencies-2026-12-01/<your file>` (named in your prompt) incrementally, one agency at a time,
reading it first so a rerun resumes. Check with Python that every action id exists in data/agencies.json and
that action_offices covers every action where your agencies are lead or support.
