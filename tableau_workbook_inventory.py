"""
Exports a full workbook inventory from a Tableau Cloud site via the REST API
and Metadata (GraphQL) API. Writes ./workbook-inventory.json and
./workbook-inventory.csv.

Credentials are read from environment variables, falling back to the
tableau server block in ./.mcp.json if present (so it reuses what's already
configured for Claude Code's MCP connection):
    SERVER     e.g. https://10ax.online.tableau.com
    SITE_NAME  the site's content URL, e.g. AI_Projects
    PAT_NAME   personal access token name
    PAT_VALUE  personal access token secret

Usage:
    pip install requests
    python tableau_workbook_inventory.py
"""

import csv
import json
import os
import sys
from pathlib import Path

import requests

OUTPUT_JSON = Path("./workbook-inventory.json")
OUTPUT_CSV = Path("./workbook-inventory.csv")
MCP_CONFIG = Path("./.mcp.json")


def load_credentials():
    creds = {
        "SERVER": os.environ.get("SERVER"),
        "SITE_NAME": os.environ.get("SITE_NAME"),
        "PAT_NAME": os.environ.get("PAT_NAME"),
        "PAT_VALUE": os.environ.get("PAT_VALUE"),
    }
    if all(creds.values()):
        return creds

    if MCP_CONFIG.exists():
        config = json.loads(MCP_CONFIG.read_text())
        env = config.get("mcpServers", {}).get("tableau", {}).get("env", {})
        for key in creds:
            creds[key] = creds[key] or env.get(key)

    missing = [k for k, v in creds.items() if not v]
    if missing:
        sys.exit(f"Missing Tableau credentials: {', '.join(missing)}")
    return creds


class TableauClient:
    def __init__(self, server, site_content_url, pat_name, pat_value):
        self.server = server.rstrip("/")
        self.site_content_url = site_content_url
        self.pat_name = pat_name
        self.pat_value = pat_value
        self.api_version = self._discover_api_version()
        self.token = None
        self.site_id = None

    def _discover_api_version(self):
        resp = requests.get(f"{self.server}/api/2.4/serverInfo")
        resp.raise_for_status()
        return resp.json()["serverInfo"]["restApiVersion"]

    def _url(self, path):
        return f"{self.server}/api/{self.api_version}/{path}"

    def sign_in(self):
        body = {
            "credentials": {
                "personalAccessTokenName": self.pat_name,
                "personalAccessTokenSecret": self.pat_value,
                "site": {"contentUrl": self.site_content_url},
            }
        }
        resp = requests.post(self._url("auth/signin"), json=body)
        resp.raise_for_status()
        creds = resp.json()["credentials"]
        self.token = creds["token"]
        self.site_id = creds["site"]["id"]

    def sign_out(self):
        if self.token:
            requests.post(self._url("auth/signout"), headers=self._headers())

    def _headers(self):
        return {"X-Tableau-Auth": self.token}

    def list_workbooks(self):
        workbooks = []
        page_number = 1
        page_size = 100
        while True:
            resp = requests.get(
                self._url(f"sites/{self.site_id}/workbooks"),
                headers=self._headers(),
                params={"pageSize": page_size, "pageNumber": page_number},
            )
            resp.raise_for_status()
            data = resp.json()
            batch = data.get("workbooks", {}).get("workbook", [])
            workbooks.extend(batch)
            total = int(data["pagination"]["totalAvailable"])
            if page_number * page_size >= total:
                break
            page_number += 1
        return workbooks

    def get_user_name(self, user_id, cache={}):
        if user_id not in cache:
            resp = requests.get(
                self._url(f"sites/{self.site_id}/users/{user_id}"),
                headers=self._headers(),
            )
            resp.raise_for_status()
            cache[user_id] = resp.json()["user"]["name"]
        return cache[user_id]

    def get_view_count(self, workbook_id):
        resp = requests.get(
            self._url(f"sites/{self.site_id}/workbooks/{workbook_id}/views"),
            headers=self._headers(),
        )
        resp.raise_for_status()
        views = resp.json().get("views", {}).get("view", [])
        return len(views)

    def get_datasource_names(self, workbook_luid):
        query = """
        query WorkbookDatasources($luid: String!) {
          workbooks(filter: {luid: $luid}) {
            upstreamDatasources { name }
          }
        }
        """
        resp = requests.post(
            f"{self.server}/api/metadata/graphql",
            headers={**self._headers(), "Content-Type": "application/json"},
            json={"query": query, "variables": {"luid": workbook_luid}},
        )
        resp.raise_for_status()
        result = resp.json()["data"]["workbooks"]
        if not result:
            return []
        return [ds["name"] for ds in result[0]["upstreamDatasources"]]


def build_inventory(client):
    records = []
    for wb in client.list_workbooks():
        owner_id = wb.get("owner", {}).get("id")
        records.append(
            {
                "id": wb["id"],
                "name": wb["name"],
                "project": wb.get("project", {}).get("name", ""),
                "owner": client.get_user_name(owner_id) if owner_id else "",
                "lastModified": wb.get("updatedAt", ""),
                "viewCount": client.get_view_count(wb["id"]),
                "dataSourcesUsed": ", ".join(client.get_datasource_names(wb["id"])),
                "description": wb.get("description", ""),
                "webpageUrl": wb.get("webpageUrl", ""),
            }
        )
    return records


def export(records):
    OUTPUT_JSON.write_text(json.dumps({"totalWorkbooks": len(records), "workbooks": records}, indent=2))

    with OUTPUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0].keys()) if records else [])
        writer.writeheader()
        writer.writerows(records)


def main():
    creds = load_credentials()
    client = TableauClient(creds["SERVER"], creds["SITE_NAME"], creds["PAT_NAME"], creds["PAT_VALUE"])
    client.sign_in()
    try:
        records = build_inventory(client)
        export(records)
        print(f"Exported {len(records)} workbooks to {OUTPUT_JSON} and {OUTPUT_CSV}")
    finally:
        client.sign_out()


if __name__ == "__main__":
    main()
