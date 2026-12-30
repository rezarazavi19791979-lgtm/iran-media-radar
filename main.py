
import os
import re
import json
import time
import html
import hashlib
import logging
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

import requests
import feedparser
from bs4 import BeautifulSoup


# =========================================================
# SETTINGS
# =========================================================

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
CHAT_ID = os.getenv("CHAT_ID", "").strip()

MAX_AGE_HOURS = int(os.getenv("MAX_AGE_HOURS", "168"))
MAX_SEND_PER_RUN = int(os.getenv("MAX_SEND_PER_RUN", "10"))
MAX_PER_SOURCE_PER_RUN = int(os.getenv("MAX_PER_SOURCE_PER_RUN", "2"))

HISTORY_FILE = "sent_ids.json"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
)

HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "application/rss+xml, application/xml, text/xml, text/html, */*"
}

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s"
)


# =========================================================
# SOURCES
# iran_topic=True means this is an Iran-specific feed.
# =========================================================

SOURCES = [

    # ---------------- GENERAL INTERNATIONAL MEDIA ----------------

    {
        "name": "New York Times",
        "url": "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "Washington Post",
        "url": "https://feeds.washingtonpost.com/rss/world",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "Wall Street Journal",
        "url": "https://feeds.content.dowjones.io/public/rss/RSSWorldNews",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "CNN",
        "url": "http://rss.cnn.com/rss/edition.rss",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "Fox News",
        "url": "https://moxie.foxnews.com/google-publisher/latest.xml",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "NBC News",
        "url": "https://feeds.nbcnews.com/nbcnews/public/news",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "Politico",
        "url": "https://rss.politico.com/politics-news.xml",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "Axios",
        "url": "https://api.axios.com/feed/",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "The Atlantic",
        "url": "https://www.theatlantic.com/feed/all/",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "Foreign Affairs",
        "url": "https://www.foreignaffairs.com/rss.xml",
        "category": "رسانه تحلیلی",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "Foreign Policy",
        "url": "https://foreignpolicy.com/feed/",
        "category": "رسانه تحلیلی",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "Financial Times",
        "url": "https://www.ft.com/rss/home",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "The Guardian",
        "url": "https://www.theguardian.com/world/rss",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "BBC",
        "url": "https://feeds.bbci.co.uk/news/world/rss.xml",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "Al Jazeera",
        "url": "https://www.aljazeera.com/xml/rss/all.xml",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "The Economist",
        "url": "https://www.economist.com/latest/rss.xml",
        "category": "رسانه تحلیلی",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "Sky News",
        "url": "https://feeds.skynews.com/feeds/rss/world.xml",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "France 24",
        "url": "https://www.france24.com/en/rss",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "Deutsche Welle",
        "url": "https://rss.dw.com/xml/rss-en-all",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },


    # ---------------- IRAN-SPECIFIC FEEDS ----------------

    {
        "name": "New York Times - Iran",
        "url": "https://www.nytimes.com/svc/collections/v1/publish/https://www.nytimes.com/topic/destination/iran/rss.xml",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": True
    },
    {
        "name": "New York Times - Middle East",
        "url": "https://rss.nytimes.com/services/xml/rss/nyt/MiddleEast.xml",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "The Guardian - Iran",
        "url": "https://www.theguardian.com/world/iran/rss",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": True
    },
    {
        "name": "Foreign Affairs - Iran",
        "url": "https://www.foreignaffairs.com/feeds/region/iran/rss.xml",
        "category": "رسانه تحلیلی",
        "language": "en",
        "iran_topic": True
    },
    {
        "name": "Foreign Policy - Iran",
        "url": "https://foreignpolicy.com/tag/iran/feed/",
        "category": "رسانه تحلیلی",
        "language": "en",
        "iran_topic": True
    },
    {
        "name": "The Hill - Iran",
        "url": "https://thehill.com/tag/iran/feed/",
        "category": "رسانه خبری",
        "language": "en",
        "iran_topic": True
    },
    {
        "name": "The Intercept - Targeting Iran",
        "url": "https://theintercept.com/series/targeting-iran/feed/",
        "category": "رسانه تحلیلی",
        "language": "en",
        "iran_topic": True
    },
    {
        "name": "Vox - Iran",
        "url": "https://www.vox.com/rss/iran/index.xml",
        "category": "رسانه تحلیلی",
        "language": "en",
        "iran_topic": True
    },


    # ---------------- ISRAELI MEDIA ----------------

    {
        "name": "The Times of Israel",
        "url": "https://www.timesofisrael.com/feed/",
        "category": "رسانه اسرائیلی",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "The Times of Israel - Israel and Region",
        "url": "https://www.timesofisrael.com/israel-and-the-region/feed/",
        "category": "رسانه اسرائیلی",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "Haaretz",
        "url": "https://www.haaretz.com/srv/israel-news-rss",
        "category": "رسانه اسرائیلی",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "Haaretz - Latest",
        "url": "https://www.haaretz.com/srv/haaretz-latest-headlines",
        "category": "رسانه اسرائیلی",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "The Jerusalem Post - Iran",
        "url": "https://www.jpost.com/rss/rssfeedsiran",
        "category": "رسانه اسرائیلی",
        "language": "en",
        "iran_topic": True
    },
    {
        "name": "Ynet - Hebrew",
        "url": "https://www.ynet.co.il/Integration/StoryRss2.xml",
        "category": "رسانه اسرائیلی",
        "language": "he",
        "iran_topic": False
    },
    {
        "name": "Ynet - Hebrew Breaking",
        "url": "https://www.ynet.co.il/Integration/StoryRss1854.xml",
        "category": "رسانه اسرائیلی",
        "language": "he",
        "iran_topic": False
    },


    # ---------------- THINK TANKS ----------------

    {
        "name": "FDD - Iran",
        "url": "https://www.fdd.org/issue/iran/feed/",
        "category": "اندیشکده",
        "language": "en",
        "iran_topic": True
    },
    {
        "name": "RUSI - Latest Publications",
        "url": "https://www.rusi.org/rss/latest-publications.xml",
        "category": "اندیشکده",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "RUSI - Latest Commentary",
        "url": "https://www.rusi.org/rss/latest-commentary.xml",
        "category": "اندیشکده",
        "language": "en",
        "iran_topic": False
    },
    {
        "name": "Chatham House",
        "url": "https://www.chathamhouse.org/path/whatsnew.xml",
        "category": "اندیشکده",
        "language": "en",
        "iran_topic": False
    },


    # ---------------- OTHER SPECIALIZED SOURCES ----------------

    {
        "name": "USNI News - Iran",
        "url": "https://news.usni.org/category/foreign-forces/iran/feed",
        "category": "رسانه تخصصی نظامی",
        "language": "en",
        "iran_topic": True
    }
]


