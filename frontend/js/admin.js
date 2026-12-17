/**
 * FocusLearn AI - Supervisor & Administrator Alert Dashboard
 */
const AdminManager = {
  refreshInterval: null,

  init() {
    this.bindEvents();
  },

  bindEvents() {
    document.getElementById('refresh-admin-alerts-btn')?.addEventListener('click', () => this.load());
    document.getElementById('send-test-admin-alert-btn')?.addEventListener('click', () => this.sendTestAlert());
  },

  async load() {
    await Promise.all([
      this.loadStats(),
      this.loadAlerts()
    ]);
  },

  async loadStats() {
    try {
      const res = await API.get('/admin/stats');
      if (res.success && res.stats) {
        const totalEl = document.getElementById('admin-stat-total-alerts');
        const unackEl = document.getElementById('admin-stat-unack-alerts');
        const monEl = document.getElementById('admin-stat-monitored');

        if (totalEl) totalEl.textContent = res.stats.total_alerts || 0;
        if (unackEl) unackEl.textContent = res.stats.unacknowledged || 0;
        if (monEl) monEl.textContent = res.stats.monitored_students || 1;
      }
    } catch (e) {
      console.warn('[Admin] Failed to load stats:', e);
    }
  },

  async loadAlerts() {
    const tbody = document.getElementById('admin-alerts-table-body');
    if (!tbody) return;

    try {
      const res = await API.get('/admin/alerts');
      if (!res.success || !res.alerts || res.alerts.length === 0) {
        tbody.innerHTML = `
          <tr>
            <td colspan="7" style="text-align: center; color: var(--text-muted); padding: 24px;">
              No admin alerts recorded yet. Incidents will stream here automatically when distractions occur.
            </td>
          </tr>
        `;
        return;
      }

      tbody.innerHTML = res.alerts.map(alert => {
        const dateStr = alert.created_at ? new Date(alert.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : 'Now';
        let sevClass = 'badge-neutral';
        if (alert.severity === 'high' || alert.severity === 'critical') sevClass = 'badge-danger';
        else if (alert.severity === 'medium') sevClass = 'badge-warning';

        const isAck = alert.is_acknowledged;

        return `
          <tr data-alert-id="${alert.id}">
            <td style="font-size: 0.82rem; color: var(--text-muted);">${dateStr}</td>
            <td><strong>${alert.student_name || 'Alex Mercer'}</strong></td>
            <td><span class="badge badge-neutral" style="font-size: 0.75rem;">${alert.alert_type}</span></td>
            <td><span class="badge ${sevClass}" style="text-transform: capitalize;">${alert.severity}</span></td>
            <td style="font-size: 0.85rem; max-width: 320px;">${alert.message}</td>
            <td>
              <span class="badge ${isAck ? 'badge-success' : 'badge-warning'}">
                ${isAck ? 'Resolved' : 'Pending'}
              </span>
            </td>
            <td>
              ${isAck ? 
                '<span style="font-size: 0.75rem; color: var(--text-muted);">Acknowledged</span>' : 
                `<button class="btn btn-sm btn-outline ack-alert-btn" data-id="${alert.id}">
                   <i data-lucide="check"></i> Ack
                 </button>`
              }
            </td>
          </tr>
        `;
      }).join('');

      App.refreshIcons();

      // Bind acknowledge buttons
      tbody.querySelectorAll('.ack-alert-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
          const id = e.currentTarget.getAttribute('data-id');
          if (id) this.acknowledgeAlert(id);
        });
      });

    } catch (e) {
      console.warn('[Admin] Failed to load alerts:', e);
    }
  },

  async acknowledgeAlert(alertId) {
    try {
      const res = await API.post(`/admin/alerts/${alertId}/acknowledge`);
      if (res.success) {
        App.toast('Alert acknowledged by supervisor.', 'success');
        this.load();
      }
    } catch (err) {
      App.toast(err.message, 'danger');
    }
  },

  async sendTestAlert() {
    try {
      const res = await API.post('/admin/alerts/test', {
        message: 'Manual supervisor test broadcast: Focus monitoring channel verified operational.',
        severity: 'medium'
      });
      if (res.success) {
        App.toast('Supervisor test alert dispatched.', 'success');
        this.load();
      }
    } catch (err) {
      App.toast(err.message, 'danger');
    }
  }
};

window.AdminManager = AdminManager;
