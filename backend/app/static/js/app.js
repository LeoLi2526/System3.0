import {
  fetchScene,
  fetchMemos,
  fetchMemoDetail,
  processText,
  verifyMemo,
  reminderAction,
  resolveConflict,
  rebuildScene
} from './api.js';
import { store, setScene, setMemos, setSelectedMemo, appendUnlockedMemo } from './state.js';
import { renderScene, renderMemos, renderMemoDetailPanel, appendLog } from './renderers.js';

const SIMULATION_SCENES = {
  inspiration_driving: {
    description: '模拟驾驶中灵感记录：顶部/右侧极简浮层，3 秒后自动收起展开内容。',
    scene: {
      scene_id: 'inspiration_driving_demo',
      scene_type: 'memo',
      driving_state: 'driving',
      attention_mode: 'focused_drive',
      layout_mode: 'top_banner',
      interaction_mode: 'voice_only',
      priority: 'medium',
      privacy_level: 'normal',
      primary_card: {
        card_type: 'memo_inspiration',
        title: '商务-客户需求',
        time_text: '14:32',
        location_text: '南山高架',
        importance: 'high',
        summary: '已快速记录灵感，避免驾驶中遗漏。',
        expanded_content: '客户更关注系统实时调布局的演示效果，需要突出安全优先与语音交互。',
        auto_collapse_seconds: 3,
      },
      secondary_cards: [
        { card_type: 'context_tag', summary: '标签：商务 / 高频工作灵感' },
      ],
      action_hints: [
        { label: '语音查看灵感', action: 'expand', trigger: 'voice' },
      ],
      status_flags: {
        distraction_risk: true,
      },
      memo: {
        id: 'sim-inspiration-1',
        memo_mode: 'inspiration',
        title: '商务-客户需求',
        content_full: '客户更关注系统实时调布局的演示效果，需要突出安全优先与语音交互。',
        importance: 'high',
        privacy_level: 'normal',
        tag: '商务',
        ui_meta: {
          time_text: '2026-03-24 14:32',
          location_text: '南山高架',
        },
      },
    },
    detail: {
      memo: {
        id: 'sim-inspiration-1',
        memo_mode: 'inspiration',
        title: '商务-客户需求',
        content_full: '客户更关注系统实时调布局的演示效果，需要突出安全优先与语音交互。',
        importance: 'high',
        privacy_level: 'normal',
        tag: '商务',
        highlight_terms: ['实时布局', '安全优先'],
        ui_meta: {
          time_text: '2026-03-24 14:32',
          location_text: '南山高架',
        },
      },
    },
  },
  notebook_low_speed: {
    description: '模拟低速行驶时的电子笔记本：右侧大卡片展示完整结构化内容。',
    scene: {
      scene_id: 'notebook_low_speed_demo',
      scene_type: 'memo',
      driving_state: 'low_speed',
      attention_mode: 'partial',
      layout_mode: 'right_panel',
      interaction_mode: 'voice_and_touch',
      priority: 'medium',
      privacy_level: 'normal',
      primary_card: {
        card_type: 'memo_notebook',
        title: '会议-车机优化',
        time_text: '16:10',
        location_text: '科技园路段',
        editable: false,
        content: 'AI 已将会议纪要拆分为结构化要点，方便后续查看。',
        structured_points: ['确定车机界面优化方向', '下周提交方案初稿', '补充安全提示的动态演示'],
      },
      secondary_cards: [
        { card_type: 'expiry_hint', text: '建议到达停车点后继续编辑' },
      ],
      action_hints: [
        { label: '语音朗读', action: 'read', trigger: 'voice' },
        { label: '到站后编辑', action: 'edit', trigger: 'parked' },
      ],
      status_flags: {},
      memo: {
        id: 'sim-notebook-1',
        memo_mode: 'notebook',
        title: '会议-车机优化',
        content_full: '会议纪要：1. 确定车机界面优化方向；2. 下周提交方案初稿；3. 补充安全提示的动态演示。',
        importance: 'medium',
        privacy_level: 'normal',
        structured_points: ['确定车机界面优化方向', '下周提交方案初稿', '补充安全提示的动态演示'],
        ui_meta: {
          time_text: '2026-03-24 16:10',
          location_text: '科技园路段',
        },
      },
    },
    detail: {
      memo: {
        id: 'sim-notebook-1',
        memo_mode: 'notebook',
        title: '会议-车机优化',
        content_full: '会议纪要：1. 确定车机界面优化方向；2. 下周提交方案初稿；3. 补充安全提示的动态演示。',
        importance: 'medium',
        privacy_level: 'normal',
        structured_points: ['确定车机界面优化方向', '下周提交方案初稿', '补充安全提示的动态演示'],
        highlight_terms: ['车机界面', '动态演示'],
        ui_meta: {
          time_text: '2026-03-24 16:10',
          location_text: '科技园路段',
        },
      },
    },
  },
  long_term_privacy: {
    description: '模拟长时备忘主动查看：居中展示、敏感内容默认遮挡，可触发验证解锁。',
    scene: {
      scene_id: 'long_term_privacy_demo',
      scene_type: 'memo',
      driving_state: 'parked',
      attention_mode: 'full',
      layout_mode: 'center_modal',
      interaction_mode: 'voice_and_touch',
      priority: 'low',
      privacy_level: 'sensitive',
      primary_card: {
        card_type: 'long_term_memo',
        title: '云服务账号',
        verification_required: true,
        expiry_hint: '⚠️ 3天后到期',
        content_masked: '账号：admin@example.com\n密码：1****5',
        content_full: '账号：admin@example.com\n密码：1a2b3c5',
      },
      secondary_cards: [
        { card_type: 'expiry_hint', text: '密码有效期临近，建议尽快更新。' },
      ],
      action_hints: [
        { label: '验证查看', action: 'verify', trigger: 'voice' },
      ],
      status_flags: {},
      memo: {
        id: 'sim-longterm-1',
        memo_mode: 'long_term',
        title: '云服务账号',
        content_masked: '账号：admin@example.com\n密码：1****5',
        content_full: '账号：admin@example.com\n密码：1a2b3c5',
        importance: 'medium',
        privacy_level: 'sensitive',
        verification_required: true,
        expiry_hint: '⚠️ 3天后到期',
        ui_meta: {
          time_text: '2026-03-01 10:05',
          location_text: '办公园区停车场',
        },
      },
    },
    detail: {
      memo: {
        id: 'sim-longterm-1',
        memo_mode: 'long_term',
        title: '云服务账号',
        content_masked: '账号：admin@example.com\n密码：1****5',
        content_full: '账号：admin@example.com\n密码：1a2b3c5',
        importance: 'medium',
        privacy_level: 'sensitive',
        verification_required: true,
        expiry_hint: '⚠️ 3天后到期',
        highlight_terms: ['账号', '密码有效期'],
        ui_meta: {
          time_text: '2026-03-01 10:05',
          location_text: '办公园区停车场',
        },
      },
    },
  },
  reminder_drive_safe: {
    description: '模拟系统提醒：根据驾驶状态切换语音优先与驻车操作按钮。',
    scene: {
      scene_id: 'reminder_drive_safe_demo',
      scene_type: 'reminder',
      driving_state: 'parked',
      attention_mode: 'full',
      layout_mode: 'right_panel',
      interaction_mode: 'voice_and_touch',
      priority: 'high',
      privacy_level: 'normal',
      primary_card: {
        card_type: 'system_reminder',
        event_text: '赴客户会议',
        time_text: '15:00 提醒',
        person_text: '与张总',
        location_text: '科兴写字楼',
        countdown_text: '距离目的地 20 分钟，今日有雨建议提前出发。',
        actions: ['done', 'delay_10m', 'voice_ack'],
      },
      secondary_cards: [
        {
          card_type: 'conflict_summary',
          summary: '当前会议提醒与另一条私人提醒存在时间冲突。',
          options: [
            { action: 'keep_latest', label: '保留最新提醒' },
            { action: 'merge', label: '合并展示' },
          ],
        },
      ],
      action_hints: [
        { label: '已完成', action: 'done', trigger: 'touch' },
        { label: '延后 10 分钟', action: 'delay_10m', trigger: 'touch' },
      ],
      status_flags: {
        bad_weather: true,
      },
      memo: {
        id: 'sim-reminder-1',
        memo_mode: 'reminder',
        title: '赴客户会议',
        content_full: '下午 15:00 与张总在科兴写字楼会面，导航显示 20 分钟到达。',
        importance: 'high',
        privacy_level: 'normal',
        ui_meta: {
          time_text: '2026-03-24 15:00',
          location_text: '科兴写字楼',
        },
      },
    },
    detail: {
      memo: {
        id: 'sim-reminder-1',
        memo_mode: 'reminder',
        title: '赴客户会议',
        content_full: '下午 15:00 与张总在科兴写字楼会面，导航显示 20 分钟到达。',
        importance: 'high',
        privacy_level: 'normal',
        highlight_terms: ['20 分钟到达', '今日有雨'],
        ui_meta: {
          time_text: '2026-03-24 15:00',
          location_text: '科兴写字楼',
        },
      },
    },
  },
};