# =========================================================
# IRAN KEYWORDS
# =========================================================

CORE_TERMS = [
    r"\biran\b",
    r"\biranian\b",
    r"\btehran\b",
    r"\bislamic republic\b",
    r"\bIRGC\b",
    r"\bIslamic Revolutionary Guard Corps\b",
    r"\bRevolutionary Guards\b",
    r"\bQuds Force\b",
    r"\bQods Force\b",
    r"\bKhamenei\b",
    r"\bPezeshkian\b",
    r"\bAraghchi\b",
    r"\bGhalibaf\b",
    r"\bIranian navy\b",
    r"\bIranian military\b",
    r"\bIranian missile\b",
    r"\bIranian drone\b",
    r"\bIran's nuclear\b",
    r"\bIranian nuclear\b",
    r"\bIran sanctions\b",
    r"\bIran war\b",
    r"\bwar with Iran\b",
    r"\bIran conflict\b",
    r"\bIran crisis\b",
    r"\bPersian Gulf\b",
    r"\bStrait of Hormuz\b",
    r"\bHormuz\b",
    r"ایران",
    r"تهران",
    r"جمهوری اسلامی",
    r"سپاه پاسداران",
    r"سپاه",
    r"خامنه‌ای",
    r"پزشکیان",
    r"عراقچی",
    r"قالیباف",
    r"خلیج فارس",
    r"تنگه هرمز",
    r"إيران",
    r"طهران",
    r"الجمهورية الإسلامية",
    r"الحرس الثوري",
    r"مضيق هرمز",
    r"الخليج الفارسي",
    r"איראן",
    r"טהרן",
    r"משמרות המהפכה"
]

CONTEXT_TERMS = [
    r"\bIran-backed\b",
    r"\bIranian-backed\b",
    r"\bIran-supported\b",
    r"\bpro-Iran\b",
    r"\bIran ally\b",
    r"\bIran allies\b",
    r"\bIran's allies\b",
    r"\bTehran-backed\b"
]

