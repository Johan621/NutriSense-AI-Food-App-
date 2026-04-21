/**
 * offline.js — IndexedDB offline queue using idb-keyval.
 * Queues meal logs when offline, syncs on reconnect.
 */
import { get, set, del, keys } from 'https://cdn.jsdelivr.net/npm/idb-keyval@6/dist/index.js';

const QUEUE_PREFIX = 'ns_offline_';

// ── Queue a meal for later sync ───────────────────────────────────────────────
export async function queueOfflineMeal(rawInput, mealType) {
  const id = `${QUEUE_PREFIX}${Date.now()}`;
  await set(id, { rawInput, mealType, queuedAt: new Date().toISOString() });
  console.log('[offline] queued meal:', id);
  return id;
}

// ── Get all queued meals ──────────────────────────────────────────────────────
export async function getQueuedMeals() {
  const allKeys = await keys();
  const queueKeys = allKeys.filter(k => String(k).startsWith(QUEUE_PREFIX));
  const items = await Promise.all(
    queueKeys.map(async (k) => ({ key: k, ...(await get(k)) }))
  );
  return items.sort((a, b) => a.queuedAt.localeCompare(b.queuedAt));
}

// ── Remove a queued item after successful sync ────────────────────────────────
export async function removeQueuedMeal(key) {
  await del(key);
}

// ── Sync all queued meals when back online ────────────────────────────────────
export async function syncOfflineQueue(logMealFn, onProgress) {
  const queued = await getQueuedMeals();
  if (queued.length === 0) return 0;

  let synced = 0;
  for (const item of queued) {
    try {
      await logMealFn(item.rawInput, item.mealType);
      await removeQueuedMeal(item.key);
      synced++;
      if (onProgress) onProgress(synced, queued.length);
    } catch (err) {
      console.error('[offline] sync failed for', item.key, err);
      // Leave in queue to retry next time
    }
  }
  return synced;
}

// ── Wire up online/offline event listeners ────────────────────────────────────
export function initOfflineListeners(logMealFn, onSynced, onOffline) {
  window.addEventListener('offline', () => {
    if (onOffline) onOffline(true);
  });

  window.addEventListener('online', async () => {
    if (onOffline) onOffline(false);
    const count = await syncOfflineQueue(logMealFn, null);
    if (count > 0 && onSynced) {
      onSynced(count);
    }
  });
}
