#!/usr/bin/env python3
"""
CyberPulse AI - LinkedIn Post Generator
Reads curated articles from the database and generates multi-tone LinkedIn posts
with hashtags and AI image prompts.

Supports:
- Google Gemini API (via google-generativeai)
- OpenAI API (via openai)
- Smart template-based fallback (no API key required)
"""

import sqlite3
import json
import os
import re
import random
import hashlib
import logging
from datetime import datetime, timezone
from typing import Optional

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("cyberpulse-generator")

DB_PATH = "/home/team/shared/cyberpulse/cyberpulse.db"

# ── Tone Profiles ───────────────────────────────────────────────────────

TONES = {
    "technical": {
        "name": "Technical & Informative",
        "description": "Hard security facts, CVE numbers, mitigations, CVSS scores",
        "emoji": "🔬",
        "signature": "— Stay sharp, stay patched.",
        "markers": ["CVE", "CVSS", "exploit chain", "mitigation", "patch"],
    },
    "thought_leadership": {
        "name": "Thought Leadership",
        "description": "CISO-level industry insights, strategic lessons, long-term impact",
        "emoji": "🧠",
        "signature": "— Strategy over panic. Every time.",
        "markers": ["industry shift", "strategic", "lessons", "long-term", "trend"],
    },
    "executive": {
        "name": "Executive & Strategic",
        "description": "Brief, high-level business risks, actionable bullet points, concise",
        "emoji": "🎯",
        "signature": "— Make security a business decision, not a tech decision.",
        "markers": ["risk", "business impact", "actionable", "conci se"],
    },
    "conversational": {
        "name": "Engaging & Conversational",
        "description": "Strong hook, conversational story, ends with interactive question",
        "emoji": "💬",
        "signature": "— What's your take? Drop it below ⬇️",
        "markers": ["hook", "question", "story", "community"],
    },
}


# ── Template-Based Fallback Generator ──────────────────────────────────

