import os
import re
import json
import time
import html
import hashlib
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

# Fixed monitoring start time:
# December 30, 2026 - 19:16 Iran time
IRAN_TIMEZONE = timezone(timedelta(hours=3, minutes=30))

START_DATE = datetime(
    2026, 12, 30, 19, 16,
    tzinfo=IRAN_TIMEZONE
).astimezone(timezone.utc)

HISTORY_FILE = "sent_ids.json"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
)

HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "application/rss+xml, application/xml, text/xml, text/html, */*"
}


# =========================================================
# RSS SOURCES
# =========================================================

SOURCES = [

    # GENERAL INTERNATIONAL MEDIA

    {
        "name": "New York Times",
        "url": "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
        "iran_topic": False
    },
    {
        "name": "Washington Post",
        "url": "https://feeds.washingtonpost.com/rss/world",
        "iran_topic": False
    },
    {
        "name": "Wall Street Journal",
        "url": "https://feeds.content.dowjones.io/public/rss/RSSWorldNews",
        "iran_topic": False
    },
    {
        "name": "CNN",
        "url": "http://rss.cnn.com/rss/edition.rss",
        "iran_topic": False
    },
    {
        "name": "Fox News",
        "url": "https://moxie.foxnews.com/google-publisher/latest.xml",
        "iran_topic": False
    },
    {
        "name": "NBC News",
        "url": "https://feeds.nbcnews.com/nbcnews/public/news",
        "iran_topic": False
    },
    {
        "name": "Politico",
        "url": "https://rss.politico.com/politics-news.xml",
        "iran_topic": False
    },
    {
        "name": "Axios",
        "url": "https://api.axios.com/feed/",
        "iran_topic": False
    },
    {
        "name": "The Atlantic",
        "url": "https://www.theatlantic.com/feed/all/",
        "iran_topic": False
    },
    {
        "name": "Foreign Affairs",
        "url": "https://www.foreignaffairs.com/rss.xml",
        "iran_topic": False
    },
    {
        "name": "Foreign Policy",
        "url": "https://foreignpolicy.com/feed/",
        "iran_topic": False
    },
    {
        "name": "Financial Times",
        "url": "https://www.ft.com/rss/home",
        "iran_topic": False
    },
    {
        "name": "The Guardian",
        "url": "https://www.theguardian.com/world/rss",
        "iran_topic": False
    },
    {
        "name": "BBC",
        "url": "https://feeds.bbci.co.uk/news/world/rss.xml",
        "iran_topic": False
    },
    {
        "name": "Al Jazeera",
        "url": "https://www.aljazeera.com/xml/rss/all.xml",
        "iran_topic": False
    },
    {
        "name": "The Economist",
        "url": "https://www.economist.com/latest/rss.xml",
        "iran_topic": False
    },
    {
        "name": "Sky News",
        "url": "https://feeds.skynews.com/feeds/rss/world.xml",
        "iran_topic": False
    },
    {
        "name": "France 24",
        "url": "https://www.france24.com/en/rss",
        "iran_topic": False
    },
    {
        "name": "Deutsche Welle",
        "url": "https://rss.dw.com/xml/rss-en-all",
        "iran_topic": False
    },


    # IRAN-SPECIFIC FEEDS

    {
        "name": "New York Times - Iran",
        "url": "https://www.nytimes.com/svc/collections/v1/publish/https://www.nytimes.com/topic/destination/iran/rss.xml",
        "iran_topic": True
    },
    {
        "name": "New York Times - Middle East",
        "url": "https://rss.nytimes.com/services/xml/rss/nyt/MiddleEast.xml",
        "iran_topic": False
    },
    {
        "name": "The Guardian - Iran",
        "url": "https://www.theguardian.com/world/iran/rss",
        "iran_topic": True
    },
    {
        "name": "Foreign Affairs - Iran",
        "url": "https://www.foreignaffairs.com/feeds/region/iran/rss.xml",
        "iran_topic": True
    },
    {
        "name": "Foreign Policy - Iran",
        "url": "https://foreignpolicy.com/tag/iran/feed/",
        "iran_topic": True
    },
    {
        "name": "The Hill - Iran",
        "url": "https://thehill.com/tag/iran/feed/",
        "iran_topic": True
    },
    {
        "name": "The Intercept - Targeting Iran",
        "url": "https://theintercept.com/series/targeting-iran/feed/",
        "iran_topic": True
    },
    {
        "name": "Vox - Iran",
        "url": "https://www.vox.com/rss/iran/index.xml",
        "iran_topic": True
    },


    # ISRAELI MEDIA

    {
        "name": "The Times of Israel",
        "url": "https://www.timesofisrael.com/feed/",
        "iran_topic": False
    },
    {
        "name": "The Times of Israel - Israel and Region",
        "url": "https://www.timesofisrael.com/israel-and-the-region/feed/",
        "iran_topic": False
    },
    {
        "name": "Haaretz",
        "url": "https://www.haaretz.com/srv/israel-news-rss",
        "iran_topic": False
    },
    {
        "name": "Haaretz - Latest",
        "url": "https://www.haaretz.com/srv/haaretz-latest-headlines",
        "iran_topic": False
    },
    {
        "name": "The Jerusalem Post - Iran",
        "url": "https://www.jpost.com/rss/rssfeedsiran",
        "iran_topic": True
    },
    {
        "name": "Ynet - Hebrew",
        "url": "https://www.ynet.co.il/Integration/StoryRss2.xml",
        "iran_topic": False
    },
    {
        "name": "Ynet - Hebrew Breaking",
        "url": "https://www.ynet.co.il/Integration/StoryRss1854.xml",
        "iran_topic": False
    },


    # THINK TANKS

    {
        "name": "FDD - Iran",
        "url": "https://www.fdd.org/issue/iran/feed/",
        "iran_topic": True
    },
    {
        "name": "RUSI - Latest Publications",
        "url": "https://www.rusi.org/rss/latest-publications.xml",
        "iran_topic": False
    },
    {
        "name": "RUSI - Latest Commentary",
        "url": "https://www.rusi.org/rss/latest-commentary.xml",
        "iran_topic": False
    },
    {
        "name": "Chatham House",
        "url": "https://www.chathamhouse.org/path/whatsnew.xml",
        "iran_topic": False
    },


    # SPECIALIZED SOURCES

    {
        "name": "USNI News - Iran",
        "url": "https://news.usni.org/category/foreign-forces/iran/feed",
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

    # Reject every article published before monitoring began.
    if date_value < START_DATE:
        return False

    # Keep the existing maximum-age protection as well.
    cutoff = datetime.now(timezone.utc) - timedelta(
        hours=MAX_AGE_HOURS
    )

    return date_value >= cutoff


def format_date(date_value):

    if not date_value:
        return "Unknown date"

    return date_value.astimezone(
        IRAN_TIMEZONE
    ).strftime("%B %d, %Y")


# =========================================================
# HTML CLEANING
# =========================================================

def clean_html(value):

    if not value:
        return ""

    soup = BeautifulSoup(
        str(value),
        "html.parser"
    )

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


# =========================================================
# RSS FETCHING
# =========================================================

def fetch_feed(source):

    response = requests.get(
        source["url"],
        headers=HEADERS,
        timeout=25
    )

    response.raise_for_status()

    return feedparser.parse(response.content)


# =========================================================
# ARTICLE EXTRACTION
# =========================================================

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

        selectors = [
            "article",
            "main",
            '[itemprop="articleBody"]',
            ".article-body",
            ".article__body",
            ".story-body",
            ".entry-content",
            ".post-content",
            ".content__article-body"
        ]

        for selector in selectors:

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

        print(
            "Article extraction error:",
            str(exc)[:250]
        )

        return ""


# =========================================================
# IRAN RELEVANCE FILTER
# =========================================================

def count_core_mentions(text):

    if not text:
        return 0

    return len(CORE_RE.findall(text))


def is_about_iran(
    source,
    title,
    summary,
    article_text=""
):

    if source.get("iran_topic"):
        return True

    title = title or ""
    summary = summary or ""
    article_text = article_text or ""

    title_core = count_core_mentions(title)
    summary_core = count_core_mentions(summary)
    article_core = count_core_mentions(article_text)

    title_context = bool(
        CONTEXT_RE.search(title)
    )

    # Direct Iran-related headlines are accepted.
    if title_core > 0 and not title_context:
        return True

    # Iran-backed alone is not enough.
    if title_context and title_core == 0:
        return False

    combined_count = (
        title_core + summary_core + article_core
    )

    if combined_count >= 3:
        return True

    if summary_core > 0 and article_core >= 2:
        return True

    return False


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

        print(
            "History loading error:",
            str(exc)
        )

        return set()


def save_history(history):

    try:

        history_list = sorted(history)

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

        print(
            "History saving error:",
            str(exc)
        )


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

        print(
            "Telegram sending error:",
            str(exc)
        )

        return False


# =========================================================
# TELEGRAM MESSAGE FORMAT
# =========================================================

def make_telegram_message(
    source,
    original_title,
    date_value,
    link
):

    # Remove feed descriptions such as "- Iran"
    source_name = source["name"].split(" - ")[0]

    safe_source = html.escape(source_name)
    safe_title = html.escape(original_title)
    safe_date = html.escape(format_date(date_value))
    safe_link = html.escape(link, quote=True)

    message = (
        f"<b>{safe_source}</b>\n\n"
        f"{safe_date}\n\n"
        f"<b>Title:</b>\n"
        f"{safe_title}\n\n"
        f'<a href="{safe_link}">Link</a>'
    )

    return message


# =========================================================
# MAIN MONITOR
# =========================================================

def main():

    print("====================================")
    print("IRAN MEDIA RADAR STARTED")
    print("====================================")

    if not BOT_TOKEN or not CHAT_ID:

        print(
            "ERROR: BOT_TOKEN or CHAT_ID is missing."
        )

        return

    history = load_history()

    print(
        "Previously sent articles:",
        len(history)
    )

    print(
        "Monitoring start time:",
        START_DATE.astimezone(IRAN_TIMEZONE).strftime(
            "%Y-%m-%d %H:%M:%S Iran time"
        )
    )

    print(
        "Maximum article age:",
        MAX_AGE_HOURS,
        "hours"
    )

    print(
        "Number of sources:",
        len(SOURCES)
    )

    candidates = []

    total_entries = 0
    recent_entries = 0
    accepted_entries = 0
    old_entries = 0
    undated_entries = 0
    duplicate_entries = 0
    feed_errors = 0

    source_stats = {}

    # -----------------------------------------------------
    # CHECK ALL SOURCES
    # -----------------------------------------------------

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

                # Iran-specific feeds are accepted directly.
                # General feeds receive an additional relevance check.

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

    # -----------------------------------------------------
    # SORT BY PUBLICATION DATE
    # -----------------------------------------------------

    candidates.sort(
        key=lambda item: item["date"],
        reverse=True
    )

    print("\n====================================")

    print(
        "Iran-related articles found:",
        len(candidates)
    )

    print("====================================")

    # -----------------------------------------------------
    # SEND ALL NEW ARTICLES
    # NO TOTAL LIMIT
    # NO PER-SOURCE LIMIT
    # -----------------------------------------------------

    sent_count = 0

    for item in candidates:

        source = item["source"]
        source_name = source["name"]

        message = make_telegram_message(
            source=source,
            original_title=item["title"],
            date_value=item["date"],
            link=item["link"]
        )

        print(
            "Sending:",
            source_name,
            "|",
            item["title"][:120]
        )

        success = send_telegram(message)

        if success:

            history.add(item["id"])

            sent_count += 1

            print("Sent successfully.")

            # Small pause to avoid Telegram rate limits.
            time.sleep(1)

        else:

            print("Sending failed.")

    # -----------------------------------------------------
    # SAVE HISTORY
    # -----------------------------------------------------

    save_history(history)

    # -----------------------------------------------------
    # FINAL REPORT
    # -----------------------------------------------------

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

        status = (
            "ERROR"
            if stats["error"]
            else "OK"
        )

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