CORE_RE = re.compile(
    "|".join(f"(?:{term})" for term in CORE_TERMS),
    re.IGNORECASE
)

CONTEXT_RE = re.compile(
    "|".join(f"(?:{term})" for term in CONTEXT_TERMS),
    re.IGNORECASE
)

IRAN_BACKED_RE = re.compile(
    r"\b(Iran-backed|Iranian-backed|Tehran-backed|pro-Iran)\b",
    re.IGNORECASE
)


# =========================================================
# TRANSLATION
# =========================================================

TRANSLATOR_READY = False


def setup_translation():
    global TRANSLATOR_READY

    try:
        import argostranslate.package
        import argostranslate.translate

        print("Checking Argos translation models...")

        argostranslate.package.update_package_index()
        available = argostranslate.package.get_available_packages()

        installed = argostranslate.package.get_installed_packages()

        installed_pairs = {
            (p.from_code, p.to_code) for p in installed
        }

        required_pairs = [
            ("en", "fa"),
            ("he", "en")
        ]

        for source_lang, target_lang in required_pairs:

            if (source_lang, target_lang) in installed_pairs:
                print(
                    f"Translation model already installed: "
                    f"{source_lang} -> {target_lang}"
                )
                continue

            package = next(
                (
                    p for p in available
                    if p.from_code == source_lang
                    and p.to_code == target_lang
                ),
                None
            )

            if package is None:
                print(
                    f"Translation model unavailable: "
                    f"{source_lang} -> {target_lang}"
                )
                continue

            print(
                f"Downloading translation model: "
                f"{source_lang} -> {target_lang}"
            )

            downloaded = package.download()
            argostranslate.package.install_from_path(downloaded)

        installed = argostranslate.package.get_installed_packages()

        installed_pairs = {
            (p.from_code, p.to_code) for p in installed
        }

        if ("en", "fa") in installed_pairs:
            TRANSLATOR_READY = True

        if TRANSLATOR_READY:
            test = translate_text(
                "Iran and the United States face a new diplomatic challenge.",
                "en"
            )
            print("Translation test:", test)
        else:
            print("English-to-Persian model is not installed.")

    except Exception as exc:
        print("Translation setup error:", str(exc))
        TRANSLATOR_READY = False


def translate_one(text, source_lang, target_lang):
    import argostranslate.translate

    return argostranslate.translate.translate(
        text,
        source_lang,
        target_lang
    )


def translate_text(text, language="en"):
    if not text:
        return ""

    text = str(text).strip()

    if not text:
        return ""

    if not TRANSLATOR_READY:
        return ""

    try:
        chunks = split_text(text, 1000)
        translated_chunks = []

        for chunk in chunks:

            if language == "he":
                try:
                    english = translate_one(chunk, "he", "en")
                    persian = translate_one(english, "en", "fa")
                except Exception:
                    persian = ""
            else:
                try:
                    persian = translate_one(chunk, "en", "fa")
                except Exception:
                    persian = ""

            if not persian:
                return ""

            translated_chunks.append(persian)

        return "\n".join(translated_chunks)

    except Exception as exc:
        print("Translation error:", str(exc))
        return ""


def split_text(text, max_length=1000):
    words = text.split()
    chunks = []
    current = ""

    for word in words:

        if len(current) + len(word) + 1 > max_length:
            if current:
                chunks.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()

    if current:
        chunks.append(current)

    return chunks


# =========================================================
# DATE HANDLING
# =========================================================

def get_entry_date(entry):

    date_value = (
        entry.get("published")
        or entry.get("updated")
        or entry.get("created")
    )

    if date_value:
        try:
            dt = parsedate_to_datetime(date_value)

            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)

            return dt.astimezone(timezone.utc)

        except Exception:
            pass

    for key in ("published_parsed", "updated_parsed"):

        value = entry.get(key)

        if value:
            try:
                return datetime(
                    *value[:6],
                    tzinfo=timezone.utc
                )
            except Exception:
                pass

    return None


def is_recent(date_value):

    if not date_value:
        return False

    cutoff = datetime.now(timezone.utc) - timedelta(
        hours=MAX_AGE_HOURS
    )

    return date_value >= cutoff


