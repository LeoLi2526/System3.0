async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {})
    },
    ...options
  });

  const contentType = response.headers.get('content-type') || '';
  const payload = contentType.includes('application/json')
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const message = typeof payload === 'object' && payload?.error ? payload.error : `http_${response.status}`;
    throw new Error(message);
  }

  return payload;
}

export function fetchScene() {
  return request('/api/scene');
}

export function fetchMemos({ memoMode = '', keyword = '' } = {}) {
  const params = new URLSearchParams();
  if (memoMode) params.set('memo_mode', memoMode);
  if (keyword) params.set('keyword', keyword);
  return request(`/api/memos?${params.toString()}`);
}

export function fetchMemoDetail(memoId) {
  return request(`/api/memo?memo_id=${encodeURIComponent(memoId)}`);
}

export function processText(text) {
  return request('/api/process', {
    method: 'POST',
    body: JSON.stringify({ text })
  });
}

export function verifyMemo(memoId, verificationMethod = 'voice', verificationValue = '') {
  return request('/api/verify', {
    method: 'POST',
    body: JSON.stringify({
      memo_id: memoId,
      verification_method: verificationMethod,
      verification_value: verificationValue
    })
  });
}

export function reminderAction(reminderState, action) {
  return request('/api/reminder/action', {
    method: 'POST',
    body: JSON.stringify({ reminder_state: reminderState, action })
  });
}

export function fetchConflict(requestMaker = '', startTime = '') {
  const params = new URLSearchParams();
  if (requestMaker) params.set('request_maker', requestMaker);
  if (startTime) params.set('start_time', startTime);
  return request(`/api/conflict?${params.toString()}`);
}

export function resolveConflict(payload) {
  return request('/api/conflict/resolve', {
    method: 'POST',
    body: JSON.stringify(payload)
  });
}

export function rebuildScene(memoId, userIntent = '') {
  return request('/api/rebuild-scene', {
    method: 'POST',
    body: JSON.stringify({ memo_id: memoId, user_intent: userIntent })
  });
}