const SIMULATION_TOUR_ORDER = ['inspiration_driving', 'notebook_low_speed', 'long_term_privacy', 'reminder_drive_safe'];

function clearTimers() {
  if (store.autoCollapseTimer) {
    window.clearTimeout(store.autoCollapseTimer);
    store.autoCollapseTimer = null;
  }
  if (store.simulationTourTimer) {
    window.clearInterval(store.simulationTourTimer);
    store.simulationTourTimer = null;
  }
}

function updateSimulationMeta() {
  const badge = document.getElementById('simulation-badge');
  const description = document.getElementById('simulation-description');
  if (badge) {
    badge.textContent = store.simulationMode ? `模拟中 · ${store.simulationKey}` : '后端实时';
  }
  if (description) {
    description.textContent = store.simulationDescription || '可在不依赖后端输入的情况下，直接切换 UI 展示场景。';
  }
}

function scheduleAutoCollapse() {
  if (store.autoCollapseTimer) {
    window.clearTimeout(store.autoCollapseTimer);
    store.autoCollapseTimer = null;
  }

  const card = store.scene?.primary_card || {};
  if (card.card_type !== 'memo_inspiration' || !card.auto_collapse_seconds) {
    return;
  }

  store.autoCollapseTimer = window.setTimeout(() => {
    if (store.scene?.primary_card?.card_type !== 'memo_inspiration') {
      return;
    }
    store.scene = {
      ...store.scene,
      primary_card: {
        ...store.scene.primary_card,
        expanded_content: '',
        auto_collapse_seconds: 0,
      },
    };
    renderScene(store);
    appendLog('灵感展开内容已自动收起。');
  }, Number(card.auto_collapse_seconds) * 1000);
}

