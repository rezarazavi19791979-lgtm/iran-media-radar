
import os
import time
import json
import re
import html
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET

from datetime import datetime
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo
from html.parser import HTMLParser

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]

STATE_FILE = "sent_ids.json"
TEHRAN = ZoneInfo("Asia/Tehran")
LAST_TRANSLATION_TIME = 0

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
        self.description = ""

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
                if content and not self.description:
                    self.description = content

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
    text = html.unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def load_sent_ids():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
        return set(data) if isinstance(data, list) else set()
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def save_sent_ids(sent_ids):
    with open(STATE_FILE, "w", encoding="utf-8") as file:
        json.dump(sorted(sent_ids)[-5000:], file, ensure_ascii=False, indent=2)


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
        url, headers={"User-Agent": "Mozilla/5.0"}
    )

    root = None

    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                root = ET.fromstring(response.read())
            break
        except Exception as error:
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
        description = clean_text(item.findtext("description", ""))
        pub_date = item.findtext("pubDate", "")

        if not title or not link or link in seen:
            continue

        try:
            published = parsedate_to_datetime(pub_date)
            if published.tzinfo is None:
                continue
            if published.astimezone(TEHRAN).date() != today:
                continue
        except (TypeError, ValueError):
            continue

        seen.add(link)
        results.append({
            "title": title,
            "link": link,
            "description": description
        })

    return results


def translate_text(text):
    global LAST_TRANSLATION_TIME

    if not text:
        return ""

    text = text[:3500]

    for attempt in range(3):
        elapsed = time.time() - LAST_TRANSLATION_TIME
        if elapsed < 5:
            time.sleep(5 - elapsed)

        url = (
            "https://translate.googleapis.com/translate_a/single"
            "?client=gtx&sl=auto&tl=fa&dt=t&q="
            + urllib.parse.quote(text)
        )

        req = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0"}
        )

        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                data = json.loads(response.read().decode("utf-8"))

            LAST_TRANSLATION_TIME = time.time()
            translated = "".join(
                part[0] for part in data[0] if part[0]
            )
            return translated if translated else text

        except Exception as error:
            LAST_TRANSLATION_TIME = time.time()
            print(f"Translation attempt {attempt + 1} failed: {error}")
            if attempt < 2:
                time.sleep(15 * (attempt + 1))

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
        with urllib.request.urlopen(req, timeout=30) as response:
            content_type = response.headers.get("Content-Type", "")
            if "html" not in content_type.lower():
                return ""
            page = response.read(1500000).decode("utf-8", errors="ignore")

        parser = ArticleParser()
        parser.feed(page)

        if parser.paragraphs:
            return " ".join(parser.paragraphs[:5])[:3500]

        return clean_text(parser.description)[:1500]

    except Exception as error:
        print(f"Article extraction failed: {error}")
        return ""


def make_summary(article_text, rss_description):
    source_text = clean_text(article_text or rss_description)

    if not source_text:
        return "متن کافی برای تهیه خلاصه در دسترس نیست."

    sentences = re.split(r"(?<=[.!?])\s+", source_text)
    selected = []
    total_length = 0

    for sentence in sentences:
        sentence = sentence.strip()

        if len(sentence) < 35:
            continue

        if total_length + len(sentence) > 650:
            break

        selected.append(sentence)
        total_length += len(sentence)

        if len(selected) == 3:
            break

    summary = " ".join(selected) if selected else source_text[:650]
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

    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=45) as response:
                result = json.loads(response.read().decode("utf-8"))

            if not result.get("ok"):
                raise RuntimeError("Telegram did not confirm delivery.")

            return True

        except Exception as error:
            print(f"Telegram attempt {attempt + 1} failed: {error}")
            if attempt < 4:
                time.sleep(10 * (attempt + 1))

    return False


def main():
    sent_ids = load_sent_ids()
    news = get_news()
    today = datetime.now(TEHRAN).strftime("%Y-%m-%d")

    new_news = [
        item for item in news if item["link"] not in sent_ids
    ]

    print(f"Today's news: {len(news)}")
    print(f"New news: {len(new_news)}")

    if not new_news:
        print("No new news to send.")
        return

    successful = 0

    for index, item in enumerate(new_news[:35], 1):
        print(f"Processing news {index}: {item['title']}")

        try:
            article_text = get_article_text(item["link"])
            persian_title = translate_text(item["title"])
            summary = make_summary(article_text, item["description"])

            message = (
                f"📰 <b>رصد رسانه‌های خارجی درباره ایران</b>\n"
                f"📅 {today}\n\n"
                f"<b>{html.escape(persian_title)}</b>\n\n"
                f"<b>خلاصه:</b>\n"
                f"{html.escape(summary)}\n\n"
                f"<a href='{html.escape(item['link'], quote=True)}'>"
                f"مشاهده منبع اصلی</a>"
            )

            delivered = send_telegram(message)

            if delivered:
                sent_ids.add(item["link"])
                save_sent_ids(sent_ids)
                successful += 1
                print(f"Sent successfully: {item['title']}")
            else:
                print(f"Could not send: {item['title']}")

        except Exception as error:
            print(f"Error processing this news: {error}")

        time.sleep(3)

    print(f"Successfully sent: {successful}")
    save_sent_ids(sent_ids)


if __name__ == "__main__":
    main()