def format_date(date_value):

    if not date_value:
        return "تاریخ نامشخص"

    return date_value.astimezone(
        timezone(timedelta(hours=3, minutes=30))
    ).strftime("%Y/%m/%d - %H:%M")


# =========================================================
# RSS AND ARTICLE EXTRACTION
# =========================================================

def clean_html(value):

    if not value:
        return ""

    soup = BeautifulSoup(str(value), "html.parser")

    for tag in soup([
        "script",
        "style",
        "iframe",
        "noscript"
    ]):
        tag.decompose()

    return re.sub(
        r"\s+",
        " ",
        soup.get_text(" ", strip=True)
    ).strip()


def fetch_feed(source):

    response = requests.get(
        source["url"],
        headers=HEADERS,
        timeout=25
    )

    response.raise_for_status()

    return feedparser.parse(response.content)


def extract_article(url):

    if not url:
        return ""

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=18
        )

        if response.status_code != 200:
            return ""

        soup = BeautifulSoup(
            response.text,
            "html.parser"
        )

        for tag in soup([
            "script",
            "style",
            "nav",
            "footer",
            "header",
            "aside",
            "form",
            "noscript"
        ]):
            tag.decompose()

        candidates = []

        for selector in [
            "article",
            "main",
            '[itemprop="articleBody"]',
            ".article-body",
            ".article__body",
            ".story-body",
            ".entry-content",
            ".post-content",
            ".content__article-body"
        ]:

            for element in soup.select(selector):

                text = element.get_text(
                    " ",
                    strip=True
                )

                if len(text) > 500:
                    candidates.append(text)

        if not candidates:
            return ""

        article_text = max(
            candidates,
            key=len
        )

        article_text = re.sub(
            r"\s+",
            " ",
            article_text
        ).strip()

        return article_text[:10000]

    except Exception as exc:
        print("Article extraction error:", str(exc))
        return ""


# =========================================================
# IRAN RELEVANCE FILTER
# =========================================================

def count_core_mentions(text):

    if not text:
        return 0

    return len(CORE_RE.findall(text))


def is_about_iran(source, title, summary, article_text=""):

    if source.get("iran_topic"):
        return True

    title = title or ""
    summary = summary or ""
    article_text = article_text or ""

    title_core = count_core_mentions(title)
    summary_core = count_core_mentions(summary)
    article_core = count_core_mentions(article_text)

    title_context = bool(CONTEXT_RE.search(title))

    # A direct Iran-related headline is a strong signal.
    if title_core > 0 and not title_context:
        return True

    # "Iran-backed" alone is not enough to classify a story
    # as mainly about Iran.
    if title_context and title_core == 0:
        return False

    # A short RSS description mentioning Iran once is not
    # enough by itself. The article body is checked below.
    combined_count = (
        title_core + summary_core + article_core
    )

    if combined_count >= 3:
        return True

    # If the RSS description contains an Iran reference,
    # inspect the article before rejecting it.
    if summary_core > 0 and article_core >= 2:
        return True

    return False


# =========================================================
# CONTENT TYPE
# =========================================================

def detect_content_type(source, title, summary):

    text = (
        (title or "") + " " + (summary or "")
    ).lower()

    if source["category"] == "اندیشکده":

        if any(word in text for word in [
            "report",
            "study",
            "assessment",
            "paper",
            "research",
            "analysis",
            "brief"
        ]):
            return "مطالعه راهبردی"

        return "تحلیل اندیشکده"

    if any(word in text for word in [
        "interview",
        "q&a",
        "question and answer"
    ]):
        return "مصاحبه"

    if any(word in text for word in [
        "opinion",
        "commentary",
        "column",
        "op-ed",
        "viewpoint"
    ]):
        return "یادداشت"

    if any(word in text for word in [
        "analysis",
        "explainer",
        "analysis:"
    ]):
        return "تحلیل"

    if any(word in text for word in [
        "investigation",
        "investigative",
        "exclusive investigation"
    ]):
        return "گزارش تحقیقی"

    if source["category"] in [
        "رسانه تحلیلی",
        "رسانه تخصصی نظامی"
    ]:
        return "گزارش / تحلیل"

    return "خبر"


# =========================================================
# SENT HISTORY
# =========================================================

