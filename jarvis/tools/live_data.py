"""Read-only live data tools: RSS news, FX exchange rates, and crypto prices (free, no API keys)."""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from urllib.parse import quote

import requests

from jarvis.tools.permissions import validate_https_url


def _clean_text(raw: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", raw or ""))).strip()


def get_live_news(query: str = "India", *, max_items: int = 5, timeout: int = 8) -> str:
    """Fetch top live news headlines from Google News RSS (read-only, no API key)."""
    topic = query.strip() or "India"
    url = validate_https_url(
        f"https://news.google.com/rss/search?q={quote(topic)}&hl=en-IN&gl=IN&ceid=IN:en"
    )
    resp = requests.get(url, headers={"User-Agent": "JARVIS-AI-Assistant/4.0"}, timeout=timeout)
    resp.raise_for_status()
    root = ET.fromstring(resp.content)
    items = root.findall("./channel/item")[: max(1, min(max_items, 8))]
    if not items:
        return f"No live news headlines found for '{topic}'."
    lines = [f"Top live news for {topic} (Google News RSS):"]
    for idx, item in enumerate(items, start=1):
        title = _clean_text(item.findtext("title") or "")
        source = _clean_text(item.findtext("source") or "")
        if not title:
            continue
        suffix = f" ({source})" if source and source not in title else ""
        lines.append(f"{idx}. {title}{suffix}")
    return "\n".join(lines)


def get_exchange_rate(base: str = "USD", target: str = "INR", *, timeout: int = 8) -> str:
    """Fetch live currency exchange rate via open.er-api.com (free, no API key)."""
    b = re.sub(r"[^A-Za-z]", "", base).upper()[:3] or "USD"
    t = re.sub(r"[^A-Za-z]", "", target).upper()[:3] or "INR"
    url = validate_https_url(f"https://open.er-api.com/v6/latest/{b}")
    resp = requests.get(url, headers={"User-Agent": "JARVIS-AI-Assistant/4.0"}, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()
    rates = data.get("rates") or {}
    if t not in rates:
        return f"Exchange rate for {b} -> {t} is not available."
    rate = float(rates[t])
    updated = str(data.get("time_last_update_utc") or "latest")
    return f"1 {b} = {rate:.2f} {t} (open.er-api.com, {updated})"


def get_crypto_price(coin: str = "bitcoin", currency: str = "inr", *, timeout: int = 8) -> str:
    """Fetch live crypto price via CoinGecko public API (free, no API key)."""
    aliases = {"btc": "bitcoin", "eth": "ethereum", "sol": "solana", "doge": "dogecoin"}
    raw = re.sub(r"[^a-z0-9-]", "", coin.strip().lower()) or "bitcoin"
    coin_id = aliases.get(raw, raw)
    vs = re.sub(r"[^a-z]", "", currency.strip().lower())[:3] or "inr"
    url = validate_https_url(
        f"https://api.coingecko.com/api/v3/simple/price?ids={quote(coin_id)}&vs_currencies={quote(vs)}"
    )
    resp = requests.get(url, headers={"User-Agent": "JARVIS-AI-Assistant/4.0"}, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()
    price = (data.get(coin_id) or {}).get(vs)
    if price is None:
        return f"Live price for '{coin_id}' in {vs.upper()} is not available."
    symbol = "₹" if vs == "inr" else "$" if vs == "usd" else f"{vs.upper()} "
    return f"{coin_id.capitalize()} live price: {symbol}{price:,.2f} (CoinGecko)"
