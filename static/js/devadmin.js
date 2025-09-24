// Developer Admin Panel JavaScript

// Global variables
let currentTab = 'sessions';
let performanceInterval = null;
let statsInterval = null;

// Initialize application
document.addEventListener('DOMContentLoaded', function () {
    console.log('Developer Admin Panel initializing...');

    // Initialize Lucide icons
    if (typeof lucide !== 'undefined') {
        lucide.createIcons();
    }

    // Initialize tab system
    initializeTabs();

    // Initialize data loading
    loadInitialData();

    // Initialize file upload
    initializeFileUpload();

    // Start auto-updates
    startAutoUpdates();

    console.log('Developer Admin Panel initialized successfully');
});

// Tab System
function initializeTabs() {
    const tabs = document.querySelectorAll('.tab');
    const tabContents = document.querySelectorAll('.tab-content');

    console.log(`Found ${tabs.length} tabs and ${tabContents.length} tab contents`);

    tabs.forEach(tab => {
        tab.addEventListener('click', function () {
            const targetTab = this.getAttribute('data-tab');
            switchTab(targetTab);
        });
    });
}

function switchTab(targetTab) {
    console.log(`Switching to tab: ${targetTab}`);

    const tabs = document.querySelectorAll('.tab');
    const tabContents = document.querySelectorAll('.tab-content');

    // Remove active class from all tabs and contents
    tabs.forEach(tab => tab.classList.remove('active'));
    tabContents.forEach(content => content.classList.remove('active'));

    // Add active class to selected tab
    const selectedTab = document.querySelector(`[data-tab="${targetTab}"]`);
    if (selectedTab) {
        selectedTab.classList.add('active');
    }

    // Show target content
    const targetContent = document.getElementById(targetTab);
    if (targetContent) {
        targetContent.classList.add('active');
        currentTab = targetTab;

        // Load tab-specific data
        loadTabData(targetTab);

        // Reinitialize icons
        if (typeof lucide !== 'undefined') {
            lucide.createIcons();
        }

        console.log(`Successfully switched to tab: ${targetTab}`);
    } else {
        console.error(`Tab content not found: ${targetTab}`);
    }
}

function loadTabData(tabName) {
    switch (tabName) {
        case 'logs':
            loadLogs();
            break;
        case 'sessions':
            refreshSessions();
            break;
        case 'performance':
            updatePerformance();
            break;
        case 'manage':
            console.log('Manage tab loaded');
            break;
        case 'debug':
            console.log('Debug tab loaded');
            break;
    }
}

// Initial data loading
function loadInitialData() {
    loadLogs();
    updatePerformance();
    updateStats();
}

// Auto-update functions
function startAutoUpdates() {
    // Update performance every 5 seconds
    performanceInterval = setInterval(updatePerformance, 5000);

    // Update stats every 30 seconds
    statsInterval = setInterval(updateStats, 30000);
}

// Session Management
function refreshSessions() {
    console.log('Refreshing sessions...');

    fetch('/devadmin')
        .then(response => response.text())
        .then(html => {
            const parser = new DOMParser();
            const newDoc = parser.parseFromString(html, 'text/html');
            const newSessionsGrid = newDoc.getElementById('sessionsGrid');
            const currentSessionsGrid = document.getElementById('sessionsGrid');

            if (newSessionsGrid && currentSessionsGrid) {
                currentSessionsGrid.innerHTML = newSessionsGrid.innerHTML;
                console.log('Sessions refreshed successfully');
            }

            // Update stats
            updateStats();

            // Reinitialize icons
            if (typeof lucide !== 'undefined') {
                lucide.createIcons();
            }
        })
        .catch(error => {
            console.error('Error refreshing sessions:', error);
            showAlert('Failed to refresh sessions', 'error');
        });
}

