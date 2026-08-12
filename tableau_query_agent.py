"""
Interactive CLI query agent over a Tableau workbook inventory.

Reads ./workbook-inventory.json fresh on every single query (and, if present,
./field-lineage.json for data-source detail) -- so edits to those files show
up immediately without restarting the agent. This tool makes no network or
Tableau API calls; it only answers questions about whatever was last
exported by tableau_workbook_inventory.py.

Usage:
    python tableau_query_agent.py                    interactive REPL
    python tableau_query_agent.py --query "..."       one-shot (repeatable)
"""

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

INVENTORY_PATH = Path("./workbook-inventory.json")
LINEAGE_PATH = Path("./field-lineage.json")


def load_inventory():
    if not INVENTORY_PATH.exists():
        raise SystemExit(f"{INVENTORY_PATH} not found. Run tableau_workbook_inventory.py first.")
    return json.loads(INVENTORY_PATH.read_text())["workbooks"]


def load_lineage():
    if not LINEAGE_PATH.exists():
        return None
    return json.loads(LINEAGE_PATH.read_text())["workbooks"]


def parse_datetime(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


# --- query handlers -------------------------------------------------------

def list_all_workbooks(_match):
    workbooks = load_inventory()
    lines = [f"Found {len(workbooks)} workbook(s):", ""]
    for wb in workbooks:
        lines.append(f"- {wb['name']}  (project: {wb['project']}, owner: {wb['owner']}, views: {wb['viewCount']})")
    return "\n".join(lines)


def find_by_owner(match):
    owner_query = match.group("owner").strip()
    workbooks = load_inventory()
    matches = [wb for wb in workbooks if owner_query.lower() in wb["owner"].lower()]
    if not matches:
        return f"No workbooks found with owner matching '{owner_query}'."
    lines = [f"{len(matches)} workbook(s) owned by '{owner_query}':", ""]
    for wb in matches:
        lines.append(f"- {wb['name']} (last modified {wb['lastModified']})")
    return "\n".join(lines)


def views_in_workbook(match):
    name_query = match.group("name").strip()
    workbooks = load_inventory()
    matches = [wb for wb in workbooks if name_query.lower() in wb["name"].lower()]
    if not matches:
        return f"No workbook found matching '{name_query}'."
    lines = []
    for wb in matches:
        lines.append(f"{wb['name']} has {wb['viewCount']} view(s):")
        lines.extend(f"  - {v}" for v in wb["views"])
    return "\n".join(lines)


def modified_recently(match):
    days = int(match.group("days"))
    workbooks = load_inventory()
    cutoff = datetime.now(timezone.utc).timestamp() - days * 86400
    matches = [wb for wb in workbooks if parse_datetime(wb["lastModified"]).timestamp() >= cutoff]
    if not matches:
        return f"No workbooks modified in the last {days} day(s)."
    lines = [f"{len(matches)} workbook(s) modified in the last {days} day(s):", ""]
    for wb in matches:
        lines.append(f"- {wb['name']} (modified {wb['lastModified']})")
    return "\n".join(lines)


def workbooks_using_datasource(match):
    ds_query = match.group("ds").strip()
    workbooks = load_inventory()
    lineage = load_lineage()

    matches = []
    for wb in workbooks:
        raw = wb.get("dataSourcesUsed", "")
        if isinstance(raw, str) and raw != "not_available_via_mcp" and ds_query.lower() in raw.lower():
            matches.append(wb["name"])

    if lineage:
        for wb in lineage:
            for ds in wb.get("dataSources", []):
                if ds_query.lower() in ds["name"].lower() and wb["name"] not in matches:
                    matches.append(wb["name"])

    if not matches:
        return (
            f"No workbooks confirmed using a data source matching '{ds_query}'.\n"
            f"(workbook-inventory.json marks dataSourcesUsed as not_available_via_mcp; "
            f"this answer is drawn from field-lineage.json where present.)"
        )
    return f"Workbook(s) using a data source matching '{ds_query}':\n\n" + "\n".join(f"- {m}" for m in matches)


def datasource_usage_stats(_match):
    lineage = load_lineage()
    if not lineage:
        return (
            "field-lineage.json not found alongside workbook-inventory.json -- "
            "data source usage stats require it."
        )
    counts = {}
    unlinked = []
    for wb in lineage:
        sources = wb.get("dataSources", [])
        if not sources:
            unlinked.append(wb["name"])
        for ds in sources:
            counts[ds["name"]] = counts.get(ds["name"], 0) + 1

    lines = ["Data source usage:"]
    if counts:
        for name, count in sorted(counts.items(), key=lambda kv: -kv[1]):
            lines.append(f"- {name}: used by {count} workbook(s)")
    else:
        lines.append("- (none confirmed)")
    if unlinked:
        lines.append("")
        lines.append("Workbook(s) with no confirmed/published data source:")
        lines.extend(f"- {name}" for name in unlinked)
    return "\n".join(lines)


def help_text(_match=None):
    return (
        "Try questions like:\n"
        "  - list all workbooks\n"
        "  - find workbooks by owner <name>\n"
        "  - what views are in <workbook>\n"
        "  - show workbooks modified in last <N> days\n"
        "  - which workbooks use <name> data source\n"
        "  - show data source usage stats\n"
        "  - help / exit"
    )


ROUTES = [
    (re.compile(r"^\s*(list|show)\s+(all\s+)?workbooks\s*$", re.I), list_all_workbooks),
    (re.compile(r"(find\s+|show\s+)?workbooks?\s+by\s+owner\s+[\"']?(?P<owner>.+?)[\"']?\s*$", re.I), find_by_owner),
    (re.compile(r"(what\s+)?views?\s+(are\s+)?in\s+[\"']?(?P<name>.+?)[\"']?\s*\??\s*$", re.I), views_in_workbook),
    (re.compile(r"(show\s+)?(me\s+)?workbooks?\s+modified\s+in\s+(the\s+)?last\s+(?P<days>\d+)\s+days?\s*$", re.I), modified_recently),
    (re.compile(r"which\s+workbooks?\s+use\s+[\"']?(?P<ds>.+?)[\"']?\s+data\s*source\s*\??\s*$", re.I), workbooks_using_datasource),
    (re.compile(r"(show\s+)?data\s*source\s+usage\s+stats?\s*\??\s*$", re.I), datasource_usage_stats),
    (re.compile(r"^\s*help\s*$", re.I), help_text),
]


def answer(question: str) -> str:
    for pattern, handler in ROUTES:
        match = pattern.match(question.strip())
        if match:
            return handler(match)
    return f"Sorry, I didn't understand that.\n\n{help_text()}"


def repl():
    print("Tableau inventory query agent. Type 'help' for examples, 'exit' to quit.")
    while True:
        try:
            question = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if question.lower() in ("exit", "quit"):
            break
        if not question:
            continue
        print(answer(question))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", action="append", default=None, help="Run one question non-interactively (repeatable).")
    args = parser.parse_args()

    if args.query:
        for q in args.query:
            print(f"> {q}")
            print(answer(q))
            print()
    else:
        repl()


if __name__ == "__main__":
    main()