function applySimulationScene(key, log = true) {
  const config = SIMULATION_SCENES[key];
  if (!config) return;
  store.simulationMode = true;
  store.simulationKey = key;
  store.simulationDescription = config.description;
  clearTimers();
  setScene(config.scene);
  store.memos = Object.values(SIMULATION_SCENES).map((item) => ({
    id: item.detail.memo.id,
    title: item.detail.memo.title,
    memo_mode: item.detail.memo.memo_mode,
    time_text: item.detail.memo.ui_meta?.time_text || '--',
    location_text: item.detail.memo.ui_meta?.location_text || '--',
    tag: item.detail.memo.tag || '',
    expiry_hint: item.detail.memo.expiry_hint || '',
    has_conflict: item.scene.secondary_cards?.some((card) => card.card_type === 'conflict_summary') || false,
  }));
  setSelectedMemo(config.detail);
  renderScene(store);
  renderMemos(store);
  renderMemoDetailPanel(store);
  updateSimulationMeta();
  scheduleAutoCollapse();
  if (log) {
    appendLog(`已切换至模拟场景：${key}`);
  }
}

function stopSimulation(log = true) {
  const hadSimulation = store.simulationMode;
  clearTimers();
  store.simulationMode = false;
  store.simulationKey = '';
  store.simulationDescription = '';
  updateSimulationMeta();
  if (log && hadSimulation) {
    appendLog('已退出模拟模式，恢复后端实时场景。');
  }
  refreshScene(true).catch((error) => appendLog(`恢复实时场景失败：${error.message}`));
  refreshMemos().catch((error) => appendLog(`恢复备忘列表失败：${error.message}`));
}

