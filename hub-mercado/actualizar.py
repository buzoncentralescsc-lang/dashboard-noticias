import json, math, datetime as dt
from pathlib import Path
from zoneinfo import ZoneInfo
import yfinance as yf
import feedparser
import requests

path = Path("hub-mercado/datos.json")
try:
    old = json.loads(path.read_text())
except (OSError, ValueError):
    old = {}
quotes = {r["ticker"]:r for r in old.get("market", [])}
news = {r["url"]:r for r in old.get("news", [])}
errors = []
now = dt.datetime.now(dt.timezone.utc)
for ticker in ["ACWI","SPY","AGG","IAU","USD/MXN"]:
    try:
        symbol = "MXN=X" if ticker == "USD/MXN" else ticker
        h = yf.Ticker(symbol).history(period="10d", auto_adjust=False, timeout=20)
        s = h["Close"].dropna()
        if ticker != "USD/MXN":
            ny = now.astimezone(ZoneInfo("America/New_York"))
            if ny.hour < 16:
                s = s[[i.date() < ny.date() for i in s.index]]
        p = float(s.iloc[-1])
        d = s.index[-1].date().isoformat()
        if not math.isfinite(p) or p <= 0:
            raise ValueError("precio inválido")
        if d >= quotes.get(ticker, {}).get("fecha",""):
            quotes[ticker] = dict(ticker=ticker,precio=p,moneda="MXN" if ticker=="USD/MXN" else "USD",fecha=d,fuente="Yahoo Finance")
    except Exception as e:
        errors.append(ticker+": "+str(e))
for source,url in [("Yahoo Finance","https://finance.yahoo.com/news/rssindex"),("Reserva Federal","https://www.federalreserve.gov/feeds/press_all.xml")]:
    try:
        response = requests.get(url,timeout=25,headers={"User-Agent":"MiHub/1.0"})
        response.raise_for_status()
        entries = feedparser.parse(response.content).entries
        count = 0
        for e in entries:
            date = e.get("published_parsed") or e.get("updated_parsed")
            link = e.get("link","")
            title = e.get("title","")
            if date and link.startswith(("https://","http://")) and title:
                news[link] = dict(title=title,date=dt.date(*date[:3]).isoformat(),source=source,url=link)
                count += 1
        if not count:
            raise ValueError("sin titulares fechados")
    except Exception as e:
        errors.append(source+": "+str(e))
path.write_text(json.dumps(dict(generated_at=now.isoformat(),market=list(quotes.values()),news=sorted(news.values(),key=lambda x:x["date"],reverse=True)[:150],errors=errors),ensure_ascii=False,indent=2),encoding="utf-8")
print(errors)
