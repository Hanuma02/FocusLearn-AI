/**
 * FocusLearn AI - Study Session & Timer Manager
 */
const SessionManager = {
  activeSession: null,
  timerInterval: null,
  mode: 'focus', // 'focus' or 'break'
  remainingSeconds: 25 * 60,
  targetDurationSeconds: 25 * 60,
  elapsedStudySeconds: 0,
  isPaused: false,

  // Deep Focus Lock State (Strict focus, no breaks, no exit until done)
  isDeepFocusRunning: false,

  // Break overtime & outside website tracking
  isBreakOverdue: false,
  breakOvertimeSeconds: 0,
  awayFromWebsiteSeconds: 0,
  isOutsideWebsite: false,
  tabLeaveTimer: null,

  async init() {
    this.bindEvents();
    this.initDurationInputs();
    this.setupWebsiteVisibilityTracker();
    await this.checkActiveSession();
    await this.loadSubjects();
    await this.loadTasks();
  },

  initDurationInputs() {
    const durInput = document.getElementById('session-duration-input');
    const deepDurInput = document.getElementById('deep-duration-input');

    if (durInput) {
      const val = parseInt(durInput.value, 10);
      const mins = (isNaN(val) || val < 1) ? 25 : val;
      this.targetDurationSeconds = mins * 60;
      if (!this.activeSession && this.mode === 'focus') {
        this.remainingSeconds = this.targetDurationSeconds;
        this.renderCountdown();
      }
      if (deepDurInput) deepDurInput.value = mins;
    }

    const breakInput = document.getElementById('session-break-duration-input');
    if (breakInput) {
      const val = parseInt(breakInput.value, 10);
      const breakMins = (isNaN(val) || val < 1) ? 5 : val;
      const breakBtnText = document.getElementById('break-btn-text');
      if (breakBtnText) breakBtnText.textContent = `${breakMins}m Break`;
    }
  },

  setupWebsiteVisibilityTracker() {
    const scheduleAwayAlert = () => {
      clearTimeout(this.tabLeaveTimer);
      if (this.activeSession && this.mode === 'focus' && !this.isPaused && !this.isDeepFocusRunning) {
        this.tabLeaveTimer = setTimeout(() => {
          if (this.isOutsideWebsite && this.activeSession && this.mode === 'focus' && !this.isPaused) {
            if (window.MonitoringManager && typeof window.MonitoringManager.sendTabLeaveAlert === 'function') {
              window.MonitoringManager.sendTabLeaveAlert();
            }
          }
        }, 2500);
      }
    };

    document.addEventListener('visibilitychange', () => {
      this.isOutsideWebsite = document.hidden;
      if (!document.hidden) {
        clearTimeout(this.tabLeaveTimer);
      } else {
        scheduleAwayAlert();
      }
      if (!document.hidden && this.isBreakOverdue) {
        const awayMins = Math.floor(this.awayFromWebsiteSeconds / 60);
        const awaySecs = this.awayFromWebsiteSeconds % 60;
        App.toast(`Break expired! You spent ${awayMins}m ${awaySecs}s outside the website. Please resume studying.`, 'warning');
      }

      // In Deep Focus mode: If user attempts to leave tab, alert immediately
      if (document.hidden && this.isDeepFocusRunning) {
        if (window.MonitoringManager && typeof window.MonitoringManager.playAlertChime === 'function') {
          window.MonitoringManager.playAlertChime();
        }
      }
    });

    window.addEventListener('blur', () => {
      this.isOutsideWebsite = true;
      scheduleAwayAlert();
      if (this.isDeepFocusRunning) {
        if (window.MonitoringManager && typeof window.MonitoringManager.playAlertChime === 'function') {
          window.MonitoringManager.playAlertChime();
        }
      }
    });

    window.addEventListener('focus', () => {
      this.isOutsideWebsite = false;
      clearTimeout(this.tabLeaveTimer);
    });
  },

  bindEvents() {
    // Normal Session view controls
    document.getElementById('start-session-btn')?.addEventListener('click', () => this.startSession());
    document.getElementById('pause-session-btn')?.addEventListener('click', () => this.togglePause());
    document.getElementById('end-session-btn')?.addEventListener('click', () => this.openEndSessionModal());
    document.getElementById('confirm-end-session-btn')?.addEventListener('click', () => this.confirmEndSession());
    document.getElementById('start-smart-break-btn')?.addEventListener('click', () => this.startBreak());

    // Deep Focus Sanctuary controls
    document.getElementById('deep-start-btn')?.addEventListener('click', () => this.startSession());
    document.getElementById('deep-pause-btn')?.addEventListener('click', () => this.togglePause());
    document.getElementById('deep-end-btn')?.addEventListener('click', () => this.openEndSessionModal());

    // Add Subject Modal controls
    document.getElementById('open-add-subject-modal-btn')?.addEventListener('click', () => this.openAddSubjectModal());
    document.getElementById('open-add-subject-planner-btn')?.addEventListener('click', () => this.openAddSubjectModal());
    document.getElementById('add-subject-form')?.addEventListener('submit', (e) => this.handleSaveSubject(e));

    // Dynamic Duration Input Listener (Normal Dashboard)
    const durInput = document.getElementById('session-duration-input');
    const deepDurInput = document.getElementById('deep-duration-input');

    if (durInput) {
      const updateDuration = () => {
        const val = parseInt(durInput.value, 10);
        const mins = (isNaN(val) || val < 1) ? 25 : val;
        this.targetDurationSeconds = mins * 60;
        if (deepDurInput) deepDurInput.value = mins;
        if (!this.activeSession && this.mode === 'focus') {
          this.remainingSeconds = this.targetDurationSeconds;
          this.renderCountdown();
        }
      };
      durInput.addEventListener('input', updateDuration);
      durInput.addEventListener('change', updateDuration);
    }

    // Dynamic Duration Input Listener (Deep Focus Overlay)
    if (deepDurInput) {
      const updateDeepDuration = () => {
        const val = parseInt(deepDurInput.value, 10);
        const mins = (isNaN(val) || val < 1) ? 25 : val;
        this.targetDurationSeconds = mins * 60;
        if (durInput) durInput.value = mins;
        if (!this.activeSession && this.mode === 'focus') {
          this.remainingSeconds = this.targetDurationSeconds;
          this.renderCountdown();
        }
      };
      deepDurInput.addEventListener('input', updateDeepDuration);
      deepDurInput.addEventListener('change', updateDeepDuration);
    }

    // Dynamic Break Duration Input Listener
    const breakInput = document.getElementById('session-break-duration-input');
    if (breakInput) {
      const updateBreak = () => {
        const val = parseInt(breakInput.value, 10);
        const breakMins = (isNaN(val) || val < 1) ? 5 : val;
        const breakBtnText = document.getElementById('break-btn-text');
        if (breakBtnText) breakBtnText.textContent = `${breakMins}m Break`;
        if (this.mode === 'break' && !this.activeSession && !this.isBreakOverdue) {
          this.remainingSeconds = breakMins * 60;
          this.renderCountdown();
        }
      };
      breakInput.addEventListener('input', updateBreak);
      breakInput.addEventListener('change', updateBreak);
    }
  },

  async loadSubjects(selectedId = null) {
    try {
      const res = await API.get('/sessions/subjects');
      const select = document.getElementById('session-subject-select');
      const plannerSelect = document.getElementById('plan-subject-select');
      if (res.subjects) {
        let optionsHtml = '<option value="">General Study (No Subject)</option>';
        res.subjects.forEach(s => {
          optionsHtml += `<option value="${s.id}">${s.name}</option>`;
        });
        if (select) select.innerHTML = optionsHtml;
        if (plannerSelect) plannerSelect.innerHTML = optionsHtml;

        if (selectedId) {
          if (select) select.value = selectedId;
          if (plannerSelect) plannerSelect.value = selectedId;
        }
      }
    } catch (e) {}
  },

  openAddSubjectModal() {
    const modal = document.getElementById('add-subject-modal');
    if (modal) {
      document.getElementById('new-subject-name').value = '';
      document.getElementById('new-subject-desc').value = '';
      modal.classList.add('active');
    }
  },

  async handleSaveSubject(e) {
    e.preventDefault();
    const nameInput = document.getElementById('new-subject-name');
    const descInput = document.getElementById('new-subject-desc');
    const colorRadio = document.querySelector('input[name="subj-color"]:checked');

    const name = (nameInput?.value || '').trim();
    const desc = (descInput?.value || '').trim();
    const color = colorRadio ? colorRadio.value : '#4f46e5';

    if (!name) {
      App.toast('Subject name is required.', 'warning');
      return;
    }

    try {
      const res = await API.post('/sessions/subjects', {
        name,
        color,
        description: desc
      });

      const modal = document.getElementById('add-subject-modal');
      if (modal) modal.classList.remove('active');

      App.toast(`Subject "${name}" created successfully!`, 'success');
      await this.loadSubjects(res.subject ? res.subject.id : null);
    } catch (err) {
      App.toast(err.message, 'danger');
    }
  },

  async loadTasks() {
    try {
      const res = await API.get('/sessions/tasks');
      const select = document.getElementById('session-task-select');
      if (select && res.tasks) {
        select.innerHTML = '<option value="">No specific task</option>';
        res.tasks.filter(t => !t.is_completed).forEach(t => {
          select.innerHTML += `<option value="${t.id}">${t.title}</option>`;
        });
      }
    } catch (e) {}
  },

  async checkActiveSession() {
    try {
      const res = await API.get('/sessions/active');
      if (res.active && res.session) {
        this.activeSession = res.session;
        this.elapsedStudySeconds = res.session.actual_duration_seconds;
        this.targetDurationSeconds = res.session.target_duration_minutes * 60;
        this.remainingSeconds = Math.max(0, this.targetDurationSeconds - this.elapsedStudySeconds);
        this.isPaused = (res.session.status === 'paused');
        this.mode = 'focus';
        this.isBreakOverdue = false;
        const isDeepOverlay = document.getElementById('deep-focus-overlay')?.classList.contains('active') || false;
        this.isDeepFocusRunning = isDeepOverlay;
        this.updateUIState(true);
        if (!this.isPaused) {
          this.startTimerTicker();
        }
      } else {
        this.updateUIState(false);
      }
    } catch (e) {
      this.updateUIState(false);
    }
  },

  async startSession() {
    const isDeepOverlay = document.getElementById('deep-focus-overlay')?.classList.contains('active') || false;

    // Request browser notification permission & unlock audio context synchronously inside user click
    if (window.MonitoringManager) {
      if (typeof window.MonitoringManager.requestNotificationPermission === 'function') {
        window.MonitoringManager.requestNotificationPermission();
      }
      try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (AudioCtx && !window.MonitoringManager.audioContext) {
          window.MonitoringManager.audioContext = new AudioCtx();
        }
        if (window.MonitoringManager.audioContext && window.MonitoringManager.audioContext.state === 'suspended') {
          window.MonitoringManager.audioContext.resume().catch(() => {});
        }
      } catch (e) {}
    }

    // Must call requestFullscreen synchronously inside user click gesture (before any await)
    if (isDeepOverlay && document.documentElement.requestFullscreen && !document.fullscreenElement) {
      document.documentElement.requestFullscreen().catch(() => {});
    }

    const subjectId = document.getElementById('session-subject-select')?.value || null;
    const taskId = document.getElementById('session-task-select')?.value || null;
    
    let targetMins = 25;
    if (isDeepOverlay) {
      const deepDurInput = document.getElementById('deep-duration-input');
      targetMins = deepDurInput ? (parseInt(deepDurInput.value, 10) || 25) : 25;
    } else {
      const durationInput = document.getElementById('session-duration-input');
      targetMins = durationInput ? (parseInt(durationInput.value, 10) || 25) : 25;
    }

    try {
      const res = await API.post('/sessions/start', {
        subject_id: subjectId ? parseInt(subjectId, 10) : null,
        task_id: taskId ? parseInt(taskId, 10) : null,
        session_type: isDeepOverlay ? 'deep_focus' : 'pomodoro',
        target_duration_minutes: targetMins
      });

      this.activeSession = res.session;
      this.mode = 'focus';
      this.isBreakOverdue = false;
      this.breakOvertimeSeconds = 0;
      this.awayFromWebsiteSeconds = 0;
      this.targetDurationSeconds = targetMins * 60;
      this.remainingSeconds = this.targetDurationSeconds;
      this.elapsedStudySeconds = 0;
      this.isPaused = false;
      this.isDeepFocusRunning = isDeepOverlay;

      const completedBanner = document.getElementById('deep-completed-banner');
      if (completedBanner) completedBanner.style.display = 'none';

      this.hideOvertimeBanner();
      this.updateUIState(true);
      this.startTimerTicker();

      App.toast(isDeepOverlay 
        ? '🔒 Deep Focus Locked: All external apps & websites are blocked until completion.' 
        : 'Study session started. Stay focused!');
    } catch (err) {
      App.toast(err.message, 'danger');
    }
  },

  startTimerTicker() {
    clearInterval(this.timerInterval);
    this.timerInterval = setInterval(() => {
      if (this.isPaused) return;

      if (this.remainingSeconds > 0) {
        this.remainingSeconds--;
        if (this.mode === 'focus') {
          this.elapsedStudySeconds++;
        } else if (this.mode === 'break') {
          if (this.isOutsideWebsite) {
            this.awayFromWebsiteSeconds++;
          }
        }
        this.renderCountdown();
      } else {
        // Timer reached 0
        if (this.mode === 'focus') {
          this.handleFocusTimerComplete();
        } else {
          // Break Overtime Mode
          this.isBreakOverdue = true;
          this.breakOvertimeSeconds++;
          if (this.isOutsideWebsite) {
            this.awayFromWebsiteSeconds++;
          }

          if (this.breakOvertimeSeconds === 1 || this.breakOvertimeSeconds % 10 === 0) {
            if (window.MonitoringManager && typeof window.MonitoringManager.playAlertChime === 'function') {
              window.MonitoringManager.playAlertChime();
            }
          }

          this.renderCountdown();
          this.renderOvertimeBanner();
        }
      }
    }, 1000);
  },

  async togglePause() {
    if (!this.activeSession) return;
    if (this.isDeepFocusRunning) {
      App.toast('🔒 Deep Focus sprint is locked! No pauses allowed.', 'warning');
      return;
    }

    if (this.isPaused) {
      await API.post(`/sessions/${this.activeSession.id}/resume`);
      this.isPaused = false;
      this.setPauseButtonsState(false);
      App.refreshIcons();
    } else {
      await API.post(`/sessions/${this.activeSession.id}/pause`, {
        actual_duration_seconds: this.elapsedStudySeconds
      });
      this.isPaused = true;
      this.setPauseButtonsState(true);
      App.refreshIcons();
    }
  },

  setPauseButtonsState(isPaused) {
    const pauseBtn = document.getElementById('pause-session-btn');
    const text = isPaused ? '<i data-lucide="play"></i> Resume' : '<i data-lucide="pause"></i> Pause';
    if (pauseBtn) pauseBtn.innerHTML = text;
  },

  handleFocusTimerComplete() {
    clearInterval(this.timerInterval);
    if (window.MonitoringManager && typeof window.MonitoringManager.playAlertChime === 'function') {
      window.MonitoringManager.playAlertChime();
    }

    if (this.isDeepFocusRunning) {
      // Deep focus sprint successfully completed!
      this.isDeepFocusRunning = false;
      if (document.fullscreenElement && document.exitFullscreen) {
        document.exitFullscreen().catch(() => {});
      }
      App.toast('🎉 Deep Focus sprint completed! You stayed focused until the end.', 'success');

      // Auto-save the completed session
      if (this.activeSession) {
        API.post(`/sessions/${this.activeSession.id}/end`, {
          actual_duration_seconds: this.elapsedStudySeconds,
          notes: 'Completed full Deep Focus sprint.',
          self_reported_focus: 5,
          mark_task_completed: true
        }).catch(() => {});
        this.activeSession = null;
      }

      this.updateUIState(false);

      const completedBanner = document.getElementById('deep-completed-banner');
      if (completedBanner) completedBanner.style.display = 'block';

      const desc = document.getElementById('deep-focus-desc');
      if (desc) desc.textContent = 'Sprint completed successfully! You may now exit Deep Focus.';
      return;
    }

    // Normal session: start restorative break
    App.toast('Focus sprint complete! Time for a restorative break.', 'success');
    this.startBreak();
  },

  startBreak(breakMinutes = null) {
    if (breakMinutes === null) {
      const breakInput = document.getElementById('session-break-duration-input');
      breakMinutes = breakInput ? (parseInt(breakInput.value, 10) || 5) : 5;
    }

    this.mode = 'break';
    this.isBreakOverdue = false;
    this.breakOvertimeSeconds = 0;
    this.awayFromWebsiteSeconds = 0;
    this.remainingSeconds = breakMinutes * 60;

    const modeBadge = document.getElementById('session-mode-badge');
    if (modeBadge) {
      modeBadge.textContent = 'Smart Break';
      modeBadge.className = 'badge badge-warning';
    }

    this.hideOvertimeBanner();
    this.renderCountdown();
    this.startTimerTicker();
    App.toast(`Starting ${breakMinutes}-minute restorative break.`);
  },

  renderOvertimeBanner() {
    const banner = document.getElementById('break-overtime-banner');
    const text = document.getElementById('break-overtime-text');
    if (banner && text) {
      banner.style.display = 'block';
      const otMins = Math.floor(this.breakOvertimeSeconds / 60);
      const otSecs = this.breakOvertimeSeconds % 60;
      const awayMins = Math.floor(this.awayFromWebsiteSeconds / 60);
      const awaySecs = this.awayFromWebsiteSeconds % 60;
      text.textContent = `⚠️ Break Expired! Overtime: ${otMins}m ${otSecs}s | Time spent outside website: ${awayMins}m ${awaySecs}s.`;
    }

    const modeBadge = document.getElementById('session-mode-badge');
    if (modeBadge) {
      modeBadge.textContent = `Break Overdue (+${Math.floor(this.breakOvertimeSeconds / 60)}m)`;
      modeBadge.className = 'badge badge-danger';
    }
  },

  hideOvertimeBanner() {
    const banner = document.getElementById('break-overtime-banner');
    if (banner) banner.style.display = 'none';

    const modeBadge = document.getElementById('session-mode-badge');
    if (modeBadge) {
      if (this.mode === 'focus') {
        modeBadge.textContent = 'Focus Sprint';
        modeBadge.className = 'badge badge-success';
      } else {
        modeBadge.textContent = 'Smart Break';
        modeBadge.className = 'badge badge-warning';
      }
    }
  },

  openEndSessionModal() {
    if (this.isDeepFocusRunning) {
      App.toast('🔒 Deep Focus sprint is locked! No early exit allowed.', 'warning');
      return;
    }
    const modal = document.getElementById('end-session-modal');
    if (modal) modal.classList.add('active');
  },

  async confirmEndSession() {
    if (!this.activeSession) return;

    const notes = document.getElementById('session-end-notes')?.value || '';
    const ratingSelect = document.getElementById('session-focus-rating');
    const focusRating = ratingSelect ? parseInt(ratingSelect.value, 10) : 4;
    const markComplete = document.getElementById('mark-task-done-check')?.checked || false;

    try {
      await API.post(`/sessions/${this.activeSession.id}/end`, {
        actual_duration_seconds: this.elapsedStudySeconds,
        notes,
        self_reported_focus: focusRating,
        mark_task_completed: markComplete
      });

      clearInterval(this.timerInterval);
      this.activeSession = null;
      this.isPaused = false;
      this.mode = 'focus';
      this.isBreakOverdue = false;
      this.breakOvertimeSeconds = 0;
      this.awayFromWebsiteSeconds = 0;
      this.isDeepFocusRunning = false;

      const durationInput = document.getElementById('session-duration-input');
      const targetMins = durationInput ? (parseInt(durationInput.value, 10) || 25) : 25;
      this.targetDurationSeconds = targetMins * 60;
      this.remainingSeconds = this.targetDurationSeconds;

      this.hideOvertimeBanner();
      this.renderCountdown();
      this.updateUIState(false);
      
      const modal = document.getElementById('end-session-modal');
      if (modal) modal.classList.remove('active');

      App.toast('Study session recorded. Well done!', 'success');
      Dashboard.load();
      this.loadHistory();
    } catch (err) {
      App.toast(err.message, 'danger');
    }
  },

  renderCountdown() {
    let formatted = "";
    if (this.isBreakOverdue) {
      const mins = Math.floor(this.breakOvertimeSeconds / 60);
      const secs = this.breakOvertimeSeconds % 60;
      formatted = `+${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
    } else {
      const mins = Math.floor(this.remainingSeconds / 60);
      const secs = this.remainingSeconds % 60;
      formatted = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
    }
    
    const display = document.getElementById('timer-display');
    if (display) {
      display.textContent = formatted;
      display.style.color = this.isBreakOverdue ? 'var(--danger)' : '';
    }

    const deepDisplay = document.getElementById('deep-timer-display');
    if (deepDisplay) {
      deepDisplay.textContent = formatted;
      deepDisplay.style.color = this.isBreakOverdue ? 'var(--danger)' : '';
    }

    document.title = `${formatted} - FocusLearn AI`;
  },

  updateUIState(isRunning) {
    // Normal Session View Controls
    const startBtn = document.getElementById('start-session-btn');
    const pauseBtn = document.getElementById('pause-session-btn');
    const endBtn = document.getElementById('end-session-btn');
    const configCard = document.getElementById('session-config-card');
    const activeCard = document.getElementById('session-active-card');

    // Deep Focus View Controls
    const deepStartBtn = document.getElementById('deep-start-btn');
    const deepPauseBtn = document.getElementById('deep-pause-btn');
    const deepEndBtn = document.getElementById('deep-end-btn');
    const deepExitBtn = document.getElementById('exit-deep-focus-btn');
    const deepDurContainer = document.getElementById('deep-duration-container');
    const deepDesc = document.getElementById('deep-focus-desc');

    if (activeCard) activeCard.style.display = 'block';

    if (isRunning) {
      if (startBtn) startBtn.style.display = 'none';
      if (pauseBtn) pauseBtn.style.display = 'inline-flex';
      if (endBtn) endBtn.style.display = 'inline-flex';
      if (configCard) configCard.style.opacity = '0.6';

      if (this.isDeepFocusRunning) {
        // Deep Focus: Strictly hide start, pause, complete, duration container, and ESC button
        if (deepStartBtn) deepStartBtn.style.display = 'none';
        if (deepPauseBtn) deepPauseBtn.style.display = 'none';
        if (deepEndBtn) deepEndBtn.style.display = 'none';
        if (deepExitBtn) deepExitBtn.style.display = 'none';
        if (deepDurContainer) deepDurContainer.style.display = 'none';
        if (deepDesc) deepDesc.textContent = '🔒 Deep Focus Locked: All other apps & websites are blocked until completion. Stay focused!';
      } else {
        if (deepStartBtn) deepStartBtn.style.display = 'none';
        if (deepPauseBtn) deepPauseBtn.style.display = 'inline-flex';
        if (deepEndBtn) deepEndBtn.style.display = 'inline-flex';
        if (deepExitBtn) deepExitBtn.style.display = 'inline-flex';
      }
    } else {
      if (startBtn) startBtn.style.display = 'inline-flex';
      if (pauseBtn) pauseBtn.style.display = 'none';
      if (endBtn) endBtn.style.display = 'none';
      if (configCard) configCard.style.opacity = '1';

      if (deepStartBtn) deepStartBtn.style.display = 'inline-flex';
      if (deepPauseBtn) deepPauseBtn.style.display = 'none';
      if (deepEndBtn) deepEndBtn.style.display = 'none';
      if (deepExitBtn) deepExitBtn.style.display = 'inline-flex';
      if (deepDurContainer) deepDurContainer.style.display = 'flex';
      if (deepDesc) deepDesc.textContent = 'Strict distraction barrier active. All external apps and websites are blocked until the sprint finishes.';
      document.title = 'FocusLearn AI';
    }
  },

  async loadHistory() {
    try {
      const res = await API.get('/sessions/history');
      const tableBody = document.getElementById('session-history-table-body');
      if (!tableBody) return;

      if (!res.sessions || res.sessions.length === 0) {
        tableBody.innerHTML = `<tr><td colspan="6" class="empty-state">No recorded sessions yet. Start your first session above!</td></tr>`;
        return;
      }

      tableBody.innerHTML = res.sessions.map(s => {
        const dateStr = s.started_at ? new Date(s.started_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }) : '-';
        const durationMin = Math.round(s.actual_duration_seconds / 60);
        return `
          <tr>
            <td>${dateStr}</td>
            <td><span class="badge" style="background-color: ${s.subject_color}1a; color: ${s.subject_color};">${s.subject_name}</span></td>
            <td>${durationMin} min</td>
            <td>${s.distraction_count}</td>
            <td>${s.self_reported_focus ? `${s.self_reported_focus}/5` : 'Unrated'}</td>
            <td><span class="badge ${s.status === 'completed' ? 'badge-success' : 'badge-neutral'}">${s.status}</span></td>
          </tr>
        `;
      }).join('');
    } catch (e) {}
  }
};
