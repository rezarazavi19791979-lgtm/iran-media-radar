
import os
import time
import json
import urllib.request
import urllib.parse
import urllib.error
import xml.etree.ElementTree as ET
import html
from datetime import datetime, timezone

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]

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
            with urllib.request.urlopen(req, timeout=30) as r:
                root = ET.fromstring(r.read())
            break

        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
            print(f"News request attempt {attempt + 1} failed: {e}")

            if attempt == 3:
                raise

            time.sleep(10 * (attempt + 1))

    results = []
    seen = set()

    for item in root.findall(".//item"):
        title = item.findtext("title", "")
        link = item.findtext("link", "")

        if not title or not link or link in seen:
            continue

        seen.add(link)
        results.append((title, link))

    return results


def translate_text(text):
    url = (
        "https://translate.googleapis.com/translate_a/single"
        "?client=gtx&sl=auto&tl=fa&dt=t&q="
        + urllib.parse.quote(text)
    )

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0"}
    )

    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            data = json.loads(response.read().decode("utf-8"))

        translated = "".join(
            part[0] for part in data[0] if part[0]
        )

        return translated if translated else text

    except Exception as e:
        print(f"Translation failed: {e}")
        return text


def send_telegram(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": "true"
    }).encode()

    req = urllib.request.Request(url, data=data)

    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def main():
    news = get_news()

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    if not news:
        send_telegram("امروز مطلب تازه‌ای از منابع رصدشده پیدا نشد.")
        return

    header = (
        f"📰 <b>رصد روزانه رسانه‌های خارجی درباره ایران</b>\n"
        f"📅 {today}\n"
        f"📊 تعداد مطالب: {len(news)}\n\n"
    )

    message = header

    for i, (title, link) in enumerate(news[:35], 1):
        print(f"Translating news {i}: {title}")

        persian_title = translate_text(title)

        item = (
            f"<b>{i}. {html.escape(persian_title)}</b>\n"
            f"<a href='{html.escape(link, quote=True)}'>مشاهده منبع اصلی</a>\n\n"
        )

        if len(message) + len(item) > 3800:
            send_telegram(message)
            message = ""

        message += item

        time.sleep(1)

    if message:
        send_telegram(message)


if __name__ == "__main__":
    main()