function viewSessionModal(sessionId) {
    console.log(`Opening session modal for: ${sessionId}`);

    const modal = document.getElementById('sessionModal');
    const details = document.getElementById('sessionDetails');

    if (!modal || !details) {
        console.error('Modal elements not found');
        return;
    }

    modal.classList.add('show');
    details.innerHTML = '<div style="text-align: center; padding: 2rem; color: #94a3b8;">Loading session...</div>';

    // Fetch session details
    fetch(`/devadmin/session/${sessionId}`)
        .then(response => response.text())
        .then(html => {
            const parser = new DOMParser();
            const doc = parser.parseFromString(html, 'text/html');

            // Try to find session details in the response
            const sessionContent = doc.querySelector('.chat-messages') ||
                doc.querySelector('[data-session-detail]') ||
                doc.querySelector('.dev-content');

            if (sessionContent) {
                details.innerHTML = sessionContent.outerHTML;
            } else {
                // Create basic session info if detailed content not found
                details.innerHTML = `
                    <div>
                        <div style="margin-bottom: 1rem; padding: 1rem; background: rgba(30, 27, 75, 0.6); border-radius: 0.5rem;">
                            <strong>Session ID:</strong> ${sessionId}<br>
                            <strong>Status:</strong> Session details loaded
                        </div>
                        <div class="chat-messages">
                            <p style="text-align: center; color: #94a3b8;">Chat messages for this session</p>
                        </div>
                    </div>
                `;
            }

            // Reinitialize icons
            if (typeof lucide !== 'undefined') {
                lucide.createIcons();
            }
        })
        .catch(error => {
            console.error('Error loading session:', error);
            details.innerHTML = `
                <div style="color: #ef4444; text-align: center; padding: 2rem;">
                    Error loading session details: ${error.message}
                </div>
            `;
        });
}

function closeSessionModal() {
    const modal = document.getElementById('sessionModal');
    if (modal) {
        modal.classList.remove('show');
    }
}

// Logging Functions
function loadLogs() {
    console.log('Loading logs...');

    fetch('/devadmin/api/logs')
        .then(response => response.json())
        .then(data => {
            displayLogs(data.logs || []);
            console.log(`Loaded ${data.logs ? data.logs.length : 0} log entries`);
        })
        .catch(error => {
            console.error('Error loading logs:', error);
            const container = document.getElementById('logContainer');
            if (container) {
                container.innerHTML = `
                    <div class="log-entry log-error">
                        <div style="font-weight: bold;">Error loading logs</div>
                        <div>${error.message}</div>
                    </div>
                `;
            }
        });
}

function displayLogs(logs) {
    const container = document.getElementById('logContainer');
    if (!container) {
        console.error('Log container not found');
        return;
    }

    if (!logs || logs.length === 0) {
        container.innerHTML = `
            <div style="text-align: center; color: #94a3b8; padding: 2rem;">
                No logs found
            </div>
        `;
        return;
    }

    container.innerHTML = logs.map(log => `
        <div class="log-entry log-${(log.level || 'info').toLowerCase()}">
            <div style="font-weight: bold;">
                ${log.timestamp || 'Unknown time'} [${log.level || 'INFO'}]
            </div>
            <div>${log.message || 'No message'}</div>
            ${log.traceback ? `<pre style="margin-top: 0.5rem; font-size: 0.7rem; opacity: 0.8;">${log.traceback}</pre>` : ''}
        </div>
    `).join('');
}

function refreshLogs() {
    const level = document.getElementById('logLevel')?.value || '';
    const date = document.getElementById('logDate')?.value || '';

    const params = new URLSearchParams();
    if (level) params.append('level', level);
    if (date) params.append('date', date);

    console.log('Refreshing logs with filters:', { level, date });

    fetch(`/devadmin/api/logs?${params}`)
        .then(response => response.json())
        .then(data => {
            displayLogs(data.logs || []);
            showAlert('Logs refreshed successfully', 'success');
        })
        .catch(error => {
            console.error('Error refreshing logs:', error);
            showAlert('Failed to refresh logs', 'error');
        });
}

function clearLogs() {
    if (!confirm('Are you sure you want to clear all logs?')) {
        return;
    }

    fetch('/devadmin/api/clear-logs', { method: 'POST' })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                showAlert('Logs cleared successfully', 'success');
                loadLogs();
            } else {
                showAlert(data.message || 'Failed to clear logs', 'error');
            }
        })
        .catch(error => {
            console.error('Error clearing logs:', error);
            showAlert('Failed to clear logs', 'error');
        });
}

// Performance Monitoring
function updatePerformance() {
    fetch('/devadmin/api/performance')
        .then(response => response.json())
        .then(data => {
            const cpuElement = document.getElementById('cpuUsage');
            const memoryElement = document.getElementById('memoryUsage');
            const diskElement = document.getElementById('diskUsage');

            if (cpuElement) cpuElement.textContent = `${data.cpu_usage}%`;
            if (memoryElement) memoryElement.textContent = `${data.memory_usage}%`;
            if (diskElement) diskElement.textContent = `${data.disk_usage}%`;

            console.log('Performance updated:', data);
        })
        .catch(error => {
            console.error('Error updating performance:', error);
        });
}

