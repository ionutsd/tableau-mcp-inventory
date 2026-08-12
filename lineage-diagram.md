# Tableau Content Lineage — AI_Projects site

Generated from [workbook-inventory.json](./workbook-inventory.json) and [field-lineage.json](./field-lineage.json).

> **Caveat:** the Superstore Datasource -> Superstore workbook link is inferred (same name, only
> published datasource on the site) — the connected MCP toolset has no workbook-connections
> endpoint to confirm it directly. The World Indicators workbook has no published datasource, so
> it has no data-source node below; its data is embedded in the workbook itself.

## Diagram

```mermaid
flowchart LR
    SDS["Superstore Datasource\n(published)\nOrders + People + Returns\ncalc: Profit Ratio"]

    subgraph SWB["Workbook: Superstore"]
        S1[Overview]
        S2[Product]
        S3[Customers]
        S4[Shipping]
        S5[Performance]
        S6[Commission Model]
        S7[Order Details]
        S8[Forecast]
        S9[What If Forecast]
    end

    subgraph WWB["Workbook: World Indicators"]
        W1[Population]
        W2[Health Indicators]
        W3[Care Spend]
        W4[Technology]
        W5[Economy]
        W6[Tourism]
        W7[Business]
        W8[Global Indicators]
    end

    WDS["(embedded extract,\nnot published)"]

    SDS -.->|inferred| SWB
    SWB --> S1
    SWB --> S2
    SWB --> S3
    SWB --> S4
    SWB --> S5
    SWB --> S6
    SWB --> S7
    SWB --> S8
    SWB --> S9

    WDS -->|embedded in workbook| WWB
    WWB --> W1
    WWB --> W2
    WWB --> W3
    WWB --> W4
    WWB --> W5
    WWB --> W6
    WWB --> W7
    WWB --> W8
```

## Text-based tree (fallback)

```
Superstore Datasource (published, 1 calc field: Profit Ratio)
  └── [inferred link] Workbook: Superstore
        ├── View: Overview
        ├── View: Product
        ├── View: Customers
        ├── View: Shipping
        ├── View: Performance
        ├── View: Commission Model
        ├── View: Order Details
        ├── View: Forecast
        └── View: What If Forecast

(embedded extract, not published)
  └── Workbook: World Indicators
        ├── View: Population
        ├── View: Health Indicators
        ├── View: Care Spend
        ├── View: Technology
        ├── View: Economy
        ├── View: Tourism
        ├── View: Business
        └── View: Global Indicators
```

## What's not represented here

- **Filters** applied per-sheet: not exposed by any connected MCP tool. These live in the
  workbook's `.twb`/`.twbx` XML, which requires downloading the workbook file directly — no
  MCP tool in this session does that.
- **Calculated fields for World Indicators**: unreachable because its data source isn't
  published (`get-datasource-metadata` only works on published datasources).
- **Confirmed workbook -> datasource bindings**: the REST API's "query workbook connections"
  capability isn't exposed by the connected MCP tools, so the Superstore link above is a
  same-name inference, not a verified connection.
