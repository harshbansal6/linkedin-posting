#!/usr/bin/env python3
"""
CyberPulse AI - News Curation Scraper
Fetches cybersecurity news from top RSS feeds, parses them,
and stores curated articles in the SQLite database.
"""

import sqlite3
import feedparser
import requests
import re
import hashlib
import time
import logging
from datetime import datetime, timezone
from typing import Optional

# ── Logging ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("cyberpulse-scraper")

# ── Database ────────────────────────────────────────────────────────────
DB_PATH = "/home/team/shared/cyberpulse/cyberpulse.db"

# ── RSS Feed Sources ────────────────────────────────────────────────────
RSS_FEEDS = {
    "BleepingComputer": "https://www.bleepingcomputer.com/feed/",
    "The Hacker News": "https://feeds.feedburner.com/TheHackersNews",
    "Krebs on Security": "https://krebsonsecurity.com/feed/",
    "Schneier on Security": "https://www.schneier.com/feed/atom/",
    "PortSwigger Research": "https://portswigger.net/research/rss",
    "SANS ISC": "https://isc.sans.edu/rssfeed.xml",
    "CISA Bulletins": "https://www.cisa.gov/cybersecurity-advisories/feed.xml",
    "Dark Reading": "https://www.darkreading.com/rss/all.xml",
    # AI & LLM sources
    "TechCrunch AI": "https://techcrunch.com/category/artificial-intelligence/feed/",
    "VentureBeat AI": "https://venturebeat.com/category/ai/feed/",
}

# ── AI Sources (for category classification) ──────────────────────────
AI_SOURCES = {"TechCrunch AI", "VentureBeat AI", "OpenAI News"}

# ── AI Severity Keywords ──────────────────────────────────────────────
AI_SEVERITY_HIGH = re.compile(
    r"\b(leak|breach|data.exposure|prompt.injection|"
    r"jailbreak|bias.crisis|regulation|ban|shutdown|safety.incident)\b",
    re.IGNORECASE,
)
AI_SEVERITY_MEDIUM = re.compile(
    r"\b(funding|regulation|policy|lawsuit|patent|"
    r"launch|release|update|research|breakthrough)\b",
    re.IGNORECASE,
)

# ── Severity Keywords ──────────────────────────────────────────────────
SEVERITY_HIGH = re.compile(
    r"\b(critical|zero.day|0.day|ransomware|CVE-\d{4}-\d{4,7}|"
    r"data.breach|exploit|remote.code.execution|RCE|unpatched)\b",
    re.IGNORECASE,
)
SEVERITY_MEDIUM = re.compile(
    r"\b(vulnerability|patch|update|malware|phishing|CVE-|"
    r"denial.of.service|privilege.escalation|XSS|SQL.injection)\b",
    re.IGNORECASE,
)


def init_db() -> sqlite3.Connection:
    """Create the database and schema if they don't exist."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS articles (
            id          TEXT PRIMARY KEY,
            title       TEXT NOT NULL,
            url         TEXT NOT NULL UNIQUE,
            source      TEXT NOT NULL,
            summary     TEXT,
            publish_date TEXT,
            severity    TEXT DEFAULT 'unknown',
            content     TEXT,
            category    TEXT DEFAULT 'security',
            curated_at  TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS posts (
            id          TEXT PRIMARY KEY,
            article_id  TEXT NOT NULL,
            content     TEXT NOT NULL,
            tone        TEXT DEFAULT 'technical',
            image_url   TEXT,
            status      TEXT DEFAULT 'draft',
            scheduled_at TEXT,
            created_at  TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (article_id) REFERENCES articles(id)
        );

        CREATE TABLE IF NOT EXISTS settings (
            key   TEXT PRIMARY KEY,
            value TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_articles_publish_date
            ON articles(publish_date DESC);
        CREATE INDEX IF NOT EXISTS idx_articles_severity
            ON articles(severity);
        CREATE INDEX IF NOT EXISTS idx_posts_status
            ON posts(status);
    """)

    # Seed default settings
    defaults = {
        "last_scrape": "",
        "sources_enabled": ",".join(RSS_FEEDS.keys()),
        "scrape_interval_minutes": "30",
        "auto_generate_posts": "true",
    }
    for k, v in defaults.items():
        conn.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v)
        )

    conn.commit()
    log.info("Database initialized at %s", DB_PATH)
    return conn


