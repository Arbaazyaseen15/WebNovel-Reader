const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

async function parseErrorMessage(response, fallback) {
  try {
    const data = await response.json();
    if (typeof data?.detail === 'string' && data.detail.trim()) {
      return data.detail;
    }
  } catch {
    // Ignore JSON parsing errors and fall back to default text.
  }
  return fallback;
}

export async function fetchHealth(signal) {
  const response = await fetch(`${API_BASE_URL}/api/health`, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  });

  if (!response.ok) {
    throw new Error(`Health check failed with status ${response.status}`);
  }

  return response.json();
}

export async function fetchSupportedSites(signal) {
  const response = await fetch(`${API_BASE_URL}/api/supported-sites`, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  });

  if (!response.ok) {
    throw new Error(
      await parseErrorMessage(response, 'Could not load supported websites.'),
    );
  }

  return response.json();
}

export async function listNovels(signal) {
  const response = await fetch(`${API_BASE_URL}/api/novels`, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  });

  if (!response.ok) {
    throw new Error(
      await parseErrorMessage(response, 'Could not load local library.'),
    );
  }

  return response.json();
}

export async function addNovelByUrl(url, signal) {
  const response = await fetch(`${API_BASE_URL}/api/novels`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({ url }),
    signal,
  });

  if (!response.ok) {
    throw new Error(
      await parseErrorMessage(response, `Request failed (${response.status}).`),
    );
  }

  return response.json();
}

export async function getNovelDetail(novelId, signal) {
  const response = await fetch(`${API_BASE_URL}/api/novels/${novelId}`, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  });

  if (!response.ok) {
    throw new Error(
      await parseErrorMessage(response, 'Could not load novel details.'),
    );
  }

  return response.json();
}

export async function refreshNovelChapters(novelId, signal) {
  const response = await fetch(`${API_BASE_URL}/api/novels/${novelId}/refresh`, {
    method: 'POST',
    headers: { Accept: 'application/json' },
    signal,
  });

  if (!response.ok) {
    throw new Error(
      await parseErrorMessage(response, 'Could not refresh chapter directory.'),
    );
  }

  return response.json();
}

export async function deleteNovel(novelId, signal) {
  const response = await fetch(`${API_BASE_URL}/api/novels/${novelId}`, {
    method: 'DELETE',
    signal,
  });

  if (!response.ok) {
    throw new Error(
      await parseErrorMessage(response, 'Could not remove novel from library.'),
    );
  }
}

export async function getChapter(chapterId, { refresh = false, signal } = {}) {
  const query = refresh ? '?refresh=true' : '';
  const response = await fetch(`${API_BASE_URL}/api/chapters/${chapterId}${query}`, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  });

  if (!response.ok) {
    throw new Error(
      await parseErrorMessage(response, 'Could not load chapter.'),
    );
  }

  return response.json();
}

export async function listRecentProgress(limit = 10, signal) {
  const response = await fetch(`${API_BASE_URL}/api/progress?limit=${limit}`, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  });

  if (!response.ok) {
    throw new Error(
      await parseErrorMessage(response, 'Could not load reading progress.'),
    );
  }

  return response.json();
}

export async function getNovelProgress(novelId, signal) {
  const response = await fetch(`${API_BASE_URL}/api/progress/${novelId}`, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  });

  if (!response.ok) {
    throw new Error(
      await parseErrorMessage(response, 'Could not load novel progress.'),
    );
  }

  return response.json();
}

export async function saveNovelProgress(novelId, payload, signal) {
  const response = await fetch(`${API_BASE_URL}/api/progress/${novelId}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
    signal,
  });

  if (!response.ok) {
    throw new Error(
      await parseErrorMessage(response, 'Could not save reading progress.'),
    );
  }

  return response.json();
}
