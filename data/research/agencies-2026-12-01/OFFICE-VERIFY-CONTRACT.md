# Verify office names (2026-12-02)

The user reports that many "likely office" names on the site are fake. For each entry in your input file
({office, agency}), find an official page of that agency (its own .gov site, an official org chart, the
Federal Register, a statute, or the agency's budget justification) that names the office or unit, and copy a
sentence or heading from the fetched page that contains the name.

Output `office-sources-<n>.json` (n = your input file's number): a list of
{"office": "exact input name", "agency": "...", "verified": true|false,
 "official_name": "the name as the page prints it (only when it differs, e.g. a fuller name)",
 "url": "page you fetched", "quote": "verbatim text from that page containing the name",
 "note": "one short line: renamed, merged, abolished, a description rather than an office, etc."}

Rules:
- verified=true only when a fetched official page names this office (or the same unit under a fuller form of
  the name). Search-result snippets do not count. News articles do not count, except that a reorganization
  reported in the agency's own release counts.
- An entry that is a description, not an office name ("NEPA and permitting staff", "Conservation programs
  staff", "regional offices"), is verified=false unless the agency names a unit by that name; say so in note.
- Two searches with nothing official: verified=false with a note. Do not guess or pad.
- Write the file after every entry (read, append, write) so nothing is lost.
- Final message: path, counts verified/unverified, and the unverified list.
