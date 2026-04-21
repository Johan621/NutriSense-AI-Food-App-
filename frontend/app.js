/**
 * app.js — NutriSense application router, state manager, and auth flow.
 * Uses plain JS state object — no framework.
 */
import * as api from './api.js?v=2';
import * as UI from './ui.js?v=999';
import { renderNutritionWheel, renderWeeklyBars } from './charts.js?v=999';
import { queueOfflineMeal, initOfflineListeners, syncOfflineQueue } from './offline.js';

// ══════════════════════════════════════════════════════════════
// STATE
// ══════════════════════════════════════════════════════════════
const state = {
  user: null,
  token: null,
  meals: [],
  summary: null,
  goals: null,
  suggestions: [],
  weeklyStats: null,
  isOnline: navigator.onLine,
};

// ── Expose globals needed by inline HTML onclick handlers ─────
window.handleGoogleCredential = handleGoogleCredential;
window.signOut = signOut;
window.switchTab = switchTabHandler;
window.handleLogMeal = handleLogMeal;
window.fetchSuggestions = fetchSuggestions;
window.saveGoals = saveGoals;
window.selectGoal = selectGoal;
window.selectDiet = selectDiet;
window.goToStep2 = goToStep2;
window.finishOnboarding = finishOnboarding;
window.devSkipLogin = devSkipLogin;

// ══════════════════════════════════════════════════════════════
// INIT
// ══════════════════════════════════════════════════════════════
async function initApp() {
  console.log("🚀 NutriSense initializing...");

  // Listen for auth expiry
  window.addEventListener('ns:auth-expired', () => {
    UI.showToast('Session expired — please sign in again', 'warning');
    signOut();
  });
  window.addEventListener('ns:rate-limited', () => {
    UI.showToast('Slow down — too many requests', 'warning');
  });

  // Offline listeners
  initOfflineListeners(
    (raw, type) => api.logMeal(raw, type),
    (count) => {
      UI.showToast(`✅ ${count} offline meal${count > 1 ? 's' : ''} synced!`, 'success');
      loadTodayData();
    },
    (offline) => {
      state.isOnline = !offline;
      UI.setOfflineBanner(offline);
    }
  );
  UI.setOfflineBanner(!navigator.onLine);

  // Restore session
  const token = sessionStorage.getItem('ns_token');
  if (token) {
    if (token === 'dev_none_123') {
      state.token = token;
      state.user = { user_id: 'dev_user_123', email: 'dev@example.com', display_name: 'Dev Tester' };
      await enterApp();
      return;
    }
    try {
      const payload = parseJwt(token);
      if (payload && payload.exp * 1000 > Date.now()) {
        state.token = token;
        state.user = { user_id: payload.sub, email: payload.email, display_name: payload.name };
        await enterApp();
        return;
      }
    } catch (_) {}
    sessionStorage.removeItem('ns_token');
  }

  // Initialize Google Sign-In
  if (window.google) {
    google.accounts.id.initialize({
      client_id: "147806516405-ldkjauj33joc8m72kn7jc3ofv6h4s4ve.apps.googleusercontent.com",
      callback: handleGoogleCredential
    });
    google.accounts.id.renderButton(
      document.getElementById("google-signin-btn"),
      { theme: "filled_black", size: "large", shape: "pill" }
    );
  }

  UI.showSection('splash');
}

// ══════════════════════════════════════════════════════════════
// AUTH
// ══════════════════════════════════════════════════════════════
async function handleGoogleCredential(response) {
  try {
    const data = await api.authWithGoogle(response.credential);
    sessionStorage.setItem('ns_token', data.token);
    state.token = data.token;
    state.user = {
      user_id: data.user_id,
      email: data.email,
      display_name: data.display_name,
      photo_url: data.photo_url,
    };

    // Check if goals are set
    try {
      const goals = await api.getGoals();
      state.goals = goals;
      if (goals && goals.goal_type) {
        await enterApp();
      } else {
        showOnboarding();
      }
    } catch (_) {
      showOnboarding();
    }
  } catch (err) {
    UI.showToast(err.message || 'Sign-in failed', 'error');
  }
}

function signOut() {
  sessionStorage.removeItem('ns_token');
  state.token = null;
  state.user = null;
  state.meals = [];
  state.summary = null;
  state.goals = null;
  UI.showSection('splash');
}