def article_id(url: str, title: str) -> str:
    """Generate a deterministic unique ID from article URL + title."""
    raw = f"{url}::{title}"
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


def classify_severity(title: str, summary: str, source: str = "") -> str:
    """Classify article severity based on content and source."""
    text = f"{title} {summary or ''}"
    
    # Check if it's an AI source first
    if source in AI_SOURCES:
        if AI_SEVERITY_HIGH.search(text):
            return "high"
        if AI_SEVERITY_MEDIUM.search(text):
            return "medium"
        return "low"
    
    # Default security classification
    if SEVERITY_HIGH.search(text):
        return "high"
    if SEVERITY_MEDIUM.search(text):
        return "medium"
    return "low"


def classify_category(source: str, title: str, summary: str) -> str:
    """Classify article as 'ai' or 'security' based on source and content."""
    if source in AI_SOURCES:
        return "ai"
    # Also check content for AI keywords even from security sources
    text = f"{title} {summary or ''}".lower()
    ai_keywords = [
        "artificial intelligence", "machine learning", "llm", "large language model",
        "generative ai", "gpt", "gemini", "claude", "openai", "anthropic",
        "neural network", "deep learning", "ai model", "transformer",
    ]
    if any(kw in text for kw in ai_keywords):
        return "ai"
    return "security"


def clean_html(text: Optional[str]) -> str:
    """Strip HTML tags and clean whitespace."""
    if not text:
        return ""
    clean = re.sub(r"<[^>]+>", " ", text)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean[:2000]  # cap length


def fetch_feed(name: str, url: str) -> list[dict]:
    """Fetch and parse a single RSS/Atom feed. Returns list of articles."""
    articles = []
    try:
        log.info("Fetching: %s (%s)", name, url)
        resp = requests.get(url, timeout=30, headers={
            "User-Agent": "CyberPulseAI/1.0 (news curator)"
        })
        resp.raise_for_status()
        feed = feedparser.parse(resp.content)

        for entry in feed.entries[:30]:  # max 30 per source
            title = clean_html(getattr(entry, "title", ""))
            link = getattr(entry, "link", "")
            if not title or not link:
                continue

            summary = clean_html(
                getattr(entry, "summary", "")
                or getattr(entry, "description", "")
                or getattr(entry, "content", [{}])[0].get("value", "")
                if hasattr(entry, "content") and entry.content
                else getattr(entry, "summary", "")
            )

            # Parse published date
            pub_date = None
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                try:
                    pub_date = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc).isoformat()
                except Exception:
                    pass
            if not pub_date and hasattr(entry, "published"):
                pub_date = entry.published

            content = clean_html(
                getattr(entry, "content", [{}])[0].get("value", "")
                if hasattr(entry, "content") and entry.content
                else summary
            )

            severity = classify_severity(title, summary, name)
            category = classify_category(name, title, summary)

            articles.append({
                "id": article_id(link, title),
                "title": title,
                "url": link,
                "source": name,
                "summary": summary[:1000],
                "publish_date": pub_date,
                "severity": severity,
                "content": content[:5000],
                "category": category,
            })

        log.info("  → %s: %d articles parsed", name, len(articles))
    except requests.RequestException as e:
        log.warning("  ✗ %s: request failed: %s", name, e)
    except Exception as e:
        log.warning("  ✗ %s: parse error: %s", name, e)

    return articles


