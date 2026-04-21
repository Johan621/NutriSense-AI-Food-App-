/**
 * api.js — Typed fetch wrappers for every NutriSense backend endpoint.
 * Handles auth headers, 401/429 errors, and typed responses.
 */

const API_BASE = 'http://localhost:8080';

// ── Custom error class ────────────────────────────────────────────────────────
export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
    this.name = 'ApiError';
  }
}

// ── Core fetch wrapper ────────────────────────────────────────────────────────
async function apiFetch(path, options = {}) {
  const token = sessionStorage.getItem('ns_token');
  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...options.headers,
  };

  let resp;
  try {
    resp = await fetch(`${API_BASE}${path}`, { ...options, headers });
  } catch (err) {
    throw new ApiError('Network error — check your connection', 0);
  }

  if (resp.status === 401) {
    sessionStorage.removeItem('ns_token');
    window.dispatchEvent(new CustomEvent('ns:auth-expired'));
    throw new ApiError('Session expired — please sign in again', 401);
  }

  if (resp.status === 429) {
    window.dispatchEvent(new CustomEvent('ns:rate-limited'));
    throw new ApiError('Too many requests — slow down a moment', 429);
  }

  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const body = await resp.json();
      detail = body.detail || detail;
    } catch (_) {}
    throw new ApiError(detail, resp.status);
  }

  if (resp.status === 204) return null;
  return resp.json();
}

// ── Auth ──────────────────────────────────────────────────────────────────────
export async function authWithGoogle(credential) {
  return apiFetch('/auth/google', {
    method: 'POST',
    body: JSON.stringify({ credential }),
  });
}

export async function refreshToken(token) {
  return apiFetch('/auth/refresh', {
    method: 'POST',
    body: JSON.stringify({ token }),
  });
}

// ── Meals ─────────────────────────────────────────────────────────────────────
export async function getTodaysMeals(timezone = Intl.DateTimeFormat().resolvedOptions().timeZone) {
  return apiFetch(`/meals/today?tz=${encodeURIComponent(timezone)}`);
}

export async function logMeal(rawInput, mealType) {
  return apiFetch('/meals', {
    method: 'POST',
    body: JSON.stringify({ raw_input: rawInput, meal_type: mealType }),
  });
}

export async function deleteMeal(mealId) {
  return apiFetch(`/meals/${mealId}`, { method: 'DELETE' });
}

export async function getMealHistory(days = 7) {
  return apiFetch(`/meals/history?days=${days}`);
}

// ── Suggestions ───────────────────────────────────────────────────────────────
export async function getSuggestions(timezone = Intl.DateTimeFormat().resolvedOptions().timeZone) {
  return apiFetch('/suggest', {
    method: 'POST',
    body: JSON.stringify({ timezone }),
  });
}

// ── Stats ─────────────────────────────────────────────────────────────────────
export async function getWeeklyStats() {
  return apiFetch('/stats/weekly');
}

export async function getStreaks() {
  return apiFetch('/stats/streaks');
}

// ── Goals ─────────────────────────────────────────────────────────────────────
export async function getGoals() {
  return apiFetch('/goals');
}

export async function updateGoals(goals) {
  return apiFetch('/goals', {
    method: 'PUT',
    body: JSON.stringify(goals),
  });
}
