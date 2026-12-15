# Browser queries — explicit user request only

This optional path applies when the user explicitly asks for browser search or download. The default script path and credential stopping condition are in SKILL.md.

- Read a user-designated credential clipboard before browser paste actions, which can overwrite it.
- Confirm the selected stream, complete query text, and time range before searching. Code-editor `fill` may append to existing text; use select-all and replacement, then inspect the actual editor value.
- Freeze relative time to absolute start/end before comparing totals, error-code counts, or samples.
- For more than 5,000 logs, the observed console offers background JSON download. Verify the completed task count, downloaded row count, and exact post-filter before claiming coverage. Download links are temporary secrets and stay out of reports.