function startSimulationTour() {
  let index = 0;
  applySimulationScene(SIMULATION_TOUR_ORDER[index]);
  clearTimers();
  scheduleAutoCollapse();
  store.simulationTourTimer = window.setInterval(() => {
    index = (index + 1) % SIMULATION_TOUR_ORDER.length;
    applySimulationScene(SIMULATION_TOUR_ORDER[index]);
  }, 6000);
  appendLog('已启动场景自动巡演。');
}

function getMemoModeFilter() {
  return document.getElementById('memo-mode-filter')?.value || '';
}

function getMemoKeyword() {
  return document.getElementById('memo-keyword')?.value.trim() || '';
}

async function refreshScene(logMessage = false) {
  if (store.simulationMode) {
    renderScene(store);
    scheduleAutoCollapse();
    return;
  }
  const scene = await fetchScene();
  setScene(scene);
  renderScene(store);
  scheduleAutoCollapse();
  if (store.selectedMemoId) {
    try {
      const detail = await fetchMemoDetail(store.selectedMemoId);
      setSelectedMemo(detail);
      renderMemoDetailPanel(store);
      renderMemos(store);
    } catch (_error) {
      // 当前选中项可能已失效，忽略即可
    }
  }
  if (logMessage) {
    appendLog(`场景已刷新：${scene.scene_id || 'system_idle'}`);
  }
}

async function refreshMemos(logMessage = false) {
  if (store.simulationMode) {
    renderMemos(store);
    if (logMessage) {
      appendLog(`模拟备忘列表已刷新，共 ${store.memos.length} 条。`);
    }
    return;
  }
  const payload = await fetchMemos({ memoMode: getMemoModeFilter(), keyword: getMemoKeyword() });
  setMemos(payload);
  if (!store.selectedMemoId && store.memos.length) {
    store.selectedMemoId = store.memos[0].id || '';
  }
  renderMemos(store);
  if (logMessage) {
    appendLog(`备忘列表已刷新，共 ${payload.total || 0} 条。`);
  }
}

async function openMemoDetail(memoId) {
  if (!memoId) return;
  if (store.simulationMode) {
    const matched = Object.values(SIMULATION_SCENES).find((item) => item.detail.memo.id === memoId);
    if (matched) {
      setSelectedMemo(matched.detail);
      renderMemos(store);
      renderMemoDetailPanel(store);
      appendLog(`已打开模拟备忘详情：${matched.detail.memo?.title || memoId}`);
    }
    return;
  }
  const detail = await fetchMemoDetail(memoId);
  setSelectedMemo(detail);
  renderMemos(store);
  renderMemoDetailPanel(store);
  appendLog(`已打开备忘详情：${detail.memo?.title || memoId}`);
}

async function handleSubmitProcess() {
  const text = document.getElementById('process-text')?.value.trim() || '';
  if (!text) {
    appendLog('请输入要提交的文本。');
    return;
  }
  const payload = await processText(text);
  store.lastProcessResult = payload;
  if (payload.scene) {
    setScene(payload.scene);
    renderScene(store);
  }
  await refreshMemos();
  if (payload.scene?.memo?.id) {
    await openMemoDetail(payload.scene.memo.id);
  }
  appendLog(`文本已提交并完成处理：${text}`);
}

