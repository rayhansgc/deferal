/**
 * Chart.js configuration and utilities for Dashboard Analytics
 */

// Chart color palette
const CHART_COLORS = {
    primary: '#3b82f6',
    success: '#10b981',
    warning: '#f59e0b',
    danger: '#ef4444',
    info: '#06b6d4',
    gray: '#6b7280',
    purple: '#8b5cf6',
    pink: '#ec4899',
    indigo: '#6366f1',
    teal: '#14b8a6'
};

const CHART_BACKGROUNDS = {
    primary: 'rgba(59, 130, 246, 0.1)',
    success: 'rgba(16, 185, 129, 0.1)',
    warning: 'rgba(245, 158, 11, 0.1)',
    danger: 'rgba(239, 68, 68, 0.1)',
    info: 'rgba(6, 182, 212, 0.1)',
    gray: 'rgba(107, 114, 128, 0.1)',
    purple: 'rgba(139, 92, 246, 0.1)',
    pink: 'rgba(236, 72, 153, 0.1)',
    indigo: 'rgba(99, 102, 241, 0.1)',
    teal: 'rgba(20, 184, 166, 0.1)'
};

// Default chart options
const DEFAULT_CHART_OPTIONS = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
        legend: {
            position: 'bottom',
            labels: {
                usePointStyle: true,
                padding: 20,
                font: {
                    size: 12
                }
            }
        },
        tooltip: {
            backgroundColor: 'rgba(0, 0, 0, 0.8)',
            titleColor: '#ffffff',
            bodyColor: '#ffffff',
            borderColor: '#374151',
            borderWidth: 1,
            cornerRadius: 8,
            displayColors: true,
            intersect: false,
            mode: 'index'
        }
    },
    scales: {
        x: {
            grid: {
                display: false
            },
            ticks: {
                font: {
                    size: 11
                }
            }
        },
        y: {
            beginAtZero: true,
            grid: {
                color: 'rgba(0, 0, 0, 0.05)'
            },
            ticks: {
                font: {
                    size: 11
                }
            }
        }
    }
};

/**
 * Initialize Status Distribution Chart (Doughnut)
 */
function initStatusChart(data) {
    const ctx = document.getElementById('statusChart');
    if (!ctx || !data) return;

    // Status color mapping
    const statusColors = {
        'Active': CHART_COLORS.success,
        'Pending Approval': CHART_COLORS.warning,
        'Expired': CHART_COLORS.danger,
        'Regularized': CHART_COLORS.info,
        'Frozen': CHART_COLORS.purple,
        'Returned': CHART_COLORS.pink,
        'Draft': CHART_COLORS.gray
    };

    const backgroundColors = data.labels.map(label => statusColors[label] || CHART_COLORS.gray);

    new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: data.labels,
            datasets: [{
                data: data.data,
                backgroundColor: backgroundColors,
                borderWidth: 2,
                borderColor: '#ffffff',
                hoverBorderWidth: 3,
                hoverOffset: 4
            }]
        },
        options: {
            ...DEFAULT_CHART_OPTIONS,
            cutout: '60%',
            plugins: {
                ...DEFAULT_CHART_OPTIONS.plugins,
                legend: {
                    ...DEFAULT_CHART_OPTIONS.plugins.legend,
                    position: 'right'
                },
                tooltip: {
                    ...DEFAULT_CHART_OPTIONS.plugins.tooltip,
                    callbacks: {
                        label: function(context) {
                            const label = context.label || '';
                            const value = context.parsed || 0;
                            const total = context.dataset.data.reduce((a, b) => a + b, 0);
                            const percentage = total > 0 ? ((value / total) * 100).toFixed(1) : 0;
                            return `${label}: ${value} (${percentage}%)`;
                        }
                    }
                }
            },
            scales: {} // Remove scales for doughnut chart
        }
    });
}

/**
 * Initialize Aging Distribution Chart (Bar)
 */
