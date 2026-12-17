/**
 * FocusLearn AI - Personal Analytics & Reports
 */
const AnalyticsManager = {
  dailyTrendChart: null,
  subjectChart: null,
  distractionChart: null,

  async init() {
    this.bindEvents();
    await this.loadAnalytics(14);
  },

  bindEvents() {
    document.getElementById('analytics-range-select')?.addEventListener('change', (e) => {
      this.loadAnalytics(parseInt(e.target.value, 10));
    });
  },

  async loadAnalytics(days = 14) {
    try {
      const res = await API.get('/analytics', { days });
      if (!res.success) return;

      const s = res.summary;
      const elTotal = document.getElementById('ana-total-study');
      const elAvg = document.getElementById('ana-avg-study');
      const elDist = document.getElementById('ana-total-distractions');
      const elRate = document.getElementById('ana-distraction-rate');

      if (elTotal) elTotal.textContent = `${Math.round(s.total_study_minutes)}m`;
      if (elAvg) elAvg.textContent = `${s.avg_daily_minutes}m`;
      if (elDist) elDist.textContent = s.total_distraction_events;
      if (elRate) elRate.textContent = `${s.distraction_rate_per_hour}/hr`;

      this.renderDailyTrend(res.daily_trend);
      this.renderSubjectChart(res.subject_distribution);
      this.renderDistractionChart(res.distraction_breakdown);
    } catch (e) {
      console.warn('[Analytics] Load notice:', e);
    }
  },

  renderDailyTrend(data) {
    const canvas = document.getElementById('analytics-daily-chart');
    if (!canvas || !window.Chart) return;

    if (this.dailyTrendChart) this.dailyTrendChart.destroy();

    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    const textColor = isDark ? '#9ca3af' : '#6b7280';
    const gridColor = isDark ? '#1f2937' : '#f3f4f6';

    const formattedLabels = data.labels.map(l => {
      const d = new Date(l);
      return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
    });

    this.dailyTrendChart = new Chart(canvas, {
      type: 'line',
      data: {
        labels: formattedLabels,
        datasets: [{
          label: 'Study Time (Minutes)',
          data: data.values,
          borderColor: '#3b82f6',
          backgroundColor: 'rgba(59, 130, 246, 0.08)',
          fill: true,
          tension: 0.25,
          pointRadius: 3
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { grid: { display: false }, ticks: { color: textColor, font: { family: 'Inter', size: 10 } } },
          y: { grid: { color: gridColor }, ticks: { color: textColor, font: { family: 'Inter', size: 10 } }, beginAtZero: true }
        }
      }
    });
  },

  renderSubjectChart(data) {
    const canvas = document.getElementById('analytics-subject-chart');
    if (!canvas || !window.Chart) return;

    if (this.subjectChart) this.subjectChart.destroy();

    const colors = ['#3b82f6', '#10b981', '#f59e0b', '#8b5cf6', '#ec4899', '#06b6d4'];

    this.subjectChart = new Chart(canvas, {
      type: 'doughnut',
      data: {
        labels: data.labels.length > 0 ? data.labels : ['No sessions recorded'],
        datasets: [{
          data: data.values.length > 0 ? data.values : [1],
          backgroundColor: data.labels.length > 0 ? colors.slice(0, data.labels.length) : ['#e5e7eb'],
          borderWidth: 0
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: 'bottom', labels: { boxWidth: 12, font: { family: 'Inter', size: 11 } } }
        },
        cutout: '70%'
      }
    });
  },

  renderDistractionChart(data) {
    const canvas = document.getElementById('analytics-distraction-chart');
    if (!canvas || !window.Chart) return;

    if (this.distractionChart) this.distractionChart.destroy();

    this.distractionChart = new Chart(canvas, {
      type: 'polarArea',
      data: {
        labels: data.labels.length > 0 ? data.labels : ['None'],
        datasets: [{
          data: data.values.length > 0 ? data.values : [0],
          backgroundColor: [
            'rgba(239, 68, 68, 0.65)',
            'rgba(245, 158, 11, 0.65)',
            'rgba(139, 92, 246, 0.65)',
            'rgba(59, 130, 246, 0.65)'
          ]
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: 'bottom', labels: { boxWidth: 12, font: { family: 'Inter', size: 11 } } }
        }
      }
    });
  }
};
