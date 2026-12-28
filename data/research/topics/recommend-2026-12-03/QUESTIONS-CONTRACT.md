# Key action and open questions (2026-12-03)

Input: `q-todo-1.json` or `q-todo-2.json` in this folder. Each row is one action the Senate-passed text of
H.R. 2347 gives a federal agency: id, section, the action as already written, kind, deadline wording, the
agencies the text names (lead, named support), recommended supporting agencies, and `doe_office` (present
when DOE has a part, as lead, named support or recommended support). Section text:
`data/research/topics/agencies-2026-12-01/text/<section>.txt`. Agency keys: `data/agency_registry.json`.

For every row write:

1. `key_action`: the action in 3 to 8 words, verb first, no period. Examples: "Appoint agency permitting
   officers", "Study transmission congestion every 3 years", "Issue final interconnection rule".
2. `open_questions`: 0 to 3 questions an implementing official would need answered that the text leaves
   open. Each a single question ending in "?", at most 25 words, specific to this provision. Good sources:
   an undefined or new term, who decides or who pays, how it interacts with an existing rule or program, an
   unclear start of a clock, no money appropriated, overlap with another agency. Read the section text
   before writing; only ask what the text really leaves open.
   - Where `doe_office` is present, give priority to the questions DOE would face (its role, which office,
     funding, its existing programs or rules), at least one when DOE has real work.
   - An empty list is right when the text is clear and complete (many standing rules and plain deadlines).
   - Neutral: ask, never argue or predict; no "should Congress", no judgment of the policy.

Write `questions-1.json` or `questions-2.json` (matching your input) in this folder, rewriting it after
every 40 rows:

```
{"actions": {"<id>": {"key_action": "...", "open_questions": ["...?"]}}}
```

Cover every id in your input file.