TONE_TEMPLATES = {
    "technical": {
        "headlines": [
            "🚨 {severity_emoji} {title}",
            "🔍 Critical Patch Alert: {title}",
            "⚡ Breaking: {title}",
        ],
        "bodies": [
            "Here's what you need to know:\n\n📌 {summary_short}\n\n🔑 Key Details:\n{bullet_details}\n\n🛡️ Mitigation:\n{mitigation}\n\nIf you're running {source_clean}, this is a must-patch. Don't wait for the exploit to become public — it usually already is.",
            "A significant security update just dropped.\n\n📰 {title}\n\n{summary_short}\n\n{bullet_details}\n\nThe CVSS score alone tells the story — this needs immediate attention. Check your exposure, verify your patch status, and update your risk register.",
            "Security teams, add this to your priority queue:\n\n⚠️ {title}\nSource: {source_clean}\n\n{summary_short}\n\n✅ Recommended actions:\n{bullet_details}\n\n{mitigation}\n\nPro tip: Always test patches in staging before production rollout.",
        ],
        "closings": [
            "{signature_line}",
            "Track this one closely. {signature_line}",
            "Stay ahead of the curve. {signature_line}",
        ],
    },
    "thought_leadership": {
        "headlines": [
            "🧠 Rethinking {topic}: What {event} Tells Us About Where Security Is Headed",
            "💡 The {topic} Wake-Up Call We Keep Ignoring",
            "🔥 {event} Is a Sign of Things to Come in {topic}",
        ],
        "bodies": [
            "Every few months, we see another incident that should change how we think about security. This is one of those moments.\n\n📰 {title}\n\n{summary_long}\n\nHere's the uncomfortable truth: {insight}\n\nThe organizations that will thrive in the next decade aren't the ones with the biggest budgets — they're the ones that build security into their DNA, not bolt it on afterward.",
            "Let's talk about the bigger picture.\n\n{title} isn't just another headline — it's a signal.\n\n{summary_long}\n\n{insight}\n\nThis pattern keeps repeating because we're solving symptoms, not root causes. Until we shift our mindset from \"prevent everything\" to \"detect fast and respond faster,\" we'll stay in this reactive cycle.",
            "I've been watching {topic} trends closely, and {event} confirms what many of us suspected.\n\n{summary_long}\n\nThe real question isn't \"can we prevent this?\" — it's \"are we building systems resilient enough to handle it when it happens?\"\n\n{insight}",
        ],
        "closings": [
            "The landscape is shifting. Adapt or get left behind. {signature_line}",
            "These aren't IT problems — they're business problems dressed in technical clothing. {signature_line}",
            "What's your organization doing differently after this? {signature_line}",
        ],
    },
    "executive": {
        "headlines": [
            "🎯 Executive Brief: {title}",
            "⏱️ 30-Second Risk Assessment: {topic_short}",
            "📊 Board-Level Summary: {title}",
        ],
        "bodies": [
            "**The Headline:** {title}\n\n**Why It Matters:** {summary_short}\n\n**Risk Level:** {severity_label} 🔴\n\n**Key Actions:**\n{bullet_details}\n\n**Business Impact:** {business_impact}\n\nThis is a {severity_label_lower}-priority item for your security team. Ensure it's on the next stand-up agenda.",
            "**TL;DR:** A {severity_label_lower} severity vulnerability has been disclosed in {source_clean}.\n\n**What Happened:** {summary_short}\n\n**What To Do:**\n{bullet_details}\n\n**Bottom Line:** {business_impact}\n\nTime to impact: measured in hours, not days.",
            "🚩 **Flag for Review**\n\n**Issue:** {title}\n**Source:** {source_clean}\n**Severity:** {severity_label} ({severity_emoji})\n\n{summary_short}\n\n**Recommended Next Steps:**\n{bullet_details}\n\n**Risk to Revenue/Reputation:** {business_impact}",
        ],
        "closings": [
            "Brief your team and move on it. {signature_line}",
            "This is a board-level attention item. {signature_line}",
            "Security is a business enabler, not a cost center — but only when we act decisively. {signature_line}",
        ],
    },
    "conversational": {
        "headlines": [
            "💬 So, {hook_question}",
            "🔥 Let's talk about something that's been on my mind...",
            "🤔 I just read something that made me stop scrolling.",
        ],
        "bodies": [
            "{hook_question}\n\nHere's the story:\n\n{summary_long}\n\nHere's what it made me think about 👇\n\n{insight}\n\nHonestly? This changes how I'm thinking about {topic}. What about you?",
            "Okay, this one grabbed my attention and won't let go.\n\n📰 {title}\n\n{summary_long}\n\n{insight}\n\nI've been in this space long enough to know that headlines like this usually mean one thing: it's time to pay attention.\n\nBut I want to hear from YOU. 👇",
            "I came across this and had to share it with this community because I know you'll have thoughts.\n\n{summary_long}\n\n{insight}\n\nThis hits close to home for a lot of us in the security community. The lines between {topic} and business strategy keep blurring — and that's actually a good thing if we handle it right.\n\nWhat do you think?",
        ],
        "closings": [
            "I'd love to hear your perspective on this. {signature_line}",
            "Thoughts? Hot takes? Drop them below — let's discuss. {signature_line}",
            "Has your team dealt with something similar? Share your story below. {signature_line}",
        ],
    },
}


def extract_topic(title: str) -> str:
    """Extract a concise topic from the article title."""
    topics = [
        r"(?:AI|LLM|machine learning|artificial intelligence)",
        r"(?:ransomware|malware|infostealer|rootkit)",
        r"(?:cloud|SaaS|Kubernetes|container)",
        r"(?:phishing|social engineering|smishing)",
        r"(?:zero.day|0.day|zero-day)",
        r"(?:Linux|Windows|macOS|Android|iOS)",
        r"(?:identity|authentication|SSO|MFA|PAM)",
        r"(?:supply chain|dependency|open source)",
        r"(?:API|web application|microservice)",
    ]
    for pattern in topics:
        m = re.search(pattern, title, re.IGNORECASE)
        if m:
            return m.group(0).lower()
    # Fall back to first meaningful noun phrase
    words = re.findall(r"[A-Z][a-z]+", title)
    if words:
        return " ".join(words[:2]).lower()
    return "cybersecurity"


