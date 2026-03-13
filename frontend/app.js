// ============================================================
//  CAMPUS INTELLIGENCE SYSTEM – Shared JS Utilities
// ============================================================

const API_BASE = 'http://localhost:5000/api';

// ── API Wrapper ──────────────────────────────────────────────
async function fetchAPI(endpoint, options = {}) {
  try {
    const res = await fetch(API_BASE + endpoint, {
      headers: { 'Content-Type': 'application/json' },
      ...options
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch (err) {
    console.error('API Error:', endpoint, err.message);
    return null;
  }
}

// ── Toast Notifications ──────────────────────────────────────
function showToast(message, type = 'info') {
  let container = document.querySelector('.toast-container');
  if (!container) {
    container = document.createElement('div');
    container.className = 'toast-container';
    document.body.appendChild(container);
  }
  const icons = { success: '✅', error: '❌', info: 'ℹ️', warning: '⚠️' };
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.innerHTML = `<span>${icons[type] || '📢'}</span><span>${message}</span>`;
  container.appendChild(toast);
  setTimeout(() => { toast.style.opacity = '0'; setTimeout(() => toast.remove(), 300); }, 3500);
}

// ── Risk Badge HTML ──────────────────────────────────────────
function riskBadge(level) {
  const lvl = (level || 'Low').toLowerCase();
  const icons = { critical: '🔴', high: '🟠', medium: '🟡', low: '🟢' };
  return `<span class="badge badge-${lvl}">${icons[lvl] || '⚪'} ${level}</span>`;
}

// ── Risk Color ───────────────────────────────────────────────
function riskColor(level) {
  const map = { Critical: '#ef4444', High: '#f97316', Medium: '#eab308', Low: '#22c55e' };
  return map[level] || '#94a3b8';
}

// ── Gauge Progress Fill ──────────────────────────────────────
function setGauge(svgEl, textEl, score, level) {
  const circumference = 352;
  const offset = circumference - (score / 100) * circumference;
  if (svgEl) {
    svgEl.style.strokeDashoffset = offset;
    svgEl.style.stroke = riskColor(level);
  }
  if (textEl) {
    textEl.querySelector('.gauge-value').textContent = score.toFixed(0);
    textEl.querySelector('.gauge-value').style.color  = riskColor(level);
    if (textEl.querySelector('.gauge-risk')) {
      textEl.querySelector('.gauge-risk').textContent = level || '';
      textEl.querySelector('.gauge-risk').style.color = riskColor(level);
    }
  }
}

// ── Counter Animation ────────────────────────────────────────
function animateCount(el, target, suffix = '', duration = 1000) {
  let start = 0;
  const step = target / (duration / 16);
  const tick = () => {
    start = Math.min(start + step, target);
    el.textContent = (Number.isInteger(target) ? Math.round(start) : start.toFixed(1)) + suffix;
    if (start < target) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

// ── Default Chart.js Config ──────────────────────────────────
const CHART_DEFAULTS = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: {
      labels: { color: '#94a3b8', font: { family: 'Inter', size: 12 }, padding: 16 }
    },
    tooltip: {
      backgroundColor: 'rgba(15,22,40,0.95)',
      borderColor: 'rgba(255,255,255,0.1)',
      borderWidth: 1,
      titleColor: '#f1f5f9',
      bodyColor: '#94a3b8',
      padding: 12,
      cornerRadius: 10,
    }
  },
  scales: {
    x: {
      grid:  { color: 'rgba(255,255,255,0.04)' },
      ticks: { color: '#94a3b8', font: { family: 'Inter', size: 11 } },
      border:{ color: 'rgba(255,255,255,0.06)' }
    },
    y: {
      grid:  { color: 'rgba(255,255,255,0.04)' },
      ticks: { color: '#94a3b8', font: { family: 'Inter', size: 11 } },
      border:{ color: 'rgba(255,255,255,0.06)' }
    }
  }
};

// ── Truncate Name ────────────────────────────────────────────
function shortName(name) {
  const parts = (name || '').split(' ');
  return parts.length >= 2 ? parts[0] + ' ' + parts[1][0] + '.' : name;
}

// ── Format Date ──────────────────────────────────────────────
function fmtDate(d) {
  if (!d) return '-';
  return new Date(d).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
}

// ── Sidebar Active Link ──────────────────────────────────────
function initSidebarNav() {
  document.querySelectorAll('.nav-item[data-target]').forEach(item => {
    item.addEventListener('click', () => {
      document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
      item.classList.add('active');
      const target = item.getAttribute('data-target');
      document.querySelectorAll('.page-section').forEach(s => {
        s.style.display = s.id === target ? 'block' : 'none';
      });
    });
  });
}

// ── Role Routing from landing page ──────────────────────────
function goTo(page) {
  window.location.href = page;
}

// ── Modal helpers ────────────────────────────────────────────
function openModal(id)  { document.getElementById(id)?.classList.add('active'); }
function closeModal(id) { document.getElementById(id)?.classList.remove('active'); }

// ── Loading State ────────────────────────────────────────────
function setLoading(el, state) {
  if (!el) return;
  if (state) {
    el.dataset.orig = el.innerHTML;
    el.innerHTML = '<span class="spinner" style="width:16px;height:16px;margin:0;border-width:2px;display:inline-block;"></span>';
    el.disabled = true;
  } else {
    el.innerHTML = el.dataset.orig || el.innerHTML;
    el.disabled = false;
  }
}

// ── Sentiment emoji ──────────────────────────────────────────
function sentimentEmoji(label) {
  const map = {
    'Very Negative': '😢', 'Negative': '😕', 'Neutral': '😐',
    'Positive': '🙂', 'Very Positive': '😊'
  };
  return map[label] || '😐';
}