function updateStats() {
    fetch('/devadmin')
        .then(response => response.text())
        .then(html => {
            const parser = new DOMParser();
            const doc = parser.parseFromString(html, 'text/html');

            // Update individual stats
            const updates = [
                { id: 'totalSessions', selector: '#totalSessions' },
                { id: 'totalMessages', selector: '#totalMessages' },
                { id: 'errorCount', selector: '#errorCount' },
                { id: 'avgResponseTime', selector: '#avgResponseTime' }
            ];

            updates.forEach(({ id, selector }) => {
                const newElement = doc.querySelector(selector);
                const currentElement = document.querySelector(selector);

                if (newElement && currentElement) {
                    currentElement.textContent = newElement.textContent;
                }
            });

            console.log('Stats updated successfully');
        })
        .catch(error => {
            console.error('Error updating stats:', error);
        });
}

// Debug Functions
function testQuery() {
    const categoryElement = document.getElementById('debugCategory');
    const queryElement = document.getElementById('debugQuery');
    const resultDiv = document.getElementById('debugResult');

    if (!categoryElement || !queryElement || !resultDiv) {
        showAlert('Debug elements not found', 'error');
        return;
    }

    const category = categoryElement.value;
    const query = queryElement.value.trim();

    if (!category || !query) {
        showAlert('Please select category and enter query', 'error');
        return;
    }

    console.log('Testing query:', { category, query });

    resultDiv.style.display = 'block';
    resultDiv.innerHTML = '<div style="color: #94a3b8;">Testing query...</div>';

    fetch('/devadmin/api/test-query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ category, query })
    })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                resultDiv.innerHTML = `
                    <div><strong>Response:</strong></div>
                    <div style="margin: 0.5rem 0; padding: 0.5rem; background: rgba(59, 130, 246, 0.1); border-radius: 0.25rem; color: #e2e8f0;">
                        ${data.response}
                    </div>
                    <div><strong>Sources:</strong> ${data.sources ? data.sources.length : 0}</div>
                    <div><strong>Processing Time:</strong> ${data.processing_time}ms</div>
                `;
                showAlert('Query test completed', 'success');
            } else {
                resultDiv.innerHTML = `
                    <div style="color: #ef4444;">
                        <strong>Error:</strong> ${data.error || 'Unknown error'}
                    </div>
                `;
                showAlert('Query test failed', 'error');
            }
        })
        .catch(error => {
            console.error('Error testing query:', error);
            resultDiv.innerHTML = `
                <div style="color: #ef4444;">
                    <strong>Error:</strong> ${error.message}
                </div>
            `;
            showAlert('Query test failed', 'error');
        });
}

function reloadVectors() {
    console.log('Reloading vector stores...');

    fetch('/devadmin/api/reload-vectors', { method: 'POST' })
        .then(response => response.json())
        .then(data => {
            showAlert(data.message || 'Vector stores reloaded', data.success ? 'success' : 'error');
        })
        .catch(error => {
            console.error('Error reloading vectors:', error);
            showAlert('Failed to reload vectors', 'error');
        });
}

function clearCache() {
    console.log('Clearing cache...');

    fetch('/devadmin/api/clear-cache', { method: 'POST' })
        .then(response => response.json())
        .then(data => {
            showAlert(data.message || 'Cache cleared', data.success ? 'success' : 'error');
        })
        .catch(error => {
            console.error('Error clearing cache:', error);
            showAlert('Failed to clear cache', 'error');
        });
}

function exportLogs() {
    console.log('Exporting logs...');
    window.open('/devadmin/api/export-logs', '_blank');
}

function resetSystem() {
    if (!confirm('This will reset the entire system including sessions and logs. Are you sure?')) {
        return;
    }

    console.log('Resetting system...');

    fetch('/devadmin/api/reset-system', { method: 'POST' })
        .then(response => response.json())
        .then(data => {
            showAlert(data.message || 'System reset', data.success ? 'success' : 'error');
            if (data.success) {
                setTimeout(() => {
                    window.location.reload();
                }, 2000);
            }
        })
        .catch(error => {
            console.error('Error resetting system:', error);
            showAlert('Failed to reset system', 'error');
        });
}