def deduplicate_and_store(conn: sqlite3.Connection, articles: list[dict]) -> tuple[int, int]:
    """Insert articles, skipping duplicates. Returns (inserted, skipped)."""
    inserted = 0
    skipped = 0
    for art in articles:
        try:
            conn.execute(
                """INSERT INTO articles
                   (id, title, url, source, summary, publish_date, severity, content, category)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    art["id"],
                    art["title"],
                    art["url"],
                    art["source"],
                    art["summary"],
                    art["publish_date"],
                    art["severity"],
                    art["content"],
                    art.get("category", "security"),
                ),
            )
            inserted += 1
        except sqlite3.IntegrityError:
            skipped += 1
    conn.commit()
    return inserted, skipped


def run_scrape(conn: sqlite3.Connection) -> dict:
    """Run the full scrape cycle across all configured feeds."""
    total_inserted = 0
    total_skipped = 0
    source_counts = {}

    for name, url in RSS_FEEDS.items():
        articles = fetch_feed(name, url)
        inserted, skipped = deduplicate_and_store(conn, articles)
        total_inserted += inserted
        total_skipped += skipped
        source_counts[name] = {"found": len(articles), "inserted": inserted, "skipped": skipped}

    # Update last_scrape timestamp
    now = datetime.now(timezone.utc).isoformat()
    conn.execute("UPDATE settings SET value = ? WHERE key = 'last_scrape'", (now,))
    conn.commit()

    return {
        "timestamp": now,
        "total_inserted": total_inserted,
        "total_skipped": total_skipped,
        "source_counts": source_counts,
    }


def verify_database(conn: sqlite3.Connection) -> dict:
    """Verify database contents and return summary stats."""
    row_count = conn.execute("SELECT COUNT(*) as c FROM articles").fetchone()["c"]
    severity_counts = {
        row["severity"]: row["c"]
        for row in conn.execute(
            "SELECT severity, COUNT(*) as c FROM articles GROUP BY severity"
        ).fetchall()
    }
    source_counts = {
        row["source"]: row["c"]
        for row in conn.execute(
            "SELECT source, COUNT(*) as c FROM articles GROUP BY source"
        ).fetchall()
    }
    recent = conn.execute(
        "SELECT title, source, severity, publish_date FROM articles ORDER BY publish_date DESC LIMIT 5"
    ).fetchall()

    settings = {
        row["key"]: row["value"]
        for row in conn.execute("SELECT key, value FROM settings").fetchall()
    }

    return {
        "total_articles": row_count,
        "by_severity": severity_counts,
        "by_source": source_counts,
        "recent_articles": [
            {
                "title": r["title"][:80],
                "source": r["source"],
                "severity": r["severity"],
                "publish_date": r["publish_date"],
            }
            for r in recent
        ],
        "settings": settings,
    }


if __name__ == "__main__":
    import json

    conn = init_db()

    log.info("=" * 60)
    log.info("CyberPulse AI - Starting news curation scrape")
    log.info("=" * 60)

    result = run_scrape(conn)

    log.info("Scrape complete: %d new articles, %d skipped",
             result["total_inserted"], result["total_skipped"])
    for src, cnt in result["source_counts"].items():
        if cnt["found"] > 0:
            log.info("  %s: %d found, %d new, %d dupes",
                     src, cnt["found"], cnt["inserted"], cnt["skipped"])

    log.info("")
    log.info("=" * 60)
    log.info("Database Verification")
    log.info("=" * 60)
    stats = verify_database(conn)
    log.info("Total articles: %d", stats["total_articles"])
    log.info("By severity: %s", json.dumps(stats["by_severity"]))
    log.info("By source: %s", json.dumps(stats["by_source"]))
    log.info("\nRecent articles:")
    for art in stats["recent_articles"]:
        log.info("  [%s] [%s] %s", art["severity"].upper(), art["source"], art["title"])
    log.info("\nSettings: %s", json.dumps(stats["settings"], indent=2))

    conn.close()
    log.info("\n✓ Scrape completed successfully!")