// ══════════════════════════════════════════════════════════════
// ONBOARDING
// ══════════════════════════════════════════════════════════════
let _selectedGoal = null;
let _selectedDiet = null;

function showOnboarding() {
  _selectedGoal = null;
  _selectedDiet = null;
  UI.showSection('onboarding');
}

function selectGoal(btn) {
  document.querySelectorAll('#step-goal .option-btn').forEach(b => {
    b.classList.remove('selected');
    b.setAttribute('aria-pressed', 'false');
  });
  btn.classList.add('selected');
  btn.setAttribute('aria-pressed', 'true');
  _selectedGoal = btn.dataset.value;
  document.getElementById('btn-next-step').disabled = false;
}

function selectDiet(btn) {
  document.querySelectorAll('#step-diet .option-btn').forEach(b => {
    b.classList.remove('selected');
    b.setAttribute('aria-pressed', 'false');
  });
  btn.classList.add('selected');
  btn.setAttribute('aria-pressed', 'true');
  _selectedDiet = btn.dataset.value;
  document.getElementById('btn-finish-onboard').disabled = false;
}

function goToStep2() {
  if (!_selectedGoal) return;
  document.getElementById('step-goal').style.display = 'none';
  document.getElementById('step-diet').style.display = 'block';
  document.getElementById('dot-2').classList.add('done');
}

async function finishOnboarding() {
  if (!_selectedGoal || !_selectedDiet) return;

  const GOAL_PRESETS = {
    lose_weight:   { daily_calorie_target: 1600, protein_target_g: 120, carbs_target_g: 160, fat_target_g: 55 },
    build_muscle:  { daily_calorie_target: 2800, protein_target_g: 180, carbs_target_g: 320, fat_target_g: 75 },
    maintain:      { daily_calorie_target: 2000, protein_target_g: 100, carbs_target_g: 250, fat_target_g: 65 },
    eat_healthier: { daily_calorie_target: 1900, protein_target_g: 110, carbs_target_g: 230, fat_target_g: 60 },
  };

  const goals = {
    goal_type: _selectedGoal,
    dietary_restriction: _selectedDiet,
    ...GOAL_PRESETS[_selectedGoal],
  };

  const btn = document.getElementById('btn-finish-onboard');
  btn.disabled = true;
  btn.textContent = 'Setting up...';

  try {
    const saved = await api.updateGoals(goals);
    state.goals = saved;
    UI.showToast('Goals saved! Let\'s go 🚀', 'success');
    await enterApp();
  } catch (err) {
    UI.showToast('Could not save goals: ' + err.message, 'error');
    btn.disabled = false;
    btn.textContent = 'Get Started 🚀';
  }
}

// ══════════════════════════════════════════════════════════════
// APP ENTRY
// ══════════════════════════════════════════════════════════════
async function enterApp() {
  UI.showSection('app');
  UI.renderAvatar(state.user);
  document.getElementById('btn-signout').style.display = '';

  await loadTodayData();
  loadStreaks();
  switchTabHandler('log');
}

async function loadTodayData() {
  try {
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
    const data = await api.getTodaysMeals(tz);
    state.meals = data.meals || [];
    state.summary = data.summary;
    state.goals = data.goals || state.goals;

    renderMealList();
    UI.renderMacroBars(state.summary, state.goals);
    renderNutritionWheel(state.summary, state.goals);
    updateDashboardStats();
    UI.populateGoalsForm(state.goals);
  } catch (err) {
    if (err.status !== 401) UI.showToast('Could not load today\'s data', 'error');
  }
}

async function loadStreaks() {
  try {
    const streaks = await api.getStreaks();
    const badge = document.getElementById('streak-badge');
    const count = document.getElementById('streak-count');
    if (streaks.current_streak > 0) {
      badge.style.display = 'flex';
      count.textContent = streaks.current_streak;
    }
    UI.updateStatBox('stat-streak', `🔥 ${streaks.current_streak}`);
  } catch (_) {}
}

