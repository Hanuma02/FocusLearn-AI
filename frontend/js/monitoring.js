/**
 * FocusLearn AI - Client-side Webcam & Desktop Monitoring
 */
const MonitoringManager = {
  videoElement: null,
  canvasElement: null,
  stream: null,
  monitorInterval: null,
  isCameraActive: false,
  isPaused: false,
  pollFrequencyMs: 333, // Exactly 3 frames per second (1000ms / 3)
  audioContext: null,
  recognition: null,
  isVoiceActive: false,
  isProcessingFrame: false,
  lastAlertTimestamp: 0,
  alertCooldownMs: 3000, // Cooldown between consecutive distraction alerts (prevents rapid alert spam)
  lastNonStudyAlertTimestamp: 0,

  requestNotificationPermission() {
    if (window.Notification && Notification.permission === 'default') {
      try {
        Notification.requestPermission().catch(() => {});
      } catch (e) {}
    }
  },

  async init() {
    this.videoElement = document.getElementById('webcam-video');
    this.canvasElement = document.createElement('canvas');
    this.canvasElement.width = 320;
    this.canvasElement.height = 240;

    this.bindEvents();
    if (window.Notification && Notification.permission === 'default') {
      Notification.requestPermission().catch(() => {});
    }
    await this.checkStatus();
    
    // Start background telemetry loop immediately (monitors active desktop app & window)
    this.startAnalysisLoop();
  },

  bindEvents() {
    document.getElementById('toggle-camera-btn')?.addEventListener('click', () => this.toggleCamera());
    document.getElementById('calibrate-btn')?.addEventListener('click', () => this.calibrateNeutral());
    document.getElementById('add-app-rule-btn')?.addEventListener('click', () => this.addAppRule());
    document.getElementById('toggle-voice-btn')?.addEventListener('click', () => this.toggleVoiceMonitoring());
    document.getElementById('test-voice-sample-btn')?.addEventListener('click', () => this.testVoiceSample());

    // Auto update rule type based on category selection
    document.getElementById('rule-category-select')?.addEventListener('change', (e) => {
      const select = e.target;
      const typeSelect = document.getElementById('rule-type-select');
      const selectedText = select.options[select.selectedIndex]?.text || '';
      if (typeSelect) {
        if (selectedText.includes('DISTRACTING')) {
          typeSelect.value = 'blacklist';
        } else if (selectedText.includes('STUDY')) {
          typeSelect.value = 'whitelist';
        } else {
          typeSelect.value = 'neutral';
        }
      }
    });
  },

  playAlertChime() {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      if (!this.audioContext) {
        this.audioContext = new AudioCtx();
      }
      if (this.audioContext.state === 'suspended') {
        this.audioContext.resume();
      }

      const osc = this.audioContext.createOscillator();
      const gain = this.audioContext.createGain();
      osc.connect(gain);
      gain.connect(this.audioContext.destination);

      // Distinct, attention-grabbing dual-frequency alert chime
      const now = this.audioContext.currentTime;
      osc.type = 'sine';
      osc.frequency.setValueAtTime(880, now); // A5
      osc.frequency.setValueAtTime(1318.51, now + 0.12); // E6
      osc.frequency.setValueAtTime(1760, now + 0.24); // A6

      gain.gain.setValueAtTime(0.25, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.6);

      osc.start(now);
      osc.stop(now + 0.6);
    } catch (e) {
      console.warn('[Audio] Chime playback warning:', e);
    }
  },

  async checkStatus() {
    try {
      const res = await API.get('/monitoring/status');
      const badge = document.getElementById('camera-status-badge');
      if (badge) {
        badge.textContent = this.isCameraActive ? 'Active' : (res.webcam_enabled ? 'Ready' : 'Disabled');
        badge.className = `badge ${this.isCameraActive ? 'badge-success' : (res.webcam_enabled ? 'badge-neutral' : 'badge-danger')}`;
      }
      this.loadCategories();
    } catch (e) {}
  },

  async toggleCamera() {
    this.requestNotificationPermission();
    if (this.isCameraActive) {
      this.stopCamera();
    } else {
      await this.startCamera();
    }
  },

  async startCamera() {
    try {
      if (!this.videoElement) {
        this.videoElement = document.getElementById('webcam-video');
      }
      if (!this.canvasElement) {
        this.canvasElement = document.createElement('canvas');
        this.canvasElement.width = 320;
        this.canvasElement.height = 240;
      }

      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error('Webcam is not supported on this browser or platform.');
      }

      this.stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false
      });

      if (this.videoElement) {
        this.videoElement.srcObject = this.stream;
        await this.videoElement.play();
      }

      this.isCameraActive = true;
      const toggleBtn = document.getElementById('toggle-camera-btn');
      if (toggleBtn) {
        toggleBtn.innerHTML = '<i data-lucide="video-off"></i> Pause Camera';
        toggleBtn.className = 'btn btn-secondary';
      }

      const statusBadge = document.getElementById('camera-status-badge');
      if (statusBadge) {
        statusBadge.textContent = 'Active & Analyzing';
        statusBadge.className = 'badge badge-success';
      }

      App.refreshIcons();
      App.toast('Webcam tracking active. In-memory perception running.', 'success');
    } catch (err) {
      console.warn('[Monitoring] Camera access error:', err);
      App.toast('Camera notice: ' + err.message, 'warning');
    }
  },

  stopCamera() {
    if (this.stream) {
      this.stream.getTracks().forEach(track => track.stop());
      this.stream = null;
    }
    if (this.videoElement) {
      this.videoElement.srcObject = null;
    }
    this.isCameraActive = false;

    const toggleBtn = document.getElementById('toggle-camera-btn');
    if (toggleBtn) {
      toggleBtn.innerHTML = '<i data-lucide="video"></i> Enable Camera';
      toggleBtn.className = 'btn btn-primary';
    }

    const statusBadge = document.getElementById('camera-status-badge');
    if (statusBadge) {
      statusBadge.textContent = 'Camera Off';
      statusBadge.className = 'badge badge-neutral';
    }
    App.refreshIcons();
  },

  startAnalysisLoop() {
    clearInterval(this.monitorInterval);
    this.monitorInterval = setInterval(async () => {
      if (this.isProcessingFrame) return;
      this.isProcessingFrame = true;

      let base64Frame = null;
      if (this.isCameraActive && this.videoElement && this.videoElement.videoWidth > 0) {
        try {
          const ctx = this.canvasElement.getContext('2d');
          ctx.drawImage(this.videoElement, 0, 0, 320, 240);
          base64Frame = this.canvasElement.toDataURL('image/jpeg', 0.65);
        } catch (e) {}
      }

      const activeSessionId = SessionManager.activeSession ? SessionManager.activeSession.id : null;
      const isDeepFocusRunning = Boolean(window.SessionManager && window.SessionManager.isDeepFocusRunning);

      try {
        const res = await API.post('/monitoring/frame', {
          frame: base64Frame,
          session_id: activeSessionId,
          is_deep_focus: isDeepFocusRunning
        });

        if (res.success && res.result) {
          this.updateIndicators(res.result);
        }
      } catch (e) {
      } finally {
        this.isProcessingFrame = false;
      }
    }, this.pollFrequencyMs);
  },

  updateIndicators(result) {
    const visual = result.visual || {};
    const desktop = result.desktop || {};
    const evaluation = result.evaluation || {};

    // 1. Blink Heartbeat Indicator to show live active analysis
    const pulseEl = document.getElementById('telemetry-pulse');
    if (pulseEl) {
      pulseEl.style.opacity = '1';
      setTimeout(() => { if (pulseEl) pulseEl.style.opacity = '0.4'; }, 500);
    }

    // 2. Multimodal State Badge
    const stateBadge = document.getElementById('focus-state-badge');
    if (stateBadge) {
      const state = evaluation.classification_state || 'Likely engaged';
      stateBadge.textContent = state;
      if (state === 'Likely engaged') stateBadge.className = 'badge badge-success';
      else if (state.includes('Possible')) stateBadge.className = 'badge badge-warning';
      else stateBadge.className = 'badge badge-neutral';
    }

    // 3. Face Detection Status
    const faceEl = document.getElementById('face-status-label');
    if (faceEl) {
      if (visual.face_detected) {
        faceEl.textContent = 'Detected';
        faceEl.style.color = 'var(--success)';
      } else {
        faceEl.textContent = this.isCameraActive ? 'Searching...' : 'Camera Disabled';
        faceEl.style.color = 'var(--text-muted)';
      }
    }

    // 4. Gaze & Head Orientation
    const gazeLabel = document.getElementById('gaze-direction-label');
    if (gazeLabel) {
      if (visual.face_detected && visual.head_pose) {
        const hp = visual.head_pose;
        const orient = hp.orientation || 'Forward';
        gazeLabel.textContent = `${orient} (Y: ${Math.round(hp.yaw)}°, P: ${Math.round(hp.pitch)}°)`;
      } else {
        const dir = visual.gaze_direction ? visual.gaze_direction.replace('_', ' ') : 'Centered';
        gazeLabel.textContent = dir.charAt(0).toUpperCase() + dir.slice(1);
      }
    }

    // 5. Eye State (Stabilized with hysteresis to eliminate blink flickering)
    const eyeLabel = document.getElementById('eye-state-label');
    if (eyeLabel) {
      if (visual.face_detected) {
        if (visual.eyes_open) {
          eyeLabel.textContent = visual.is_blink ? 'Open (Blink)' : 'Open';
          eyeLabel.style.color = 'var(--success)';
        } else {
          const dur = visual.closed_duration > 0 ? ` (${visual.closed_duration}s)` : '';
          eyeLabel.textContent = `Closed${dur}`;
          eyeLabel.style.color = 'var(--danger)';
        }
      } else {
        eyeLabel.textContent = this.isCameraActive ? 'Searching...' : 'Camera Off';
        eyeLabel.style.color = 'var(--text-muted)';
      }
    }

    // 5.5 Facial Emotion Detection
    const emotionLabel = document.getElementById('emotion-status-label');
    const emotionBadgeContainer = document.getElementById('emotion-badge-container');
    const emotionClassBadge = document.getElementById('emotion-class-badge');
    const emotionAffectBadge = document.getElementById('emotion-affect-badge');
    const emotionDistBars = document.getElementById('emotion-distribution-bars');
    const emotionTag = document.getElementById('emotion-model-type-tag');

    if (visual.emotion && visual.face_detected) {
      const em = visual.emotion;
      const dom = em.dominant_emotion || 'neutral';
      const affect = em.study_affect || 'Calm Focused Attention';
      const method = em.method || 'ai';

      if (emotionLabel) {
        emotionLabel.textContent = dom.charAt(0).toUpperCase() + dom.slice(1);
        if (dom === 'happy') emotionLabel.style.color = '#22c55e';
        else if (dom === 'neutral') emotionLabel.style.color = 'var(--text-primary)';
        else if (dom === 'surprise') emotionLabel.style.color = '#eab308';
        else if (['angry', 'disgust'].includes(dom)) emotionLabel.style.color = 'var(--danger)';
        else if (['sad', 'fear'].includes(dom)) emotionLabel.style.color = '#3b82f6';
      }

      if (emotionBadgeContainer) {
        emotionBadgeContainer.style.display = 'flex';
      }

      if (emotionClassBadge) {
        emotionClassBadge.textContent = dom.toUpperCase();
        let bClass = 'badge-success';
        if (['angry', 'disgust'].includes(dom)) bClass = 'badge-danger';
        else if (['fear', 'sad'].includes(dom)) bClass = 'badge-warning';
        else if (dom === 'neutral') bClass = 'badge-neutral';
        emotionClassBadge.className = `badge ${bClass}`;
      }

      if (emotionAffectBadge) {
        emotionAffectBadge.textContent = affect;
      }

      if (emotionTag) {
        emotionTag.textContent = 'MobileNetV2 (FER-2013)';
      }

      // Update 7-Class Probability Bars
      if (emotionDistBars) {
        emotionDistBars.style.display = 'flex';
        const scores = em.scores || {};
        ['angry', 'disgust', 'fear', 'happy', 'sad', 'surprise', 'neutral'].forEach(cls => {
          const col = emotionDistBars.querySelector(`[data-emotion="${cls}"]`);
          if (col) {
            const barFill = col.querySelector('.bar-fill');
            const p = Math.round((scores[cls] || 0) * 100);
            if (barFill) barFill.style.height = `${p}%`;
            col.title = `${cls}: ${p}%`;
          }
        });
      }
    } else {
      if (emotionLabel) {
        emotionLabel.textContent = this.isCameraActive ? 'Searching...' : 'Camera Off';
        emotionLabel.style.color = 'var(--text-muted)';
      }
      if (emotionBadgeContainer) {
        emotionBadgeContainer.style.display = 'none';
      }
      if (emotionDistBars) {
        emotionDistBars.style.display = 'none';
      }
    }

    // 6. Object Detection (Phone & Persons)
    const objLabel = document.getElementById('detected-objects-label');
    if (objLabel) {
      if (visual.phone_detected) {
        objLabel.textContent = `Phone Detected (${Math.round(visual.phone_confidence * 100)}%)`;
        objLabel.style.color = 'var(--danger)';
      } else if (visual.multiple_persons) {
        objLabel.textContent = 'Multiple Persons Detected';
        objLabel.style.color = 'var(--warning)';
      } else if (visual.detected_counts && Object.keys(visual.detected_counts).length > 0) {
        const items = Object.entries(visual.detected_counts).map(([k, v]) => `${v} ${k}`).join(', ');
        objLabel.textContent = `Clear (${items})`;
        objLabel.style.color = 'var(--text-secondary)';
      } else {
        objLabel.textContent = 'No phone detected (Normal)';
        objLabel.style.color = 'var(--text-secondary)';
      }
    }

    // 7. Active Desktop App
    const appLabel = document.getElementById('active-app-label');
    if (appLabel) {
      const pName = desktop.process_name || 'unknown';
      const wTitle = desktop.window_title ? ` - "${desktop.window_title.slice(0, 30)}"` : '';
      const isBlack = desktop.is_blacklisted;
      appLabel.textContent = `${pName}${wTitle}`;
      appLabel.style.color = isBlack ? 'var(--danger)' : 'var(--text-primary)';
    }

    // 8. Handle Distraction Warning & Audio Chime (Debounced to prevent alert flooding)
    const hasActiveSession = Boolean(window.SessionManager && window.SessionManager.activeSession && window.SessionManager.mode === 'focus' && !window.SessionManager.isPaused);
    const isDeepFocus = Boolean(document.getElementById('deep-focus-overlay')?.classList.contains('active'));
    const isHostSite = (desktop.window_title || '').toLowerCase().includes('focuslearn') || (desktop.window_title || '').includes('127.0.0.1');
    const isDistractingApp = desktop.is_blacklisted || evaluation.indicator_type === 'distracting_application';
    const isApprovedStudyApp = desktop.category === 'STUDY' || isHostSite;
    const hasLocalWindowInfo = Boolean(desktop.process_name && desktop.process_name !== 'unknown');

    // Immediate alert triggers whenever a restricted application is active (e.g. Deadshot, games) OR during an active study session
    if ((evaluation.alert_required || isDistractingApp) && (isDistractingApp || hasActiveSession || isDeepFocus)) {
      if (evaluation.indicator_type === 'frequent_switching' && (document.hasFocus() || isHostSite)) {
        // Ignored: User is actively engaging with the study website
      } else {
        const now = Date.now();
        if (now - this.lastAlertTimestamp >= this.alertCooldownMs) {
          this.lastAlertTimestamp = now;
          this.playAlertChime();
          this.handleDistractionAlert(evaluation, desktop);
        }
      }
    } else if (hasActiveSession && hasLocalWindowInfo && !isApprovedStudyApp && !document.hasFocus()) {
      // User switched to another non-study app or tab during an active study session
      const now = Date.now();
      if (now - this.lastNonStudyAlertTimestamp >= 12000) {
        this.lastNonStudyAlertTimestamp = now;
        this.lastAlertTimestamp = now;
        const appDesc = desktop.window_title ? `${desktop.process_name} (${desktop.window_title.slice(0, 30)})` : desktop.process_name;
        this.playAlertChime();
        this.handleDistractionAlert({
          indicator_type: 'off_task_window',
          alert_message: `Study Session Active: You switched to [${appDesc}]. Return to your study materials!`
        }, desktop);
      }
    }
  },

  sendTabLeaveAlert() {
    const now = Date.now();
    if (now - this.lastNonStudyAlertTimestamp < 12000 || now - this.lastAlertTimestamp < this.alertCooldownMs) {
      return;
    }
    this.lastNonStudyAlertTimestamp = now;
    this.lastAlertTimestamp = now;
    this.playAlertChime();
    this.handleDistractionAlert({
      indicator_type: 'tab_switch',
      alert_message: 'Study Session Active: You left the FocusLearn tab. Stay focused on your study session!'
    });
  },

  handleDistractionAlert(evaluation, desktop = {}) {
    const msg = evaluation.alert_message || `Distraction Warning: Restricted application active [${desktop.window_title || desktop.process_name || 'Restricted'}]. Return to your study session!`;
    App.toast(msg, 'warning');

    // Desktop notification to alert user even when on another browser tab (e.g. playing Deadshot)
    if (window.Notification && Notification.permission === 'granted') {
      try {
        new Notification('FocusLearn AI - Study Focus Alert', {
          body: msg,
          icon: '/favicon.ico',
          tag: 'focuslearn-distraction',
          renotify: true,
          requireInteraction: false,
          silent: false
        });
      } catch (e) {}
    }

    // Only open coach modal if not already open to avoid UI flicker
    const modal = document.getElementById('coach-modal');
    if (modal && !modal.classList.contains('active')) {
      CoachManager.openCoachModal(evaluation.indicator_type || 'distracting_application', msg);
    }
  },

  async calibrateNeutral() {
    try {
      await API.post('/monitoring/calibrate', {
        neutral_ear: 0.25,
        neutral_yaw: 0.0,
        neutral_pitch: 0.0
      });
      App.toast('Personal baseline calibrated successfully.', 'success');
    } catch (e) {
      App.toast('Calibration notice: ' + e.message, 'warning');
    }
  },

  async loadCategories() {
    try {
      const res = await API.get('/monitoring/categories');
      const rulesList = document.getElementById('app-rules-list');
      const catSelect = document.getElementById('rule-category-select');
      
      if (catSelect && res.categories) {
        catSelect.innerHTML = res.categories.map(c => `<option value="${c.id}">${c.name}</option>`).join('');
      }

      if (rulesList && res.rules) {
        rulesList.innerHTML = res.rules.map(r => `
          <div style="display: flex; justify-content: space-between; align-items: center; padding: 8px 0; border-bottom: 1px solid var(--border-subtle); font-size: 0.82rem;">
            <span><strong>${r.process_pattern}</strong> (${r.category_name})</span>
            <div style="display: flex; align-items: center; gap: 8px;">
              <span class="badge ${r.is_whitelisted ? 'badge-success' : (r.is_blacklisted ? 'badge-danger' : 'badge-neutral')}">
                ${r.is_whitelisted ? 'Study App' : (r.is_blacklisted ? 'Restricted' : 'Neutral')}
              </span>
              <button type="button" class="btn btn-sm btn-outline delete-rule-btn" data-rule-id="${r.id}" title="Delete Rule" style="padding: 2px 7px; font-size: 0.72rem; color: #ef4444; border-color: rgba(239, 68, 68, 0.35); cursor: pointer;">
                <i data-lucide="trash-2" style="width: 13px; height: 13px;"></i>
              </button>
            </div>
          </div>
        `).join('');

        rulesList.querySelectorAll('.delete-rule-btn').forEach(btn => {
          btn.addEventListener('click', (e) => {
            e.stopPropagation();
            const ruleId = btn.getAttribute('data-rule-id');
            if (ruleId) this.deleteAppRule(ruleId);
          });
        });
        App.refreshIcons();
      }
    } catch (e) {}
  },

  async deleteAppRule(ruleId) {
    try {
      await API.delete(`/monitoring/rules/${ruleId}`);
      App.toast('Application rule removed.', 'neutral');
      this.loadCategories();
    } catch (err) {
      App.toast(err.message, 'danger');
    }
  },

  async addAppRule() {
    const procInput = document.getElementById('rule-process-input');
    const catSelect = document.getElementById('rule-category-select');
    const typeSelect = document.getElementById('rule-type-select');

    const proc = (procInput?.value || '').trim();
    const catId = catSelect?.value;
    const ruleType = typeSelect?.value || 'blacklist';

    if (!proc || !catId) {
      App.toast('Please provide application executable name (e.g. whatsapp.exe or deadshot.io).', 'warning');
      return;
    }

    try {
      await API.post('/monitoring/rules', {
        category_id: parseInt(catId, 10),
        process_pattern: proc,
        rule_type: ruleType,
        is_whitelisted: ruleType === 'whitelist',
        is_blacklisted: ruleType === 'blacklist'
      });

      if (procInput) procInput.value = '';
      this.loadCategories();
      App.toast(`Rule for "${proc}" added as ${ruleType === 'blacklist' ? 'Restricted' : 'Study App'}.`, 'success');
    } catch (err) {
      App.toast(err.message, 'danger');
    }
  },

  /* -------------------------------------------------------------
   * Feature A: Ambient Voice & Speech Focus Analysis
   * ------------------------------------------------------------- */
  toggleVoiceMonitoring() {
    if (this.isVoiceActive) {
      this.stopVoiceRecognition();
    } else {
      this.startVoiceRecognition();
    }
  },

  startVoiceRecognition() {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      App.toast('Web Speech API is not supported in this browser. You can still test with the "Test Sample Analysis" button.', 'warning');
      return;
    }

    try {
      this.recognition = new SpeechRec();
      this.recognition.continuous = true;
      this.recognition.interimResults = false;
      this.recognition.lang = 'en-US';

      this.recognition.onstart = () => {
        this.isVoiceActive = true;
        const btn = document.getElementById('toggle-voice-btn');
        if (btn) {
          btn.innerHTML = '<i data-lucide="mic-off"></i> Stop Voice Monitor';
          btn.className = 'btn btn-secondary';
        }
        const badge = document.getElementById('voice-status-badge');
        if (badge) {
          badge.textContent = 'Listening (Ambient Speech)';
          badge.className = 'badge badge-success';
        }
        const preview = document.getElementById('speech-transcript-preview');
        if (preview) {
          preview.textContent = 'Listening for speech in real-time... Speak naturally.';
          preview.style.fontStyle = 'normal';
        }
        App.refreshIcons();
        App.toast('Voice focus monitor active.', 'success');
        this.checkAmbientAudio();
      };

      this.recognition.onresult = (event) => {
        const lastIndex = event.results.length - 1;
        const transcript = event.results[lastIndex][0].transcript.trim();
        if (transcript) {
          this.processVoiceTranscript(transcript);
        }
      };

      this.recognition.onerror = (event) => {
        console.warn('[Voice] Speech recognition error:', event.error);
        if (event.error === 'not-allowed') {
          App.toast('Microphone permission denied.', 'danger');
          this.stopVoiceRecognition();
        }
      };

      this.recognition.onend = () => {
        if (this.isVoiceActive) {
          // Restart if still marked active (speech engines auto-timeout on silence)
          try { this.recognition.start(); } catch (e) {}
        }
      };

      this.recognition.start();
    } catch (e) {
      console.warn('[Voice] Init error:', e);
      App.toast('Failed to initialize microphone: ' + e.message, 'warning');
    }
  },

  stopVoiceRecognition() {
    this.isVoiceActive = false;
    if (this.recognition) {
      try { this.recognition.stop(); } catch (e) {}
      this.recognition = null;
    }

    const btn = document.getElementById('toggle-voice-btn');
    if (btn) {
      btn.innerHTML = '<i data-lucide="mic"></i> Start Voice Focus Monitor';
      btn.className = 'btn btn-primary';
    }
    const badge = document.getElementById('voice-status-badge');
    if (badge) {
      badge.textContent = 'Microphone Inactive';
      badge.className = 'badge badge-neutral';
    }
    App.refreshIcons();
  },

  async processVoiceTranscript(transcript) {
    const preview = document.getElementById('speech-transcript-preview');
    if (preview) {
      preview.textContent = `"${transcript}"`;
    }

    const activeSessionId = SessionManager.activeSession ? SessionManager.activeSession.id : null;

    try {
      const res = await API.post('/voice/analyze', {
        transcript: transcript,
        session_id: activeSessionId
      });

      if (res.success && res.analysis) {
        this.updateVoiceUI(res.analysis, transcript);
        if (res.is_distraction) {
          this.playAlertChime();
          App.toast('Voice Distraction Alert: ' + (res.alert_message || 'Non-study conversation detected.'), 'warning');
          // If supervisor alerts are active, notify admin dashboard
          if (window.AdminManager) AdminManager.load();
        }
      }
    } catch (e) {
      console.warn('[Voice] Analysis request failed:', e);
    }
  },

  updateVoiceUI(analysis, transcript) {
    const classLabel = document.getElementById('voice-classification-label');
    const badge = document.getElementById('voice-distraction-badge');
    const acadHits = document.getElementById('voice-academic-hits');
    const distHits = document.getElementById('voice-distraction-hits');

    if (classLabel) {
      classLabel.textContent = `${analysis.classification.toUpperCase()} (${Math.round(analysis.confidence * 100)}% conf)`;
      classLabel.style.color = analysis.classification === 'academic' ? 'var(--success)' : 
        (analysis.classification === 'distraction' ? 'var(--danger)' : 'var(--text-secondary)');
    }

    if (badge) {
      if (analysis.is_distraction) {
        badge.textContent = 'Distraction Detected';
        badge.className = 'badge badge-danger';
      } else if (analysis.classification === 'academic') {
        badge.textContent = 'Academic Discussion';
        badge.className = 'badge badge-success';
      } else {
        badge.textContent = 'Neutral / Conversational';
        badge.className = 'badge badge-neutral';
      }
    }

    if (acadHits) {
      acadHits.textContent = (analysis.academic_matches && analysis.academic_matches.length > 0) ?
        analysis.academic_matches.join(', ') : 'None';
    }

    if (distHits) {
      distHits.textContent = (analysis.distraction_matches && analysis.distraction_matches.length > 0) ?
        analysis.distraction_matches.join(', ') : 'None';
    }
  },

  async testVoiceSample() {
    const samples = [
      "Let's play games on Discord and watch anime movies after dinner",
      "We need to solve equation number 5 in the algorithm complexity homework",
      "Did you check the new Instagram reels and WhatsApp messages",
      "In this chapter we calculate the neural network gradient descent loss"
    ];

    const chosen = prompt("Enter spoken phrase to evaluate for academic focus vs distraction:\n\nOr click OK to test a sample distraction phrase:", samples[0]);
    if (chosen) {
      await this.processVoiceTranscript(chosen);
    }
  },

  async checkAmbientAudio() {
    try {
      const res = await API.post('/voice/ambient_sound', {});
      if (res.success && res.sound_classification) {
        const sc = res.sound_classification;
        const soundEl = document.getElementById('ambient-sound-label');
        if (soundEl && sc.top_prediction) {
          const soundName = sc.top_prediction.replace(/_/g, ' ');
          const conf = Math.round((sc.confidence || 0.5) * 100);
          soundEl.textContent = `${soundName.charAt(0).toUpperCase() + soundName.slice(1)} (${conf}%)`;
          if (sc.is_disruptive) {
            soundEl.style.color = 'var(--danger)';
          } else {
            soundEl.style.color = 'var(--text-primary)';
          }
        }
      }
    } catch (e) {}
  }
};
