import datetime
import email.utils
import html
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

RSS_URL = (
    "https://news.google.com/rss/search?"
    "q=(%22linha+amarela%22+OR+%22maquinas+pesadas%22+OR+%22escavadeira%22+OR+%22retroescavadeira%22+OR+%22pa+carregadeira%22)"
    "&hl=pt-BR&gl=BR&ceid=BR:pt-419"
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; HorimetroPro-NewsBot/2.0; +https://github.com/)"
}

KEYWORD_MAP = [
    ("retroescavadeira", "backhoe loader construction"),
    ("escavadeira", "hydraulic excavator construction"),
    ("carregadeira", "wheel loader construction"),
    ("motoniveladora", "motor grader construction"),
    ("patrol", "motor grader construction"),
    ("trator de esteira", "bulldozer earthmoving"),
    ("trator", "tractor bulldozer heavy equipment"),
    ("rolo compactador", "road roller compactor"),
    ("compactador", "road roller compactor"),
    ("guindaste", "mobile crane construction"),
    ("basculante", "dump truck mining"),
    ("caminhão", "dump truck construction"),
    ("caminhao", "dump truck construction"),
    ("mineração", "open pit mining excavator"),
    ("mineracao", "open pit mining excavator"),
    ("terraplenagem", "earthmoving excavator"),
    ("manutenção", "heavy equipment mechanic maintenance"),
    ("manutencao", "heavy equipment mechanic maintenance"),
]

_commons_cache = {}


def format_date(raw_date: str) -> str:
    if not raw_date:
        return ""
    try:
        dt = email.utils.parsedate_to_datetime(raw_date)
        return dt.strftime("%d/%m/%Y")
    except Exception:
        return ""


def is_valid_photo_url(url: str) -> bool:
    if not url or not url.startswith("http"):
        return False
    lower = url.lower()
    blocked = (
        "news.google.com",
        "gstatic.com",
        "googleusercontent.com/s2/favicons",
        "lh3.googleusercontent.com/j6_finfb",
        "favicon",
        "logo-google",
    )
    return not any(b in lower for b in blocked)


def extract_rss_image(item: ET.Element) -> str:
    for el in item.iter():
        tag = el.tag.lower()
        if tag.endswith("content") or tag.endswith("thumbnail"):
            url = (el.attrib.get("url") or "").strip()
            if is_valid_photo_url(url):
                return url
    enclosure = item.find("enclosure")
    if enclosure is not None:
        enc_url = (enclosure.attrib.get("url") or "").strip()
        enc_type = (enclosure.attrib.get("type") or "").lower()
        if is_valid_photo_url(enc_url) and (not enc_type or enc_type.startswith("image/")):
            return enc_url
    desc = item.findtext("description") or ""
    m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', desc, re.IGNORECASE)
    if m and is_valid_photo_url(m.group(1)):
        return m.group(1)
    return ""


def extract_og_image(article_url: str) -> str:
    if not article_url or "news.google.com" in article_url:
        return ""
    try:
        req = urllib.request.Request(article_url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=4) as resp:
            final_url = resp.geturl() or article_url
            if "news.google.com" in final_url or "consent.google" in final_url:
                return ""
            chunk = resp.read(40000).decode("utf-8", errors="ignore")
        patterns = [
            r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
            r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']twitter:image["\']',
        ]
        for pat in patterns:
            m = re.search(pat, chunk, re.IGNORECASE)
            if m:
                candidate = html.unescape(m.group(1).strip())
                if is_valid_photo_url(candidate):
                    return candidate
    except Exception:
        pass
    return ""


def search_commons_photo(title: str, index: int) -> str:
    lower_title = (title or "").lower()
    query = "heavy construction machinery excavator"
    for pt_term, en_query in KEYWORD_MAP:
        if pt_term in lower_title:
            query = en_query
            break

    if query not in _commons_cache:
        urls = []
        try:
            api_url = (
                "https://commons.wikimedia.org/w/api.php?"
                + urllib.parse.urlencode({
                    "action": "query",
                    "generator": "search",
                    "gsrnamespace": "6",
                    "gsrsearch": query,
                    "gsrlimit": "8",
                    "prop": "imageinfo",
                    "iiprop": "url",
                    "iiurlwidth": "400",
                    "format": "json",
                })
            )
            req = urllib.request.Request(api_url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=6) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            pages = (data.get("query") or {}).get("pages") or {}
            for page in pages.values():
                info = (page.get("imageinfo") or [{}])[0]
                thumb = info.get("thumburl") or info.get("url") or ""
                if thumb.startswith("http") and any(
                    ext in thumb.lower() for ext in (".jpg", ".jpeg", ".png", ".webp")
                ):
                    urls.append(thumb)
        except Exception:
            pass
        _commons_cache[query] = urls

    pool = _commons_cache.get(query) or []
    if pool:
        return pool[index % len(pool)]
    return ""


def main():
    req = urllib.request.Request(RSS_URL, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        xml_data = resp.read()

    root = ET.fromstring(xml_data)
    items = []
    for idx, item in enumerate(root.findall("./channel/item")[:12]):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = format_date((item.findtext("pubDate") or "").strip())
        source_el = item.find("source")
        source = (source_el.text or "").strip() if source_el is not None and source_el.text else "Google Notícias"
        if title.endswith(" - " + source):
            title = title[: -(len(source) + 3)].strip()

        if not (title and link):
            continue

        image_url = (
            extract_rss_image(item)
            or extract_og_image(link)
            or search_commons_photo(title, idx)
        )

        entry = {
            "title": title,
            "source": source,
            "published": pub_date,
            "link": link,
        }
        if image_url:
            entry["image"] = image_url
        items.append(entry)

    payload = {
        "updatedAt": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "items": items,
    }
    with open("noticias.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"Salvas {len(items)} noticias em noticias.json")


if __name__ == "__main__":
    main()

