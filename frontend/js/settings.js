/**
 * FocusLearn AI - Application Settings & Privacy Management
 */
const SettingsManager = {
  async init() {
    this.bindEvents();
    await this.loadPreferences();
  },

  bindEvents() {
    document.getElementById('save-general-settings-btn')?.addEventListener('click', () => this.savePreferences());
    document.getElementById('save-monitoring-settings-btn')?.addEventListener('click', () => this.savePreferences());
    document.getElementById('save-deep-focus-settings-btn')?.addEventListener('click', () => this.savePreferences());
    document.getElementById('export-pdf-report-btn')?.addEventListener('click', () => this.generatePDFReport());
    document.getElementById('export-data-btn')?.addEventListener('click', () => this.exportUserData());
    document.getElementById('delete-account-btn')?.addEventListener('click', () => this.deleteAccount());
  },

  async loadPreferences() {
    try {
      const res = await API.get('/user/preferences');
      if (!res.success || !res.settings) return;

      const s = res.settings;
      const themeSelect = document.getElementById('settings-theme-select');
      const webcamCheck = document.getElementById('settings-webcam-check');
      const windowCheck = document.getElementById('settings-window-check');
      const soundCheck = document.getElementById('settings-sound-check');
      const sensitivitySelect = document.getElementById('settings-sensitivity-select');
      const cooldownInput = document.getElementById('settings-cooldown-input');
      const focusDurInput = document.getElementById('settings-focus-dur-input');
      const breakDurInput = document.getElementById('settings-break-dur-input');
      const restrictedApps = document.getElementById('settings-restricted-apps');
      const restrictedUrls = document.getElementById('settings-restricted-urls');

      if (themeSelect) themeSelect.value = s.theme || 'light';
      if (webcamCheck) webcamCheck.checked = s.webcam_enabled;
      if (windowCheck) windowCheck.checked = s.active_window_monitoring;
      if (soundCheck) soundCheck.checked = s.alert_sound_enabled;
      if (sensitivitySelect) sensitivitySelect.value = s.detection_sensitivity || 'medium';
      if (cooldownInput) cooldownInput.value = s.alert_cooldown_seconds || 60;
      if (focusDurInput) focusDurInput.value = s.default_session_duration || 25;
      if (breakDurInput) breakDurInput.value = s.default_break_duration || 5;
      if (restrictedApps) restrictedApps.value = s.deep_focus_restricted_apps || '';
      if (restrictedUrls) restrictedUrls.value = s.deep_focus_restricted_urls || '';
    } catch (e) {}
  },

  async savePreferences() {
    try {
      const theme = document.getElementById('settings-theme-select')?.value || 'light';
      const webcam = document.getElementById('settings-webcam-check')?.checked ?? true;
      const windowMon = document.getElementById('settings-window-check')?.checked ?? true;
      const sound = document.getElementById('settings-sound-check')?.checked ?? false;
      const sens = document.getElementById('settings-sensitivity-select')?.value || 'medium';
      const cooldown = parseInt(document.getElementById('settings-cooldown-input')?.value || 60, 10);
      const focusDur = parseInt(document.getElementById('settings-focus-dur-input')?.value || 25, 10);
      const breakDur = parseInt(document.getElementById('settings-break-dur-input')?.value || 5, 10);
      const restrictedApps = document.getElementById('settings-restricted-apps')?.value || '';
      const restrictedUrls = document.getElementById('settings-restricted-urls')?.value || '';

      await API.put('/user/preferences', {
        theme,
        webcam_enabled: webcam,
        active_window_monitoring: windowMon,
        alert_sound_enabled: sound,
        detection_sensitivity: sens,
        alert_cooldown_seconds: cooldown,
        default_session_duration: focusDur,
        default_break_duration: breakDur,
        deep_focus_restricted_apps: restrictedApps,
        deep_focus_restricted_urls: restrictedUrls
      });

      document.documentElement.setAttribute('data-theme', theme);
      localStorage.setItem('focuslearn_theme', theme);

      App.toast('Settings saved successfully.', 'success');
    } catch (err) {
      App.toast(err.message, 'danger');
    }
  },

  async generatePDFReport() {
    try {
      App.toast('Preparing your PDF Study Performance Report...', 'neutral');
      const user = API.getUser() || { full_name: 'Student', email: '' };
      const analyticsRes = await API.get('/analytics', { days: 30 });
      const historyRes = await API.get('/sessions/history', { limit: 50 });
      const journalRes = await API.get('/journal');
      const achRes = await API.get('/achievements');

      const s = analyticsRes.summary || {};
      const sessions = historyRes.sessions || [];
      const journals = journalRes.entries || [];
      const achs = achRes.achievements || [];
      const dateStr = new Date().toLocaleDateString(undefined, { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });

      // Generate Clean Printable HTML
      const printWindow = window.open('', '_blank');
      if (!printWindow) {
        alert('Please allow popups to generate and print your PDF report.');
        return;
      }

      printWindow.document.write(`
        <!DOCTYPE html>
        <html>
        <head>
          <title>FocusLearn AI — Student Focus & Productivity Report</title>
          <style>
            body {
              font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
              color: #111827;
              padding: 40px;
              max-width: 850px;
              margin: 0 auto;
              line-height: 1.5;
            }
            .header {
              border-bottom: 2px solid #3b82f6;
              padding-bottom: 16px;
              margin-bottom: 24px;
              display: flex;
              justify-content: space-between;
              align-items: flex-end;
            }
            .brand {
              font-size: 24px;
              font-weight: 700;
              color: #111827;
            }
            .brand span { color: #3b82f6; }
            .kpi-grid {
              display: grid;
              grid-template-columns: repeat(4, 1fr);
              gap: 12px;
              margin-bottom: 24px;
            }
            .kpi-card {
              border: 1px solid #e5e7eb;
              border-radius: 6px;
              padding: 12px;
              background: #f9fafb;
            }
            .kpi-label { font-size: 11px; text-transform: uppercase; color: #6b7280; font-weight: 600; }
            .kpi-val { font-size: 22px; font-weight: 700; color: #111827; margin-top: 4px; }
            h2 {
              font-size: 16px;
              font-weight: 600;
              border-bottom: 1px solid #e5e7eb;
              padding-bottom: 6px;
              margin-top: 24px;
              margin-bottom: 12px;
            }
            table {
              width: 100%;
              border-collapse: collapse;
              font-size: 12px;
              margin-bottom: 20px;
            }
            th, td {
              border: 1px solid #e5e7eb;
              padding: 8px 10px;
              text-align: left;
            }
            th {
              background: #f3f4f6;
              font-weight: 600;
              color: #374151;
            }
            .badge {
              display: inline-block;
              padding: 2px 6px;
              border-radius: 4px;
              font-size: 10px;
              font-weight: 600;
              background: #e0f2fe;
              color: #0369a1;
            }
            .footer {
              margin-top: 40px;
              border-top: 1px solid #e5e7eb;
              padding-top: 12px;
              font-size: 11px;
              color: #9ca3af;
              display: flex;
              justify-content: space-between;
            }
            @media print {
              body { padding: 0; }
              @page { margin: 1.5cm; }
            }
          </style>
        </head>
        <body>
          <div class="header">
            <div>
              <div class="brand">FocusLearn <span>AI</span></div>
              <div style="font-size: 13px; color: #6b7280; margin-top: 4px;">Student Focus, Engagement & Productivity Report</div>
            </div>
            <div style="text-align: right; font-size: 12px; color: #6b7280;">
              <div><strong>Student:</strong> ${user.full_name || 'Alex Mercer'}</div>
              <div>${dateStr}</div>
            </div>
          </div>

          <!-- KPI Strip -->
          <div class="kpi-grid">
            <div class="kpi-card">
              <div class="kpi-label">Total Study Time</div>
              <div class="kpi-val">${Math.round(s.total_study_minutes || 0)} min</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Daily Average</div>
              <div class="kpi-val">${s.avg_daily_minutes || 0} min</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Completed Sprints</div>
              <div class="kpi-val">${s.total_sessions || 0}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Distraction Alerts</div>
              <div class="kpi-val">${s.total_distraction_events || 0}</div>
            </div>
          </div>

          <!-- Session History Table -->
          <h2>Recent Study Sessions Log</h2>
          <table>
            <thead>
              <tr>
                <th>Date & Time</th>
                <th>Subject</th>
                <th>Duration</th>
                <th>Distractions</th>
                <th>Focus Quality</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              ${sessions.length > 0 ? sessions.slice(0, 15).map(sess => `
                <tr>
                  <td>${new Date(sess.started_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}</td>
                  <td><strong>${sess.subject_name}</strong></td>
                  <td>${Math.round(sess.actual_duration_seconds / 60)} min</td>
                  <td>${sess.distraction_count}</td>
                  <td>${sess.self_reported_focus ? `${sess.self_reported_focus} / 5` : 'Unrated'}</td>
                  <td><span class="badge">${sess.status}</span></td>
                </tr>
              `).join('') : '<tr><td colspan="6" style="text-align: center; color: #9ca3af;">No sessions recorded in this period.</td></tr>'}
            </tbody>
          </table>

          <!-- Focus Journal Highlights -->
          ${journals.length > 0 ? `
            <h2>Focus Journal Reflections</h2>
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Topic Studied</th>
                  <th>Completed Work</th>
                  <th>Key Learning & Next Target</th>
                </tr>
              </thead>
              <tbody>
                ${journals.slice(0, 5).map(j => `
                  <tr>
                    <td>${j.entry_date}</td>
                    <td><strong>${j.what_studied}</strong></td>
                    <td>${j.what_completed || '-'}</td>
                    <td>${j.key_learnings ? `<em>${j.key_learnings}</em>` : ''} ${j.improvement_goal ? `<br><small style="color: #3b82f6;">Target: ${j.improvement_goal}</small>` : ''}</td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          ` : ''}

          <div class="footer">
            <div>FocusLearn AI — Academic Productivity System</div>
            <div>Confidential Student Record · Generated via local privacy-first perception engine</div>
          </div>

          <script>
            window.onload = function() {
              window.print();
            };
          </script>
        </body>
        </html>
      `);
      printWindow.document.close();
    } catch (e) {
      App.toast('PDF generation error: ' + e.message, 'danger');
    }
  },

  async exportUserData() {
    try {
      const history = await API.get('/sessions/history', { limit: 1000 });
      const journal = await API.get('/journal');
      const achievements = await API.get('/achievements');

      const fullExport = {
        exported_at: new Date().toISOString(),
        product: 'FocusLearn AI',
        history: history.sessions || [],
        journal: journal.entries || [],
        achievements: achievements.achievements || []
      };

      const dataStr = 'data:text/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(fullExport, null, 2));
      const downloadAnchor = document.createElement('a');
      downloadAnchor.setAttribute('href', dataStr);
      downloadAnchor.setAttribute('download', `FocusLearnAI_Data_${new Date().toISOString().split('T')[0]}.json`);
      document.body.appendChild(downloadAnchor);
      downloadAnchor.click();
      downloadAnchor.remove();

      App.toast('JSON data exported.', 'success');
    } catch (e) {
      App.toast('Export error: ' + e.message, 'danger');
    }
  },

  async deleteAccount() {
    if (!confirm('CAUTION: Are you sure you want to permanently delete your account and all focus records? This cannot be undone.')) return;
    try {
      await API.delete('/account');
      API.setToken(null);
      API.setUser(null);
      window.location.reload();
    } catch (err) {
      App.toast(err.message, 'danger');
    }
  }
};