// Data Management Functions
function createCategory() {
    const nameElement = document.getElementById('newCategory');
    if (!nameElement) {
        showAlert('Category input not found', 'error');
        return;
    }

    const name = nameElement.value.trim();
    if (!name) {
        showAlert('Please enter category name', 'error');
        return;
    }

    console.log('Creating category:', name);

    fetch('/api/create_category', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name })
    })
        .then(response => response.json())
        .then(data => {
            showAlert(data.message || 'Category created', data.success ? 'success' : 'error');
            if (data.success) {
                nameElement.value = '';
                setTimeout(() => {
                    window.location.reload();
                }, 1000);
            }
        })
        .catch(error => {
            console.error('Error creating category:', error);
            showAlert('Failed to create category', 'error');
        });
}

function deleteCategory(categoryName) {
    if (!confirm(`Delete category "${categoryName}" and all its documents?`)) {
        return;
    }

    console.log('Deleting category:', categoryName);

    fetch('/api/delete_category', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ category: categoryName })
    })
        .then(response => response.json())
        .then(data => {
            showAlert(data.message || 'Category deleted', data.success ? 'success' : 'error');
            if (data.success) {
                setTimeout(() => {
                    window.location.reload();
                }, 1000);
            }
        })
        .catch(error => {
            console.error('Error deleting category:', error);
            showAlert('Failed to delete category', 'error');
        });
}

// File Upload Functions
function initializeFileUpload() {
    const form = document.getElementById('devUploadForm');
    if (!form) {
        console.log('Upload form not found');
        return;
    }

    form.addEventListener('submit', handleFileUpload);
    console.log('File upload initialized');
}

async function handleFileUpload(event) {
    event.preventDefault();

    const fileInput = document.getElementById('devFileInput');
    const categorySelect = document.getElementById('devUploadCategory');

    if (!fileInput || !categorySelect) {
        showAlert('Upload form elements not found', 'error');
        return;
    }

    if (!fileInput.files[0] || !categorySelect.value) {
        showAlert('Please select file and category', 'error');
        return;
    }

    const formData = new FormData();
    formData.append('file', fileInput.files[0]);
    formData.append('category', categorySelect.value);

    console.log('Uploading file:', fileInput.files[0].name);

    try {
        showAlert('Uploading file...', 'success');

        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });

        const result = await response.json();

        showAlert(result.message || 'Upload completed', result.success ? 'success' : 'error');

        if (result.success) {
            event.target.reset();
            setTimeout(() => {
                window.location.reload();
            }, 1000);
        }

    } catch (error) {
        console.error('Error uploading file:', error);
        showAlert('Upload failed', 'error');
    }
}

// Utility Functions
function showAlert(message, type = 'success') {
    const alertsContainer = document.getElementById('alerts');
    if (!alertsContainer) {
        console.warn('Alerts container not found');
        return;
    }

    const alert = document.createElement('div');
    alert.className = `alert alert-${type}`;
    alert.textContent = message;

    alertsContainer.appendChild(alert);

    // Auto-remove after 5 seconds
    setTimeout(() => {
        if (alert.parentNode) {
            alert.remove();
        }
    }, 5000);

    console.log(`Alert: ${type} - ${message}`);
}

// Advanced Functions
function refreshCurrentTab() {
    loadTabData(currentTab);
    showAlert('Tab data refreshed', 'success');
}

function togglePerformanceUpdates() {
    if (performanceInterval) {
        clearInterval(performanceInterval);
        performanceInterval = null;
        showAlert('Performance updates paused', 'success');
    } else {
        performanceInterval = setInterval(updatePerformance, 5000);
        showAlert('Performance updates resumed', 'success');
    }
}

