/**
 * FocusLearn AI - Meaningful Achievements & Streaks
 */
const AchievementsManager = {
  async init() {
    await this.load();
  },

  async load() {
    try {
      const res = await API.get('/achievements');
      if (!res.success) return;

      const streakEl = document.getElementById('ach-current-streak');
      const pointsEl = document.getElementById('ach-total-points');
      const unlockedEl = document.getElementById('ach-unlocked-count');

      if (streakEl) streakEl.textContent = `${res.current_streak_days} Days`;
      if (pointsEl) pointsEl.textContent = res.total_points;
      if (unlockedEl) unlockedEl.textContent = `${res.unlocked_count}/${res.total_badges}`;

      const grid = document.getElementById('achievements-grid');
      if (!grid) return;

      grid.innerHTML = res.achievements.map(a => {
        return `
          <div class="card" style="opacity: ${a.is_unlocked ? '1' : '0.55'};">
            <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px;">
              <div style="width: 36px; height: 36px; border-radius: var(--radius-md); background: ${a.is_unlocked ? 'var(--accent-light)' : 'var(--bg-hover)'}; color: ${a.is_unlocked ? 'var(--accent)' : 'var(--text-muted)'}; display: flex; align-items: center; justify-content: center;">
                <i data-lucide="${a.icon || 'award'}"></i>
              </div>
              <span class="badge ${a.is_unlocked ? 'badge-success' : 'badge-neutral'}">
                ${a.is_unlocked ? 'Unlocked' : `${a.points} pts`}
              </span>
            </div>
            <div style="font-weight: 600; font-size: 0.9rem; color: var(--text-primary); margin-bottom: 4px;">${a.title}</div>
            <div style="font-size: 0.78rem; color: var(--text-secondary);">${a.description}</div>
            ${a.is_unlocked && a.earned_at ? `<div style="font-size: 0.7rem; color: var(--text-muted); margin-top: 8px;">Earned ${new Date(a.earned_at).toLocaleDateString()}</div>` : ''}
          </div>
        `;
      }).join('');
      App.refreshIcons();
    } catch (e) {}
  }
};
