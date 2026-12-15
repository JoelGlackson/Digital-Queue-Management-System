// Token Detail Page - WebSocket Connection Logic

class TokenDetailWebSocket {
    constructor(tokenUuid) {
        this.tokenUuid = tokenUuid;
        this.ws = null;
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 5;
        this.reconnectDelay = 3000;
        this.isConnected = false;
    }

    connect() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws/token/${this.tokenUuid}/`;

        console.log(`Connecting to WebSocket: ${wsUrl}`);

        try {
            this.ws = new WebSocket(wsUrl);
            this.setupEventHandlers();
        } catch (error) {
            console.error('Failed to create WebSocket connection:', error);
            this.scheduleReconnect();
        }
    }

    setupEventHandlers() {
        this.ws.onopen = () => {
            console.log('Token WebSocket connected');
            this.isConnected = true;
            this.reconnectAttempts = 0;
            this.showConnectionStatus(true);
        };

        this.ws.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                this.handleMessage(data);
            } catch (error) {
                console.error('Error parsing WebSocket message:', error);
            }
        };

        this.ws.onclose = () => {
            console.log('Token WebSocket disconnected');
            this.isConnected = false;
            this.showConnectionStatus(false);
            this.scheduleReconnect();
        };

        this.ws.onerror = (error) => {
            console.error('Token WebSocket error:', error);
        };
    }

    handleMessage(data) {
        console.log('Received token update:', data);

        switch (data.type) {
            case 'position_update':
                this.updatePosition(data.position, data.wait_time);
                break;
            case 'status_change':
                this.updateStatus(data.status, data);
                break;
            case 'called':
                this.handleCalled(data);
                break;
            case 'serving':
                this.handleServing(data);
                break;
            case 'completed':
                this.handleCompleted(data);
                break;
            case 'cancelled':
                this.handleCancelled(data);
                break;
            case 'queue_update':
                this.updateQueueInfo(data);
                break;
            case 'error':
                this.showError(data.message);
                break;
            default:
                console.log('Unknown message type:', data.type);
        }
    }

    updatePosition(position, waitTime) {
        const positionNumber = document.getElementById('position-number');
        const positionCircle = document.getElementById('position-circle');
        const waitTimeEl = document.getElementById('wait-time');

        if (positionNumber) {
            positionNumber.textContent = position;
        }

        if (waitTimeEl) {
            waitTimeEl.textContent = `${waitTime} min`;
        }

        // Update position circle color based on position
        if (positionCircle) {
            positionCircle.className = 'position-circle waiting pulse';
            if (position <= 3) {
                positionCircle.classList.add('almost-turn');
            }
        }

        // Animate the update
        if (positionNumber) {
            positionNumber.style.transform = 'scale(1.2)';
            setTimeout(() => {
                positionNumber.style.transform = 'scale(1)';
            }, 200);
        }
    }

    updateStatus(status, data) {
        const statusBadge = document.querySelector('.card-header .badge');
        const positionCircle = document.getElementById('position-circle');
        const cancelBtn = document.getElementById('cancel-btn');

        // Update status badge
        if (statusBadge) {
            statusBadge.className = `badge ${this.getStatusBadgeClass(status)} fs-6 px-3 py-2`;
            statusBadge.textContent = this.getStatusDisplay(status);
        }

        // Update position circle
        if (positionCircle) {
            positionCircle.className = `position-circle ${this.getPositionCircleClass(status)}`;
            if (status === 'serving') {
                positionCircle.classList.remove('pulse');
            } else if (status === 'waiting') {
                positionCircle.classList.add('pulse');
            }
        }

        // Show/hide cancel button
        if (cancelBtn) {
            cancelBtn.style.display = (status === 'waiting' || status === 'serving') ? 'inline-block' : 'none';
        }

        // Update timeline
        this.updateTimeline(status, data);

        // Show notification
        this.showNotification(`Status updated: ${this.getStatusDisplay(status)}`, 'info');
    }

    handleCalled(data) {
        this.updateStatus('serving', data);
        this.showNotification('You have been called! Please proceed to the counter.', 'success');
        this.playNotificationSound();
    }

    handleServing(data) {
        this.updateStatus('serving', data);
        this.showNotification('Service started. Thank you for your patience.', 'info');
    }

    handleCompleted(data) {
        this.updateStatus('completed', data);
        this.showNotification('Service completed. Thank you for visiting!', 'success');
        this.disableActions();
    }

    handleCancelled(data) {
        this.updateStatus('cancelled', data);
        this.showNotification('Your token has been cancelled.', 'warning');
        this.disableActions();
    }

    updateQueueInfo(data) {
        // Update queue status if provided
        if (data.queue_status) {
            const queueStatusBadge = document.querySelector('.card:last-of-type .badge');
            if (queueStatusBadge) {
                queueStatusBadge.className = `badge ${this.getQueueStatusBadgeClass(data.queue_status)}`;
                queueStatusBadge.textContent = data.queue_status_display || data.queue_status;
            }
        }
    }

    updateTimeline(status, data) {
        const timelineContainer = document.querySelector('.status-timeline');
        if (!timelineContainer) return;

        const timelineItems = timelineContainer.querySelectorAll('.timeline-item');

        // Reset all items
        timelineItems.forEach(item => {
            item.classList.remove('current', 'completed');
            const icon = item.querySelector('.timeline-icon');
            if (icon) {
                icon.style.background = '#dee2e6';
                icon.style.boxShadow = '0 0 0 2px #dee2e6';
            }
        });

        // Update based on current status
        const statusOrder = ['waiting', 'called', 'serving', 'completed'];
        const currentIndex = statusOrder.indexOf(status);

        timelineItems.forEach((item, index) => {
            const icon = item.querySelector('.timeline-icon');
            if (index < currentIndex) {
                item.classList.add('completed');
                if (icon) {
                    icon.style.background = '#198754';
                    icon.style.boxShadow = '0 0 0 2px #198754';
                }
            } else if (index === currentIndex) {
                item.classList.add('current');
                if (icon) {
                    const color = status === 'waiting' ? '#ffc107' : status === 'called' ? '#fd7e14' : '#198754';
                    icon.style.background = color;
                    icon.style.boxShadow = `0 0 0 2px ${color}`;
                }
            }
        });
    }

    getStatusBadgeClass(status) {
        switch (status) {
            case 'waiting': return 'bg-warning text-dark';
            case 'serving': return 'bg-success';
            case 'completed': return 'bg-secondary';
            case 'cancelled': return 'bg-danger';
            case 'no_show': return 'bg-dark';
            default: return 'bg-secondary';
        }
    }

    getStatusDisplay(status) {
        switch (status) {
            case 'waiting': return 'Waiting';
            case 'serving': return 'Being Served';
            case 'completed': return 'Completed';
            case 'cancelled': return 'Cancelled';
            case 'no_show': return 'No Show';
            default: return status;
        }
    }

    getPositionCircleClass(status) {
        switch (status) {
            case 'waiting': return 'waiting pulse';
            case 'serving': return 'serving';
            case 'completed': return 'completed';
            case 'cancelled': return 'cancelled';
            case 'no_show': return 'no_show';
            default: return 'waiting pulse';
        }
    }

    getQueueStatusBadgeClass(status) {
        switch (status) {
            case 'open': return 'bg-success';
            case 'paused': return 'bg-warning';
            case 'closed': return 'bg-danger';
            default: return 'bg-secondary';
        }
    }

    showConnectionStatus(connected) {
        const refreshBtn = document.getElementById('refresh-btn');
        if (refreshBtn) {
            if (connected) {
                refreshBtn.innerHTML = '<i class="bi bi-wifi me-1"></i>Live';
                refreshBtn.classList.remove('btn-outline-primary');
                refreshBtn.classList.add('btn-success');
                refreshBtn.disabled = true;
            } else {
                refreshBtn.innerHTML = '<i class="bi bi-wifi-off me-1"></i>Reconnecting...';
                refreshBtn.classList.remove('btn-success');
                refreshBtn.classList.add('btn-outline-secondary');
                refreshBtn.disabled = true;
            }
        }
    }

    scheduleReconnect() {
        if (this.reconnectAttempts < this.maxReconnectAttempts) {
            this.reconnectAttempts++;
            console.log(`Reconnecting in ${this.reconnectDelay}ms (attempt ${this.reconnectAttempts})`);
            setTimeout(() => this.connect(), this.reconnectDelay);
        } else {
            console.log('Max reconnect attempts reached');
            const refreshBtn = document.getElementById('refresh-btn');
            if (refreshBtn) {
                refreshBtn.innerHTML = '<i class="bi bi-wifi-off me-1"></i>Disconnected';
                refreshBtn.classList.remove('btn-success', 'btn-outline-secondary');
                refreshBtn.classList.add('btn-outline-danger');
                refreshBtn.disabled = false;
                refreshBtn.onclick = () => {
                    this.reconnectAttempts = 0;
                    this.connect();
                };
            }
        }
    }

    showNotification(message, type = 'info') {
        // Create toast notification
        const toastContainer = this.getOrCreateToastContainer();

        const toastId = 'toast-' + Date.now();
        const toastHtml = `
            <div id="${toastId}" class="toast align-items-center text-white bg-${type === 'success' ? 'success' : type === 'warning' ? 'warning text-dark' : type === 'danger' ? 'danger' : 'info'}" role="alert" aria-live="assertive" aria-atomic="true">
                <div class="d-flex">
                    <div class="toast-body">${message}</div>
                    <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
                </div>
            </div>
        `;

        toastContainer.insertAdjacentHTML('beforeend', toastHtml);

        const toastEl = document.getElementById(toastId);
        const toast = new bootstrap.Toast(toastEl, { delay: 5000 });
        toast.show();

        toastEl.addEventListener('hidden.bs.toast', () => toastEl.remove());
    }

    getOrCreateToastContainer() {
        let container = document.getElementById('toast-container');
        if (!container) {
            container = document.createElement('div');
            container.id = 'toast-container';
            container.className = 'toast-container position-fixed bottom-0 end-0 p-3';
            container.style.zIndex = '1055';
            document.body.appendChild(container);
        }
        return container;
    }

    showError(message) {
        this.showNotification(message, 'danger');
    }

    playNotificationSound() {
        // Create a simple notification sound using Web Audio API
        try {
            const audioContext = new (window.AudioContext || window.webkitAudioContext)();
            const oscillator = audioContext.createOscillator();
            const gainNode = audioContext.createGain();

            oscillator.connect(gainNode);
            gainNode.connect(audioContext.destination);

            oscillator.frequency.value = 800;
            oscillator.type = 'sine';
            gainNode.gain.value = 0.1;

            oscillator.start();
            setTimeout(() => oscillator.stop(), 200);
        } catch (e) {
            // Ignore audio errors
        }
    }

    disableActions() {
        const cancelBtn = document.getElementById('cancel-btn');
        if (cancelBtn) {
            cancelBtn.style.display = 'none';
        }

        const refreshBtn = document.getElementById('refresh-btn');
        if (refreshBtn) {
            refreshBtn.disabled = true;
            refreshBtn.innerHTML = '<i class="bi bi-check-circle me-1"></i>Done';
            refreshBtn.classList.remove('btn-outline-primary', 'btn-outline-secondary', 'btn-outline-danger');
            refreshBtn.classList.add('btn-outline-success');
        }
    }

    disconnect() {
        if (this.ws) {
            this.ws.close();
            this.ws = null;
        }
        this.isConnected = false;
    }
}

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    if (window.tokenUuid) {
        window.tokenWs = new TokenDetailWebSocket(window.tokenUuid);
        window.tokenWs.connect();

        // Handle cancel button
        const cancelBtn = document.getElementById('cancel-btn');
        if (cancelBtn) {
            cancelBtn.addEventListener('click', () => {
                if (confirm('Are you sure you want to cancel your token? This action cannot be undone.')) {
                    cancelToken(window.tokenUuid);
                }
            });
        }

        // Handle refresh button
        const refreshBtn = document.getElementById('refresh-btn');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => {
                if (!window.tokenWs.isConnected) {
                    window.tokenWs.reconnectAttempts = 0;
                    window.tokenWs.connect();
                }
            });
        }
    }
});

// API call to cancel token
async function cancelToken(tokenUuid) {
    try {
        const response = await fetch(`/api/token/${tokenUuid}/cancel/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCsrfToken()
            }
        });

        const data = await response.json();

        if (data.success) {
            window.tokenWs.showNotification('Token cancelled successfully', 'success');
        } else {
            window.tokenWs.showError(data.error || 'Failed to cancel token');
        }
    } catch (error) {
        console.error('Cancel token error:', error);
        window.tokenWs.showError('Failed to cancel token. Please try again.');
    }
}

// Helper to get CSRF token
function getCsrfToken() {
    const cookie = document.cookie.split('; ').find(row => row.startsWith('csrftoken='));
    return cookie ? cookie.split('=')[1] : '';
}

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
    if (window.tokenWs) {
        window.tokenWs.disconnect();
    }
});