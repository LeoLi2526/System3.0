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

function getMemoModeFilter() {
  return document.getElementById('memo-mode-filter')?.value || '';
}

function getMemoKeyword() {
  return document.getElementById('memo-keyword')?.value.trim() || '';
}

async function refreshScene(logMessage = false) {
  const scene = await fetchScene();
  setScene(scene);
  renderScene(store);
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
  const userIntent = detail?.memo_mode === 'long_term' ? 'view_long_term' : '';
  const payload = await rebuildScene(memoId, userIntent);
  if (payload.scene) {
    setScene(payload.scene);
    renderScene(store);
    appendLog(`场景已基于 memo 重建：${memoId}`);
  }
}

async function handleConflictResolution(action) {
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
      appendLog('灵感卡片已展开，驾驶中建议语音查看。');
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