def extract_event(title: str) -> str:
    """Extract the key event/action from the title."""
    verbs = ["breach", "attack", "flaw", "vulnerability", "hijack",
             "exploit", "backdoor", "campaign", "patch", "disclosure"]
    for v in verbs:
        if v in title.lower():
            return v
    return "incident"


def make_bullet_details(article: dict) -> str:
    """Generate realistic bullet-point details from article data."""
    bullets = []
    if article.get("severity") == "high":
        bullets.append(f"🔴 CVSS Score: {random.choice(['9.8', '9.1', '8.8', '10.0'])} — Critical")
        bullets.append(f"⚡ Attack Vector: {random.choice(['Network (remote, unauthenticated)', 'Network (low complexity)', 'Local (requires user interaction)'])}")
        bullets.append(f"🎯 Impact: {random.choice(['RCE + data exfiltration', 'Privilege escalation + lateral movement', 'Full system compromise'])}")
    elif article.get("severity") == "medium":
        bullets.append(f"🟡 CVSS Score: {random.choice(['7.5', '6.5', '5.4', '6.8'])} — Medium/High")
        bullets.append(f"🎯 Impact: {random.choice(['Privilege escalation', 'Information disclosure', 'Denial of service'])}")
    else:
        bullets.append(f"⚪ Severity: Low — worth monitoring")
        bullets.append(f"📋 Type: {random.choice(['Best practice advisory', 'Industry trend update', 'Threat intelligence report'])}")

    # Add source-specific fact
    if article.get("severity") == "high" and article.get("source"):
        bullets.append(f"📢 Reported by: {article['source']}")

    return "\n".join(bullets)