// ══════════════════════════════════════════════════════════════
// MEAL LOGGING
// ══════════════════════════════════════════════════════════════
async function handleLogMeal() {
  const input = document.getElementById('meal-input');
  const typeSelect = document.getElementById('meal-type-select');
  const btn = document.getElementById('btn-log-meal');
  const btnText = document.getElementById('log-btn-text');

  const rawInput = input.value.trim();
  if (!rawInput || rawInput.length < 2) {
    UI.showToast('Please describe your meal (at least 2 characters)', 'warning');
    input.focus();
    return;
  }

  const mealType = typeSelect.value;

  // Optimistic UI
  btn.disabled = true;
  btnText.innerHTML = '<span class="spinner"></span> Analyzing...';
  const mealList = document.getElementById('meal-list');
  const skelId = UI.showSkeletonCard(mealList);

  // Offline handling
  if (!navigator.onLine) {
    await queueOfflineMeal(rawInput, mealType);
    UI.removeSkeletonCard(skelId);
    UI.showToast('Saved offline — will sync when reconnected 📶', 'warning');
    input.value = '';
    btn.disabled = false;
    btnText.textContent = 'Analyze & Log';
    return;
  }

  try {
    const entry = await api.logMeal(rawInput, mealType);
    UI.removeSkeletonCard(skelId);
    state.meals.unshift(entry);

    // Recompute summary locally for instant feedback
    const totalCal = state.meals.reduce((s, m) => s + m.calories, 0);
    if (state.summary) state.summary.total_calories = totalCal;

    renderMealList();
    UI.renderMacroBars(state.summary, state.goals);
    renderNutritionWheel(state.summary, state.goals);
    updateDashboardStats();

    UI.showToast(`✅ ${entry.food_name} logged — ${entry.calories} kcal`, 'success');
    input.value = '';
  } catch (err) {
    UI.removeSkeletonCard(skelId);
    UI.showToast(err.message || 'Failed to log meal', 'error');
  } finally {
    btn.disabled = false;
    btnText.textContent = 'Analyze & Log';
  }
}

function renderMealList() {
  const container = document.getElementById('meal-list');
  const badge = document.getElementById('meal-count-badge');
  if (!container) return;

  container.innerHTML = '';

  if (!state.meals || state.meals.length === 0) {
    container.innerHTML = UI.emptyState('🍽️', 'No meals logged yet today. Type what you ate above!');
    if (badge) badge.textContent = '';
    return;
  }

  if (badge) badge.textContent = `${state.meals.length} meal${state.meals.length > 1 ? 's' : ''}`;

  state.meals.forEach(meal => {
    const card = UI.renderMealCard(meal, handleDeleteMeal);
    container.appendChild(card);
  });
}

async function handleDeleteMeal(mealId, cardEl) {
  try {
    await api.deleteMeal(mealId);
    cardEl.style.opacity = '0';
    cardEl.style.transition = 'opacity 0.25s';
    setTimeout(() => {
      state.meals = state.meals.filter(m => m.id !== mealId);
      renderMealList();
      UI.renderMacroBars(state.summary, state.goals);
    }, 250);
    UI.showToast('Meal deleted', 'info');
  } catch (err) {
    UI.showToast('Delete failed: ' + err.message, 'error');
  }
}

// ══════════════════════════════════════════════════════════════
// SUGGESTIONS
// ══════════════════════════════════════════════════════════════
async function fetchSuggestions() {
  UI.showSuggestLoading();
  try {
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
    const suggestions = await api.getSuggestions(tz);
    state.suggestions = suggestions;
    renderSuggestions();
  } catch (err) {
    UI.showToast('Could not fetch suggestions: ' + err.message, 'error');
    document.getElementById('suggest-cards').innerHTML =
      UI.emptyState('🤔', 'Could not load suggestions. Try again!');
  }
}

function renderSuggestions() {
  const container = document.getElementById('suggest-cards');
  if (!container) return;
  container.innerHTML = '';

  if (!state.suggestions || state.suggestions.length === 0) {
    container.innerHTML = UI.emptyState('💡', 'No suggestions yet. Click Refresh!');
    return;
  }

  state.suggestions.forEach(s => {
    const card = UI.renderSuggestionCard(s, handleSuggestionLog);
    container.appendChild(card);
  });
}

function handleSuggestionLog(suggestion) {
  const input = document.getElementById('meal-input');
  if (input) input.value = suggestion.name;
  switchTabHandler('log');
  input?.focus();
  UI.showToast(`Pre-filled: ${suggestion.name}. Hit Analyze & Log!`, 'info');
}

