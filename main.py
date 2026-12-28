import os
import re
import json
import time
import hashlib
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET

from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser


# ==================================================
# تنظیمات اصلی
# ==================================================

BOT_TOKEN = os.environ.get("BOT_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")

HISTORY_FILE = "sent_ids.json"

MAX_NEWS_PER_RUN = 10
NEWS_MAX_AGE_HOURS = 24

USER_AGENT = (
    "Mozilla/5.0 (compatible; IranMediaRadar/2.0; "
    "+https://github.com/)"
)


# ==================================================
# فهرست رسانه‌ها و فیدهای مستقیم
# ==================================================

SOURCES = {
    "New York Times": "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",

    "Washington Post": "https://feeds.washingtonpost.com/rss/world",

    "Wall Street Journal": "https://feeds.content.dowjones.io/public/rss/RSSWorldNews",

    "CNN": "http://rss.cnn.com/rss/edition.rss",

    "Fox News": "https://moxie.foxnews.com/google-publisher/latest.xml",

    "NBC News": "https://feeds.nbcnews.com/nbcnews/public/news",

    "Politico": "https://rss.politico.com/politics-news.xml",

    "Axios": "https://api.axios.com/feed/",

    "The Atlantic": "https://www.theatlantic.com/feed/all/",

    "Foreign Affairs": "https://www.foreignaffairs.com/rss.xml",

    "Foreign Policy": "https://foreignpolicy.com/feed/",

    "Financial Times": "https://www.ft.com/rss/home",

    "The Guardian": "https://www.theguardian.com/world/rss",

    "BBC": "https://feeds.bbci.co.uk/news/world/rss.xml",

    "Al Jazeera": "https://www.aljazeera.com/xml/rss/all.xml",

    "The Economist": "https://www.economist.com/latest/rss.xml",

    "Sky News": "https://feeds.skynews.com/feeds/rss/world.xml",

    "France 24": "https://www.france24.com/en/rss",

    "Deutsche Welle": "https://rss.dw.com/xml/rss-en-all",
}


# رویترز و آسوشیتدپرس در این نسخه فعال نیستند؛
# چون فید عمومی رسمی و قابل اتکای مستقیمی برایشان نداریم.


# ==================================================
# کلیدواژه‌های مربوط به ایران
# ==================================================

IRAN_KEYWORDS = [
    "iran",
    "iranian",
    "iran's",
    "tehran",
    "islamic republic",
    "islamic republic of iran",
    "iranian government",
    "iranian military",
    "iranian forces",
    "iranian officials",
    "iranian president",
    "iranian leader",
    "iranian navy",
    "iranian missiles",
    "iranian drones",
    "iran nuclear",
    "iran's nuclear",
    "iran war",
    "war with iran",
    "iran conflict",
    "iran crisis",
    "iran sanctions",
    "iran deal",
    "iran talks",
    "iran negotiations",
    "iran diplomacy",
    "iran economy",
    "iran oil",
    "iran attack",
    "iranian attack",
    "iranian strike",
    "iranian strikes",
    "irgc",
    "revolutionary guard",
    "qods force",
    "quds force",
    "khamenei",
    "pezeshkian",
    "araghchi",
    "ghalibaf",
    "persian gulf",
    "strait of hormuz",
    "hormuz",
]


# ==================================================
# کلیدواژه‌های تشخیص نوع مطلب
# ==================================================

FORMAT_KEYWORDS = {
    "تحلیل": [
        "analysis",
        "analyze",
        "analysing",
        "what it means",
        "why it matters",
        "explainer",
        "explained",
        "perspective",
        "deep dive",
    ],

    "یادداشت": [
        "opinion",
        "commentary",
        "column",
        "op-ed",
        "viewpoint",
        "my view",
    ],

    "سرمقاله": [
        "editorial",
        "the editorial board",
        "our view",
    ],

    "گزارش تحقیقی": [
        "investigation",
        "investigative",
        "special report",
        "exclusive investigation",
    ],

    "مصاحبه": [
        "interview",
        "q&a",
        "in conversation",
    ],

    "گزارش ویژه": [
        "special report",
        "long read",
        "feature",
        "inside",
        "on the ground",
    ],
}


# ==================================================
# ابزارهای عمومی
# ==================================================