function initAgingChart(data) {
    const ctx = document.getElementById('agingChart');
    if (!ctx || !data) return;

    // Aging bucket colors (gradient from green to red)
    const agingColors = [
        CHART_COLORS.success,  // 0-14 days
        CHART_COLORS.warning,  // 15-28 days
        CHART_COLORS.primary,  // 29-42 days
        CHART_COLORS.danger    // 43+ days
    ];

    new Chart(ctx, {
        type: 'bar',
        data: {
            labels: data.labels,
            datasets: [{
                label: 'Number of Deferrals',
                data: data.data,
                backgroundColor: agingColors.slice(0, data.labels.length),
                borderColor: agingColors.slice(0, data.labels.length),
                borderWidth: 1,
                borderRadius: 4,
                borderSkipped: false
            }]
        },
        options: {
            ...DEFAULT_CHART_OPTIONS,
            plugins: {
                ...DEFAULT_CHART_OPTIONS.plugins,
                legend: {
                    display: false
                },
                tooltip: {
                    ...DEFAULT_CHART_OPTIONS.plugins.tooltip,
                    callbacks: {
                        title: function(context) {
                            return `${context[0].label} Days`;
                        },
                        label: function(context) {
                            return `Deferrals: ${context.parsed.y}`;
                        }
                    }
                }
            },
            scales: {
                ...DEFAULT_CHART_OPTIONS.scales,
                y: {
                    ...DEFAULT_CHART_OPTIONS.scales.y,
                    title: {
                        display: true,
                        text: 'Number of Deferrals'
                    },
                    ticks: {
                        ...DEFAULT_CHART_OPTIONS.scales.y.ticks,
                        stepSize: 1
                    }
                },
                x: {
                    ...DEFAULT_CHART_OPTIONS.scales.x,
                    title: {
                        display: true,
                        text: 'Age Groups (Days)'
                    }
                }
            }
        }
    });
}

/**
 * Initialize Trend Chart (Line)
 */
function initTrendChart(data) {
    const ctx = document.getElementById('trendChart');
    if (!ctx || !data) return;

    new Chart(ctx, {
        type: 'line',
        data: {
            labels: data.labels,
            datasets: [{
                label: 'Daily Deferrals Created',
                data: data.data,
                borderColor: CHART_COLORS.primary,
                backgroundColor: CHART_BACKGROUNDS.primary,
                borderWidth: 2,
                fill: true,
                tension: 0.4,
                pointBackgroundColor: CHART_COLORS.primary,
                pointBorderColor: '#ffffff',
                pointBorderWidth: 2,
                pointRadius: 4,
                pointHoverRadius: 6
            }]
        },
        options: {
            ...DEFAULT_CHART_OPTIONS,
            interaction: {
                intersect: false,
                mode: 'index'
            },
            plugins: {
                ...DEFAULT_CHART_OPTIONS.plugins,
                legend: {
                    display: false
                },
                tooltip: {
                    ...DEFAULT_CHART_OPTIONS.plugins.tooltip,
                    callbacks: {
                        title: function(context) {
                            return `Date: ${context[0].label}`;
                        },
                        label: function(context) {
                            return `Deferrals Created: ${context.parsed.y}`;
                        }
                    }
                }
            },
            scales: {
                ...DEFAULT_CHART_OPTIONS.scales,
                y: {
                    ...DEFAULT_CHART_OPTIONS.scales.y,
                    title: {
                        display: true,
                        text: 'Number of Deferrals'
                    },
                    ticks: {
                        ...DEFAULT_CHART_OPTIONS.scales.y.ticks,
                        stepSize: 1
                    }
                },
                x: {
                    ...DEFAULT_CHART_OPTIONS.scales.x,
                    title: {
                        display: true,
                        text: 'Date'
                    }
                }
            }
        }
    });
}

/**
 * Initialize Workflow Performance Chart (Horizontal Bar)
 */
function initWorkflowChart(data) {
    const ctx = document.getElementById('workflowChart');
    if (!ctx || !data) return;

    new Chart(ctx, {
        type: 'bar',
        data: {
            labels: data.labels,
            datasets: [{
                label: 'Average Processing Days',
                data: data.data,
                backgroundColor: CHART_COLORS.info,
                borderColor: CHART_COLORS.info,
                borderWidth: 1
            }]
        },
        options: {
            ...DEFAULT_CHART_OPTIONS,
            indexAxis: 'y',
            plugins: {
                ...DEFAULT_CHART_OPTIONS.plugins,
                legend: {
                    display: false
                }
            },
            scales: {
                x: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Average Days'
                    }
                },
                y: {
                    title: {
                        display: true,
                        text: 'Workflow Type'
                    }
                }
            }
        }
    });
}

/**
 * Initialize Monthly Comparison Chart (Multi-line)
 */
function initMonthlyChart(data) {
    const ctx = document.getElementById('monthlyChart');
    if (!ctx || !data) return;

    const datasets = data.datasets.map((dataset, index) => ({
        label: dataset.label,
        data: dataset.data,
        borderColor: Object.values(CHART_COLORS)[index % Object.values(CHART_COLORS).length],
        backgroundColor: Object.values(CHART_BACKGROUNDS)[index % Object.values(CHART_BACKGROUNDS).length],
        borderWidth: 2,
        fill: false,
        tension: 0.4,
        pointRadius: 3,
        pointHoverRadius: 5
    }));

    new Chart(ctx, {
        type: 'line',
        data: {
            labels: data.labels,
            datasets: datasets
        },
        options: {
            ...DEFAULT_CHART_OPTIONS,
            interaction: {
                intersect: false,
                mode: 'index'
            },
            scales: {
                ...DEFAULT_CHART_OPTIONS.scales,
                y: {
                    ...DEFAULT_CHART_OPTIONS.scales.y,
                    title: {
                        display: true,
                        text: 'Count'
                    }
                },
                x: {
                    ...DEFAULT_CHART_OPTIONS.scales.x,
                    title: {
                        display: true,
                        text: 'Month'
                    }
                }
            }
        }
    });
}

