/**
 * FocusLearn AI - Dashboard Visuals & Quick Actions
 */
const Dashboard = {
  weeklyChart: null,

  async load() {
    try {
      const res = await API.get('/dashboard');
      if (!res.success) return;

      // Welcome and Date
      const dateEl = document.getElementById('dash-date');
      const userEl = document.getElementById('dash-username');
      if (dateEl) dateEl.textContent = res.date;
      if (userEl) userEl.textContent = res.user_name;

      // Top Metrics
      const studyMinsEl = document.getElementById('metric-today-study');
      const sessionsEl = document.getElementById('metric-today-sessions');
      const weekHoursEl = document.getElementById('metric-week-hours');
      const pendingTasksEl = document.getElementById('metric-pending-tasks');

      if (studyMinsEl) studyMinsEl.textContent = `${res.metrics.today_study_minutes}m`;
      if (sessionsEl) sessionsEl.textContent = res.metrics.today_sessions_completed;
      if (weekHoursEl) weekHoursEl.textContent = `${res.metrics.weekly_study_hours}h`;
      if (pendingTasksEl) pendingTasksEl.textContent = res.metrics.pending_tasks_count;

      // Render Weekly Trend Chart
      this.renderWeeklyChart(res.weekly_distribution);

      // Render Pending Tasks
      this.renderPendingTasks(res.pending_tasks);

      // Render Recent Sessions
      this.renderRecentSessions(res.recent_sessions);

      // Render Coach Recommendations
      this.renderRecommendations(res.recommendations);

    } catch (err) {
      console.warn('[Dashboard] Load notice:', err);
    }
  },

  renderWeeklyChart(data) {
    const canvas = document.getElementById('dash-weekly-chart');
    if (!canvas || !window.Chart) return;

    if (this.weeklyChart) {
      this.weeklyChart.destroy();
    }

    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    const textColor = isDark ? '#9ca3af' : '#6b7280';
    const gridColor = isDark ? '#1f2937' : '#f3f4f6';

    this.weeklyChart = new Chart(canvas, {
      type: 'bar',
      data: {
        labels: data.labels,
        datasets: [{
          label: 'Study Minutes',
          data: data.minutes,
          backgroundColor: '#3b82f6',
          borderRadius: 4,
          maxBarThickness: 32
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false }
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: { color: textColor, font: { family: 'Inter', size: 11 } }
          },
          y: {
            grid: { color: gridColor },
            ticks: { color: textColor, font: { family: 'Inter', size: 11 } },
            beginAtZero: true
          }
        }
      }
    });
  },

  renderPendingTasks(tasks) {
    const container = document.getElementById('dash-pending-tasks-list');
    if (!container) return;

    if (!tasks || tasks.length === 0) {
      container.innerHTML = `<div class="empty-state"><p>No pending study tasks. Create one in the Study Planner!</p></div>`;
      return;
    }

    container.innerHTML = tasks.map(t => `
      <div style="display: flex; align-items: center; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid var(--border-subtle);">
        <div style="display: flex; align-items: center; gap: 10px;">
          <input type="checkbox" onchange="Dashboard.toggleTask(${t.id})" style="cursor: pointer;">
          <div>
            <div style="font-size: 0.85rem; font-weight: 500; color: var(--text-primary);">${t.title}</div>
            <div style="font-size: 0.75rem; color: var(--text-muted);">${t.subject_name || 'General'} · ~${t.estimated_minutes} min</div>
          </div>
        </div>
        <span class="badge ${t.priority === 'urgent' ? 'badge-danger' : (t.priority === 'high' ? 'badge-warning' : 'badge-neutral')}">${t.priority}</span>
      </div>
    `).join('');
  },

  async toggleTask(taskId) {
    try {
      await API.post(`/sessions/tasks/${taskId}/toggle`);
      this.load();
      App.toast('Task status updated.', 'success');
    } catch (e) {}
  },

  renderRecentSessions(sessions) {
    const tableBody = document.getElementById('dash-recent-sessions-body');
    if (!tableBody) return;

    if (!sessions || sessions.length === 0) {
      tableBody.innerHTML = `<tr><td colspan="4" class="empty-state">No recent sessions recorded.</td></tr>`;
      return;
    }

    tableBody.innerHTML = sessions.map(s => {
      const dateStr = s.started_at ? new Date(s.started_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }) : '-';
      return `
        <tr>
          <td>${dateStr}</td>
          <td><span class="badge" style="background-color: ${s.subject_color}1a; color: ${s.subject_color};">${s.subject_name}</span></td>
          <td>${Math.round(s.actual_duration_seconds / 60)} min</td>
          <td><span class="badge ${s.status === 'completed' ? 'badge-success' : 'badge-neutral'}">${s.status}</span></td>
        </tr>
      `;
    }).join('');
  },

  renderRecommendations(recs) {
    const container = document.getElementById('dash-recommendations-list');
    if (!container) return;

    if (!recs || recs.length === 0) {
      container.innerHTML = `
        <div style="padding: 12px; background: var(--bg-hover); border-radius: var(--radius-md); font-size: 0.82rem; color: var(--text-secondary);">
          Keep studying! Once you complete 3 sessions, your personalized Focus Improvement Engine will reveal tailored recommendations.
        </div>
      `;
      return;
    }

    container.innerHTML = recs.map(r => `
      <div style="padding: 12px; border: 1px solid var(--border-subtle); border-radius: var(--radius-md); margin-bottom: 8px; background: var(--bg-surface);">
        <div style="font-weight: 600; font-size: 0.85rem; color: var(--text-primary); margin-bottom: 4px;">${r.title}</div>
        <div style="font-size: 0.8rem; color: var(--text-secondary); margin-bottom: 8px;">${r.message}</div>
        <div style="display: flex; gap: 8px;">
          <button class="btn btn-sm btn-primary" onclick="CoachManager.acceptRecommendation(${r.id})">Accept</button>
          <button class="btn btn-sm btn-outline" onclick="CoachManager.dismissRecommendation(${r.id})">Dismiss</button>
        </div>
      </div>
    `).join('');
  }
};