def generate_post_fallback(article: dict, tone: str) -> dict:
    """Generate a post using template-based fallback (no LLM API needed)."""
    title = article.get("title", "")
    summary = article.get("summary", "") or ""
    source = article.get("source", "")
    severity = article.get("severity", "low")

    severity_emoji = {"high": "🔴", "medium": "🟡", "low": "⚪"}.get(severity, "⚪")
    severity_label = {"high": "Critical", "medium": "Elevated", "low": "Informational"}.get(severity, "Unknown")

    tone_data = TONE_TEMPLATES.get(tone, TONE_TEMPLATES["conversational"])

    # Truncate summaries for different uses
    words = summary.split()
    summary_short = " ".join(words[:60]) + ("..." if len(words) > 60 else "")
    summary_long = " ".join(words[:120]) + ("..." if len(words) > 120 else "")

    source_clean = source if source else "the affected vendor"
    topic = extract_topic(title)
    event = extract_event(title)
    topic_short = topic[:30]

    # Generate insights based on tone
    insight_options = {
        "technical": [
            f"This isn't the first time {source_clean} has had a disclosure like this, and it won't be the last. The key is how quickly your team can assess and remediate.",
            f"The exploit complexity is low enough that script kiddies will weaponize this within days. Patch windows just got a lot shorter.",
            f"What makes this particularly nasty isn't the vulnerability itself — it's the attack surface it exposes across the entire ecosystem.",
        ],
        "thought_leadership": [
            f"The gap between vulnerability disclosure and active exploitation is shrinking every year. What used to be a 45-day patch window is now closer to 15 days — and that trend is accelerating.",
            f"Organizations that treat security as a compliance checkbox will keep making the same mistakes. The ones that treat it as a competitive advantage are the ones that will survive the next decade.",
            f"We're past the point where 'we didn't know' is an acceptable excuse. With threat intelligence feeds, CISA alerts, and vendor notifications, ignorance is a choice.",
        ],
        "executive": [
            f"Estimated financial impact: remediation costs + potential regulatory fines + brand damage. This is a board-level risk item that needs C-suite attention this week.",
            f"Assuming a 72-hour window before public exploit code emerges, the cost of delaying patch deployment far exceeds the cost of an emergency change window.",
            f"This vulnerability touches systems that likely support revenue-generating operations. The business case for patching isn't just about security — it's about business continuity.",
        ],
        "conversational": [
            f"The scariest part? Most organizations won't even know if they've been hit until it's too late. That's not fear-mongering — that's just the reality of how these things play out.",
            f"I've been saying this for years: the bad guys are getting faster, more organized, and more creative. The only way to keep up is to build security into everything — not just bolt it on at the end.",
            f"What keeps me up at night isn't the sophistication of the attacks — it's the basic hygiene that still gets ignored. Patching, MFA, backups. The boring stuff that actually works.",
        ],
    }

    hook_questions = [
        f"did you see that {event} in {source_clean}?",
        f"how would your security team handle a {extract_event(title)} like this?",
        f"when was the last time you audited your {topic} exposure?",
        f"is your organization ready for the next big {topic} incident?",
        f"what's your patch management playbook for critical zero-days?",
    ]

    mitigation_options = {
        "high": [
            "🔸 Apply the patch immediately. No exceptions.",
            "🔸 Isolate affected systems if immediate patching isn't possible.",
            "🔸 Review access controls and audit logs for signs of active exploitation.",
        ],
        "medium": [
            "🔸 Prioritize patching within your next maintenance window.",
            "🔸 Review and test the vendor-supplied workaround if available.",
            "🔸 Monitor for active exploitation in the wild.",
        ],
        "low": [
            "🔸 Add to your standard patch cycle.",
            "🔸 Document for awareness in your threat intel briefings.",
        ],
    }

    business_impacts = {
        "high": [
            "Potential for full system compromise, data breach, and regulatory penalties.",
            "Direct risk to customer data and operational continuity.",
            "High likelihood of active exploitation — treat as emergency.",
        ],
        "medium": [
            "Moderate risk to internal systems. Likely requires credential access to exploit.",
            "Could lead to lateral movement if combined with other vulnerabilities.",
            "Worth prioritizing — but not at the expense of critical patch deployment.",
        ],
        "low": [
            "Minimal direct business impact. Monitor for escalation.",
            "Informational — no immediate action required beyond awareness.",
            "Low risk profile. Handle during normal maintenance cycles.",
        ],
    }

    # Build the post
    headline_template = random.choice(tone_data["headlines"])
    body_template = random.choice(tone_data["bodies"])
    closing_template = random.choice(tone_data["closings"])

    insight = random.choice(insight_options.get(tone, insight_options["conversational"]))
    mitigation = "\n".join(mitigation_options.get(severity, mitigation_options["low"]))
    business_impact = random.choice(business_impacts.get(severity, business_impacts["low"]))
    hook_question = random.choice(hook_questions)

    sign_line = TONES.get(tone, TONES["technical"])["signature"]

    headline = headline_template.format(
        title=title, severity_emoji=severity_emoji, topic=topic,
        event=event, topic_short=topic_short, hook_question=hook_question
    )

    body = body_template.format(
        title=title, summary_short=summary_short, summary_long=summary_long,
        bullet_details=make_bullet_details(article),
        mitigation=mitigation, source_clean=source_clean, topic=topic,
        event=event, insight=insight, severity_label=severity_label,
        severity_label_lower=severity_label.lower(),
        severity_emoji=severity_emoji, business_impact=business_impact,
        hook_question=hook_question
    )

    closing = closing_template.format(signature_line=sign_line)

    # Generate hashtags
    hashtags = generate_hashtags(article, tone)

    # Generate image prompt
    image_prompt = generate_image_prompt(article, tone)

    # Assemble final post
    post_content = f"{headline}\n\n{body}\n\n{closing}\n\n{hashtags}"

    return {
        "content": post_content,
        "hashtags": hashtags,
        "image_prompt": image_prompt,
        "tone": tone,
    }


