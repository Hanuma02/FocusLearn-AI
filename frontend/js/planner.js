/**
 * FocusLearn AI - Intelligent Study Planner UI
 */
const PlannerManager = {
  async init() {
    this.bindEvents();
    await this.loadPlans();
  },

  bindEvents() {
    document.getElementById('generate-plan-form')?.addEventListener('submit', (e) => {
      e.preventDefault();
      this.generatePlan();
    });
  },

  async loadPlans() {
    try {
      const res = await API.get('/planner');
      const container = document.getElementById('planner-schedules-container');
      if (!container) return;

      if (!res.plans || res.plans.length === 0) {
        container.innerHTML = `
          <div class="empty-state">
            <i data-lucide="calendar"></i>
            <p>No study plans generated yet. Fill out the parameters above to build your personalized schedule.</p>
          </div>
        `;
        App.refreshIcons();
        return;
      }

      container.innerHTML = res.plans.map(p => {
        const targetStr = p.target_date ? new Date(p.target_date).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' }) : 'Flexible';
        const completedCount = p.tasks.filter(t => t.is_completed).length;
        const totalCount = p.tasks.length;
        const percent = totalCount > 0 ? Math.round((completedCount / totalCount) * 100) : 0;

        return `
          <div class="card" style="margin-bottom: 20px;">
            <div class="card-header">
              <div>
                <div class="card-title">${p.title}</div>
                <div style="font-size: 0.75rem; color: var(--text-muted);">Deadline: ${targetStr} · Difficulty: ${p.difficulty} · ${p.available_hours_per_day} hrs/day</div>
              </div>
              <div style="display: flex; align-items: center; gap: 12px;">
                <span class="badge badge-neutral">${percent}% Completed</span>
                <button class="btn btn-sm btn-outline" onclick="PlannerManager.deletePlan(${p.id})">Delete Plan</button>
              </div>
            </div>

            <div style="margin-top: 12px;">
              ${p.tasks.map(t => {
                const schedDate = t.scheduled_date ? new Date(t.scheduled_date).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }) : '';
                return `
                  <div style="display: flex; align-items: center; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid var(--border-subtle); font-size: 0.82rem;">
                    <div style="display: flex; align-items: center; gap: 10px;">
                      <input type="checkbox" ${t.is_completed ? 'checked' : ''} onchange="PlannerManager.togglePlanTask(${t.id})" style="cursor: pointer;">
                      <span style="${t.is_completed ? 'text-decoration: line-through; opacity: 0.6;' : ''}">${t.chapter_or_topic}</span>
                    </div>
                    <div style="display: flex; align-items: center; gap: 10px;">
                      <span class="badge badge-neutral">${t.task_type}</span>
                      <span style="color: var(--text-muted); font-size: 0.75rem;">${schedDate} · ${t.duration_minutes}m</span>
                    </div>
                  </div>
                `;
              }).join('')}
            </div>
          </div>
        `;
      }).join('');
      App.refreshIcons();
    } catch (e) {}
  },

  async generatePlan() {
    const title = document.getElementById('plan-title-input')?.value || '';
    const subjectId = document.getElementById('plan-subject-select')?.value || null;
    const diff = document.getElementById('plan-difficulty-select')?.value || 'medium';
    const hours = document.getElementById('plan-hours-input')?.value || 2.0;
    const deadline = document.getElementById('plan-deadline-input')?.value || null;
    const topicsText = document.getElementById('plan-topics-textarea')?.value || '';
    const includeRevision = document.getElementById('plan-revision-check')?.checked ?? true;

    if (!title) {
      App.toast('Please provide a study plan title.', 'warning');
      return;
    }

    try {
      const topics = topicsText.split('\n').map(t => t.trim()).filter(Boolean);
      await API.post('/planner/generate', {
        title,
        subject_id: subjectId ? parseInt(subjectId, 10) : null,
        difficulty: diff,
        available_hours_per_day: parseFloat(hours),
        target_date: deadline,
        topics,
        include_revision: includeRevision
      });

      // Clear inputs
      document.getElementById('plan-title-input').value = '';
      document.getElementById('plan-topics-textarea').value = '';

      App.toast('Intelligent study plan generated!', 'success');
      this.loadPlans();
    } catch (err) {
      App.toast(err.message, 'danger');
    }
  },

  async togglePlanTask(taskId) {
    try {
      await API.post(`/planner/tasks/${taskId}/toggle`);
      this.loadPlans();
      Dashboard.load();
    } catch (e) {}
  },

  async deletePlan(planId) {
    if (!confirm('Are you sure you want to delete this study plan?')) return;
    try {
      await API.delete(`/planner/${planId}`);
      App.toast('Plan removed.', 'neutral');
      this.loadPlans();
    } catch (e) {}
  }
};
