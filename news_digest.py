"""Personal evening RSS digest. No model calls and no article scraping."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from html import escape
from html.parser import HTMLParser
import re
import sys
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from main import MYT, DAYS, MONTHS, send_telegram

FEEDS = (
    ("🇲🇾 Malaysia", (
        ("Malay Mail", "https://www.malaymail.com/feed/rss/malaysia", "malaymail.com"),
        ("Free Malaysia Today", "https://www.freemalaysiatoday.com/category/nation/feed/", "freemalaysiatoday.com"),
    )),
    ("🌍 Dunia", (("BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml", "bbc.co.uk"),)),
    ("🤖 AI & Teknologi", (("TechCrunch", "https://techcrunch.com/category/artificial-intelligence/feed/", "techcrunch.com"),)),
)
LIMIT = 2_000_000
# A short automated brief isn't the place for attack reports or graphic crime coverage.
VIOLENCE = re.compile(r"\b(shooting|shootings|gunman|gunmen|massacre|attacks?|"
                      r"bombing|bombings|stabbing|mass killings?|amok|serangan|tembakan)\b", re.I)


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def plain(value):
    parser = PlainText()
    parser.feed(value or "")
    parser.close()
    return " ".join(" ".join(parser.parts).split())


def article_url(raw, domain):
    parts = urlsplit(raw.strip())
    if (parts.scheme != "https" or parts.hostname not in {domain, "www." + domain}
            or parts.username or parts.password or parts.port not in (None, 443)
            or parts.path in ("", "/")):
        return None
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith(("utm_", "at_"))]
    return urlunsplit(("https", parts.hostname, parts.path, urlencode(query), ""))


def fetch_feed(feed):
    _, url, _ = feed
    request = Request(url, headers={"User-Agent":"EddyUpdateBot/1.0 (personal RSS reader)"})
    with urlopen(request, timeout=12) as response:
        raw = response.read(LIMIT + 1)
    if len(raw) > LIMIT or re.search(br"<!\s*(DOCTYPE|ENTITY)\b", raw, re.I):
        raise ValueError("Unexpected feed format or size")
    return ET.fromstring(raw)


def find_story(root, feed, lower, upper, used):
    name, _, domain = feed
    for item in root.findall("./channel/item")[:100]:
        try:
            published = parsedate_to_datetime(item.findtext("pubDate", ""))
            if published.tzinfo is None or not lower < published <= upper:
                continue
            link = article_url(item.findtext("link", ""), domain)
            title = plain(item.findtext("title", ""))
            summary = plain(item.findtext("description", ""))
            title_key = re.sub(r"[^\w]+", " ", title.casefold()).strip()
            if not link or not title_key or link in used or title_key in used:
                continue
            if VIOLENCE.search(title) or VIOLENCE.search(summary):
                continue
            title_words = title.split()[:25]
            display = " ".join(title_words)
            if len(display) > 240:
                display = display[:239].rsplit(" ", 1)[0] + "…"
            full_words = summary.split()
            excerpt_words = full_words[:min(12, max(0, 25-len(title_words)))]
            excerpt = " ".join(excerpt_words)
            if excerpt and excerpt.casefold() in title.casefold():
                excerpt = ""
            elif excerpt and len(excerpt_words) < len(full_words):
                excerpt = excerpt.rstrip(".,;:") + "…"
            used.update((link, title_key))
            return display, excerpt, link, name
        except (TypeError, ValueError, OverflowError):
            continue
    return None


def get_group(group):
    label, feeds = group
    result = []
    for feed in feeds:
        try:
            result.append((feed, fetch_feed(feed)))
        except (OSError, ValueError, ET.ParseError) as exc:
            print(f"RSS {feed[0]}: {type(exc).__name__}", file=sys.stderr)
    return label, result


def digest(now, mode):
    upper = now if mode != "scheduled" else now.replace(hour=20, minute=30, second=0, microsecond=0)
    lower = upper - timedelta(days=1)
    used = set()
    date = f"{DAYS[upper.weekday()]}, {upper.day} {MONTHS[upper.month-1]} {upper.year}"
    parts = ["📰 <b>BERITA 60 SAAT</b>", f"📅 {date}"]
    if mode == "test":
        parts.append("<i>Ujian penghantaran</i>")
    with ThreadPoolExecutor(max_workers=3) as pool:
        groups = list(pool.map(get_group, FEEDS))
    count = 0
    for label, feeds in groups:
        story = next((s for feed, root in feeds if (s := find_story(root, feed, lower, upper, used))), None)
        if not story:
            continue
        title, excerpt, link, source = story
        parts.extend(("", f"<b>{escape(label)}</b>", f"<b>{escape(title)}</b>"))
        if excerpt:
            parts.append(escape(excerpt))
        parts.append(f'<a href="{escape(link, quote=True)}">Baca di {escape(source)}</a>')
        count += 1
    print(f"Kategori dengan berita baharu: {count}/{len(FEEDS)}", file=sys.stderr)
    if not count and not any(feeds for _, feeds in groups):
        raise RuntimeError("Semua sumber RSS tidak dapat dihubungi.")
    return "\n".join(parts) if count else None


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("preview", "test", "scheduled"))
    mode = parser.parse_args().mode
    now = datetime.now(MYT)
    if mode == "scheduled" and not (now.hour * 60 + now.minute >= 20 * 60 + 30):
        print("Di luar slot malam; abaikan run lewat.")
        return 0
    try:
        message = digest(now, mode)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if message is None:
        print("Tiada berita baharu yang sesuai; tiada mesej dihantar.")
        return 0
    if mode == "preview":
        print(message)
        return 0
    return 0 if send_telegram(message) else 1


if __name__ == "__main__":
    sys.exit(run())