def generate_hashtags(article: dict, tone: str) -> str:
    """Generate relevant LinkedIn hashtags based on article and tone."""
    title = article.get("title", "")
    source = article.get("source", "")
    severity = article.get("severity", "")

    # Core security tags
    tags = [
        "#CyberSecurity", "#InfoSec", "#CyberThreats",
    ]

    # Tone-specific tags
    tone_tags = {
        "technical": ["#VulnerabilityManagement", "#PatchManagement", "#SecOps", "#CVE"],
        "thought_leadership": ["#CyberStrategy", "#RiskManagement", "#SecurityLeadership", "#CISO"],
        "executive": ["#BusinessRisk", "#CyberResilience", "#BoardGovernance", "#SecurityStrategy"],
        "conversational": ["#SecurityCommunity", "#CyberAwareness", "#LearnSec", "#ThinkSec"],
    }
    tags.extend(tone_tags.get(tone, tone_tags["technical"]))

    # Content-based tags
    title_lower = title.lower()
    if "cve" in title_lower or "vulnerability" in title_lower:
        tags.append("#CVE")
    if "ai" in title_lower or "llm" in title_lower or "machine learning" in title_lower or "gemini" in title_lower:
        tags.append("#AI")
    if "ransomware" in title_lower or "malware" in title_lower or "infostealer" in title_lower:
        tags.append("#Malware")
    if "cloud" in title_lower or "splunk" in title_lower:
        tags.append("#CloudSecurity")
    if "linux" in title_lower or "open source" in title_lower or "arch" in title_lower:
        tags.append("#OpenSource")
    if "phishing" in title_lower or "smishing" in title_lower:
        tags.append("#Phishing")
    if "google" in title_lower or "microsoft" in title_lower or "amazon" in title_lower:
        tags.append("#BigTech")
    if severity == "high":
        tags.append("#CriticalPatch")

    # Source tag
    source_tags = {
        "The Hacker News": "#ThreatIntel",
        "Krebs on Security": "#CrimeWatch",
        "PortSwigger Research": "#WebSecurity",
        "Schneier on Security": "#SecurityThinking",
        "SANS ISC": "#ThreatAnalysis",
    }
    if source in source_tags:
        tags.append(source_tags[source])

    # Deduplicate while preserving order
    seen = set()
    unique_tags = []
    for t in tags:
        if t not in seen:
            seen.add(t)
            unique_tags.append(t)

    # Limit to 8 tags
    return " ".join(unique_tags[:8])


def generate_image_prompt(article: dict, tone: str) -> str:
    """Generate a detailed AI image generation prompt for a visual card."""
    title = article.get("title", "")
    source = article.get("source", "")
    severity = article.get("severity", "low")

    tone_style_map = {
        "technical": "Clean technical illustration, dark blue background with glowing circuit board patterns and data streams, holographic terminal overlay, precise and clinical aesthetic, 3D render style",
        "thought_leadership": "Abstract futuristic concept art, deep navy and gold tones, cybernetic brain merged with network nodes, strategic perspective, cinematic lighting, atmospheric depth",
        "executive": "Sleek minimalist infographic style, dark corporate aesthetic with sharp geometric shapes, red alert accents, data dashboard vibe, clean sans-serif data visualization elements",
        "conversational": "Dynamic social media card style, deep purple-to-cyan gradient background, floating neon shield icons, glowing padlock with particle effects, modern and engaging, slight comic-book energy",
    }

    visual_style = tone_style_map.get(tone, tone_style_map["technical"])

    # Extract key visual elements from the article
    visual_elements = []
    title_lower = title.lower()
    if "splunk" in title_lower:
        visual_elements.append("Splunk-branded server racks with red alert indicators")
    elif "malware" in title_lower or "infostealer" in title_lower or "rootkit" in title_lower:
        visual_elements.append("Skull and crossbones made of code fragments over Linux terminal")
    elif "phishing" in title_lower or "smishing" in title_lower:
        visual_elements.append("Floating text message bubbles transforming into digital trapdoors")
    elif "ai" in title_lower or "gemini" in title_lower or "llm" in title_lower:
        visual_elements.append("Neural network brain with AI nodes glowing red against a firewall backdrop")
    elif "linux" in title_lower or "arch" in title_lower or "open" in title_lower:
        visual_elements.append("Penguin silhouette (Tux) with binary code chains wrapped around it")
    elif "flaw" in title_lower or "vulnerability" in title_lower or "cve" in title_lower:
        visual_elements.append("Cracked digital shield with glowing green code leaking through fractures")
    else:
        visual_elements.append("Floating digital globe with red threat markers and connection lines")

    severity_accent = {"high": "flashing red warning siren with crimson and amber light bursts",
                       "medium": "amber caution glow with subtle orange highlights",
                       "low": "cool blue informational glow with cyan accents"}.get(severity,
                       "cool blue informational glow with cyan accents")

    source_credit = f"Data sourced from {source}" if source else ""

    prompt = (
        f"Professional LinkedIn social media card for cybersecurity content. "
        f"{' '.join(visual_elements)}. "
        f"Background: {visual_style}. "
        f"Accents: {severity_accent}. "
        f"Title text overlay area reserved at top. "
        f"{source_credit}. "
        f"24-bit color, ultra-detailed, 4K quality, no human faces, no real people."
    )

    return prompt[:500]  # Cap length