async function handleVerifyMemo(memoId) {
  if (store.simulationMode) {
    appendUnlockedMemo(memoId);
    renderScene(store);
    renderMemoDetailPanel(store);
    appendLog(`模拟敏感内容验证通过：${memoId}`);
    return;
  }
  const result = await verifyMemo(memoId, 'voice');
  if (result.ok) {
    appendUnlockedMemo(memoId);
    renderScene(store);
    renderMemoDetailPanel(store);
    appendLog(`敏感内容验证通过：${memoId}`);
  } else {
    appendLog(`敏感内容验证失败：${result.error || memoId}`);
  }
}

async function handleReminderAction(action) {
  if (store.simulationMode) {
    appendLog(`模拟提醒动作已执行：${action}`);
    return;
  }
  const reminderState = {
    ...(store.scene.memo || {}),
    ...(store.reminderState || {})
  };
  const payload = await reminderAction(reminderState, action);
  store.reminderState = payload.reminder_state || null;
  appendLog(`提醒动作已执行：${action}`);
}

async function handleRebuildScene(memoId) {
  if (!memoId) {
    appendLog('当前没有可重建的 memo。');
    return;
  }
  const detail = store.selectedMemoDetail?.memo;
  if (store.simulationMode) {
    const target = Object.entries(SIMULATION_SCENES).find(([, value]) => value.detail.memo.id === memoId);
    if (target) {
      applySimulationScene(target[0]);
    }
    return;
  }
  const userIntent = detail?.memo_mode === 'long_term' ? 'view_long_term' : '';
  const payload = await rebuildScene(memoId, userIntent);
  if (payload.scene) {
    setScene(payload.scene);
    renderScene(store);
    appendLog(`场景已基于 memo 重建：${memoId}`);
  }
}

async function handleConflictResolution(action) {
  if (store.simulationMode) {
    appendLog(`模拟冲突处理动作已提交：${action}`);
    return;
  }
  const detail = store.selectedMemoDetail?.memo || store.scene?.memo || {};
  const sourceMaker = detail.source_request_maker || '';
  const sourceStartTime = detail.source_start_time || '';
  if (!sourceMaker || !sourceStartTime) {
    appendLog('缺少冲突处理所需目录信息。');
    return;
  }

  const safeTime = sourceStartTime.replace(/\s+/g, '_').replace(/:/g, '-');
  const directory = `/home/leoli/Downloads_for_ai/Programs/System3.0/output/memo_extraction/${sourceMaker}/${safeTime}`;
  await resolveConflict({
    directory,
    record_id: detail.id,
    action
  });
  await refreshScene(true);
  await refreshMemos();
  appendLog(`冲突处理动作已提交：${action}`);
}

