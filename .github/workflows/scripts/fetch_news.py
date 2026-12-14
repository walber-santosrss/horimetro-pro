import datetime
import email.utils
import json
import urllib.request
import xml.etree.ElementTree as ET

RSS_URL = (
    "https://news.google.com/rss/search?"
    "q=(%22linha+amarela%22+OR+%22maquinas+pesadas%22+OR+%22escavadeira%22+OR+%22retroescavadeira%22+OR+%22pa+carregadeira%22)"
    "&hl=pt-BR&gl=BR&ceid=BR:pt-419"
)


def format_date(raw_date: str) -> str:
    if not raw_date:
        return ""
    try:
        dt = email.utils.parsedate_to_datetime(raw_date)
        return dt.strftime("%d/%m/%Y")
    except Exception:
        return ""


def main():
    req = urllib.request.Request(RSS_URL, headers={"User-Agent": "HorimetroPro-NewsBot/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        xml_data = resp.read()

    root = ET.fromstring(xml_data)
    items = []
    for item in root.findall("./channel/item")[:12]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = format_date((item.findtext("pubDate") or "").strip())
        source_el = item.find("source")
        source = (source_el.text or "").strip() if source_el is not None and source_el.text else "Google Notícias"
        if title.endswith(" - " + source):
            title = title[: -(len(source) + 3)].strip()
        if title and link:
            items.append({
                "title": title,
                "source": source,
                "published": pub_date,
                "link": link
            })

    payload = {
        "updatedAt": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "items": items
    }
    with open("noticias.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"Salvas {len(items)} noticias em noticias.json")


if __name__ == "__main__":
    main()
