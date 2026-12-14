# Handoff, 2026-12-13 (redesign research and plan)

Branch `jam/hungry-tereshkova-fc4886`. Nothing pushed, no pull request open.

## Done

- Five Sonnet research runs, files in `data/research/redesign-2026-12-13/` (federal_cross_agency, federal_agency_systems, state_local, tools_survey, design_references).
- `docs/redesign-plan.md`: findings, site map, architecture options, data model, scripts, order of work, four decisions the user has not made yet.
- `docs/agent-runs.md`: one row for the research runs.
- `make check` green on 2026-12-13. No site code or data file changed.

## Not done

- The user has not approved the plan or answered its four decisions (architecture, first-release scope, API keys, pull requests).
- Two checks the plan lists before any clock is shown: the law's applicability clause for the section 1106 limits, and how many Dashboard projects carry target dates.
- Research entries marked `unverified` are leads only.

## Next

Start a fresh session, read `docs/redesign-plan.md`, get the user's answers, then phase 0 (design direction, Fable) or phase 1 (project data, Opus). First command of phase 1:

    curl -sG "https://data.permits.performance.gov/resource/mcm3-xbid.json" --data-urlencode '$select=project_field_project_status,count(distinct project_id)' --data-urlencode '$group=project_field_project_status'