function downloadSystemInfo() {
    const systemInfo = {
        timestamp: new Date().toISOString(),
        currentTab: currentTab,
        performance: {
            cpu: document.getElementById('cpuUsage')?.textContent || 'N/A',
            memory: document.getElementById('memoryUsage')?.textContent || 'N/A',
            disk: document.getElementById('diskUsage')?.textContent || 'N/A'
        },
        stats: {
            sessions: document.getElementById('totalSessions')?.textContent || 'N/A',
            messages: document.getElementById('totalMessages')?.textContent || 'N/A',
            errors: document.getElementById('errorCount')?.textContent || 'N/A',
            avgResponse: document.getElementById('avgResponseTime')?.textContent || 'N/A'
        }
    };

    const blob = new Blob([JSON.stringify(systemInfo, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `system-info-${new Date().toISOString().split('T')[0]}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);

    showAlert('System info downloaded', 'success');
}

function copySessionId(sessionId) {
    if (navigator.clipboard) {
        navigator.clipboard.writeText(sessionId).then(() => {
            showAlert('Session ID copied to clipboard', 'success');
        }).catch(() => {
            showAlert('Failed to copy session ID', 'error');
        });
    } else {
        // Fallback for older browsers
        const textArea = document.createElement('textarea');
        textArea.value = sessionId;
        document.body.appendChild(textArea);
        textArea.select();
        document.execCommand('copy');
        document.body.removeChild(textArea);
        showAlert('Session ID copied to clipboard', 'success');
    }
}

function searchLogs(searchTerm) {
    const logEntries = document.querySelectorAll('.log-entry');
    const term = searchTerm.toLowerCase();

    logEntries.forEach(entry => {
        const text = entry.textContent.toLowerCase();
        if (text.includes(term)) {
            entry.style.display = 'block';
            entry.style.backgroundColor = 'rgba(59, 130, 246, 0.1)';
        } else {
            entry.style.display = 'none';
        }
    });

    const visibleCount = Array.from(logEntries).filter(entry => entry.style.display !== 'none').length;
    showAlert(`Found ${visibleCount} matching log entries`, 'success');
}

function resetLogSearch() {
    const logEntries = document.querySelectorAll('.log-entry');
    logEntries.forEach(entry => {
        entry.style.display = 'block';
        entry.style.backgroundColor = '';
    });
    showAlert('Log search cleared', 'success');
}

// Event Listeners
document.addEventListener('click', function (event) {
    // Close modal when clicking outside
    const modal = document.getElementById('sessionModal');
    if (event.target === modal) {
        closeSessionModal();
    }

    // Handle session ID clicks for copying
    if (event.target.classList.contains('session-id')) {
        const sessionId = event.target.textContent.replace('...', '');
        copySessionId(sessionId);
    }
});

// Keyboard shortcuts
document.addEventListener('keydown', function (event) {
    // Escape key closes modal
    if (event.key === 'Escape') {
        closeSessionModal();
    }

    // Ctrl+R refreshes current tab data
    if (event.ctrlKey && event.key === 'r') {
        event.preventDefault();
        refreshCurrentTab();
    }

    // Ctrl+Shift+D downloads system info
    if (event.ctrlKey && event.shiftKey && event.key === 'D') {
        event.preventDefault();
        downloadSystemInfo();
    }

    // Ctrl+/ toggles performance updates
    if (event.ctrlKey && event.key === '/') {
        event.preventDefault();
        togglePerformanceUpdates();
    }
});

// Auto-save form data
function saveFormState() {
    const forms = document.querySelectorAll('form');
    forms.forEach(form => {
        const inputs = form.querySelectorAll('input, select, textarea');
        inputs.forEach(input => {
            if (input.type !== 'file' && input.type !== 'password') {
                localStorage.setItem(`devadmin_${input.id}`, input.value);
            }
        });
    });
}

function restoreFormState() {
    const forms = document.querySelectorAll('form');
    forms.forEach(form => {
        const inputs = form.querySelectorAll('input, select, textarea');
        inputs.forEach(input => {
            if (input.type !== 'file' && input.type !== 'password') {
                const savedValue = localStorage.getItem(`devadmin_${input.id}`);
                if (savedValue) {
                    input.value = savedValue;
                }
            }
        });
    });
}

// Cleanup on page unload
window.addEventListener('beforeunload', function () {
    saveFormState();

    if (performanceInterval) {
        clearInterval(performanceInterval);
    }
    if (statsInterval) {
        clearInterval(statsInterval);
    }
});

// Restore form state on load
window.addEventListener('load', function () {
    restoreFormState();
});

// Connection status monitoring
function checkConnection() {
    fetch('/devadmin/api/health', { method: 'HEAD' })
        .then(() => {
            document.body.classList.remove('offline');
        })
        .catch(() => {
            document.body.classList.add('offline');
            showAlert('Connection lost - some features may not work', 'error');
        });
}

// Check connection every 30 seconds
setInterval(checkConnection, 30000);

// Export functions for global access
window.devAdmin = {
    switchTab,
    refreshSessions,
    viewSessionModal,
    closeSessionModal,
    loadLogs,
    refreshLogs,
    clearLogs,
    updatePerformance,
    testQuery,
    reloadVectors,
    clearCache,
    exportLogs,
    resetSystem,
    createCategory,
    deleteCategory,
    showAlert,
    refreshCurrentTab,
    togglePerformanceUpdates,
    downloadSystemInfo,
    copySessionId,
    searchLogs,
    resetLogSearch
};

console.log('DevAdmin JavaScript loaded successfully - All functions available');