/**
 * Initialize Priority Distribution Chart (Polar Area)
 */
function initPriorityChart(data) {
    const ctx = document.getElementById('priorityChart');
    if (!ctx || !data) return;

    const priorityColors = {
        'High': CHART_COLORS.danger,
        'Medium': CHART_COLORS.warning,
        'Low': CHART_COLORS.success,
        'Critical': CHART_COLORS.purple
    };

    const backgroundColors = data.labels.map(label => priorityColors[label] || CHART_COLORS.gray);

    new Chart(ctx, {
        type: 'polarArea',
        data: {
            labels: data.labels,
            datasets: [{
                data: data.data,
                backgroundColor: backgroundColors.map(color => color.replace('1)', '0.6)')),
                borderColor: backgroundColors,
                borderWidth: 2
            }]
        },
        options: {
            ...DEFAULT_CHART_OPTIONS,
            scales: {
                r: {
                    beginAtZero: true,
                    ticks: {
                        stepSize: 1
                    }
                }
            },
            plugins: {
                ...DEFAULT_CHART_OPTIONS.plugins,
                legend: {
                    ...DEFAULT_CHART_OPTIONS.plugins.legend,
                    position: 'bottom'
                }
            }
        }
    });
}

/**
 * Create a simple metric card chart (sparkline)
 */
function createSparkline(canvasId, data, color = CHART_COLORS.primary) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || !data) return;

    new Chart(ctx, {
        type: 'line',
        data: {
            labels: data.labels,
            datasets: [{
                data: data.data,
                borderColor: color,
                backgroundColor: 'transparent',
                borderWidth: 2,
                fill: false,
                tension: 0.4,
                pointRadius: 0,
                pointHoverRadius: 3
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: false
                },
                tooltip: {
                    enabled: false
                }
            },
            scales: {
                x: {
                    display: false
                },
                y: {
                    display: false
                }
            },
            elements: {
                point: {
                    hoverRadius: 3
                }
            }
        }
    });
}

/**
 * Update chart data dynamically
 */
function updateChart(chart, newData) {
    if (!chart || !newData) return;

    chart.data.labels = newData.labels;
    chart.data.datasets.forEach((dataset, i) => {
        if (newData.datasets && newData.datasets[i]) {
            dataset.data = newData.datasets[i].data;
        } else if (newData.data) {
            dataset.data = newData.data;
        }
    });
    
    chart.update('active');
}

/**
 * Export chart as image
 */
function exportChart(chartId, filename = 'chart.png') {
    const chart = Chart.getChart(chartId);
    if (!chart) return;

    const url = chart.toBase64Image();
    const link = document.createElement('a');
    link.download = filename;
    link.href = url;
    link.click();
}

/**
 * Print chart
 */
function printChart(chartId) {
    const chart = Chart.getChart(chartId);
    if (!chart) return;

    const url = chart.toBase64Image();
    const printWindow = window.open('', '_blank');
    printWindow.document.write(`
        <html>
            <head>
                <title>Chart</title>
                <style>
                    body { margin: 0; padding: 20px; text-align: center; }
                    img { max-width: 100%; height: auto; }
                </style>
            </head>
            <body>
                <img src="${url}" alt="Chart">
            </body>
        </html>
    `);
    printWindow.document.close();
    printWindow.print();
}

/**
 * Utility function to format numbers for charts
 */
function formatChartNumber(value, type = 'number') {
    switch (type) {
        case 'currency':
            return new Intl.NumberFormat('en-US', {
                style: 'currency',
                currency: 'USD'
            }).format(value);
        case 'percentage':
            return `${(value * 100).toFixed(1)}%`;
        case 'decimal':
            return value.toFixed(2);
        default:
            return value.toLocaleString();
    }
}

/**
 * Generate random color for dynamic charts
 */
function generateChartColor(alpha = 1) {
    const colors = Object.values(CHART_COLORS);
    const randomColor = colors[Math.floor(Math.random() * colors.length)];
    
    if (alpha < 1) {
        return randomColor.replace('1)', `${alpha})`);
    }
    
    return randomColor;
}

// Export functions for global use
window.ChartUtils = {
    initStatusChart,
    initAgingChart,
    initTrendChart,
    initWorkflowChart,
    initMonthlyChart,
    initPriorityChart,
    createSparkline,
    updateChart,
    exportChart,
    printChart,
    formatChartNumber,
    generateChartColor,
    CHART_COLORS,
    CHART_BACKGROUNDS
};

console.log('Chart utilities loaded');