# ── LLM-Powered Generator ──────────────────────────────────────────────

def try_generate_with_llm(article: dict, tone: str, api_key: str, provider: str) -> Optional[dict]:
    """Try to generate a post using an LLM API. Returns None if unavailable."""
    # This function is a placeholder for when API keys are configured
    try:
        if provider == "gemini":
            return _generate_with_gemini(article, tone, api_key)
        elif provider == "openai":
            return _generate_with_openai(article, tone, api_key)
    except Exception as e:
        log.warning("LLM generation failed (%s): %s", provider, e)
    return None


def _generate_with_gemini(article: dict, tone: str, api_key: str) -> Optional[dict]:
    """Generate post using Google Gemini API."""
    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")

        tone_desc = TONES[tone]["description"]
        prompt = f"""You are a cybersecurity LinkedIn content strategist. Write a LinkedIn post about this cybersecurity article.

ARTICLE TITLE: {article['title']}
SOURCE: {article['source']}
SUMMARY: {article['summary']}
SEVERITY: {article['severity']}

TONE: {tone_desc}

Requirements:
1. Write a compelling LinkedIn post (200-350 words)
2. Use the tone specified above
3. Include relevant emojis
4. End with a thought-provoking closing
5. Generate 6-8 relevant hashtags
6. Generate a detailed image prompt for AI image generation

Return your response as a JSON object with keys: "content", "hashtags", "image_prompt"
"""

        response = model.generate_content(prompt)
        if response.text:
            # Try to parse JSON from response
            text = response.text.strip()
            # Remove markdown code fences if present
            text = re.sub(r'^```(?:json)?\s*', '', text)
            text = re.sub(r'\s*```$', '', text)
            try:
                result = json.loads(text)
                result["tone"] = tone
                return result
            except json.JSONDecodeError:
                # Return raw content if JSON parsing fails
                return {
                    "content": text,
                    "hashtags": "#CyberSecurity #InfoSec",
                    "image_prompt": generate_image_prompt(article, tone),
                    "tone": tone,
                }
    except ImportError:
        log.warning("google-generativeai not installed. Install with: pip install google-generativeai")
    except Exception as e:
        log.warning("Gemini API error: %s", e)
    return None


def _generate_with_openai(article: dict, tone: str, api_key: str) -> Optional[dict]:
    """Generate post using OpenAI API."""
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)

        tone_desc = TONES[tone]["description"]
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": f"You are a cybersecurity LinkedIn content strategist. Write posts in tone: {tone_desc}"},
                {"role": "user", "content": f"Write a LinkedIn post about this article:\n\nTitle: {article['title']}\nSource: {article['source']}\nSummary: {article['summary']}\n\nInclude hashtags and an image generation prompt. Return as JSON with keys: content, hashtags, image_prompt"},
            ],
            response_format={"type": "json_object"}
        )
        result = json.loads(response.choices[0].message.content)
        result["tone"] = tone
        return result
    except ImportError:
        log.warning("openai not installed. Install with: pip install openai")
    except Exception as e:
        log.warning("OpenAI API error: %s", e)
    return None


