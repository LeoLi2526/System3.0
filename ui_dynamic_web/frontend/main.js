const API_BASE = 'http://127.0.0.1:8000';

const primaryEl = document.getElementById('primary');
const secondaryEl = document.getElementById('secondary');
const tertiaryEl = document.getElementById('tertiary');
const metaEl = document.getElementById('meta');
const statusEl = document.getElementById('status');

let lastVersion = -1;

function iconGlyph(kind) {
  const map = {
    conflict: '⚠',
    todo: '✓',
    schedule: '🗓',
    memo: '✎',
    environment: '☁',
    driving: '⇢',
  };
  return map[kind] || '•';
}

function clearColumns() {
  primaryEl.innerHTML = '';
  secondaryEl.innerHTML = '';
  tertiaryEl.innerHTML = '';
}

function card(block) {
  const el = document.createElement('article');
  el.className = `card ${block.emphasis === 'high' ? 'high pulse' : block.emphasis === 'low' ? 'low' : 'medium'}`;
  el.style.setProperty('--glow', block.color);

  const badgeText = `${block.kind} · score ${block.score.toFixed(2)}`;

  el.innerHTML = `
    <div class="cardHeader">
      <div class="left">
        <div class="icon">${iconGlyph(block.kind)}</div>
        <div class="title">${block.title}</div>
      </div>
      <div class="badge">${badgeText}</div>
    </div>
    <div class="summary">${block.summary}</div>
  `;

  return el;
}

function render(state) {
  clearColumns();
  metaEl.textContent = `${state.speaker || '未知用户'} / ${state.session_key || '无会话'} / 风险系数 ${Number(state.meta?.env_risk || 0).toFixed(2)}`;

  for (const block of state.blocks || []) {
    const el = card(block);
    if (block.region === 'primary') primaryEl.appendChild(el);
    else if (block.region === 'secondary') secondaryEl.appendChild(el);
    else tertiaryEl.appendChild(el);
  }

  statusEl.textContent = `更新时间：${new Date(state.ts * 1000).toLocaleString('zh-CN')}`;
}

async function fetchState() {
  const res = await fetch(`${API_BASE}/state`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function fetchVersion() {
  const res = await fetch(`${API_BASE}/version`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function boot() {
  try {
    const state = await fetchState();
    render(state);
  } catch (err) {
    statusEl.textContent = `初始加载失败：${err.message}`;
  }

  setInterval(async () => {
    try {
      const v = await fetchVersion();
      if (v.version !== lastVersion) {
        lastVersion = v.version;
        const state = await fetchState();
        render(state);
      }
    } catch (err) {
      statusEl.textContent = `监听失败：${err.message}`;
    }
  }, 1000);
}

boot();
