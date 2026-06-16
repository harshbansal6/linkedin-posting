#!/usr/bin/env python3
"""DB Bridge: Called by Express server for SQLite operations. Outputs JSON."""
import sqlite3, json, sys, uuid, hashlib, os
from datetime import datetime, timezone

DB_PATH = "/home/team/shared/cyberpulse/cyberpulse.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def json_rows(rows):
    return [dict(r) for r in rows]

def api_get_articles():
    conn = get_conn()
    search = sys.argv[2] if len(sys.argv) > 2 else None
    source = sys.argv[3] if len(sys.argv) > 3 else None
    severity = sys.argv[4] if len(sys.argv) > 4 else None
    
    query = "SELECT * FROM articles WHERE 1=1"
    params = []
    if search:
        query += " AND (title LIKE ? OR summary LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    if source:
        query += " AND source = ?"
        params.append(source)
    if severity:
        query += " AND severity = ?"
        params.append(severity)
    query += " ORDER BY COALESCE(publish_date, curated_at) DESC LIMIT 100"
    
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return json_rows(rows)

def api_get_article_by_id():
    aid = sys.argv[2]
    conn = get_conn()
    row = conn.execute("SELECT * FROM articles WHERE id = ?", (aid,)).fetchone()
    conn.close()
    return dict(row) if row else {"error": "not found"}

def api_get_posts():
    conn = get_conn()
    article_id = sys.argv[2] if len(sys.argv) > 2 else None
    tone = sys.argv[3] if len(sys.argv) > 3 else None
    
    query = """SELECT p.*, a.title as article_title, a.source as article_source,
               a.severity as article_severity
               FROM posts p JOIN articles a ON p.article_id = a.id WHERE 1=1"""
    params = []
    if article_id:
        query += " AND p.article_id = ?"
        params.append(article_id)
    if tone:
        query += " AND p.tone = ?"
        params.append(tone)
    query += " ORDER BY p.created_at DESC"
    
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return json_rows(rows)

def api_save_post():
    data = json.loads(sys.argv[2])
    conn = get_conn()
    post_id = data.get("id", hashlib.sha256(f"{data['article_id']}::{data.get('tone','technical')}::{datetime.now().isoformat()}".encode()).hexdigest()[:24])
    
    conn.execute("""INSERT OR REPLACE INTO posts
        (id, article_id, content, tone, image_url, status, scheduled_at, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))""",
        (post_id, data["article_id"], data["content"], data.get("tone","technical"),
         data.get("image_url",""), data.get("status","draft"), data.get("scheduled_at")))
    conn.commit()
    conn.close()
    return {"id": post_id, "status": "saved"}

def api_get_sources():
    conn = get_conn()
    rows = conn.execute("SELECT DISTINCT source FROM articles ORDER BY source").fetchall()
    conn.close()
    return [r["source"] for r in rows]

def api_get_settings():
    conn = get_conn()
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}

def api_save_settings():
    data = json.loads(sys.argv[2])
    conn = get_conn()
    for key, value in data.items():
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))
    conn.commit()
    conn.close()
    return {"status": "saved"}

def api_get_stats():
    conn = get_conn()
    stats = {
        "total_articles": conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0],
        "total_posts": conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0],
        "articles_with_posts": conn.execute("SELECT COUNT(DISTINCT article_id) FROM posts").fetchone()[0],
        "by_severity": {r["severity"]: r["c"] for r in conn.execute("SELECT severity, COUNT(*) as c FROM articles GROUP BY severity").fetchall()},
        "by_source": {r["source"]: r["c"] for r in conn.execute("SELECT source, COUNT(*) as c FROM articles GROUP BY source").fetchall()},
        "by_tone": {r["tone"]: r["c"] for r in conn.execute("SELECT tone, COUNT(*) as c FROM posts GROUP BY tone").fetchall()},
    }
    conn.close()
    return stats

def api_trigger_scrape():
    """Run the scraper via subprocess."""
    import subprocess
    result = subprocess.run(
        ["bash", "/home/team/shared/cyberpulse/run.sh"],
        capture_output=True, text=True, timeout=120
    )
    # Parse result for key info
    lines = result.stdout.split('\n')
    new_articles = 0
    for line in lines:
        if 'new articles' in line.lower() or 'Scrape complete' in line:
            import re
            m = re.search(r'(\d+) new', line)
            if m: new_articles = int(m.group(1))
    return {"status": "completed", "new_articles": new_articles, "stdout": result.stdout[-500:], "stderr": result.stderr[-500:]}

commands = {
    "get_articles": api_get_articles,
    "get_article": api_get_article_by_id,
    "get_posts": api_get_posts,
    "save_post": api_save_post,
    "get_sources": api_get_sources,
    "get_settings": api_get_settings,
    "save_settings": api_save_settings,
    "get_stats": api_get_stats,
    "trigger_scrape": api_trigger_scrape,
}

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"error": "No command specified"}))
        sys.exit(1)
    
    cmd = sys.argv[1]
    if cmd in commands:
        result = commands[cmd]()
        print(json.dumps(result, default=str))
    else:
        print(json.dumps({"error": f"Unknown command: {cmd}"}))
        sys.exit(1)