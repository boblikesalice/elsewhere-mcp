# elsewhere-mcp

A read-only MCP server to search the VIE job offers collected by Elsewhere, my job monitoring tool.
It reads the public CSV of [Elsewhere-dashboard](https://github.com/boblikesalice/Elsewhere-dashboard)
(refreshed every 2 hours) and works out each offer's country and job category.

## Try it

Add this address in Claude as a custom web connector:

    https://YOUR-SERVER-NAME.fastmcp.app/mcp

Then ask, in English or French:

- *What AI or data VIE offers are open in New York?*
- *Show me cybersecurity offers in Europe*
- *Quelles offres en finance au Luxembourg ?*
- *Which countries have the most offers?*

## Tools

| Tool | What it does |
|---|---|
| `search_offers` | Free text plus optional country, city, category and company filters |
| `list_countries` | Countries with their number of offers |
| `list_cities` | Cities, optionally for one country |
| `list_categories` | Job categories (Cybersecurity, AI & Data, Finance...) |
| `latest_offers` | Newest offers |
| `stats` | Totals and data freshness |

Country and city names work in English or French (Germany / Allemagne, Lisbon / Lisbonne, NYC).
Categories come from keywords in the job title, so they are a best guess.

## Run the tests locally (Python 3.10+)

    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    python test_server.py

## Skill

`.claude/skills/rank-offers` tells Claude Code how to score and rank offers for a profile.

Built with Claude.
