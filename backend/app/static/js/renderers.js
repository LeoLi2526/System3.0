function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function renderPrimaryCard(scene, unlockedMemoIds = new Set()) {
  const card = scene?.primary_card || {};
  const memo = scene?.memo || {};
  const memoUnlocked = unlockedMemoIds.has(memo?.id);
  const cardType = card.card_type || 'system_idle';

  if (cardType === 'memo_inspiration') {
    return `
      <article class="card hero-card inspiration-card glass-card">
        <div class="card-kicker">短时备忘 · 灵感记录</div>
        <h3>${escapeHtml(card.title || '未命名灵感')}</h3>
        <div class="meta-inline">
          <span>${escapeHtml(card.time_text || '--:--')}</span>
          <span>${escapeHtml(card.location_text || '位置待确认')}</span>
          <span class="importance-tag importance-${escapeHtml(card.importance || 'medium')}">${escapeHtml(card.importance || 'medium')}</span>
        </div>
        <p class="card-summary">${escapeHtml(card.summary || '记录成功')}</p>
        <div class="expanded-box">
          <div class="label-row">
            <span>展开内容</span>
            <span>${escapeHtml(String(card.auto_collapse_seconds || 0))}s 自动收起</span>
          </div>
          <p>${escapeHtml(card.expanded_content || memo.content_full || '')}</p>
        </div>
      </article>
    `;
  }

  if (cardType === 'memo_notebook') {
    const points = Array.isArray(card.structured_points) ? card.structured_points : [];
    return `
      <article class="card hero-card notebook-card glass-card">
        <div class="card-kicker">短时备忘 · 电子笔记本</div>
        <h3>${escapeHtml(card.title || memo.title || '未命名笔记')}</h3>
        <div class="meta-inline">
          <span>${escapeHtml(card.time_text || '--')}</span>
          <span>${escapeHtml(card.location_text || '位置待确认')}</span>
          <span>${card.editable ? '可编辑' : '只读'}</span>
        </div>
        <p class="card-summary">${escapeHtml(card.content || memo.content_full || '')}</p>
        ${points.length ? `<ol class="structured-list">${points.map((point) => `<li>${escapeHtml(point)}</li>`).join('')}</ol>` : ''}
      </article>
    `;
  }

  if (cardType === 'long_term_memo') {
    const content = memoUnlocked ? (card.content_full || memo.content_full || '') : (card.content_masked || memo.content_masked || '');
    return `
      <article class="card hero-card longterm-card glass-card">
        <div class="card-kicker">长时备忘 · 隐私保护</div>
        <h3>${escapeHtml(card.title || memo.title || '未命名长时备忘')}</h3>
        <div class="meta-inline">
          <span>${card.verification_required ? '需验证' : '可直接查看'}</span>
          <span>${escapeHtml(card.expiry_hint || memo.expiry_hint || '无时效提醒')}</span>
        </div>
        <div class="masked-box ${memoUnlocked ? 'unlocked' : ''}">
          <p>${escapeHtml(content)}</p>
        </div>
      </article>
    `;
  }

  if (cardType === 'system_reminder') {
    const actions = Array.isArray(card.actions) ? card.actions : [];
    return `
      <article class="card hero-card reminder-card glass-card">
        <div class="card-kicker">驾驶提醒 · 安全优先</div>
        <h3>${escapeHtml(card.event_text || memo.title || '提醒')}</h3>
        <div class="meta-inline">
          <span>${escapeHtml(card.time_text || '--:--')}</span>
          <span>${escapeHtml(card.person_text || '无关联人物')}</span>
          <span>${escapeHtml(card.location_text || '无地点')}</span>
        </div>
        <p class="card-summary">${escapeHtml(card.weather_hint || card.countdown_text || '提醒已准备就绪')}</p>
        <div class="chips-wrap">
          ${actions.map((action) => `<button class="chip-btn reminder-action" data-action="${escapeHtml(action)}">${escapeHtml(action)}</button>`).join('')}
        </div>
      </article>
    `;
  }

  return `
    <article class="card hero-card idle-card glass-card">
      <div class="card-kicker">系统空闲</div>
      <h3>${escapeHtml(card.title || '等待新输入')}</h3>
      <p class="card-summary">${escapeHtml(card.summary || '当前无新的备忘或提醒')}</p>
    </article>
  `;
}

function renderActionHints(hints = []) {
  if (!hints.length) {
    return '<div class="empty-state small">当前场景暂无建议动作</div>';
  }
  return hints
    .map((hint) => `<button class="chip-btn scene-action" data-action="${escapeHtml(hint.action)}">${escapeHtml(hint.label)} · ${escapeHtml(hint.trigger)}</button>`)
    .join('');
}