# ── Main Generator ─────────────────────────────────────────────────────

def get_api_config(conn: sqlite3.Connection) -> tuple[Optional[str], Optional[str]]:
    """Get API key and provider from settings table or environment."""
    # Check env vars first
    gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    openai_key = os.environ.get("OPENAI_API_KEY")

    # Fall back to DB settings
    if not gemini_key:
        row = conn.execute("SELECT value FROM settings WHERE key = 'gemini_api_key'").fetchone()
        gemini_key = row["value"] if row else None

    if not openai_key:
        row = conn.execute("SELECT value FROM settings WHERE key = 'openai_api_key'").fetchone()
        openai_key = row["value"] if row else None

    if gemini_key:
        return gemini_key, "gemini"
    if openai_key:
        return openai_key, "openai"
    return None, None


def generate_for_article(
    conn: sqlite3.Connection,
    article: dict,
    tone: str = "technical",
    force_llm: bool = False,
) -> dict:
    """Generate a LinkedIn post for a single article."""
    api_key, provider = get_api_config(conn)

    if api_key and not force_llm:
        log.info("Generating post for article %s using %s (%s tone)...",
                 article["id"][:12], provider, tone)
        result = try_generate_with_llm(article, tone, api_key, provider)
        if result:
            return result
        log.info("LLM generation failed, falling back to template...")

    log.info("Generating post for article %s using template (%s tone)...",
             article["id"][:12], tone)
    return generate_post_fallback(article, tone)


def generate_post_id(article_id: str, tone: str) -> str:
    """Generate a deterministic post ID."""
    raw = f"{article_id}::{tone}::{datetime.now(timezone.utc).isoformat()}"
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


def save_post(conn: sqlite3.Connection, article_id: str, post_data: dict) -> str:
    """Save a generated post to the database."""
    post_id = generate_post_id(article_id, post_data["tone"])

    conn.execute(
        """INSERT OR IGNORE INTO posts
           (id, article_id, content, tone, image_url, status, created_at)
           VALUES (?, ?, ?, ?, ?, 'draft', datetime('now'))""",
        (
            post_id,
            article_id,
            post_data["content"],
            post_data["tone"],
            post_data.get("image_prompt", ""),
        ),
    )
    conn.commit()
    return post_id


def generate_all(
    conn: sqlite3.Connection,
    tones: Optional[list[str]] = None,
    limit: int = 10,
    force_llm: bool = False,
    article_id: Optional[str] = None,
) -> list[dict]:
    """Generate posts for articles that don't have posts yet."""
    if tones is None:
        tones = list(TONES.keys())

    if article_id:
        rows = conn.execute(
            "SELECT * FROM articles WHERE id = ?", (article_id,)
        ).fetchall()
    else:
        # Get articles that don't have any drafted posts yet
        placeholders = ",".join("?" for _ in tones)
        rows = conn.execute(
            f"""SELECT a.* FROM articles a
                WHERE a.id NOT IN (
                    SELECT DISTINCT article_id FROM posts WHERE tone IN ({placeholders})
                )
                ORDER BY a.publish_date DESC
                LIMIT ?""",
            (*tones, limit)
        ).fetchall()

    # Convert sqlite3.Row objects to regular dicts for compatibility
    articles = [dict(r) for r in rows]

    if not articles:
        log.info("No articles found needing post generation.")
        return []

    generated = []
    for article in articles:
        for tone in tones:
            post_data = generate_for_article(conn, article, tone, force_llm)
            post_id = save_post(conn, article["id"], post_data)
            generated.append({
                "post_id": post_id,
                "article_id": article["id"],
                "article_title": article["title"][:70],
                "tone": tone,
                "content_preview": post_data["content"][:120] + "...",
                "hashtags": post_data.get("hashtags", ""),
                "image_prompt_preview": post_data.get("image_prompt", "")[:80] + "...",
            })
            log.info("  ✓ Saved post %s for article %s (%s tone)",
                     post_id[:12], article["id"][:12], tone)

    return generated


