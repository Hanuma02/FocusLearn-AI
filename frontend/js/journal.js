/**
 * FocusLearn AI - Focus Journal Manager
 */
const JournalManager = {
  async init() {
    this.bindEvents();
    await this.loadEntries();
  },

  bindEvents() {
    document.getElementById('new-journal-form')?.addEventListener('submit', (e) => {
      e.preventDefault();
      this.saveEntry();
    });

    document.getElementById('journal-search-input')?.addEventListener('input', (e) => {
      this.loadEntries(e.target.value);
    });
  },

  async loadEntries(search = '') {
    try {
      const res = await API.get('/journal', { search });
      const container = document.getElementById('journal-entries-container');
      if (!container) return;

      if (!res.entries || res.entries.length === 0) {
        container.innerHTML = `
          <div class="empty-state">
            <i data-lucide="book-open"></i>
            <p>No journal reflections recorded. Use the reflection form above to capture your daily study habits.</p>
          </div>
        `;
        App.refreshIcons();
        return;
      }

      container.innerHTML = res.entries.map(e => {
        const dateStr = e.entry_date ? new Date(e.entry_date).toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' }) : '';
        return `
          <div class="card" style="margin-bottom: 16px;">
            <div class="card-header">
              <div>
                <div class="card-title">${e.what_studied}</div>
                <div style="font-size: 0.75rem; color: var(--text-muted);">${dateStr} · Self Focus: ${'★'.repeat(e.focus_rating)}${'☆'.repeat(5 - e.focus_rating)}</div>
              </div>
              <button class="btn btn-sm btn-icon" onclick="JournalManager.deleteEntry(${e.id})">
                <i data-lucide="trash-2"></i>
              </button>
            </div>
            ${e.what_completed ? `<div style="font-size: 0.82rem; margin-bottom: 6px;"><strong>Completed:</strong> ${e.what_completed}</div>` : ''}
            ${e.interruptions_faced ? `<div style="font-size: 0.82rem; color: var(--warning); margin-bottom: 6px;"><strong>Interruptions:</strong> ${e.interruptions_faced}</div>` : ''}
            ${e.key_learnings ? `<div style="font-size: 0.82rem; margin-bottom: 6px;"><strong>Key Takeaway:</strong> ${e.key_learnings}</div>` : ''}
            ${e.improvement_goal ? `<div style="font-size: 0.82rem; color: var(--accent); margin-bottom: 6px;"><strong>Improvement Target:</strong> ${e.improvement_goal}</div>` : ''}
          </div>
        `;
      }).join('');
      App.refreshIcons();
    } catch (e) {}
  },

  async saveEntry() {
    const whatStudied = document.getElementById('journal-studied-input')?.value || '';
    const whatCompleted = document.getElementById('journal-completed-input')?.value || '';
    const interruptions = document.getElementById('journal-interruptions-input')?.value || '';
    const rating = document.getElementById('journal-rating-select')?.value || 4;
    const learnings = document.getElementById('journal-learnings-input')?.value || '';
    const goal = document.getElementById('journal-goal-input')?.value || '';

    if (!whatStudied.trim()) {
      App.toast('Please describe what you studied.', 'warning');
      return;
    }

    try {
      const activeSessionId = SessionManager.activeSession ? SessionManager.activeSession.id : null;
      await API.post('/journal', {
        what_studied: whatStudied,
        what_completed: whatCompleted,
        interruptions_faced: interruptions,
        focus_rating: parseInt(rating, 10),
        key_learnings: learnings,
        improvement_goal: goal,
        session_id: activeSessionId
      });

      // Clear form
      document.getElementById('journal-studied-input').value = '';
      document.getElementById('journal-completed-input').value = '';
      document.getElementById('journal-interruptions-input').value = '';
      document.getElementById('journal-learnings-input').value = '';
      document.getElementById('journal-goal-input').value = '';

      App.toast('Focus Journal entry recorded.', 'success');
      this.loadEntries();
      AchievementsManager.load();
    } catch (err) {
      App.toast(err.message, 'danger');
    }
  },

  async deleteEntry(entryId) {
    if (!confirm('Delete this journal reflection?')) return;
    try {
      await API.delete(`/journal/${entryId}`);
      App.toast('Entry deleted.', 'neutral');
      this.loadEntries();
    } catch (e) {}
  }
};
