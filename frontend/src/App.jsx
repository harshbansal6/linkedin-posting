import React, { useState, useEffect, useCallback } from 'react';

const API = ''; // proxied by Vite

// ── Icons ──────────────────────────────────────────────────────────────
const icons = {
  shield: '🛡️', search: '🔍', settings: '⚙️', analytics: '📊',
  send: '📤', schedule: '📅', copy: '📋', check: '✅', close: '✕',
  left: '◀', right: '▶', spinner: '⏳', refresh: '🔄', add: '➕',
  sparkle: '✨', linkedin: '🔗',
};

const TONES = [
  { id: 'technical', label: 'Technical', emoji: '🔬', color: '#3399ff' },
  { id: 'thought_leadership', label: 'Thought Leadership', emoji: '🧠', color: '#ff9900' },
  { id: 'executive', label: 'Executive', emoji: '🎯', color: '#ff3333' },
  { id: 'conversational', label: 'Conversational', emoji: '💬', color: '#00ff88' },
];

const SEV_COLORS = { high: { bg: 'bg-red-900/30', text: 'text-red-400', border: 'border-red-500/30', glow: 'glow-red', badge: 'bg-red-600' },
  medium: { bg: 'bg-amber-900/30', text: 'text-amber-400', border: 'border-amber-500/30', glow: 'glow-amber', badge: 'bg-amber-600' },
  low: { bg: 'bg-blue-900/30', text: 'text-blue-400', border: 'border-blue-500/30', glow: 'glow-blue', badge: 'bg-blue-600' } };

function SevBadge({ severity }) {
  const s = SEV_COLORS[severity] || SEV_COLORS.low;
  return <span className={`px-2 py-0.5 rounded text-xs font-bold ${s.badge} text-white`}>{severity?.toUpperCase()}</span>;
}

function Toast({ message, type, onClose }) {
  useEffect(() => { const t = setTimeout(onClose, 3000); return () => clearTimeout(t); }, [onClose]);
  const bg = type === 'success' ? 'bg-green-600' : type === 'error' ? 'bg-red-600' : 'bg-blue-600';
  return <div className={`fixed bottom-6 right-6 ${bg} text-white px-5 py-3 rounded-lg shadow-2xl z-50 animate-slide-up flex items-center gap-2`}>
    <span>{type === 'success' ? '✅' : type === 'error' ? '❌' : 'ℹ️'}</span><span>{message}</span>
    <button onClick={onClose} className="ml-3 opacity-70 hover:opacity-100">✕</button>
  </div>;
}

function Spinner() { return <div className="flex items-center justify-center p-8"><div className="w-8 h-8 border-2 border-cyber-accent border-t-transparent rounded-full animate-spin"></div></div>; }