function bindEvents() {
  document.getElementById('submit-process')?.addEventListener('click', () => {
    handleSubmitProcess().catch((error) => appendLog(`提交失败：${error.message}`));
  });

  document.getElementById('refresh-scene')?.addEventListener('click', () => {
    refreshScene(true).catch((error) => appendLog(`刷新场景失败：${error.message}`));
  });

  document.querySelectorAll('.simulator-btn').forEach((button) => {
    button.addEventListener('click', () => {
      const key = button.getAttribute('data-sim-scene');
      applySimulationScene(key);
    });
  });

  document.getElementById('play-sim-tour')?.addEventListener('click', () => {
    startSimulationTour();
  });

  document.getElementById('clear-sim-mode')?.addEventListener('click', () => {
    stopSimulation();
  });

  document.getElementById('reload-memos')?.addEventListener('click', () => {
    refreshMemos(true).catch((error) => appendLog(`刷新列表失败：${error.message}`));
  });

  document.getElementById('memo-mode-filter')?.addEventListener('change', () => {
    refreshMemos(true).catch((error) => appendLog(`筛选失败：${error.message}`));
  });

  document.getElementById('memo-keyword')?.addEventListener('change', () => {
    refreshMemos(true).catch((error) => appendLog(`搜索失败：${error.message}`));
  });

  document.getElementById('memo-keyword')?.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      refreshMemos(true).catch((error) => appendLog(`搜索失败：${error.message}`));
    }
  });

  document.getElementById('memo-list')?.addEventListener('click', (event) => {
    const button = event.target.closest('[data-memo-id]');
    if (!button) return;
    const memoId = button.getAttribute('data-memo-id');
    openMemoDetail(memoId).catch((error) => appendLog(`加载详情失败：${error.message}`));
  });

  document.getElementById('memo-detail')?.addEventListener('click', (event) => {
    const verifyButton = event.target.closest('.verify-btn');
    if (verifyButton) {
      handleVerifyMemo(verifyButton.getAttribute('data-memo-id')).catch((error) => appendLog(`验证失败：${error.message}`));
      return;
    }

    const rebuildButton = event.target.closest('.rebuild-btn');
    if (rebuildButton) {
      handleRebuildScene(rebuildButton.getAttribute('data-memo-id')).catch((error) => appendLog(`重建失败：${error.message}`));
    }
  });

  document.getElementById('primary-card-host')?.addEventListener('click', (event) => {
    const actionButton = event.target.closest('.reminder-action');
    if (!actionButton) return;
    handleReminderAction(actionButton.getAttribute('data-action')).catch((error) => appendLog(`提醒动作失败：${error.message}`));
  });

  document.getElementById('action-hints')?.addEventListener('click', (event) => {
    const button = event.target.closest('.scene-action');
    if (!button) return;
    const action = button.getAttribute('data-action');
    if (action === 'verify') {
      handleVerifyMemo(store.scene?.memo?.id).catch((error) => appendLog(`验证失败：${error.message}`));
      return;
    }
    if (action === 'done' || action === 'delay_10m' || action === 'voice_ack' || action === 'dismiss') {
      handleReminderAction(action).catch((error) => appendLog(`提醒动作失败：${error.message}`));
      return;
    }
    if (action === 'expand') {
      const expandedContent = Object.values(SIMULATION_SCENES).find((item) => item.scene.primary_card.card_type === 'memo_inspiration')?.scene.primary_card.expanded_content
        || store.selectedMemoDetail?.memo?.content_full
        || '暂无更多内容';
      store.scene = {
        ...store.scene,
        primary_card: {
          ...store.scene.primary_card,
          expanded_content: expandedContent,
          auto_collapse_seconds: 3,
        },
      };
      renderScene(store);
      scheduleAutoCollapse();
      appendLog('灵感卡片已展开，3 秒后自动收起。');
      return;
    }
    if (action === 'edit') {
      appendLog('当前 Demo 暂未实现写回编辑，仅展示编辑入口。');
      return;
    }
    appendLog(`已触发动作提示：${action}`);
  });

  document.getElementById('secondary-cards')?.addEventListener('click', (event) => {
    const button = event.target.closest('.conflict-action');
    if (!button) return;
    handleConflictResolution(button.getAttribute('data-action')).catch((error) => appendLog(`冲突处理失败：${error.message}`));
  });

  document.getElementById('rebuild-scene')?.addEventListener('click', () => {
    handleRebuildScene(store.selectedMemoId || store.scene?.memo?.id).catch((error) => appendLog(`重建失败：${error.message}`));
  });
}

async function bootstrap() {
  bindEvents();
  updateSimulationMeta();
  await refreshScene();
  await refreshMemos();
  if (store.selectedMemoId) {
    await openMemoDetail(store.selectedMemoId);
  } else {
    renderMemoDetailPanel(store);
  }
  appendLog('System3.0 前端已连接。');

  store.pollTimer = window.setInterval(() => {
    refreshScene().catch((error) => appendLog(`轮询失败：${error.message}`));
  }, store.pollIntervalMs);
}

bootstrap().catch((error) => {
  appendLog(`初始化失败：${error.message}`);
});
