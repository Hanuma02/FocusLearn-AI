/**
 * FocusLearn AI - Core App Controller & Navigation Router
 */
const App = {
  currentView: 'overview',

  async init() {
    this.initTheme();
    this.bindGlobalEvents();
    if (window.AdminManager) AdminManager.init();
    this.checkAuth();
  },

  initTheme() {
    const savedTheme = localStorage.getItem('focuslearn_theme') || 'light';
    document.documentElement.setAttribute('data-theme', savedTheme);
  },

  toggleTheme() {
    const current = document.documentElement.getAttribute('data-theme') || 'light';
    const next = current === 'light' ? 'dark' : 'light';
    document.documentElement.setAttribute('data-theme', next);
    localStorage.setItem('focuslearn_theme', next);
    this.toast(`Switched to ${next} mode`);
    // Re-render charts
    if (this.currentView === 'overview') Dashboard.load();
    if (this.currentView === 'analytics') AnalyticsManager.loadAnalytics();
  },

  bindGlobalEvents() {
    // Navigation items
    document.querySelectorAll('.nav-item').forEach(item => {
      item.addEventListener('click', (e) => {
        e.preventDefault();
        const targetView = item.getAttribute('data-view');
        if (targetView) this.navigate(targetView);
      });
    });

    // Theme toggle button
    document.getElementById('theme-toggle-btn')?.addEventListener('click', () => this.toggleTheme());

    // Deep focus toggle button
    document.getElementById('launch-deep-focus-btn')?.addEventListener('click', () => this.enterDeepFocus());
    document.getElementById('exit-deep-focus-btn')?.addEventListener('click', () => this.exitDeepFocus());

    // Deep focus one-time permission modal
    document.getElementById('grant-deep-focus-perm-btn')?.addEventListener('click', () => {
      localStorage.setItem('focuslearn_deep_focus_permission', 'granted');
      document.getElementById('deep-focus-permission-modal')?.classList.remove('active');
      this._openDeepFocusOverlay();
    });
    document.getElementById('deny-deep-focus-perm-btn')?.addEventListener('click', () => {
      document.getElementById('deep-focus-permission-modal')?.classList.remove('active');
    });

    // Fullscreen re-lock guard if user exits fullscreen during locked sprint
    document.addEventListener('fullscreenchange', () => {
      const relockBanner = document.getElementById('deep-fullscreen-relock-banner');
      if (window.SessionManager && window.SessionManager.isDeepFocusRunning && !document.fullscreenElement) {
        if (relockBanner) relockBanner.style.display = 'block';
        this.toast('🔒 Fullscreen exited — click anywhere to re-lock Fullscreen.', 'warning');
      } else {
        if (relockBanner) relockBanner.style.display = 'none';
      }
    });

    document.getElementById('deep-focus-overlay')?.addEventListener('click', () => {
      if (window.SessionManager && window.SessionManager.isDeepFocusRunning && !document.fullscreenElement) {
        if (document.documentElement.requestFullscreen) {
          document.documentElement.requestFullscreen().catch(() => {});
        }
      }
    });

    // Auth forms
    document.getElementById('login-form')?.addEventListener('submit', (e) => this.handleLogin(e));
    document.getElementById('register-form')?.addEventListener('submit', (e) => this.handleRegister(e));
    document.getElementById('switch-to-register')?.addEventListener('click', () => this.toggleAuthTab('register'));
    document.getElementById('switch-to-login')?.addEventListener('click', () => this.toggleAuthTab('login'));
    document.getElementById('demo-login-btn')?.addEventListener('click', () => this.handleDemoLogin());
    document.getElementById('logout-btn')?.addEventListener('click', () => this.handleLogout());

    // Listen for auth expired event
    window.addEventListener('auth:expired', () => {
      this.toast('Session expired. Please log in.', 'warning');
      this.showAuthModal();
    });

    // Native Electron emergency exit listener
    if (window.electronAPI) {
      window.electronAPI.onEmergencyExit(() => this.exitDeepFocus());
    }

    // Keyboard ESC for Deep Focus exit (strictly blocked once sprint starts!)
    window.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        const overlay = document.getElementById('deep-focus-overlay');
        if (overlay && overlay.classList.contains('active')) {
          if (window.SessionManager && window.SessionManager.isDeepFocusRunning) {
            e.preventDefault();
            this.toast('🔒 Deep Focus sprint is locked! Run completely until the timer finishes.', 'warning');
            return;
          }
          this.exitDeepFocus();
        }
      }
    });
  },

  async checkAuth() {
    const token = API.getToken();
    if (!token) {
      this.showAuthModal();
      return;
    }

    try {
      const res = await API.get('/profile');
      if (res.success && res.user) {
        this.onAuthenticated(res.user);
      } else {
        this.showAuthModal();
      }
    } catch {
      this.showAuthModal();
    }
  },

  onAuthenticated(user) {
    API.setUser(user);
    this.hideAuthModal();

    // Update user profile displays
    const nameEl = document.getElementById('sidebar-user-name');
    const avatarEl = document.getElementById('sidebar-user-avatar');
    if (nameEl) nameEl.textContent = user.full_name || user.username;
    if (avatarEl) avatarEl.textContent = (user.full_name || user.username).charAt(0).toUpperCase();

    // Initialize all modules
    Dashboard.load();
    SessionManager.init();
    MonitoringManager.init();
    CoachManager.init();
    PlannerManager.init();
    AnalyticsManager.init();
    JournalManager.init();
    AchievementsManager.init();
    SettingsManager.init();

    this.refreshIcons();
  },

  showAuthModal() {
    const modal = document.getElementById('auth-modal');
    if (modal) modal.classList.add('active');
  },

  hideAuthModal() {
    const modal = document.getElementById('auth-modal');
    if (modal) modal.classList.remove('active');
  },

  toggleAuthTab(tab) {
    const loginCard = document.getElementById('login-card-section');
    const registerCard = document.getElementById('register-card-section');
    if (tab === 'register') {
      loginCard.style.display = 'none';
      registerCard.style.display = 'block';
    } else {
      loginCard.style.display = 'block';
      registerCard.style.display = 'none';
    }
  },

  async handleLogin(e) {
    e.preventDefault();
    const ident = document.getElementById('login-identity').value;
    const pass = document.getElementById('login-password').value;

    try {
      const res = await API.post('/login', { email_or_username: ident, password: pass });
      API.setToken(res.token);
      this.onAuthenticated(res.user);
      this.toast('Welcome back to FocusLearn AI!', 'success');
    } catch (err) {
      this.toast(err.message, 'danger');
    }
  },

  async handleRegister(e) {
    e.preventDefault();
    const name = document.getElementById('reg-name').value;
    const email = document.getElementById('reg-email').value;
    const user = document.getElementById('reg-username').value;
    const pass = document.getElementById('reg-password').value;

    try {
      const res = await API.post('/register', { full_name: name, email, username: user, password: pass });
      API.setToken(res.token);
      this.onAuthenticated(res.user);
      this.toast('Account created successfully!', 'success');
    } catch (err) {
      this.toast(err.message, 'danger');
    }
  },

  async handleDemoLogin() {
    try {
      // Auto register or login default demo student
      const res = await API.post('/login', { email_or_username: 'student@focuslearn.ai', password: 'password123' })
        .catch(async () => {
          return await API.post('/register', {
            full_name: 'Alex Mercer',
            email: 'student@focuslearn.ai',
            username: 'alexmercer',
            password: 'password123'
          });
        });

      API.setToken(res.token);
      this.onAuthenticated(res.user);
      this.toast('Logged in as Demo Student', 'success');
    } catch (err) {
      this.toast(err.message, 'danger');
    }
  },

  async handleLogout() {
    try {
      await API.post('/logout');
    } catch {}
    API.setToken(null);
    API.setUser(null);
    window.location.reload();
  },

  navigate(viewId) {
    // Hide current view, show new view
    document.querySelectorAll('.app-view').forEach(v => v.classList.remove('active'));
    document.querySelectorAll('.nav-item').forEach(i => i.classList.remove('active'));

    const targetView = document.getElementById(`view-${viewId}`);
    const targetNav = document.querySelector(`.nav-item[data-view="${viewId}"]`);

    if (targetView) targetView.classList.add('active');
    if (targetNav) targetNav.classList.add('active');

    this.currentView = viewId;

    // Update top bar title
    const titleEl = document.getElementById('top-bar-title');
    if (titleEl && targetNav) {
      const text = targetNav.querySelector('span')?.textContent || 'FocusLearn AI';
      titleEl.textContent = text;
    }

    // Refresh view specific components
    if (viewId === 'overview') Dashboard.load();
    if (viewId === 'sessions') SessionManager.loadHistory();
    if (viewId === 'monitoring' && window.MonitoringManager) MonitoringManager.checkStatus();
    if (viewId === 'analytics') AnalyticsManager.loadAnalytics();
    if (viewId === 'achievements') AchievementsManager.load();
    if (viewId === 'journal') JournalManager.loadEntries();
    if (viewId === 'coach') CoachManager.loadRecommendations();
    if (viewId === 'admin') AdminManager.load();

    this.refreshIcons();
  },

  enterDeepFocus() {
    const hasPerm = localStorage.getItem('focuslearn_deep_focus_permission') === 'granted';
    if (!hasPerm) {
      const permModal = document.getElementById('deep-focus-permission-modal');
      if (permModal) {
        permModal.classList.add('active');
        this.refreshIcons();
        return;
      }
    }
    this._openDeepFocusOverlay();
  },

  _openDeepFocusOverlay() {
    const overlay = document.getElementById('deep-focus-overlay');
    if (overlay) overlay.classList.add('active');

    // Notify Electron if running inside desktop container
    if (window.electronAPI) {
      window.electronAPI.setDeepFocus(true);
    }

    this.toast('Deep Focus Mode opened. Set your duration and start your sprint.', 'neutral');
  },

  exitDeepFocus() {
    if (window.SessionManager && window.SessionManager.isDeepFocusRunning) {
      this.toast('🔒 Deep Focus sprint is locked! Run completely until the timer finishes.', 'warning');
      return;
    }
    const overlay = document.getElementById('deep-focus-overlay');
    if (overlay) overlay.classList.remove('active');

    if (window.electronAPI) {
      window.electronAPI.setDeepFocus(false);
    }

    this.toast('Returned from Deep Focus Mode.', 'neutral');
  },

  refreshIcons() {
    if (window.lucide && typeof window.lucide.createIcons === 'function') {
      window.lucide.createIcons();
    }
  },

  toast(message, type = 'neutral') {
    const container = document.getElementById('toast-container');
    if (!container) return;

    // Prevent duplicate toast stacking if identical message is already showing
    const existingToasts = Array.from(container.querySelectorAll('.toast'));
    if (existingToasts.some(t => t.textContent.includes(message.slice(0, 30)))) {
      return;
    }

    // Keep at most 2 active toasts at any time
    while (container.children.length >= 2) {
      container.removeChild(container.firstChild);
    }

    const toast = document.createElement('div');
    toast.className = 'toast';
    let icon = 'info';
    let color = 'var(--accent)';
    if (type === 'success') { icon = 'check-circle'; color = 'var(--success)'; }
    if (type === 'warning') { icon = 'alert-triangle'; color = 'var(--warning)'; }
    if (type === 'danger') { icon = 'alert-circle'; color = 'var(--danger)'; }

    toast.innerHTML = `<i data-lucide="${icon}" style="color: ${color}; width: 16px; height: 16px;"></i> <span>${message}</span>`;
    container.appendChild(toast);
    this.refreshIcons();

    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transition = 'opacity 0.3s ease';
      setTimeout(() => toast.remove(), 300);
    }, 3800);
  }
};

window.addEventListener('DOMContentLoaded', () => App.init());
