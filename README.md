# Clinical Pathway Audit

Survey-readiness audit app for Jericho Care Group. Clinical coaches and Administrators audit any of the nine
buildings against the CMS Long-Term Care Survey Process (LTCSP) Critical Element pathways, and a dashboard
shows results across buildings.

- `index.html` — the whole app (sign in, audit, finished audit, dashboard).
- `pathways.js` — 42 CMS pathways (CMS-20052 to CMS-20140), built from the CMS Word forms by
  `tools/build_pathways.py`. Wording is CMS text, unedited. Critical element keys (`c1`, `c2`, ...) are stored
  in audit data: never renumber.
- Data: Supabase table `pathway_audits`, reached only through PIN-checked functions
  (`pathway_audit_list`, `pathway_audit_save`, `pathway_audit_delete_draft`). The audit PIN is set in the app
  with the leadership PIN.
- Privacy: the app stores a room-bed and a 4-letter resident name code only. The code is made in the browser;
  the typed name is never stored or sent. No names, birth dates, record numbers or diagnoses.
- A "No" answer is a possible F-tag to look into, not a citation.
