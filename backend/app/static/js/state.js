const defaultScene = {
  scene_id: 'system_idle',
  scene_type: 'system',
  driving_state: 'parked',
  attention_mode: 'full',
  layout_mode: 'right_panel',
  interaction_mode: 'voice_and_touch',
  priority: 'low',
  privacy_level: 'normal',
  timestamp: '',
  primary_card: {
    card_type: 'system_idle',
    title: '等待新输入',
    summary: '当前无新的备忘或提醒'
  },
  secondary_cards: [],
  action_hints: [],
  status_flags: {},
  memo: {}
};

export const store = {
  scene: structuredClone(defaultScene),
  memos: [],
  selectedMemoId: '',
  selectedMemoDetail: null,
  reminderState: null,
  unlockedMemoIds: new Set(),
  pollTimer: null,
  autoCollapseTimer: null,
  simulationTourTimer: null,
  pollIntervalMs: 3000,
  lastProcessResult: null,
  simulationMode: false,
  simulationKey: '',
  simulationDescription: ''
};

export function setScene(scene) {
  store.scene = { ...defaultScene, ...(scene || {}) };
}

export function setMemos(payload) {
  const items = Array.isArray(payload?.items) ? payload.items : [];
  store.memos = items;
}

export function setSelectedMemo(detail) {
  store.selectedMemoDetail = detail;
  store.selectedMemoId = detail?.memo?.id || detail?.id || '';
}

export function appendUnlockedMemo(memoId) {
  if (memoId) {
    store.unlockedMemoIds.add(memoId);
  }
}
