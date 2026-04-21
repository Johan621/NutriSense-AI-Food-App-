/**
 * ui.js — DOM helpers, toast notifications, progress bars, skeleton loaders.
 */

// ── Toast system ──────────────────────────────────────────────────────────────
export function showToast(message, type = 'info', duration = 3500) {
  const container = document.getElementById('toast-container');
  const icons = { success: '✅', error: '❌', warning: '⚠️', info: 'ℹ️' };
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.setAttribute('role', 'alert');
  toast.innerHTML = `<span>${icons[type] || 'ℹ️'}</span><span>${message}</span>`;
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateX(20px)';
    toast.style.transition = 'all 0.3s ease';
    setTimeout(() => toast.remove(), 300);
  }, duration);
}

// ── Section/panel visibility ──────────────────────────────────────────────────
export function showSection(id) {
  ['splash', 'onboarding', 'app'].forEach(s => {
    const el = document.getElementById(s);
    if (el) el.classList.toggle('active', s === id);
  });
}

export function switchTab(name) {
  document.querySelectorAll('.nav-tab').forEach(t => {
    t.classList.toggle('active', t.id === `tab-${name}`);
    t.setAttribute('aria-selected', t.id === `tab-${name}`);
  });
  document.querySelectorAll('.panel').forEach(p => {
    p.classList.toggle('active', p.id === `panel-${name}`);
  });
}

// ── Skeleton loaders ──────────────────────────────────────────────────────────
export function showSkeletonCard(container) {
  const id = `skel-${Date.now()}`;
  const el = document.createElement('div');
  el.className = 'skeleton skeleton-card';
  el.id = id;
  container.prepend(el);
  return id;
}

export function removeSkeletonCard(id) {
  const el = document.getElementById(id);
  if (el) el.remove();
}

