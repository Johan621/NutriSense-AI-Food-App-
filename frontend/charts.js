/**
 * charts.js — Chart.js nutrition wheel and weekly bar chart.
 */

let wheelChart = null;
let weeklyChart = null;

const COLORS = {
  green: '#6ee7b7',
  blue: '#38bdf8',
  purple: '#a78bfa',
  amber: '#fbbf24',
  red: '#f87171',
  bg: '#131929',
  border: '#1e2d45',
  text: '#8899bb',
};

Chart.defaults.color = COLORS.text;
Chart.defaults.borderColor = COLORS.border;
Chart.defaults.font.family = "'Inter', system-ui, sans-serif";

// ── Nutrition Wheel (donut) ────────────────────────────────────────────────────
export function renderNutritionWheel(summary, goals) {
  const canvas = document.getElementById('nutrition-wheel');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');

  const g = goals || {};
  const calTarget = g.daily_calorie_target || 2000;
  const protTarget = g.protein_target_g || 100;
  const carbTarget = g.carbs_target_g || 250;

  const calActual = summary?.total_calories || 0;
  const protActual = summary?.total_protein_g || 0;
  const carbActual = summary?.total_carbs_g || 0;

  const calPct = Math.min(100, Math.round((calActual / calTarget) * 100));
  const protPct = Math.min(100, Math.round((protActual / protTarget) * 100));
  const carbPct = Math.min(100, Math.round((carbActual / carbTarget) * 100));

  const colorFor = (pct) => pct > 100 ? COLORS.red : pct >= 80 ? COLORS.amber : COLORS.green;

  const data = {
    labels: [`Calories (${calPct}%)`, `Protein (${protPct}%)`, `Carbs (${carbPct}%)`],
    datasets: [{
      data: [calPct || 1, protPct || 1, carbPct || 1],
      backgroundColor: [
        hexAlpha(colorFor(calPct), 0.85),
        hexAlpha(colorFor(protPct), 0.85),
        hexAlpha(colorFor(carbPct), 0.85),
      ],
      borderColor: [colorFor(calPct), colorFor(protPct), colorFor(carbPct)],
      borderWidth: 2,
      hoverOffset: 8,
    }],
  };

  const centerTextPlugin = {
    id: 'centerText',
    afterDraw(chart) {
      const { ctx, chartArea: { width, height, left, top } } = chart;
      ctx.save();
      ctx.font = 'bold 1.4rem Space Grotesk, sans-serif';
      ctx.fillStyle = '#f0f4ff';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(`${summary?.total_calories || 0}`, left + width / 2, top + height / 2 - 10);
      ctx.font = '0.72rem Inter, sans-serif';
      ctx.fillStyle = COLORS.text;
      ctx.fillText(`/ ${calTarget} kcal`, left + width / 2, top + height / 2 + 14);
      ctx.restore();
    },
  };

  if (wheelChart) wheelChart.destroy();
  wheelChart = new Chart(ctx, {
    type: 'doughnut',
    data,
    options: {
      cutout: '68%',
      plugins: {
        legend: { position: 'bottom', labels: { padding: 16, usePointStyle: true, pointStyle: 'circle' } },
        tooltip: {
          callbacks: {
            label: (item) => ` ${item.label}`,
          },
        },
      },
      animation: { animateRotate: true, duration: 900 },
    },
    plugins: [centerTextPlugin],
  });
}

// ── Weekly Bar Chart ──────────────────────────────────────────────────────────
export function renderWeeklyBars(weeklyData, goals) {
  const canvas = document.getElementById('weekly-bars');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');

  const sorted = [...weeklyData].sort((a, b) => a.date.localeCompare(b.date));
  const labels = sorted.map(d => {
    const dt = new Date(d.date + 'T12:00:00Z');
    return dt.toLocaleDateString('en-US', { weekday: 'short', month: 'numeric', day: 'numeric' });
  });

  const calories = sorted.map(d => d.total_calories);
  const protein = sorted.map(d => d.total_protein_g);

  const calTarget = goals?.daily_calorie_target || 2000;
  const protTarget = goals?.protein_target_g || 100;

  if (weeklyChart) weeklyChart.destroy();
  weeklyChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [
        {
          label: 'Calories',
          data: calories,
          backgroundColor: hexAlpha(COLORS.green, 0.7),
          borderColor: COLORS.green,
          borderWidth: 1.5,
          borderRadius: 6,
          yAxisID: 'y',
        },
        {
          label: 'Protein (g)',
          data: protein,
          backgroundColor: hexAlpha(COLORS.purple, 0.7),
          borderColor: COLORS.purple,
          borderWidth: 1.5,
          borderRadius: 6,
          yAxisID: 'y1',
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: { position: 'top', labels: { usePointStyle: true, padding: 14 } },
        tooltip: {
          callbacks: {
            afterBody: (items) => {
              const idx = items[0]?.dataIndex;
              const d = sorted[idx];
              if (!d) return '';
              return [
                `Carbs: ${d.total_carbs_g}g`,
                `Fat: ${d.total_fat_g}g`,
                `Fiber: ${d.total_fiber_g}g`,
                `Health avg: ${d.health_score_avg}/10`,
                `Meals: ${d.meal_count}`,
              ];
            },
          },
        },
        annotation: {},
      },
      scales: {
        x: { grid: { color: COLORS.border } },
        y: {
          position: 'left',
          title: { display: true, text: 'Calories (kcal)' },
          grid: { color: COLORS.border },
        },
        y1: {
          position: 'right',
          title: { display: true, text: 'Protein (g)' },
          grid: { drawOnChartArea: false },
        },
      },
    },
  });

  // Draw goal lines manually via plugin
  weeklyChart.options.plugins.annotation = {};
  weeklyChart.update();
}

// ── Helpers ───────────────────────────────────────────────────────────────────
function hexAlpha(hex, alpha) {
  const r = parseInt(hex.slice(1, 3), 16);
  const g = parseInt(hex.slice(3, 5), 16);
  const b = parseInt(hex.slice(5, 7), 16);
  return `rgba(${r},${g},${b},${alpha})`;
}