def load_history():

    if not os.path.exists(HISTORY_FILE):
        return set()

    try:
        with open(
            HISTORY_FILE,
            "r",
            encoding="utf-8"
        ) as file:

            data = json.load(file)

        if isinstance(data, list):
            return set(str(x) for x in data)

        if isinstance(data, dict):
            return set(str(x) for x in data.keys())

        return set()

    except Exception as exc:
        print("History loading error:", str(exc))
        return set()


def save_history(history):

    try:
        # Keep a large history so old articles are not resent.
        history_list = list(history)[-5000:]

        with open(
            HISTORY_FILE,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                history_list,
                file,
                ensure_ascii=False,
                indent=2
            )

    except Exception as exc:
        print("History saving error:", str(exc))


def make_article_id(entry):

    value = (
        entry.get("id")
        or entry.get("guid")
        or entry.get("link")
        or entry.get("title")
        or ""
    )

    return hashlib.sha256(
        str(value).encode("utf-8")
    ).hexdigest()


# =========================================================
# TELEGRAM
# =========================================================

def send_telegram(message):

    if not BOT_TOKEN or not CHAT_ID:
        print("Telegram configuration is missing.")
        return False

    url = (
        f"https://api.telegram.org/"
        f"bot{BOT_TOKEN}/sendMessage"
    )

    try:
        response = requests.post(
            url,
            data={
                "chat_id": CHAT_ID,
                "text": message,
                "parse_mode": "HTML",
                "disable_web_page_preview": True
            },
            timeout=25
        )

        if response.status_code != 200:
            print(
                "Telegram error:",
                response.status_code,
                response.text[:500]
            )
            return False

        return True

    except Exception as exc:
        print("Telegram sending error:", str(exc))
        return False


def make_telegram_message(
    source,
    title,
    description,
    date_value,
    link,
    content_type,
    content_label
):

    safe_source = html.escape(source["name"])
    safe_category = html.escape(source["category"])
    safe_type = html.escape(content_type)
    safe_title = html.escape(title)
    safe_description = html.escape(description)
    safe_date = html.escape(format_date(date_value))
    safe_link = html.escape(link, quote=True)
    safe_label = html.escape(content_label)

    message = (
        f"🌐 <b>{safe_source}</b>\n"
        f"📂 {safe_category} | {safe_type}\n"
        f"📅 {safe_date}\n\n"
        f"<b>{safe_title}</b>\n\n"
        f"{safe_label}:\n"
        f"{safe_description}\n\n"
        f"🔗 <a href=\"{safe_link}\">متن اصلی مطلب</a>"
    )

    # Telegram message limit is 4096 characters.
    if len(message) > 3900:
        message = message[:3850] + "\n\nادامه مطلب در لینک اصلی."

    return message


# =========================================================
# MAIN MONITOR
# =========================================================

