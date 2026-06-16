const express = require('express');
const cors = require('cors');
const path = require('path');
const { execSync } = require('child_process');

const app = express();
const PORT = 3000;

app.use(cors());
app.use(express.json({ limit: '5mb' }));

// ── DB Bridge Helper ──────────────────────────────────────────────────
const VENV_PYTHON = '/home/team/shared/venv/bin/python3';
const DB_BRIDGE = '/home/team/shared/cyberpulse/db_bridge.py';

function db(action, ...args) {
  try {
    const cmd = `${VENV_PYTHON} ${DB_BRIDGE} ${action} ${args.map(a => `'${a.replace(/'/g, "'\\''")}'`).join(' ')}`;
    const output = execSync(cmd, { timeout: 120000, encoding: 'utf-8', maxBuffer: 10 * 1024 * 1024 });
    return JSON.parse(output.trim());
  } catch (err) {
    console.error(`DB error (${action}):`, err.message);
    if (err.stdout) {
      try { return JSON.parse(err.stdout.trim()); } catch (e) {}
    }
    throw new Error(`Database operation failed: ${action} - ${err.message}`);
  }
}

function dbPost(action, jsonData) {
  try {
    const input = JSON.stringify(jsonData).replace(/'/g, "'\\''");
    const cmd = `${VENV_PYTHON} ${DB_BRIDGE} ${action} '${input}'`;
    const output = execSync(cmd, { timeout: 120000, encoding: 'utf-8', maxBuffer: 10 * 1024 * 1024 });
    return JSON.parse(output.trim());
  } catch (err) {
    console.error(`DB error (${action}):`, err.message);
    if (err.stdout) {
      try { return JSON.parse(err.stdout.trim()); } catch (e) {}
    }
    throw new Error(`Database operation failed: ${action} - ${err.message}`);
  }
}

// ── API Routes ────────────────────────────────────────────────────────

// Articles
app.get('/api/articles', (req, res) => {
  try {
    const { search, source, severity } = req.query;
    const articles = db('get_articles', search || '', source || '', severity || '');
    res.json(articles);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.get('/api/articles/:id', (req, res) => {
  try {
    const article = db('get_article', req.params.id);
    if (article.error) return res.status(404).json(article);
    res.json(article);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// Posts
app.get('/api/posts', (req, res) => {
  try {
    const { article_id, tone } = req.query;
    const posts = db('get_posts', article_id || '', tone || '');
    res.json(posts);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.post('/api/posts', (req, res) => {
  try {
    const result = dbPost('save_post', req.body);
    res.json(result);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.post('/api/posts/generate', (req, res) => {
  try {
    const { article_id, tone, limit } = req.body;
    let cmd = `${VENV_PYTHON} /home/team/shared/cyberpulse/generator.py`;
    if (article_id) cmd += ` --article ${article_id}`;
    if (tone) cmd += ` --tones ${tone}`;
    if (limit) cmd += ` --limit ${limit}`;
    
    const output = execSync(cmd, { timeout: 300000, encoding: 'utf-8', maxBuffer: 10 * 1024 * 1024 });
    
    // Parse JSON output from generator
    const jsonStart = output.indexOf('{');
    if (jsonStart >= 0) {
      const jsonStr = output.substring(jsonStart);
      const result = JSON.parse(jsonStr);
      res.json(result);
    } else {
      res.json({ generated: true, raw: output.substring(0, 1000) });
    }
  } catch (err) {
    res.status(500).json({ error: err.message, stdout: err.stdout?.substring(0, 1000) });
  }
});

// Image / Visual Card Generation (SVG-based)
app.post('/api/image/generate', (req, res) => {
  try {
    const { title, severity, source, tone, image_prompt } = req.body;
    const svg = generateThreatCard(title, severity, source, tone);
    res.json({ svg, format: 'svg' });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// Sources
app.get('/api/sources', (req, res) => {
  try {
    const sources = db('get_sources');
    res.json(sources);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// Settings
app.get('/api/settings', (req, res) => {
  try {
    const settings = db('get_settings');
    res.json(settings);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.post('/api/settings', (req, res) => {
  try {
    const result = dbPost('save_settings', req.body);
    res.json(result);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// Scrape trigger
app.post('/api/scrape', (req, res) => {
  try {
    const result = db('trigger_scrape');
    res.json(result);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// Stats
app.get('/api/stats', (req, res) => {
  try {
    const stats = db('get_stats');
    res.json(stats);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// ── SVG Threat Card Generator ─────────────────────────────────────────

function generateThreatCard(title, severity = 'medium', source = '', tone = 'technical') {
  const colors = {
    high: { bg: '#1a0a0a', accent: '#ff3333', glow: 'rgba(255,51,51,0.3)', text: '#ff6b6b', badge: '#cc0000' },
    medium: { bg: '#1a1208', accent: '#ff9900', glow: 'rgba(255,153,0,0.3)', text: '#ffcc00', badge: '#cc7700' },
    low: { bg: '#0a0f1a', accent: '#3399ff', glow: 'rgba(51,153,255,0.3)', text: '#66ccff', badge: '#0055cc' },
  };
  const c = colors[severity] || colors.medium;
  const sevLabel = { high: 'CRITICAL', medium: 'ELEVATED', low: 'INFO' }[severity] || 'INFO';
  const sevEmoji = { high: '🔴', medium: '🟡', low: '🔵' }[severity] || '🔵';
  const truncatedTitle = (title || 'Security Alert').substring(0, 80);
  
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 340" width="600" height="340">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" style="stop-color:${c.bg};stop-opacity:1" />
      <stop offset="100%" style="stop-color:#000000;stop-opacity:1" />
    </linearGradient>
    <linearGradient id="accentLine" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" style="stop-color:${c.accent};stop-opacity:0" />
      <stop offset="15%" style="stop-color:${c.accent};stop-opacity:1" />
      <stop offset="85%" style="stop-color:${c.accent};stop-opacity:1" />
      <stop offset="100%" style="stop-color:${c.accent};stop-opacity:0" />
    </linearGradient>
    <filter id="glow">
      <feGaussianBlur stdDeviation="3" result="blur" />
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="glowHeavy">
      <feGaussianBlur stdDeviation="6" result="blur" />
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>
  
  <!-- Background -->
  <rect width="600" height="340" rx="12" fill="url(#bgGrad)" stroke="${c.accent}" stroke-width="1" stroke-opacity="0.4"/>
  
  <!-- Grid pattern -->
  <g opacity="0.05" stroke="${c.accent}" stroke-width="0.5">
    ${Array.from({length: 12}, (_, i) => `<line x1="${i * 50}" y1="0" x2="${i * 50}" y2="340"/>`).join('')}
    ${Array.from({length: 7}, (_, i) => `<line x1="0" y1="${i * 50}" x2="600" y2="${i * 50}"/>`).join('')}
  </g>
  
  <!-- Accent line top -->
  <rect x="0" y="0" width="600" height="4" fill="url(#accentLine)" />
  
  <!-- Shield icon -->
  <g transform="translate(40, 55)" filter="url(#glowHeavy)">
    <path d="M30 0 L60 15 L60 55 C60 80 30 95 30 95 C30 95 0 80 0 55 L0 15 Z" 
          fill="none" stroke="${c.accent}" stroke-width="2.5" opacity="0.9"/>
    <path d="M30 0 L60 15 L60 55 C60 80 30 95 30 95 C30 95 0 80 0 55 L0 15 Z" 
          fill="${c.glow}" opacity="0.2"/>
    <text x="30" y="55" text-anchor="middle" font-size="22" fill="${c.accent}" filter="url(#glow)">${severity === 'high' ? '!' : '✓'}</text>
  </g>
  
  <!-- Severity Badge -->
  <rect x="470" y="15" width="115" height="28" rx="14" fill="${c.badge}" opacity="0.9"/>
  <text x="527" y="34" text-anchor="middle" font-family="monospace" font-size="11" font-weight="bold" fill="#ffffff">${sevLabel}</text>
  
  <!-- Title -->
  <text x="110" y="65" font-family="sans-serif" font-size="16" font-weight="bold" fill="${c.text}" filter="url(#glow)">
    ${truncatedTitle.length > 55 ? truncatedTitle.substring(0, 52) + '...' : truncatedTitle}
  </text>
  
  <!-- Divider -->
  <line x1="110" y1="80" x2="560" y2="80" stroke="${c.accent}" stroke-width="0.5" opacity="0.3"/>
  
  <!-- Source -->
  <g transform="translate(110, 100)">
    <text font-family="sans-serif" font-size="12" fill="#8899aa">Source</text>
    <text x="60" y="0" font-family="sans-serif" font-size="12" fill="#ccddee">${source || 'Unknown'}</text>
  </g>
  
  <!-- Data lines (decorative) -->
  <g transform="translate(110, 130)" opacity="0.4">
    ${Array.from({length: 5}, (_, i) => 
      `<rect x="0" y="${i * 18}" width="${150 + Math.random() * 200}" height="3" rx="1.5" fill="${c.accent}"/>`
    ).join('')}
  </g>
  
  <!-- Pulse icon bottom right -->
  <g transform="translate(540, 280)" opacity="0.15">
    <circle cx="20" cy="20" r="18" fill="none" stroke="${c.accent}" stroke-width="1"/>
    <path d="M8 20 L14 14 L18 24 L24 12 L30 20" fill="none" stroke="${c.accent}" stroke-width="2"/>
  </g>
  
  <!-- CyberPulse AI Brand -->
  <text x="30" y="310" font-family="monospace" font-size="10" fill="#445566">CYBERPULSE AI</text>
  
  <!-- Timestamp -->
  <text x="570" y="310" text-anchor="end" font-family="monospace" font-size="10" fill="#445566">${new Date().toISOString().substring(0, 10)}</text>
</svg>`;
}

// ── Serve Static Frontend ────────────────────────────────────────────
const frontendDist = path.join(__dirname, 'frontend', 'dist');
app.use(express.static(frontendDist));

// SPA fallback - serve index.html for any unmatched route
app.use((req, res, next) => {
  if (req.path.startsWith('/api/')) return res.status(404).json({ error: 'API endpoint not found' });
  res.sendFile(path.join(frontendDist, 'index.html'), err => {
    if (err) {
      res.status(200).send(`<!DOCTYPE html><html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"><title>CyberPulse AI</title></head><body style="background:#0a0e17;color:#e0e6ed;font-family:sans-serif;display:flex;align-items:center;justify-content:center;height:100vh;margin:0"><div style="text-align:center"><h1 style="color:#00ff88;font-size:3rem">🚀 CyberPulse AI</h1><p style="color:#667788;font-size:1.2rem">Dashboard is being built...</p><p style="color:#445566;font-size:0.9rem;margin-top:2rem">API server is running</p></div></body></html>`);
    }
  });
});

// ── Start ─────────────────────────────────────────────────────────────
app.listen(PORT, '0.0.0.0', () => {
  console.log(`CyberPulse AI server running on http://0.0.0.0:${PORT}`);
});