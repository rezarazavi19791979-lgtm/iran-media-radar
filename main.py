import os
import time
import json
import re
import html
import urllib.request
import urllib.parse
import urllib.error
import xml.etree.ElementTree as ET

from datetime import datetime
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo
from html.parser import HTMLParser


BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]

STATE_FILE = "sent_ids.json"
TEHRAN = ZoneInfo("Asia/Tehran")

SOURCES = [
    "nytimes.com", "washingtonpost.com",
    "wsj.com", "cnn.com", "foxnews.com",
    "nbcnews.com", "politico.com", "axios.com",
    "theatlantic.com", "foreignaffairs.com",
    "foreignpolicy.com", "reuters.com",
    "apnews.com", "ft.com", "theguardian.com",
    "bbc.com", "aljazeera.com"
]

TOPICS = [
    "Iran", "Iranian", "Tehran",
    "Iran nuclear", "Iran sanctions",
    "Iran Israel", "Iran United States",
    "Persian Gulf", "Strait of Hormuz"
]


class ArticleParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paragraphs = []
        self.current = ""
        self.in_paragraph = False
        self.meta_description = ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag == "p":
            self.in_paragraph = True
            self.current = ""

        if tag == "meta":
            name = attrs.get("name", "").lower()
            prop = attrs.get("property", "").lower()

            if name == "description" or prop == "og:description":
                content = attrs.get("content", "")
                if content and not self.meta_description:
                    self.meta_description = content

    def handle_data(self, data):
        if self.in_paragraph:
            self.current += data + " "

    def handle_endtag(self, tag):
        if tag == "p" and self.in_paragraph:
            text = clean_text(self.current)

            if len(text) > 60:
                self.paragraphs.append(text)

            self.current = ""
            self.in_paragraph = False


def clean_text(text):
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def load_sent_ids():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        if isinstance(data, list):
            return set(data)

        return set()

    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def save_sent_ids(sent_ids):
    with open(STATE_FILE, "w", encoding="utf-8") as file:
        json.dump(
            sorted(sent_ids)[-5000:],
            file,
            ensure_ascii=False,
            indent=2
        )


def get_news():
    sites = " OR ".join("site:" + s for s in SOURCES)
    topics = " OR ".join('"' + t + '"' for t in TOPICS)

    query = f"({topics}) ({sites}) when:1d"

    url = (
        "https://news.google.com/rss/search?q="
        + urllib.parse.quote(query)
        + "&hl=en-US&gl=US&ceid=US:en"
    )

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0"}
    )

    root = None

    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                root = ET.fromstring(response.read())
            break

        except (
            urllib.error.HTTPError,
            urllib.error.URLError,
            TimeoutError
        ) as error:
            print(f"News request attempt {attempt + 1} failed: {error}")

            if attempt == 3:
                raise

            time.sleep(10 * (attempt + 1))

    results = []
    seen = set()

    today = datetime.now(TEHRAN).date()

    for item in root.findall(".//item"):
        title = item.findtext("title", "").strip()
        link = item.findtext("link", "").strip()
        description = item.findtext("description", "")
        pub_date = item.findtext("pubDate", "")

        if not title or not link or link in seen:
            continue

        try:
            published = parsedate_to_datetime(pub_date)

            if published.tzinfo is None:
                continue

            published_date = published.astimezone(TEHRAN).date()

            if published_date != today:
                continue

        except (TypeError, ValueError):
            continue

        seen.add(link)

        results.append({
            "title": title,
            "link": link,
            "description": clean_text(description),
            "published": pub_date
        })

    return results


def translate_text(text):
    if not text:
        return ""

    url = (
        "https://translate.googleapis.com/translate_a/single"
        "?client=gtx&sl=auto&tl=fa&dt=t&q="
        + urllib.parse.quote(text[:4500])
    )

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0"}
    )

    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            data = json.loads(response.read().decode("utf-8"))

        translated = "".join(
            part[0] for part in data[0] if part[0]
        )

        return translated if translated else text

    except Exception as error:
        print(f"Translation failed: {error}")
        return text


def get_article_text(url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
            )
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            content_type = response.headers.get("Content-Type", "")

            if "html" not in content_type.lower():
                return ""

            page = response.read(1500000).decode(
                "utf-8",
                errors="ignore"
            )

        parser = ArticleParser()
        parser.feed(page)

        paragraphs = parser.paragraphs

        if paragraphs:
            return " ".join(paragraphs[:5])[:4500]

        return parser.meta_description[:2000]

    except Exception as error:
        print(f"Article extraction failed: {error}")
        return ""


def make_summary(article_text, rss_description):
    source_text = article_text or rss_description

    if not source_text:
        return "متن و توضیحات کافی از این خبر در دسترس نیست."

    source_text = clean_text(source_text)

    sentences = re.split(r"(?<=[.!?])\s+", source_text)

    selected = []
    total_length = 0

    for sentence in sentences:
        sentence = sentence.strip()

        if len(sentence) < 35:
            continue

        if total_length + len(sentence) > 750:
            break

        selected.append(sentence)
        total_length += len(sentence)

        if len(selected) >= 3:
            break

    if not selected:
        summary = source_text[:750]
    else:
        summary = " ".join(selected)

    return translate_text(summary)


def send_telegram(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": "true"
    }).encode()

    req = urllib.request.Request(url, data=data)

    with urllib.request.urlopen(req, timeout=30) as response:
        return response.read()


def main():
    sent_ids = load_sent_ids()
    news = get_news()

    today = datetime.now(TEHRAN).strftime("%Y-%m-%d")

    new_news = [
        item for item in news
        if item["link"] not in sent_ids
    ]

    print(f"Today's news: {len(news)}")
    print(f"New news: {len(new_news)}")

    if not new_news:
        print("No new news to send.")
        return

    for index, item in enumerate(new_news[:35], 1):
        print(f"Processing news {index}: {item['title']}")

        article_text = get_article_text(item["link"])

        persian_title = translate_text(item["title"])

        summary = make_summary(
            article_text,
            item["description"]
        )

        message = (
            f"📰 <b>رصد رسانه‌های خارجی درباره ایران</b>\n"
            f"📅 {today}\n\n"
            f"<b>{html.escape(persian_title)}</b>\n\n"
            f"<b>خلاصه:</b>\n"
            f"{html.escape(summary)}\n\n"
            f"<a href='{html.escape(item['link'], quote=True)}'>"
            f"مشاهده منبع اصلی</a>"
        )

        send_telegram(message)

        sent_ids.add(item["link"])
        save_sent_ids(sent_ids)

        print(f"Sent successfully: {item['title']}")

        time.sleep(2)


if __name__ == "__main__":
    main()