// ── Main App ──────────────────────────────────────────────────────────
export default function App() {
  const [articles, setArticles] = useState([]);
  const [posts, setPosts] = useState([]);
  const [selectedArticle, setSelectedArticle] = useState(null);
  const [selectedTone, setSelectedTone] = useState('technical');
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [activeTab, setActiveTab] = useState('workspace');
  const [toast, setToast] = useState(null);
  const [stats, setStats] = useState(null);
  const [settings, setSettings] = useState({});
  const [editingPost, setEditingPost] = useState('');
  const [svgCard, setSvgCard] = useState(null);
  const [scheduleDate, setScheduleDate] = useState('');
  const [generating, setGenerating] = useState(false);

  const showToast = useCallback((msg, type = 'success') => setToast({ message: msg, type }), []);
  const closeToast = useCallback(() => setToast(null), []);

  // Fetch data
  const fetchArticles = useCallback(async (q = '') => {
    try {
      const url = q ? `/api/articles?search=${encodeURIComponent(q)}` : '/api/articles';
      const res = await fetch(url);
      const data = await res.json();
      setArticles(data);
    } catch (e) { console.error(e); }
  }, []);

  const fetchPosts = useCallback(async (articleId, tone) => {
    try {
      let url = '/api/posts';
      const params = [];
      if (articleId) params.push(`article_id=${articleId}`);
      if (tone) params.push(`tone=${tone}`);
      if (params.length) url += '?' + params.join('&');
      const res = await fetch(url);
      return await res.json();
    } catch (e) { console.error(e); return []; }
  }, []);

  const fetchStats = useCallback(async () => {
    try {
      const res = await fetch('/api/stats');
      const data = await res.json();
      setStats(data);
    } catch (e) { console.error(e); }
  }, []);

  useEffect(() => {
    Promise.all([fetchArticles(), fetchStats()]).then(() => setLoading(false));
  }, [fetchArticles, fetchStats]);

  // Handle article selection
  const handleSelectArticle = async (article) => {
    setSelectedArticle(article);
    setSvgCard(null);
    setSelectedTone('technical');
    const p = await fetchPosts(article.id);
    setPosts(p);
    const existing = p.find(po => po.tone === 'technical');
    setEditingPost(existing?.content || '');
  };

  // Handle tone switch
  const handleToneSwitch = async (tone) => {
    setSelectedTone(tone);
    const existing = posts.find(p => p.tone === tone);
    if (existing) {
      setEditingPost(existing.content);
    } else {
      setEditingPost('');
    }
  };

  // Generate post
  const handleGenerate = async () => {
    if (!selectedArticle) return;
    setGenerating(true);
    try {
      const res = await fetch('/api/posts/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ article_id: selectedArticle.id, tone: selectedTone, limit: 1 }),
      });
      const data = await res.json();
      if (data.error) { showToast(data.error, 'error'); } else {
        showToast(`Post generated in ${selectedTone} tone!`);
        const p = await fetchPosts(selectedArticle.id);
        setPosts(p);
        const existing = p.find(po => po.tone === selectedTone);
        setEditingPost(existing?.content || '');
      }
    } catch (e) { showToast('Generation failed', 'error'); }
    setGenerating(false);
  };

  // Save post
  const handleSavePost = async () => {
    if (!selectedArticle || !editingPost) return;
    try {
      const existing = posts.find(p => p.tone === selectedTone);
      const res = await fetch('/api/posts', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: existing?.id,
          article_id: selectedArticle.id,
          content: editingPost,
          tone: selectedTone,
          status: 'draft',
        }),
      });
      const data = await res.json();
      showToast('Draft saved!');
      const p = await fetchPosts(selectedArticle.id);
      setPosts(p);
    } catch (e) { showToast('Save failed', 'error'); }
  };

  // Copy to clipboard
  const handleCopy = () => {
    navigator.clipboard.writeText(editingPost).then(() => showToast('Copied to clipboard!'));
  };

  // Simulate publish
  const handlePublish = () => {
    showToast('📤 Published to LinkedIn (simulated)!', 'success');
  };

  // Simulate schedule
  const handleSchedule = () => {
    if (!scheduleDate) { showToast('Select a date/time first', 'error'); return; }
    showToast(`📅 Scheduled for ${new Date(scheduleDate).toLocaleString()}`, 'success');
  };

  // Generate SVG card
  const handleGenerateCard = async () => {
    if (!selectedArticle) return;
    try {
      const res = await fetch('/api/image/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title: selectedArticle.title,
          severity: selectedArticle.severity,
          source: selectedArticle.source,
          tone: selectedTone,
        }),
      });
      const data = await res.json();
      setSvgCard(data.svg);
      showToast('Threat card generated!');
    } catch (e) { showToast('Card generation failed', 'error'); }
  };

  // Filter articles
  const filteredArticles = articles.filter(a =>
    !searchQuery || a.title?.toLowerCase().includes(searchQuery.toLowerCase()) ||
    a.summary?.toLowerCase().includes(searchQuery.toLowerCase()) ||
    a.source?.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const currentPost = posts.find(p => p.tone === selectedTone);

  if (loading) return <div className="min-h-screen flex items-center justify-center"><Spinner /><p className="ml-3 text-cyber-muted">Loading CyberPulse...</p></div>;

  return <div className="min-h-screen flex flex-col">
    {/* Header */}
    <header className="bg-cyber-card border-b border-cyber-border px-6 py-3 flex items-center justify-between">
      <div className="flex items-center gap-3">
        <span className="text-2xl">🛡️</span>
        <h1 className="text-xl font-bold tracking-tight"><span className="text-cyber-accent">Cyber</span>Pulse <span className="text-cyber-muted font-normal text-sm">AI</span></h1>
      </div>
      <nav className="flex gap-1">
        {[{ id: 'workspace', label: 'Workspace', icon: '🛡️' }, { id: 'settings', label: 'Settings', icon: '⚙️' }, { id: 'analytics', label: 'Analytics', icon: '📊' }].map(t =>
          <button key={t.id} onClick={() => setActiveTab(t.id)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${activeTab === t.id ? 'bg-cyber-accent/20 text-cyber-accent' : 'text-cyber-muted hover:text-white hover:bg-cyber-border/50'}`}>
            <span className="mr-1.5">{t.icon}</span>{t.label}
          </button>
        )}
      </nav>
    </header>

    {activeTab === 'workspace' && <WorkspaceTab
      articles={filteredArticles} selectedArticle={selectedArticle} onSelectArticle={handleSelectArticle}
      searchQuery={searchQuery} onSearchChange={setSearchQuery} posts={posts}
      selectedTone={selectedTone} onToneSwitch={handleToneSwitch}
      editingPost={editingPost} onEditingPostChange={setEditingPost}
      onGenerate={handleGenerate} onSave={handleSavePost} onCopy={handleCopy}
      onPublish={handlePublish} onSchedule={handleSchedule}
      scheduleDate={scheduleDate} onScheduleDateChange={setScheduleDate}
      generating={generating} svgCard={svgCard} onGenerateCard={handleGenerateCard}
      currentPost={currentPost}
    />}

    {activeTab === 'settings' && <SettingsTab settings={settings} setSettings={setSettings} showToast={showToast} />}
    {activeTab === 'analytics' && <AnalyticsTab stats={stats} />}

    {toast && <Toast message={toast.message} type={toast.type} onClose={closeToast} />}
  </div>;
}

// ── Workspace Tab ────────────────────────────────────────────────────
function WorkspaceTab({
  articles, selectedArticle, onSelectArticle, searchQuery, onSearchChange,
  posts, selectedTone, onToneSwitch, editingPost, onEditingPostChange,
  onGenerate, onSave, onCopy, onPublish, onSchedule,
  scheduleDate, onScheduleDateChange, generating, svgCard, onGenerateCard, currentPost
}) {
  return <div className="flex flex-1 overflow-hidden">
    {/* Left pane - Articles */}
    <div className="w-[380px] min-w-[320px] border-r border-cyber-border flex flex-col bg-cyber-bg">
      <div className="p-3 border-b border-cyber-border">
        <div className="relative">
          <span className="absolute left-3 top-1/2 -translate-y-1/2 text-cyber-muted">🔍</span>
          <input
            type="text" placeholder="Search articles..." value={searchQuery}
            onChange={e => onSearchChange(e.target.value)}
            className="w-full bg-cyber-card border border-cyber-border rounded-lg pl-9 pr-3 py-2 text-sm text-cyber-text placeholder-cyber-muted focus:outline-none focus:border-cyber-accent/50 transition-all"
          />
        </div>
      </div>
      <div className="flex-1 overflow-y-auto">
        {articles.length === 0 && <div className="p-8 text-center text-cyber-muted text-sm">No articles found</div>}
        {articles.map(a => {
          const sc = SEV_COLORS[a.severity] || SEV_COLORS.low;
          return <div key={a.id}
            onClick={() => onSelectArticle(a)}
            className={`p-3 border-b border-cyber-border/50 cursor-pointer transition-all hover:bg-cyber-card/80 ${selectedArticle?.id === a.id ? `bg-cyber-card border-l-2 ${sc.border} ${sc.glow}` : 'border-l-2 border-transparent'}`}>
            <div className="flex items-start gap-2">
              <SevBadge severity={a.severity} />
              <span className="text-xs text-cyber-muted whitespace-nowrap">{a.source}</span>
            </div>
            <h3 className="text-sm font-medium mt-1.5 leading-snug text-cyber-text">{a.title}</h3>
            {a.summary && <p className="text-xs text-cyber-muted mt-1 line-clamp-2">{a.summary}</p>}
            <div className="flex items-center gap-2 mt-2 text-xs text-cyber-muted">
              <span>📅 {a.publish_date ? new Date(a.publish_date).toLocaleDateString() : 'N/A'}</span>
            </div>
          </div>;
        })}
      </div>
    </div>

    {/* Right pane - Detail + Editor */}
    <div className="flex-1 flex flex-col bg-cyber-card/30 overflow-hidden">
      {!selectedArticle ? (
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center">
            <span className="text-5xl">🛡️</span>
            <h2 className="text-xl font-bold mt-4 text-cyber-muted">Select an article</h2>
            <p className="text-cyber-muted/60 mt-2">Choose a news story from the left pane to generate LinkedIn posts</p>
          </div>
        </div>
      ) : (
        <div className="flex-1 flex flex-col overflow-hidden">
          {/* Article meta */}
          <div className="p-4 border-b border-cyber-border">
            <div className="flex items-center gap-2 mb-2">
              <SevBadge severity={selectedArticle.severity} />
              <span className="text-sm text-cyber-muted">{selectedArticle.source}</span>
              <span className="text-xs text-cyber-muted">• {selectedArticle.publish_date ? new Date(selectedArticle.publish_date).toLocaleDateString() : ''}</span>
            </div>
            <h2 className="text-lg font-bold">{selectedArticle.title}</h2>
            <p className="text-sm text-cyber-muted mt-2">{selectedArticle.summary}</p>
          </div>

          {/* Tone switcher */}
          <div className="px-4 py-3 border-b border-cyber-border flex items-center gap-2 flex-wrap">
            <span className="text-xs text-cyber-muted font-medium mr-1">TONE:</span>
            {TONES.map(t => (
              <button key={t.id} onClick={() => onToneSwitch(t.id)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all border ${selectedTone === t.id
                  ? 'bg-opacity-20 border-opacity-100' : 'border-cyber-border/50 text-cyber-muted hover:text-white'}`}
                style={selectedTone === t.id ? { backgroundColor: `${t.color}20`, borderColor: `${t.color}80`, color: t.color } : {}}>
                {t.emoji} {t.label}
              </button>
            ))}
            <div className="ml-auto flex gap-1">
              <button onClick={onGenerate} disabled={generating}
                className="px-3 py-1.5 rounded-lg text-xs font-bold bg-cyber-accent/20 text-cyber-accent border border-cyber-accent/30 hover:bg-cyber-accent/30 transition-all disabled:opacity-50">
                {generating ? '⏳ Generating...' : '✨ Generate'}
              </button>
            </div>
          </div>

          {/* Editor + Card */}
          <div className="flex-1 flex overflow-hidden">
            {/* Post Editor */}
            <div className="flex-1 flex flex-col p-4">
              <textarea
                value={editingPost}
                onChange={e => onEditingPostChange(e.target.value)}
                className="flex-1 w-full bg-cyber-bg border border-cyber-border rounded-lg p-4 text-sm leading-relaxed resize-none focus:outline-none focus:border-cyber-accent/50 font-mono-custom"
                placeholder="Generated post will appear here. You can edit it directly..."
              />
              {/* Action buttons */}
              <div className="flex gap-2 mt-3 flex-wrap">
                <button onClick={onSave} className="px-4 py-2 rounded-lg text-sm font-medium bg-blue-600/20 text-blue-400 border border-blue-500/30 hover:bg-blue-600/30 transition-all">💾 Save Draft</button>
                <button onClick={onCopy} className="px-4 py-2 rounded-lg text-sm font-medium bg-cyber-border/50 text-cyber-text hover:bg-cyber-border transition-all">📋 Copy</button>
                <button onClick={onPublish} className="px-4 py-2 rounded-lg text-sm font-medium bg-green-600/20 text-green-400 border border-green-500/30 hover:bg-green-600/30 transition-all">📤 Publish</button>

                {/* Schedule */}
                <div className="flex items-center gap-2 ml-auto">
                  <input type="datetime-local" value={scheduleDate}
                    onChange={e => onScheduleDateChange(e.target.value)}
                    className="bg-cyber-bg border border-cyber-border rounded px-2 py-1.5 text-xs text-cyber-text focus:outline-none focus:border-cyber-accent/50"
                  />
                  <button onClick={onSchedule} className="px-3 py-1.5 rounded-lg text-xs font-medium bg-amber-600/20 text-amber-400 border border-amber-500/30 hover:bg-amber-600/30 transition-all">📅 Schedule</button>
                </div>
              </div>
            </div>

            {/* Visual Card Sidebar */}
            <div className="w-[340px] border-l border-cyber-border p-4 flex flex-col">
              <div className="flex items-center justify-between mb-3">
                <h3 className="text-sm font-medium">🎨 Visual Card</h3>
                <button onClick={onGenerateCard} className="px-3 py-1.5 rounded-lg text-xs font-medium bg-purple-600/20 text-purple-400 border border-purple-500/30 hover:bg-purple-600/30 transition-all">Generate</button>
              </div>
              {svgCard ? (
                <div className="flex-1 flex items-center justify-center bg-cyber-bg rounded-lg border border-cyber-border overflow-hidden">
                  <div dangerouslySetInnerHTML={{ __html: svgCard }} className="w-full" />
                </div>
              ) : (
                <div className="flex-1 flex items-center justify-center rounded-lg border border-dashed border-cyber-border/50">
                  <div className="text-center">
                    <span className="text-3xl">🖼️</span>
                    <p className="text-xs text-cyber-muted mt-2">Click "Generate" to create a threat card</p>
                  </div>
                </div>
              )}
              {/* Image prompt */}
              {currentPost?.image_url && (
                <div className="mt-2">
                  <p className="text-xs text-cyber-muted mb-1">🎯 Image Prompt:</p>
                  <p className="text-xs text-cyber-muted/60 italic line-clamp-3">{currentPost.image_url}</p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  </div>;
}

// ── Settings Tab ─────────────────────────────────────────────────────
function SettingsTab({ settings, setSettings, showToast }) {
  const [localSettings, setLocalSettings] = useState({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch('/api/settings').then(r => r.json()).then(data => {
      setLocalSettings(data);
      setLoading(false);
    });
  }, []);

  const handleSave = async () => {
    try {
      const res = await fetch('/api/settings', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(localSettings),
      });
      await res.json();
      showToast('Settings saved!');
    } catch (e) { showToast('Failed to save', 'error'); }
  };

  if (loading) return <div className="flex-1 flex items-center justify-center"><Spinner /></div>;

  return <div className="flex-1 overflow-y-auto p-6 max-w-3xl mx-auto w-full">
    <h2 className="text-xl font-bold mb-6">⚙️ Settings</h2>

    <div className="space-y-8">
      {/* API Keys */}
      <section className="bg-cyber-card rounded-xl p-5 border border-cyber-border">
        <h3 className="text-sm font-semibold text-cyber-accent mb-4">🔑 LLM API Keys</h3>
        <div className="space-y-4">
          <div>
            <label className="text-xs text-cyber-muted block mb-1">Google Gemini API Key</label>
            <input type="password" value={localSettings.gemini_api_key || ''}
              onChange={e => setLocalSettings({ ...localSettings, gemini_api_key: e.target.value })}
              className="w-full bg-cyber-bg border border-cyber-border rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-cyber-accent/50"
              placeholder="sk-... or leave empty for template fallback" />
          </div>
          <div>
            <label className="text-xs text-cyber-muted block mb-1">OpenAI API Key</label>
            <input type="password" value={localSettings.openai_api_key || ''}
              onChange={e => setLocalSettings({ ...localSettings, openai_api_key: e.target.value })}
              className="w-full bg-cyber-bg border border-cyber-border rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-cyber-accent/50"
              placeholder="sk-... or leave empty for template fallback" />
          </div>
        </div>
      </section>

      {/* Scraping */}
      <section className="bg-cyber-card rounded-xl p-5 border border-cyber-border">
        <h3 className="text-sm font-semibold text-cyber-accent mb-4">📡 News Curation</h3>
        <div className="space-y-4">
          <div>
            <label className="text-xs text-cyber-muted block mb-1">Scrape Interval (minutes)</label>
            <input type="number" value={localSettings.scrape_interval_minutes || '30'}
              onChange={e => setLocalSettings({ ...localSettings, scrape_interval_minutes: e.target.value })}
              className="w-full bg-cyber-bg border border-cyber-border rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-cyber-accent/50" />
          </div>
          <div>
            <label className="text-xs text-cyber-muted block mb-1">Enabled Sources</label>
            <input type="text" value={localSettings.sources_enabled || ''}
              onChange={e => setLocalSettings({ ...localSettings, sources_enabled: e.target.value })}
              className="w-full bg-cyber-bg border border-cyber-border rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-cyber-accent/50"
              placeholder="Comma-separated source names" />
          </div>
          <div>
            <label className="text-xs text-cyber-muted block mb-1">Auto-Generate Posts</label>
            <select value={localSettings.auto_generate_posts || 'true'}
              onChange={e => setLocalSettings({ ...localSettings, auto_generate_posts: e.target.value })}
              className="w-full bg-cyber-bg border border-cyber-border rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-cyber-accent/50">
              <option value="true">Enabled</option>
              <option value="false">Disabled</option>
            </select>
          </div>
        </div>
      </section>

      <button onClick={handleSave} className="px-6 py-2.5 rounded-lg text-sm font-bold bg-cyber-accent/20 text-cyber-accent border border-cyber-accent/30 hover:bg-cyber-accent/30 transition-all">💾 Save All Settings</button>
    </div>
  </div>;
}