def clean_text(text):
    if not text:
        return ""

    text = re.sub(r"<[^>]+>", " ", str(text))
    text = text.replace("&nbsp;", " ")
    text = text.replace("&amp;", "&")
    text = text.replace("&quot;", '"')
    text = text.replace("&#39;", "'")
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def get_url(url, timeout=20):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/rss+xml, application/xml, text/xml, text/html, */*",
        },
    )

    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def translate_to_persian(text):
    text = clean_text(text)

    if not text:
        return ""

    # متن‌هایی که از قبل فارسی هستند ترجمه نشوند.
    if re.search(r"[\u0600-\u06FF]", text):
        return text

    chunks = []
    remaining = text

    while remaining:
        if len(remaining) <= 3500:
            chunks.append(remaining)
            break

        split_at = remaining.rfind(" ", 0, 3500)

        if split_at < 1000:
            split_at = 3500

        chunks.append(remaining[:split_at])
        remaining = remaining[split_at:].strip()

    translated_chunks = []

    for chunk in chunks:
        translated = None

        for attempt in range(3):
            try:
                url = (
                    "https://translate.googleapis.com/translate_a/single"
                    "?client=gtx&sl=auto&tl=fa&dt=t&q="
                    + urllib.parse.quote(chunk)
                )

                data = json.loads(
                    get_url(url, timeout=30).decode("utf-8")
                )

                result = "".join(
                    part[0]
                    for part in data[0]
                    if part and part[0]
                ).strip()

                if result and re.search(r"[\u0600-\u06FF]", result):
                    translated = result
                    break

            except Exception as error:
                print(
                    f"Translation attempt {attempt + 1} failed: {error}"
                )

            time.sleep(2)

        if not translated:
            raise Exception("Google Translate failed to translate the text.")

        translated_chunks.append(translated)

    return " ".join(translated_chunks)

# ==================================================
# خواندن تاریخ انتشار
# ==================================================

def parse_date(value):
    if not value:
        return None

    try:
        dt = parsedate_to_datetime(value)

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        return dt.astimezone(timezone.utc)

    except Exception:
        pass

    try:
        value = value.replace("Z", "+00:00")
        dt = datetime.fromisoformat(value)

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        return dt.astimezone(timezone.utc)

    except Exception:
        return None


def is_recent(date):
    if not date:
        return False

    now = datetime.now(timezone.utc)
    limit = now - timedelta(hours=NEWS_MAX_AGE_HOURS)

    return limit <= date <= now + timedelta(hours=1)


def format_date(date):
    if not date:
        return "نامشخص"

    return date.astimezone(
        timezone(timedelta(hours=3, minutes=30))
    ).strftime("%Y/%m/%d - %H:%M")


# ==================================================
# استخراج متن فیدهای RSS و Atom
# ==================================================

def find_text(element, names):
    for child in element.iter():
        tag = child.tag.split("}")[-1].lower()

        if tag in names and child.text:
            return child.text.strip()

    return ""


def get_entry_link(entry):
    for child in entry:
        tag = child.tag.split("}")[-1].lower()

        if tag == "link":
            href = child.attrib.get("href")

            if href:
                return href

            if child.text:
                return child.text.strip()

    return ""


def parse_feed(xml_data):
    root = ET.fromstring(xml_data)
    entries = []

    for entry in root.iter():
        tag = entry.tag.split("}")[-1].lower()

        if tag not in ("item", "entry"):
            continue

        title = find_text(entry, {"title"})
        link = get_entry_link(entry)

        description = find_text(
            entry,
            {"description", "summary", "content", "encoded"},
        )

        date_text = find_text(
            entry,
            {"pubdate", "published", "updated", "date"},
        )

        if not title or not link:
            continue

        entries.append({
            "title": clean_text(title),
            "link": link.strip(),
            "description": clean_text(description),
            "date": parse_date(date_text),
        })

    return entries


# ==================================================
# تشخیص ارتباط واقعی مطلب با ایران
# ==================================================

def is_about_iran(title, description):
    title = title.lower()
    description = description.lower()

    title_hits = [
        word for word in IRAN_KEYWORDS
        if word in title
    ]

    description_hits = [
        word for word in IRAN_KEYWORDS
        if word in description
    ]

    # اگر ایران در تیتر آمده باشد، مطلب بررسی می‌شود.
    if title_hits:
        return True

    # اگر موضوعی مثل تنگه هرمز در تیتر باشد،
    # وجود اشاره به ایران در توضیحات هم لازم است.
    special_topics = [
        "hormuz",
        "strait of hormuz",
        "persian gulf",
    ]

    if any(word in title for word in special_topics):
        return bool(description_hits)

    # اگر نام ایران فقط در توضیحات آمده باشد،
    # برای جلوگیری از مطالب حاشیه‌ای ارسال نمی‌شود.
    return False


# ==================================================
# تشخیص قالب مطلب
# ==================================================

def detect_format(title, description):
    text = (title + " " + description).lower()

    for category, keywords in FORMAT_KEYWORDS.items():
        if any(word in text for word in keywords):
            return category

    return "خبر"


# ==================================================
# استخراج متن واقعی مقاله از سایت رسانه
# ==================================================

class ArticleParser(HTMLParser):

    def __init__(self):
        super().__init__()

        self.paragraphs = []
        self.current = []
        self.in_paragraph = False
        self.skip = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag in ("script", "style", "nav", "footer", "header"):
            self.skip = True

        if tag == "p" and not self.skip:
            self.in_paragraph = True
            self.current = []

    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "footer", "header"):
            self.skip = False

        if tag == "p" and self.in_paragraph:
            paragraph = clean_text(" ".join(self.current))

            if len(paragraph) > 60:
                self.paragraphs.append(paragraph)

            self.current = []
            self.in_paragraph = False

    def handle_data(self, data):
        if self.in_paragraph and not self.skip:
            self.current.append(data)


def get_article_text(url):
    try:
        html = get_url(url, timeout=15).decode(
            "utf-8",
            errors="ignore",
        )

        parser = ArticleParser()
        parser.feed(html)

        paragraphs = parser.paragraphs

        if not paragraphs:
            return ""

        text = " ".join(paragraphs)

        text = clean_text(text)

        if "coverage from around the world" in text.lower():
            return ""

        if "comprehensive and up to date news coverage" in text.lower():
            return ""

        return text[:9000]

    except Exception:
        return ""


# ==================================================
# ساخت خلاصه
# ==================================================

def make_summary(description, article_text):
    description = clean_text(description)
    article_text = clean_text(article_text)

    generic_phrases = [
        "comprehensive and up to date news coverage",
        "comprehensive coverage from around the world",
        "collected from sources around the world",
        "google news",
    ]

    if any(
        phrase in description.lower()
        for phrase in generic_phrases
    ):
        description = ""

    if len(description) > 100:
        summary = description

    elif len(article_text) > 100:
        sentences = re.split(
            r"(?<=[.!?])\s+",
            article_text,
        )

        summary = " ".join(sentences[:4])

    else:
        summary = description

    summary = summary[:1800].strip()

    if not summary:
        return "خلاصه قابل اتکایی از متن این مطلب در دسترس نیست."

    return translate_to_persian(summary)


# ==================================================
# تاریخچه مطالب ارسال‌شده
# ==================================================

def load_history():
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

            if isinstance(data, list):
                return set(data)

            return set()

    except Exception:
        return set()


def save_history(history):
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as file:
            json.dump(
                list(history)[-5000:],
                file,
                ensure_ascii=False,
                indent=2,
            )

    except Exception as error:
        print("History save error:", error)


def make_id(link):
    return hashlib.sha256(
        link.encode("utf-8")
    ).hexdigest()


# ==================================================
# ارسال پیام به تلگرام
# ==================================================

def send_telegram(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    payload = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": message,
        "disable_web_page_preview": "false",
    }).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode("utf-8"))

        if not result.get("ok"):
            raise Exception(str(result))


# ==================================================
# ساخت پیام نهایی
# ==================================================

def make_message(source, item, category, summary):
    title_fa = translate_to_persian(item["title"])

    message = (
        f"📰 {source}\n"
        f"📂 نوع مطلب: {category}\n"
        f"🕒 تاریخ انتشار: {format_date(item['date'])}\n"
        f"\n"
        f"🔹 {title_fa}\n"
        f"\n"
        f"📝 خلاصه:\n{summary}\n"
        f"\n"
        f"🔗 لینک مطلب اصلی:\n{item['link']}"
    )

    if len(message) > 4000:
        message = message[:3900] + "\n\nمتن کوتاه شده است."

    return message


# ==================================================
# اجرای رصد رسانه‌ها
# ==================================================

def main():

    if not BOT_TOKEN or not CHAT_ID:
        print("ERROR: BOT_TOKEN or CHAT_ID is missing.")
        return

    history = load_history()

    collected = []

    print("Iran Media Radar started.")

    for source, feed_url in SOURCES.items():

        print("Checking:", source)

        try:
            xml_data = get_url(feed_url)
            entries = parse_feed(xml_data)

            print(f"{source}: {len(entries)} entries found.")

            for item in entries:

                if not is_recent(item["date"]):
                    continue

                item_id = make_id(item["link"])

                if item_id in history:
                    continue

                if not is_about_iran(
                    item["title"],
                    item["description"],
                ):
                    continue

                category = detect_format(
                    item["title"],
                    item["description"],
                )

                collected.append({
                    "source": source,
                    "item": item,
                    "category": category,
                    "id": item_id,
                })

        except Exception as error:
            print(f"Source error ({source}): {error}")

        time.sleep(1)

    # مطالب جدیدتر زودتر ارسال شوند.
    collected.sort(
        key=lambda x: x["item"]["date"] or datetime.min.replace(
            tzinfo=timezone.utc
        ),
        reverse=True,
    )

    print("Iran-related articles found:", len(collected))

    sent_count = 0

    for article in collected[:MAX_NEWS_PER_RUN]:

        source = article["source"]
        item = article["item"]

        print("Preparing:", item["title"])

        article_text = get_article_text(item["link"])

        summary = make_summary(
            item["description"],
            article_text,
        )

        message = make_message(
            source,
            item,
            article["category"],
            summary,
        )

        try:
            send_telegram(message)

            history.add(article["id"])
            sent_count += 1

            print("Sent:", item["title"])

            time.sleep(2)

        except Exception as error:
            print("Telegram error:", error)

    save_history(history)

    print("Radar finished.")
    print("Sent articles:", sent_count)


if __name__ == "__main__":
    main()