function renderSecondaryCards(cards = []) {
  if (!cards.length) {
    return '<div class="empty-state small">暂无辅助卡片</div>';
  }
  return cards
    .map((card) => {
      if (card.card_type === 'conflict_summary') {
        return `
          <article class="mini-card conflict-card">
            <div class="mini-card-title">冲突摘要</div>
            <p>${escapeHtml(card.summary || '检测到潜在冲突')}</p>
            <div class="chips-wrap">${(card.options || []).map((item) => `<button class="chip-btn conflict-action" data-action="${escapeHtml(item.action || '')}">${escapeHtml(item.label || item.action || '')}</button>`).join('')}</div>
          </article>
        `;
      }
      if (card.card_type === 'expiry_hint') {
        return `
          <article class="mini-card expiry-card">
            <div class="mini-card-title">时效提醒</div>
            <p>${escapeHtml(card.text || '即将到期')}</p>
          </article>
        `;
      }
      return `
        <article class="mini-card">
          <div class="mini-card-title">${escapeHtml(card.card_type || '辅助信息')}</div>
          <p>${escapeHtml(card.summary || card.text || '')}</p>
        </article>
      `;
    })
    .join('');
}

function renderStatusFlags(flags = {}) {
  const enabled = Object.entries(flags).filter(([, value]) => Boolean(value));
  if (!enabled.length) {
    return '<span class="chip neutral">状态正常</span>';
  }
  return enabled
    .map(([key]) => `<span class="chip warning">${escapeHtml(key)}</span>`)
    .join('');
}

function renderMemoList(items = [], selectedMemoId = '') {
  if (!items.length) {
    return '<div class="empty-state">暂无备忘数据</div>';
  }
  return items
    .map((item) => `
      <button class="memo-item ${item.id === selectedMemoId ? 'active' : ''}" data-memo-id="${escapeHtml(item.id || '')}">
        <div class="memo-item-top">
          <strong>${escapeHtml(item.title || '未命名备忘')}</strong>
          <span class="memo-mode memo-mode-${escapeHtml(item.memo_mode || 'unknown')}">${escapeHtml(item.memo_mode || 'unknown')}</span>
        </div>
        <div class="memo-item-meta">
          <span>${escapeHtml(item.time_text || '--')}</span>
          <span>${escapeHtml(item.location_text || '位置待确认')}</span>
        </div>
        <div class="memo-item-tags">
          ${item.tag ? `<span class="chip">${escapeHtml(item.tag)}</span>` : ''}
          ${item.expiry_hint ? `<span class="chip warning">${escapeHtml(item.expiry_hint)}</span>` : ''}
          ${item.has_conflict ? `<span class="chip danger">冲突</span>` : ''}
        </div>
      </button>
    `)
    .join('');
}

function renderMemoDetail(detail, unlockedMemoIds = new Set()) {
  if (!detail?.memo) {
    return '<div class="empty-state">请选择一条备忘查看详情</div>';
  }
  const memo = detail.memo;
  const unlocked = unlockedMemoIds.has(memo.id);
  const displayContent = unlocked ? (memo.content_full || memo.desc || '') : (memo.content_masked || memo.content_full || memo.desc || '');
  const points = Array.isArray(memo.structured_points) ? memo.structured_points : [];
  const highlights = Array.isArray(memo.highlight_terms) ? memo.highlight_terms : [];

  return `
    <div class="detail-stack">
      <div class="detail-header-row">
        <div>
          <div class="eyebrow">${escapeHtml(memo.memo_mode || 'memo')}</div>
          <h4>${escapeHtml(memo.title || '未命名备忘')}</h4>
        </div>
        <div class="chips-wrap">
          <span class="chip">${escapeHtml(memo.importance || 'medium')}</span>
          <span class="chip">${escapeHtml(memo.privacy_level || 'normal')}</span>
        </div>
      </div>

      <div class="detail-meta-grid">
        <div><span>时间</span><strong>${escapeHtml(memo.ui_meta?.time_text || memo.start_ts || '--')}</strong></div>
        <div><span>地点</span><strong>${escapeHtml(memo.ui_meta?.location_text || memo.location || '--')}</strong></div>
        <div><span>标签</span><strong>${escapeHtml(memo.tag || '--')}</strong></div>
        <div><span>时效</span><strong>${escapeHtml(memo.expiry_hint || '无')}</strong></div>
      </div>

      <div class="detail-content-box">
        <span class="detail-label">内容</span>
        <p>${escapeHtml(displayContent)}</p>
      </div>

      ${points.length ? `<div class="detail-content-box"><span class="detail-label">结构化要点</span><ol class="structured-list">${points.map((point) => `<li>${escapeHtml(point)}</li>`).join('')}</ol></div>` : ''}
      ${highlights.length ? `<div class="detail-content-box"><span class="detail-label">高亮关键词</span><div class="chips-wrap">${highlights.map((term) => `<span class="chip">${escapeHtml(term)}</span>`).join('')}</div></div>` : ''}

      <div class="detail-actions-row">
        ${memo.verification_required ? `<button class="secondary-btn verify-btn" data-memo-id="${escapeHtml(memo.id)}">${unlocked ? '已解锁' : '验证查看完整内容'}</button>` : ''}
        <button class="ghost-btn rebuild-btn" data-memo-id="${escapeHtml(memo.id)}">基于该记录重建场景</button>
      </div>
    </div>
  `;
}