// ── Meal card renderer ────────────────────────────────────────────────────────
export function renderMealCard(meal, onDelete) {
  const div = document.createElement('div');
  div.className = 'meal-card';
  div.id = `meal-${meal.id}`;
  div.setAttribute('aria-label', `${meal.food_name} — ${meal.calories} kcal`);

  const mealIcons = { breakfast: '🌅', lunch: '☀️', dinner: '🌙', snack: '🍎' };
  const icon = mealIcons[meal.meal_type] || '🍽️';

  const hs = meal.health_score;
  const hsClass = hs >= 7 ? 'hs-high' : hs >= 5 ? 'hs-mid' : 'hs-low';
  const srcClass = meal.source === 'cache' ? 'source-cache' : 'source-gemini';
  const srcLabel = meal.source === 'cache' ? 'cached' : 'gemini';

  const time = new Date(meal.logged_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

  div.innerHTML = `
    <div class="meal-card-icon" aria-hidden="true">${icon}</div>
    <div class="meal-card-body">
      <div style="display:flex;align-items:center;gap:0.5rem;flex-wrap:wrap">
        <span class="meal-card-name">${escHtml(meal.food_name)}</span>
        <span class="health-score ${hsClass}" aria-label="Health score ${hs} out of 10">⭐ ${hs}/10</span>
        <span class="source-badge ${srcClass}">${srcLabel}</span>
      </div>
      <div class="meal-card-meta">${meal.meal_type} · ${time}</div>
      <div class="meal-card-macros">
        <span class="macro-pill">🔥 ${meal.calories} kcal</span>
        <span class="macro-pill">🥩 ${meal.protein_g}g protein</span>
        <span class="macro-pill">🍞 ${meal.carbs_g}g carbs</span>
        <span class="macro-pill">🧈 ${meal.fat_g}g fat</span>
        ${meal.fiber_g > 0 ? `<span class="macro-pill">🌾 ${meal.fiber_g}g fiber</span>` : ''}
      </div>
      <div class="meal-card-tip" aria-label="Nutrition tip">${escHtml(meal.tip)}</div>
    </div>
    <button class="btn btn-danger btn-sm" aria-label="Delete meal ${escHtml(meal.food_name)}">🗑️</button>
  `;

  div.querySelector('button').addEventListener('click', () => onDelete(meal.id, div));
  return div;
}

// ── Macro progress bars ───────────────────────────────────────────────────────
export function renderMacroBars(summary, goals) {
  const container = document.getElementById('macro-bars');
  if (!container) return;

  const items = [
    { label: 'Calories', actual: summary?.total_calories || 0, target: goals?.daily_calorie_target || 2000, unit: 'kcal', cls: 'cal' },
    { label: 'Protein', actual: summary?.total_protein_g || 0, target: goals?.protein_target_g || 100, unit: 'g', cls: 'protein' },
    { label: 'Carbs', actual: summary?.total_carbs_g || 0, target: goals?.carbs_target_g || 250, unit: 'g', cls: 'carbs' },
    { label: 'Fat', actual: summary?.total_fat_g || 0, target: goals?.fat_target_g || 65, unit: 'g', cls: 'fat' },
  ];

  container.innerHTML = items.map(({ label, actual, target, unit, cls }) => {
    const pct = Math.min(100, Math.round((actual / target) * 100));
    const over = actual > target;
    return `
      <div class="macro-bar-row">
        <span class="macro-label">${label}</span>
        <div class="macro-track" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100" aria-label="${label} ${pct}%">
          <div class="macro-fill ${cls}${over ? ' over' : ''}" style="width:${pct}%"></div>
        </div>
        <span class="macro-val">${actual}/${target}${unit}</span>
      </div>`;
  }).join('');
}

// ── Suggestion card renderer ──────────────────────────────────────────────────
export function renderSuggestionCard(s, onLog) {
  const div = document.createElement('div');
  div.className = 'suggest-card';
  div.innerHTML = `
    <div class="suggest-emoji" aria-hidden="true">${s.emoji}</div>
    <div class="suggest-body">
      <div class="suggest-name">${escHtml(s.name)}</div>
      <div class="suggest-why">${escHtml(s.why)}</div>
      <div class="suggest-meta">
        <span class="suggest-tag">🔥 ~${s.calories_est} kcal</span>
        <span class="suggest-tag">🥩 ~${s.protein_est_g}g protein</span>
        <span class="suggest-tag">⏱ ${s.prep_time_mins} min</span>
        <span class="suggest-tag">${s.meal_category}</span>
      </div>
    </div>
    <div class="suggest-actions">
      <button class="btn btn-primary btn-sm" aria-label="Log ${escHtml(s.name)}">Log it</button>
    </div>
  `;
  div.querySelector('button').addEventListener('click', () => onLog(s));
  return div;
}

// ── Stats grid update ─────────────────────────────────────────────────────────
export function updateStatBox(id, value) {
  const el = document.getElementById(id);
  if (el) el.textContent = value;
}

// ── Empty state ───────────────────────────────────────────────────────────────
export function emptyState(icon, message) {
  return `<div class="empty-state"><div class="empty-icon">${icon}</div><p>${message}</p></div>`;
}

// ── Loading state for suggest panel ──────────────────────────────────────────
export function showSuggestLoading() {
  const container = document.getElementById('suggest-cards');
  if (!container) return;
  container.innerHTML = Array(3).fill('')
    .map(() => `<div class="skeleton" style="height:100px;border-radius:10px"></div>`).join('');
}

// ── Goals form population ─────────────────────────────────────────────────────
export function populateGoalsForm(goals) {
  if (!goals) return;
  const fields = {
    'goals-goal-type': goals.goal_type,
    'goals-diet': goals.dietary_restriction,
    'goals-calories': goals.daily_calorie_target,
    'goals-protein': goals.protein_target_g,
    'goals-carbs': goals.carbs_target_g,
    'goals-fat': goals.fat_target_g,
  };
  Object.entries(fields).forEach(([id, val]) => {
    const el = document.getElementById(id);
    if (el) el.value = val;
  });
}

// ── Offline banner ────────────────────────────────────────────────────────────
export function setOfflineBanner(offline) {
  document.querySelectorAll('#offline-banner').forEach(b => {
    b.classList.toggle('visible', offline);
  });
}

// ── Avatar ────────────────────────────────────────────────────────────────────
export function renderAvatar(user) {
  const wrap = document.getElementById('user-avatar-wrap');
  if (!wrap) return;
  if (user?.photo_url) {
    wrap.innerHTML = `<img src="${escHtml(user.photo_url)}" class="user-avatar" alt="${escHtml(user.display_name || 'User')}" />`;
  } else {
    const initials = (user?.display_name || 'U').charAt(0).toUpperCase();
    wrap.innerHTML = `<div class="avatar-placeholder" aria-label="User avatar">${initials}</div>`;
  }
}

// ── Utility ───────────────────────────────────────────────────────────────────
function escHtml(str) {
  if (!str) return '';
  return String(str).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