// ══════════════════════════════════════════════════════════════
// HISTORY + STATS
// ══════════════════════════════════════════════════════════════
async function loadHistory() {
  try {
    const [history, weeklyStats, goals] = await Promise.all([
      api.getMealHistory(7),
      api.getWeeklyStats(),
      api.getGoals(),
    ]);
    state.weeklyStats = weeklyStats;
    state.goals = goals || state.goals;

    renderWeeklyBars(history, state.goals);

    const bestDay = weeklyStats.best_day
      ? new Date(weeklyStats.best_day + 'T12:00:00Z').toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })
      : '—';

    UI.updateStatBox('ws-avg-cal', Math.round(weeklyStats.avg_daily_calories));
    UI.updateStatBox('ws-best-day', bestDay);
    UI.updateStatBox('ws-adherence', `${weeklyStats.goal_adherence_pct}%`);
    UI.updateStatBox('ws-protein-hit', `${weeklyStats.protein_hit_rate}%`);
  } catch (err) {
    UI.showToast('Could not load weekly data', 'error');
  }
}

// ══════════════════════════════════════════════════════════════
// GOALS
// ══════════════════════════════════════════════════════════════
async function saveGoals() {
  const goals = {
    goal_type: document.getElementById('goals-goal-type')?.value,
    dietary_restriction: document.getElementById('goals-diet')?.value,
    daily_calorie_target: parseInt(document.getElementById('goals-calories')?.value),
    protein_target_g: parseInt(document.getElementById('goals-protein')?.value),
    carbs_target_g: parseInt(document.getElementById('goals-carbs')?.value),
    fat_target_g: parseInt(document.getElementById('goals-fat')?.value),
  };

  const btn = document.getElementById('btn-save-goals');
  btn.disabled = true;
  btn.textContent = 'Saving...';

  try {
    const saved = await api.updateGoals(goals);
    state.goals = saved;
    UI.showToast('Goals updated ✅', 'success');
    UI.renderMacroBars(state.summary, state.goals);
    renderNutritionWheel(state.summary, state.goals);
  } catch (err) {
    UI.showToast('Failed to save goals: ' + err.message, 'error');
  } finally {
    btn.disabled = false;
    btn.textContent = 'Save Goals';
  }
}

// ══════════════════════════════════════════════════════════════
// NAVIGATION
// ══════════════════════════════════════════════════════════════
function switchTabHandler(name) {
  UI.switchTab(name);

  if (name === 'dashboard') {
    UI.renderMacroBars(state.summary || {}, state.goals);
    renderNutritionWheel(state.summary || {}, state.goals);
    updateDashboardStats();
  }
  if (name === 'suggest' && state.suggestions.length === 0) {
    fetchSuggestions();
  }
  if (name === 'history') {
    loadHistory();
  }
  if (name === 'goals') {
    UI.populateGoalsForm(state.goals);
  }
}

function updateDashboardStats() {
  const s = state.summary;
  if (!s) return;
  UI.updateStatBox('stat-meals', s.meal_count || 0);
  UI.updateStatBox('stat-health', s.health_score_avg ? `${s.health_score_avg}/10` : '—');
  if (state.weeklyStats) {
    UI.updateStatBox('stat-adherence', `${state.weeklyStats.goal_adherence_pct}%`);
  }
}

// ══════════════════════════════════════════════════════════════
// UTILITIES
// ══════════════════════════════════════════════════════════════
function parseJwt(token) {
  try {
    const base64 = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    return JSON.parse(atob(base64));
  } catch {
    return null;
  }
}

async function devSkipLogin() {
  UI.showToast('Connecting to dev server...', 'info');
  
  try {
    const data = await api.devLogin();
    sessionStorage.setItem('ns_token', data.token);
    state.token = data.token;
    state.user = {
      user_id: data.user_id,
      email: data.email,
      display_name: data.display_name,
      photo_url: data.photo_url,
    };

    UI.showToast('🚀 Dev Mode Active - Full AI Features Enabled!', 'success');
    await enterApp();
  } catch (err) {
    UI.showToast('Could not connect to dev server: ' + err.message, 'error');
  }
}

// ══════════════════════════════════════════════════════════════
// BOOTSTRAP
// ══════════════════════════════════════════════════════════════
document.addEventListener('DOMContentLoaded', initApp);