function updateCockpit(scene = {}) {
  const memo = scene.memo || {};
  const primaryCard = scene.primary_card || {};
  const drivingState = scene.driving_state || 'parked';
  const speedMap = {
    driving: 78,
    low_speed: 24,
    parked: 0,
  };
  const modeMap = {
    driving: '巡航中',
    low_speed: '低速通行',
    parked: '驻车模式',
  };
  const roadText = primaryCard.location_text || memo.ui_meta?.location_text || memo.location || '城市快速路';
  const timeText = primaryCard.time_text || memo.ui_meta?.time_text || '14:00';
  const weatherText = scene.status_flags?.bad_weather ? '小雨' : '晴';
  const etaText = drivingState === 'parked' ? 'ETA 待出发' : drivingState === 'low_speed' ? 'ETA 8 分钟' : 'ETA 20 分钟';
  const laneText = drivingState === 'driving' ? '保持当前车道' : drivingState === 'low_speed' ? '前方路口减速' : '驻车状态';

  const bindings = {
    'cockpit-road-name': roadText,
    'cockpit-weather': weatherText,
    'cockpit-clock': timeText,
    'cockpit-eta': etaText,
    'cockpit-lane': laneText,
    'cockpit-speed': String(speedMap[drivingState] ?? 0),
    'cockpit-driving-mode': modeMap[drivingState] || '驻车模式',
    'cockpit-adas-1': scene.status_flags?.navigation_hidden ? '导航受限' : 'ACC 正常',
    'cockpit-adas-2': scene.status_flags?.distraction_risk ? '注意力预警' : '车距安全',
    'cockpit-adas-3': scene.attention_mode === 'focused_drive' ? '仅保留关键提示' : '注意力监测开启',
  };

  Object.entries(bindings).forEach(([id, value]) => {
    const node = document.getElementById(id);
    if (node) {
      node.textContent = value;
    }
  });
}

export function renderScene(state) {
  const scene = state.scene || {};
  const stage = document.getElementById('scene-stage');
  const title = document.getElementById('scene-title');
  const drivingState = document.getElementById('scene-driving-state');
  const layoutMode = document.getElementById('scene-layout-mode');
  const interactionMode = document.getElementById('scene-interaction-mode');
  const primary = document.getElementById('primary-card-host');
  const hints = document.getElementById('action-hints');
  const secondary = document.getElementById('secondary-cards');
  const flags = document.getElementById('status-flags');

  stage.className = `scene-stage scene-layout-${scene.layout_mode || 'right_panel'} driving-${scene.driving_state || 'parked'}`;
  title.textContent = scene.scene_id || 'system_idle';
  drivingState.textContent = scene.driving_state || 'parked';
  layoutMode.textContent = scene.layout_mode || 'right_panel';
  interactionMode.textContent = scene.interaction_mode || 'voice_and_touch';
  primary.innerHTML = renderPrimaryCard(scene, state.unlockedMemoIds);
  hints.innerHTML = renderActionHints(scene.action_hints || []);
  secondary.innerHTML = renderSecondaryCards(scene.secondary_cards || []);
  flags.innerHTML = renderStatusFlags(scene.status_flags || {});
  updateCockpit(scene);
}

export function renderMemos(state) {
  const host = document.getElementById('memo-list');
  host.innerHTML = renderMemoList(state.memos || [], state.selectedMemoId || '');
}

export function renderMemoDetailPanel(state) {
  const host = document.getElementById('memo-detail');
  host.innerHTML = renderMemoDetail(state.selectedMemoDetail, state.unlockedMemoIds);
}

export function appendLog(message) {
  const host = document.getElementById('system-log');
  const timestamp = new Date().toLocaleTimeString('zh-CN', { hour12: false });
  host.textContent = `[${timestamp}] ${message}\n${host.textContent}`.trim();
}