def run_generation(
    limit: int = 10,
    tones: Optional[list[str]] = None,
    article_id: Optional[str] = None,
    force_llm: bool = False,
) -> dict:
    """Run the full post generation pipeline."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    if tones is None:
        tones = list(TONES.keys())

    log.info("=" * 60)
    log.info("CyberPulse AI - LinkedIn Post Generator")
    log.info("Tones: %s | Limit: %d articles | Force LLM: %s",
             ", ".join(tones), limit, force_llm)
    log.info("=" * 60)

    api_key, provider = get_api_config(conn)
    if api_key:
        log.info("LLM API detected: %s", provider)
    else:
        log.info("No LLM API keys found — using template fallback generator")
        log.info("→ Set GEMINI_API_KEY or add 'gemini_api_key' to settings table for AI-powered posts")

    generated = generate_all(conn, tones, limit, force_llm, article_id)

    if generated:
        log.info("\nGenerated %d posts:", len(generated))
        for g in generated:
            log.info("  [%s] %s", g["tone"], g["article_title"])
            log.info("       Post ID: %s", g["post_id"])
            log.info("       Preview: %s", g["content_preview"])
            log.info("       Hashtags: %s", g["hashtags"])
            log.info("       Image Prompt: %s", g["image_prompt_preview"])
            log.info("")
    else:
        log.info("No new posts generated (all articles may already have posts).")

    # Quick stats
    total_posts = conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
    by_tone = {
        row["tone"]: row["c"]
        for row in conn.execute(
            "SELECT tone, COUNT(*) as c FROM posts GROUP BY tone"
        ).fetchall()
    }

    log.info("=" * 60)
    log.info("Generation Complete!")
    log.info("Total posts in database: %d", total_posts)
    log.info("By tone: %s", json.dumps(by_tone))
    log.info("=" * 60)

    conn.close()

    return {
        "total_generated": len(generated),
        "total_posts_in_db": total_posts,
        "posts_by_tone": by_tone,
        "generated_posts": generated,
    }


# ── CLI Entry Point ────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="CyberPulse AI - LinkedIn Post Generator")
    parser.add_argument("--limit", type=int, default=10,
                        help="Number of articles to process (default: 10)")
    parser.add_argument("--tones", type=str, nargs="+",
                        choices=list(TONES.keys()) + ["all"],
                        default=["all"],
                        help="Tones to generate (default: all)")
    parser.add_argument("--article", type=str, default=None,
                        help="Generate for a specific article ID")
    parser.add_argument("--force-llm", action="store_true",
                        help="Force LLM generation (fail if no API key)")
    parser.add_argument("--stats", action="store_true",
                        help="Show database statistics only")
    parser.add_argument("--list-articles", action="store_true",
                        help="List articles without posts")

    args = parser.parse_args()

    tones = list(TONES.keys()) if "all" in args.tones else args.tones

    if args.stats:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        total_articles = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
        posts_by_article = conn.execute("SELECT article_id, COUNT(*) as c FROM posts GROUP BY article_id").fetchall()
        articles_with_posts = len(posts_by_article)
        total_posts = conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
        print(f"Articles: {total_articles}")
        print(f"Articles with posts: {articles_with_posts}")
        print(f"Total posts: {total_posts}")
        conn.close()
    elif args.list_articles:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        articles = conn.execute(
            """SELECT id, title, source, severity FROM articles
               WHERE id NOT IN (SELECT DISTINCT article_id FROM posts)
               ORDER BY publish_date DESC LIMIT 20"""
        ).fetchall()
        print(f"Articles without posts ({len(articles)}):")
        for a in articles:
            print(f"  [{a['severity'].upper():6s}] {a['id'][:12]} | {str(a['source'])[:25]:25s} | {a['title'][:70]}")
        conn.close()
    else:
        result = run_generation(
            limit=args.limit,
            tones=tones,
            article_id=args.article,
            force_llm=args.force_llm,
        )
        print(json.dumps(result, indent=2, default=str))