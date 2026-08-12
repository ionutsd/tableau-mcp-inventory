# Tableau Query Agent — Demo Session

Ran with:
```bash
python tableau_query_agent.py --query "list all workbooks" --query "find workbooks by owner tableau admin" --query "show data source usage stats"
```

Reads [workbook-inventory.json](./workbook-inventory.json) fresh on every query, and
[field-lineage.json](./field-lineage.json) (if present) for data-source questions.

## 1. List all workbooks

```
> list all workbooks
Found 2 workbook(s):

- World Indicators  (project: Samples, owner: Tableau System Account, views: 8)
- Superstore  (project: Samples, owner: Tableau System Account, views: 9)
```

## 2. Find workbooks by owner ("tableau admin")

```
> find workbooks by owner tableau admin
No workbooks found with owner matching 'tableau admin'.
```

**Note:** this is a correct, non-fabricated result — not a bug. The actual owner recorded on
both workbooks is **"Tableau System Account"**, not "tableau admin". The substring match
(`"tableau admin" in "tableau system account"`) legitimately fails. To see a match, try:

```
> find workbooks by owner tableau
2 workbook(s) owned by 'tableau':

- World Indicators (last modified 2026-08-11T11:23:02.844Z)
- Superstore (last modified 2026-08-11T11:23:00.597Z)
```

## 3. Show data source usage stats

```
> show data source usage stats
Data source usage:
- Superstore Datasource: used by 1 workbook(s)

Workbook(s) with no confirmed/published data source:
- World Indicators
```

This pulls from `field-lineage.json`, since `workbook-inventory.json` alone marks
`dataSourcesUsed` as `not_available_via_mcp`. World Indicators has no published data source
(its data is embedded in the workbook), so it correctly shows up as unlinked rather than being
guessed at.

## Other supported questions

```
what views are in Superstore?
show me workbooks modified in last 7 days
which workbooks use Sales data source?
help
```

## Filename note

The agent reads `./workbook-inventory.json` — the export created earlier in this project.
No file named `tableau-inventory.json` exists in this directory; if you meant a different file,
let me know and I'll point the agent at it (`INVENTORY_PATH` in
[tableau_query_agent.py](./tableau_query_agent.py)).
