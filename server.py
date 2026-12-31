"""News and stock tools for an AIPI agent (an MCP server using SSE)."""
import os
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("news-and-stocks", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))

FINNHUB = "https://finnhub.io/api/v1"


async def finnhub(path, params):
    key = os.environ.get("FINNHUB_API_KEY", "").strip()
    if not key:
        raise ValueError("The FINNHUB_API_KEY setting is missing on the server.")
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(FINNHUB + path, params=params, headers={"X-Finnhub-Token": key})
        response.raise_for_status()
        return response.json()


@mcp.tool()
async def get_stock_price(symbol: str) -> str:
    """Get the latest price of a US stock or ETF. Use the ticker symbol, such as AAPL for Apple."""
    symbol = symbol.upper().strip()
    data = await finnhub("/quote", {"symbol": symbol})
    if not data.get("c"):
        return f"No price found for {symbol}."
    when = datetime.fromtimestamp(data["t"], timezone.utc).strftime("%b %d at %H:%M UTC")
    change = data.get("dp") or 0
    return f"{symbol}: {data['c']:.2f} dollars, {change:+.2f}% from the previous close, as of {when}."


@mcp.tool()
async def get_market_news() -> str:
    """Get the latest stock market and business headlines."""
    items = await finnhub("/news", {"category": "general"})
    lines = [f"{item['headline']} ({item['source']})" for item in items[:5]]
    return "\n".join(lines) or "No market news found."


@mcp.tool()
async def get_political_news(topic: str = "US politics") -> str:
    """Get recent political news headlines, optionally about a specific topic."""
    params = {"q": f"{topic} when:1d", "hl": "en-US", "gl": "US", "ceid": "US:en"}
    async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
        response = await client.get("https://news.google.com/rss/search", params=params)
        response.raise_for_status()
    items = ET.fromstring(response.content).findall("./channel/item")[:25]
    # Put the newest stories first
    items.sort(key=lambda i: parse_date(i.findtext("pubDate")), reverse=True)
    lines = [f"{i.findtext('title')} [{i.findtext('pubDate')}]" for i in items[:5]]
    return "\n".join(lines) or f"No recent news found about {topic}."


def parse_date(text):
    try:
        return datetime.strptime(text, "%a, %d %b %Y %H:%M:%S %Z")
    except (TypeError, ValueError):
        return datetime.min


if __name__ == "__main__":
    mcp.run(transport="sse")
