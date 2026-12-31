"""Tests for Step 2: Live News RSS, FX exchange rate, and Crypto price tools."""

from unittest.mock import MagicMock, patch

from jarvis.tools.builtins import parse_direct_command
from jarvis.tools.live_data import get_crypto_price, get_exchange_rate, get_live_news


def test_parse_live_data_commands():
    assert parse_direct_command("aaj ki news batao") == ("get_live_news", {"query": "India"})
    assert parse_direct_command("latest news about AI") == ("get_live_news", {"query": "AI"})
    assert parse_direct_command("dollar rate kitna hai") == ("get_exchange_rate", {"base": "USD", "target": "INR"})
    assert parse_direct_command("euro to inr") == ("get_exchange_rate", {"base": "EUR", "target": "INR"})
    assert parse_direct_command("bitcoin price kitna hai") == ("get_crypto_price", {"coin": "bitcoin", "currency": "inr"})
    assert parse_direct_command("btc price in usd") == ("get_crypto_price", {"coin": "btc", "currency": "usd"})


def test_get_live_news_parses_rss():
    rss = b"""<rss><channel>
      <item><title>India economy grows - Reuters</title><source>Reuters</source></item>
      <item><title>ISRO launch succeeds</title><source>PTI</source></item>
    </channel></rss>"""
    mock_resp = MagicMock(content=rss)
    mock_resp.raise_for_status.return_value = None
    with patch("jarvis.tools.live_data.requests.get", return_value=mock_resp):
        out = get_live_news("India", max_items=2)
    assert "India economy grows - Reuters" in out
    assert "ISRO launch succeeds (PTI)" in out


def test_get_exchange_rate_and_crypto_price():
    fx_resp = MagicMock()
    fx_resp.raise_for_status.return_value = None
    fx_resp.json.return_value = {"rates": {"INR": 85.42}, "time_last_update_utc": "2026-12-31"}
    with patch("jarvis.tools.live_data.requests.get", return_value=fx_resp):
        assert "1 USD = 85.42 INR" in get_exchange_rate("USD", "INR")

    crypto_resp = MagicMock()
    crypto_resp.raise_for_status.return_value = None
    crypto_resp.json.return_value = {"bitcoin": {"inr": 8100000}}
    with patch("jarvis.tools.live_data.requests.get", return_value=crypto_resp):
        out = get_crypto_price("btc", "inr")
        assert "Bitcoin live price: ₹8,100,000.00" in out