// ── Analytics Tab ────────────────────────────────────────────────────
function AnalyticsTab({ stats }) {
  const [data, setData] = useState(stats);
  const [loading, setLoading] = useState(!stats);

  useEffect(() => {
    if (!stats) fetch('/api/stats').then(r => r.json()).then(setData).then(() => setLoading(false));
    else setLoading(false);
  }, [stats]);

  if (loading) return <div className="flex-1 flex items-center justify-center"><Spinner /></div>;

  const severityColors = { high: { bg: 'bg-red-600', text: 'text-red-400' }, medium: { bg: 'bg-amber-600', text: 'text-amber-400' }, low: { bg: 'bg-blue-600', text: 'text-blue-400' } };

  return <div className="flex-1 overflow-y-auto p-6 max-w-4xl mx-auto w-full">
    <h2 className="text-xl font-bold mb-6">📊 Analytics Dashboard</h2>

    {/* KPI Cards */}
    <div className="grid grid-cols-3 gap-4 mb-8">
      {[
        { label: 'Total Articles', value: data?.total_articles || 0, icon: '📰', color: 'text-blue-400' },
        { label: 'Generated Posts', value: data?.total_posts || 0, icon: '✍️', color: 'text-green-400' },
        { label: 'Articles w/ Posts', value: data?.articles_with_posts || 0, icon: '✅', color: 'text-purple-400' },
      ].map(k => (
        <div key={k.label} className="bg-cyber-card rounded-xl p-5 border border-cyber-border text-center">
          <span className="text-2xl">{k.icon}</span>
          <p className={`text-3xl font-bold mt-2 ${k.color}`}>{k.value}</p>
          <p className="text-xs text-cyber-muted mt-1">{k.label}</p>
        </div>
      ))}
    </div>

    {/* Severity Distribution */}
    <div className="bg-cyber-card rounded-xl p-5 border border-cyber-border mb-6">
      <h3 className="text-sm font-semibold text-cyber-accent mb-4">📊 Severity Distribution</h3>
      <div className="space-y-3">
        {Object.entries(data?.by_severity || {}).map(([sev, count]) => {
          const total = Object.values(data?.by_severity || {}).reduce((a, b) => a + b, 0);
          const pct = total ? Math.round(count / total * 100) : 0;
          const c = severityColors[sev] || severityColors.low;
          return <div key={sev}>
            <div className="flex justify-between text-xs mb-1">
              <span className={c.text}>{sev.toUpperCase()}</span>
              <span className="text-cyber-muted">{count} ({pct}%)</span>
            </div>
            <div className="h-2 bg-cyber-bg rounded-full overflow-hidden">
              <div className={`h-full rounded-full ${c.bg} transition-all`} style={{ width: `${pct}%` }} />
            </div>
          </div>;
        })}
      </div>
    </div>

    {/* Sources & Tones */}
    <div className="grid grid-cols-2 gap-6">
      <div className="bg-cyber-card rounded-xl p-5 border border-cyber-border">
        <h3 className="text-sm font-semibold text-cyber-accent mb-4">📡 Articles by Source</h3>
        <div className="space-y-2">
          {Object.entries(data?.by_source || {}).map(([src, count]) => (
            <div key={src} className="flex justify-between text-xs">
              <span className="text-cyber-text">{src}</span>
              <span className="text-cyber-muted font-mono-custom">{count}</span>
            </div>
          ))}
        </div>
      </div>
      <div className="bg-cyber-card rounded-xl p-5 border border-cyber-border">
        <h3 className="text-sm font-semibold text-cyber-accent mb-4">🎨 Posts by Tone</h3>
        <div className="space-y-2">
          {Object.entries(data?.by_tone || {}).map(([tone, count]) => {
            const t = TONES.find(t => t.id === tone);
            return <div key={tone} className="flex justify-between text-xs">
              <span style={{ color: t?.color }}>{t?.emoji} {t?.label || tone}</span>
              <span className="text-cyber-muted font-mono-custom">{count}</span>
            </div>;
          })}
        </div>
      </div>
    </div>
  </div>;
}