def main():

    print("====================================")
    print("IRAN MEDIA RADAR STARTED")
    print("====================================")

    if not BOT_TOKEN or not CHAT_ID:
        print("ERROR: BOT_TOKEN or CHAT_ID is missing.")
        return

    setup_translation()

    history = load_history()

    print("Previously sent articles:", len(history))
    print("Maximum article age:", MAX_AGE_HOURS, "hours")
    print("Maximum messages per run:", MAX_SEND_PER_RUN)

    candidates = []

    total_entries = 0
    recent_entries = 0
    accepted_entries = 0
    old_entries = 0
    undated_entries = 0
    duplicate_entries = 0
    feed_errors = 0

    source_stats = {}

    for source in SOURCES:

        name = source["name"]

        stats = {
            "total": 0,
            "recent": 0,
            "accepted": 0,
            "old": 0,
            "undated": 0,
            "duplicates": 0,
            "error": False
        }

        print("\nChecking:", name)

        try:
            feed = fetch_feed(source)

            entries = feed.entries

            stats["total"] = len(entries)
            total_entries += len(entries)

            if not entries:
                print("No entries received.")
                source_stats[name] = stats
                continue

            for entry in entries:

                title = clean_html(
                    entry.get("title", "")
                )

                link = (
                    entry.get("link", "")
                    or entry.get("id", "")
                )

                summary = clean_html(
                    entry.get("summary", "")
                    or entry.get("description", "")
                )

                if not title or not link:
                    continue

                date_value = get_entry_date(entry)

                if not date_value:
                    stats["undated"] += 1
                    undated_entries += 1
                    continue

                if not is_recent(date_value):
                    stats["old"] += 1
                    old_entries += 1
                    continue

                stats["recent"] += 1
                recent_entries += 1

                article_id = make_article_id(entry)

                if article_id in history:
                    stats["duplicates"] += 1
                    duplicate_entries += 1
                    continue

                article_text = ""

                # Dedicated Iran feeds do not need an additional
                # relevance check. For general feeds, inspect the
                # article when the RSS description suggests Iran.
                if not source.get("iran_topic"):

                    if not is_about_iran(
                        source,
                        title,
                        summary,
                        ""
                    ):

                        if (
                            CORE_RE.search(summary)
                            or CONTEXT_RE.search(summary)
                        ):
                            article_text = extract_article(link)

                        if not is_about_iran(
                            source,
                            title,
                            summary,
                            article_text
                        ):
                            continue

                stats["accepted"] += 1
                accepted_entries += 1

                candidates.append({
                    "source": source,
                    "title": title,
                    "summary": summary,
                    "article_text": article_text,
                    "link": link,
                    "date": date_value,
                    "id": article_id
                })

            print(
                f"{name}: "
                f"total={stats['total']} | "
                f"recent={stats['recent']} | "
                f"accepted={stats['accepted']} | "
                f"old={stats['old']} | "
                f"undated={stats['undated']} | "
                f"duplicates={stats['duplicates']}"
            )

        except Exception as exc:

            stats["error"] = True
            feed_errors += 1

            print(
                f"FEED ERROR - {name}:",
                str(exc)[:300]
            )

        source_stats[name] = stats

    # Newest articles first.
    candidates.sort(
        key=lambda item: item["date"],
        reverse=True
    )

    print("\n====================================")
    print("Iran-related articles found:", len(candidates))
    print("====================================")

    sent_count = 0
    source_sent_counts = {}

    for item in candidates:

        if sent_count >= MAX_SEND_PER_RUN:
            break

        source = item["source"]
        source_name = source["name"]

        current_source_count = source_sent_counts.get(
            source_name,
            0
        )

        if current_source_count >= MAX_PER_SOURCE_PER_RUN:
            continue

        language = source.get("language", "en")

        # Prefer the article body if it was successfully extracted.
        original_text = (
            item["article_text"]
            or item["summary"]
        )

        if item["article_text"]:
            content_label = "ترجمه بخش در دسترس مقاله"
        else:
            content_label = "ترجمه توضیحات فید"

        translated_title = translate_text(
            item["title"],
            language
        )

        translated_description = translate_text(
            original_text[:5000],
            language
        )

        if not translated_title:
            print(
                "Translation failed for title:",
                item["title"][:100]
            )
            continue

        if not translated_description:
            translated_description = (
                "ترجمه توضیحات این مطلب در حال حاضر در دسترس نیست."
            )

        content_type = detect_content_type(
            source,
            item["title"],
            item["summary"]
        )

        message = make_telegram_message(
            source=source,
            title=translated_title,
            description=translated_description,
            date_value=item["date"],
            link=item["link"],
            content_type=content_type,
            content_label=content_label
        )

        print(
            "Sending:",
            source_name,
            "|",
            item["title"][:100]
        )

        success = send_telegram(message)

        if success:

            history.add(item["id"])

            sent_count += 1

            source_sent_counts[source_name] = (
                current_source_count + 1
            )

            print("Sent successfully.")

            time.sleep(1)

        else:
            print("Sending failed.")

    save_history(history)

    print("\n====================================")
    print("FINAL REPORT")
    print("====================================")

    print("Sources checked:", len(SOURCES))
    print("Total feed entries:", total_entries)
    print("Recent entries:", recent_entries)
    print("Iran-related candidates:", len(candidates))
    print("Sent articles:", sent_count)
    print("Duplicates:", duplicate_entries)
    print("Old entries:", old_entries)
    print("Undated entries:", undated_entries)
    print("Feed errors:", feed_errors)
    print("Saved article IDs:", len(history))

    print("\nSource-by-source report:")

    for name, stats in source_stats.items():

        status = "ERROR" if stats["error"] else "OK"

        print(
            f"{name}: {status} | "
            f"total={stats['total']} | "
            f"recent={stats['recent']} | "
            f"accepted={stats['accepted']} | "
            f"old={stats['old']} | "
            f"undated={stats['undated']} | "
            f"duplicates={stats['duplicates']}"
        )

    print("\nIRAN MEDIA RADAR FINISHED.")


if __name__ == "__main__":
    main()
