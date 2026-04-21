/**
 * api.js — Typed fetch wrappers for every NutriSense backend endpoint.
 * Handles auth headers, 401/429 errors, and typed responses.
 */

const API_BASE = window.location.origin;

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

  // ── DEV MOCK BYPASS ────────────────────────────────────────────────────────
  const isDev = token?.includes('none') || token === 'dev_none_123';
  if (isDev && !path.includes('/auth/dev-login')) {
    console.log(`🛠️ Mocking API call: ${path}`);
    if (path.includes('/meals/today')) return { 
      meals: [{ id: 'mock_1', food_name: 'Avocado Toast & Eggs', calories: 450, protein_g: 18, carbs_g: 35, fat_g: 22, fiber_g: 5, health_score: 9, meal_type: 'breakfast', logged_at: new Date().toISOString(), tip: 'Great start! Add a sprinkle of chili flakes for metabolism.' }], 
      summary: { total_calories: 450, total_protein_g: 18, total_carbs_g: 35, total_fat_g: 22, meal_count: 1, health_score_avg: 9 }, 
      goals: { goal_type: 'lose_weight', daily_calorie_target: 2000, protein_target_g: 150, carbs_target_g: 200, fat_target_g: 65 } 
    };
    if (path.includes('/goals')) return { goal_type: 'lose_weight', daily_calorie_target: 2000, protein_target_g: 150, carbs_target_g: 200, fat_target_g: 65 };
    if (path.includes('/streaks')) return { current_streak: 5, longest_streak: 12 };
    if (path.includes('/suggest')) return [{ name: 'Grilled Salmon with Asparagus', why: 'Perfect high-protein dinner to stay within your goal', calories_est: 350, protein_est_g: 35, prep_time_mins: 15, meal_category: 'High Protein', emoji: '🐟' }];
    if (path.includes('/history')) return { history: [], stats: { avg_daily_calories: 1850, goal_adherence_pct: 85, protein_hit_rate: 90 } };
    if (path.includes('/stats/weekly')) return { avg_daily_calories: 1850, goal_adherence_pct: 85, protein_hit_rate: 90, best_day: new Date().toISOString().split('T')[0] };
    if (path.includes('/meals') && options.method === 'POST') return { id: 'mock_' + Date.now(), food_name: 'Analyzed Meal', calories: 300, protein_g: 25, carbs_g: 10, fat_g: 15, health_score: 8, meal_type: 'lunch', logged_at: new Date().toISOString(), tip: 'Looking good! Try pairing with a glass of water.' };
  }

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

export async function devLogin() {
  return apiFetch('/auth/dev-login', { method: 'POST' });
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
