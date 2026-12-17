/**
 * FocusLearn AI - Unified API Client
 */
const API = {
  baseUrl: (window.location.hostname === '127.0.0.1' || window.location.hostname === 'localhost')
    ? '/api'
    : (window.FOCUSLEARN_API_URL || 'https://focuslearn-ai-1.onrender.com/api'),

  getToken() {
    return localStorage.getItem('focuslearn_token') || '';
  },

  setToken(token) {
    if (token) {
      localStorage.setItem('focuslearn_token', token);
    } else {
      localStorage.removeItem('focuslearn_token');
    }
  },

  getUser() {
    try {
      return JSON.parse(localStorage.getItem('focuslearn_user') || 'null');
    } catch {
      return null;
    }
  },

  setUser(user) {
    if (user) {
      localStorage.setItem('focuslearn_user', JSON.stringify(user));
    } else {
      localStorage.removeItem('focuslearn_user');
    }
  },

  async request(endpoint, options = {}) {
    const url = `${this.baseUrl}${endpoint}`;
    const headers = {
      'Content-Type': 'application/json',
      ...options.headers
    };

    const token = this.getToken();
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    try {
      const response = await fetch(url, {
        ...options,
        headers
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        if (response.status === 401 && !endpoint.includes('/login') && !endpoint.includes('/register')) {
          this.setToken(null);
          this.setUser(null);
          window.dispatchEvent(new CustomEvent('auth:expired'));
        }
        throw new Error(data.error || `HTTP ${response.status}`);
      }

      return data;
    } catch (err) {
      console.warn(`[API] Error on ${endpoint}:`, err.message);
      throw err;
    }
  },

  get(endpoint, params = {}) {
    const query = new URLSearchParams(params).toString();
    const ep = query ? `${endpoint}?${query}` : endpoint;
    return this.request(ep, { method: 'GET' });
  },

  post(endpoint, body = {}) {
    return this.request(endpoint, {
      method: 'POST',
      body: JSON.stringify(body)
    });
  },

  put(endpoint, body = {}) {
    return this.request(endpoint, {
      method: 'PUT',
      body: JSON.stringify(body)
    });
  },

  delete(endpoint) {
    return this.request(endpoint, { method: 'DELETE' });
  }
};
