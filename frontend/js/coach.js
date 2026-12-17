/**
 * FocusLearn AI - Focus Recovery Coach & AI Focus Improvement Engine
 */
const CoachManager = {
  currentEventId: null,

  init() {
    this.bindEvents();
    this.loadRecommendations();
  },

  bindEvents() {
    document.querySelectorAll('.coach-opt-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const reason = e.currentTarget.getAttribute('data-reason');
        this.selectReason(reason);
      });
    });

    document.getElementById('coach-close-modal-btn')?.addEventListener('click', () => {
      this.closeCoachModal();
    });
  },

  openCoachModal(indicatorType, message) {
    const modal = document.getElementById('coach-modal');
    const msgEl = document.getElementById('coach-modal-alert-msg');
    const guidanceCard = document.getElementById('coach-guidance-card');
    const optionsList = document.getElementById('coach-options-list');

    if (msgEl) msgEl.textContent = message || 'We detected that you might have stepped away or encountered an interruption.';
    if (guidanceCard) guidanceCard.style.display = 'none';
    if (optionsList) optionsList.style.display = 'flex';
    if (modal) modal.classList.add('active');
  },

  closeCoachModal() {
    const modal = document.getElementById('coach-modal');
    if (modal) modal.classList.remove('active');
  },

  async selectReason(reason) {
    try {
      const activeSessionId = SessionManager.activeSession ? SessionManager.activeSession.id : null;
      const res = await API.post('/coach/respond', {
        reason: reason,
        session_id: activeSessionId,
        event_id: this.currentEventId
      });

      if (res.success && res.guidance) {
        this.displayGuidance(res.guidance);
      }
    } catch (e) {
      this.closeCoachModal();
    }
  },

  displayGuidance(guidance) {
    const guidanceCard = document.getElementById('coach-guidance-card');
    const optionsList = document.getElementById('coach-options-list');
    const titleEl = document.getElementById('coach-guidance-title');
    const bodyEl = document.getElementById('coach-guidance-body');

    if (optionsList) optionsList.style.display = 'none';
    if (titleEl) titleEl.textContent = guidance.title;
    if (bodyEl) bodyEl.textContent = guidance.message;
    if (guidanceCard) guidanceCard.style.display = 'block';

    // If guidance suggests smart break, provide action button
    const actionBtn = document.getElementById('coach-guidance-action-btn');
    if (actionBtn) {
      if (guidance.action === 'smart_break') {
        actionBtn.textContent = 'Start 5-min Restorative Break';
        actionBtn.onclick = () => {
          this.closeCoachModal();
          SessionManager.startBreak(5);
        };
      } else {
        actionBtn.textContent = 'Resume Study Session';
        actionBtn.onclick = () => {
          this.closeCoachModal();
        };
      }
    }
  },

  async loadRecommendations() {
    try {
      const res = await API.get('/coach/recommendations');
      const list = document.getElementById('coach-recommendations-view-list');
      if (!list) return;

      if (!res.recommendations || res.recommendations.length === 0) {
        list.innerHTML = `
          <div class="empty-state">
            <i data-lucide="compass"></i>
            <p>No active recommendations yet. The AI Focus Improvement Engine continuously analyzes your study sessions to detect patterns and improve your schedule.</p>
          </div>
        `;
        App.refreshIcons();
        return;
      }

      list.innerHTML = res.recommendations.map(r => `
        <div class="card" style="margin-bottom: 16px;">
          <div class="card-header">
            <div class="card-title">
              <i data-lucide="sparkles" style="color: var(--accent); width: 16px;"></i>
              ${r.title}
            </div>
            <span class="badge badge-neutral">${r.recommendation_type.replace('_', ' ')}</span>
          </div>
          <p style="font-size: 0.85rem; color: var(--text-secondary); margin-bottom: 12px;">${r.message}</p>
          <div style="font-size: 0.75rem; color: var(--text-muted); background: var(--bg-hover); padding: 8px 12px; border-radius: var(--radius-sm); margin-bottom: 14px;">
            <strong>Observed Pattern:</strong> ${r.supporting_evidence}
          </div>
          <div style="display: flex; gap: 10px;">
            <button class="btn btn-sm btn-primary" onclick="CoachManager.acceptRecommendation(${r.id})">Apply Recommendation</button>
            <button class="btn btn-sm btn-outline" onclick="CoachManager.dismissRecommendation(${r.id})">Dismiss</button>
          </div>
        </div>
      `).join('');
      App.refreshIcons();
    } catch (e) {}
  },

  async acceptRecommendation(recId) {
    try {
      await API.post(`/coach/recommendations/${recId}/accept`);
      App.toast('Recommendation applied to your focus routine.', 'success');
      this.loadRecommendations();
      Dashboard.load();
    } catch (e) {}
  },

  async dismissRecommendation(recId) {
    try {
      await API.post(`/coach/recommendations/${recId}/dismiss`);
      App.toast('Recommendation dismissed.', 'neutral');
      this.loadRecommendations();
      Dashboard.load();
    } catch (e) {}
  }
};
