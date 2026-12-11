"""Run: python test_server.py  (checks the tools on the live CSV)."""
import asyncio

from fastmcp import Client

from server import mcp

SEARCHES = [
    {"query": "data new york"},
    {"query": "cyber"},
    {"query": "cybersécurité"},
    {"country": "Allemagne"},
    {"country": "USA", "category": "IA"},
    {"country": "Etats-Unis"},
    {"city": "Lisbon"},
    {"city": "Munich"},
    {"city": "NYC"},
    {"category": "finance", "country": "Luxembourg"},
    {"query": "marketing luxe"},
    {"query": "cybersecurity"},
    {"query": "finance suisse"},
    {"query": "united states supply chain"},
    {"query": "supply chain mexique"},
    {"query": "IA canada"},
    {"company": "credit agricole", "city": "Tokyo"},
    {"query": "numberly"},
    {"country": "Atlantis"},
]


async def main():
    async with Client(mcp) as client:
        tools = [t.name for t in await client.list_tools()]
        print("tools:", tools)
        print("stats:", (await client.call_tool("stats", {})).data)
        countries = (await client.call_tool("list_countries", {})).data
        print("countries:", ", ".join(f"{c['country']} {c['offers']}" for c in countries[:12]), "...")
        categories = (await client.call_tool("list_categories", {})).data
        print("categories:", ", ".join(f"{c['category']} {c['offers']}" for c in categories))
        for args in SEARCHES:
            r = (await client.call_tool("search_offers", {**args, "limit": 3})).data
            if "error" in r:
                print(f"\n{args} -> {r['error']}")
                continue
            print(f"\n{args} -> {r['total']} offers")
            if r.get("note"):
                print("   " + r["note"])
            for o in r["offers"] or r.get("closest_matches", []):
                print(f"   {o['company']} | {o['title'][:60]} | {o['location']} | {o['date']}")
        latest = (await client.call_tool("latest_offers", {"limit": 3})).data
        print("\nlatest:", [(o["date"], o["company"]) for o in latest])


asyncio.run(main())
