// Queue Detail Page - WebSocket and UI Logic
let ws = null;
let reconnectAttempts = 0;
const maxReconnectAttempts = 5;

function connectWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/queue/${window.queueId}/`;

    ws = new WebSocket(wsUrl);

    ws.onopen = function() {
        console.log('WebSocket connected to queue updates');
        reconnectAttempts = 0;
    };

    ws.onmessage = function(event) {
        const data = JSON.parse(event.data);
        handleQueueUpdate(data);
    };

    ws.onclose = function() {
        console.log('WebSocket disconnected');
        if (reconnectAttempts < maxReconnectAttempts) {
            reconnectAttempts++;
            setTimeout(connectWebSocket, 1000 * reconnectAttempts);
        }
    };

    ws.onerror = function(error) {
        console.error('WebSocket error:', error);
    };
}

function handleQueueUpdate(data) {
    if (data.type === 'queue_status') {
        updateQueueDisplay(data);
    } else if (data.type === 'token_update' && window.tokenUuid && data.token_uuid === window.tokenUuid) {
        updateTokenDisplay(data);
    } else if (data.type === 'serving_update') {
        updateServingDisplay(data);
    }
}

function updateQueueDisplay(data) {
    if (data.waiting_count !== undefined) {
        document.getElementById('waiting-count').textContent = data.waiting_count;
    }
}

function updateTokenDisplay(data) {
    if (data.position !== undefined) {
        document.getElementById('position-number').textContent = data.position;
        const circle = document.getElementById('position-circle');
        circle.className = 'position-circle waiting pulse';
    }
    if (data.estimated_wait_time !== undefined) {
        document.getElementById('wait-time').textContent = data.estimated_wait_time + ' min';
    }
    if (data.status !== undefined) {
        document.getElementById('token-status-badge').textContent = data.status;
        const badge = document.getElementById('token-status-badge');
        badge.className = 'badge ' + getStatusBadgeClass(data.status);

        // Disable/enable cancel button based on status
        const cancelBtn = document.getElementById('cancel-btn');
        if (data.status === 'waiting' || data.status === 'serving') {
            cancelBtn.disabled = false;
        } else {
            cancelBtn.disabled = true;
        }
    }
}

function updateServingDisplay(data) {
    const servingInfo = document.getElementById('serving-info');
    if (data.token_number) {
        servingInfo.innerHTML = `
            <div class="p-3 bg-light rounded">
                <h3 class="text-success mb-1">Token #${data.token_number}</h3>
                <p class="text-muted mb-0">${data.user_name || ''}</p>
            </div>
        `;
    } else {
        servingInfo.innerHTML = '<p class="text-muted mb-0">No one is currently being served</p>';
    }
}

function getStatusBadgeClass(status) {
    switch(status) {
        case 'waiting': return 'bg-warning text-dark';
        case 'serving': return 'bg-success';
        case 'completed': return 'bg-secondary';
        case 'cancelled': return 'bg-danger';
        case 'no_show': return 'bg-dark';
        default: return 'bg-secondary';
    }
}

// Join Queue Form Handler
document.addEventListener('DOMContentLoaded', function() {
    const joinForm = document.getElementById('join-form');
    if (joinForm) {
        joinForm.addEventListener('submit', function(e) {
            e.preventDefault();
            joinQueue();
        });
    }

    const refreshBtn = document.getElementById('refresh-btn');
    if (refreshBtn) {
        refreshBtn.addEventListener('click', refreshTokenStatus);
    }

    const cancelBtn = document.getElementById('cancel-btn');
    if (cancelBtn) {
        cancelBtn.addEventListener('click', cancelToken);
    }

    // Connect WebSocket if we have a queue ID
    if (window.queueId) {
        connectWebSocket();
    }
});

async function joinQueue() {
    const joinBtn = document.getElementById('join-btn');
    const userName = document.getElementById('user_name').value.trim();
    const userPhone = document.getElementById('user_phone').value.trim();
    const userEmail = document.getElementById('user_email').value.trim();

    if (!userName) {
        alert('Please enter your name');
        return;
    }

    joinBtn.disabled = true;
    joinBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Joining...';

    try {
        const response = await fetch(`/api/queue/${window.queueId}/join/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken'),
            },
            body: JSON.stringify({
                user_name: userName,
                user_phone: userPhone,
                user_email: userEmail,
            }),
        });

        const data = await response.json();

        if (data.success) {
            // Store token UUID
            window.tokenUuid = data.token.uuid;

            // Update UI
            document.getElementById('join-form-section').classList.add('d-none');
            const tokenSection = document.getElementById('token-section');
            tokenSection.classList.remove('d-none');
            tokenSection.dataset.tokenUuid = data.token.uuid;

            document.getElementById('position-number').textContent = data.token.position;
            document.getElementById('token-number').textContent = data.token.token_number;
            document.getElementById('wait-time').textContent = data.token.estimated_wait_time + ' min';
            document.getElementById('token-status-badge').textContent = data.token.status;
            document.getElementById('token-status-badge').className = 'badge ' + getStatusBadgeClass(data.token.status);

            // Update share link
            document.getElementById('token-link').textContent = window.location.origin + '/token/' + data.token.uuid + '/';

            // Update WebSocket connection for token-specific updates
            if (ws) {
                ws.close();
            }
            connectWebSocket();
        } else {
            alert('Error: ' + data.error);
        }
    } catch (error) {
        alert('Network error. Please try again.');
        console.error(error);
    } finally {
        joinBtn.disabled = false;
        joinBtn.innerHTML = '<i class="bi bi-ticket-perforated me-2"></i>Get My Token';
    }
}

async function refreshTokenStatus() {
    if (!window.tokenUuid) return;

    const refreshBtn = document.getElementById('refresh-btn');
    refreshBtn.disabled = true;
    refreshBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Refreshing...';

    try {
        const response = await fetch(`/api/token/${window.tokenUuid}/status/`);
        const data = await response.json();

        if (data.position !== undefined) {
            document.getElementById('position-number').textContent = data.position;
        }
        if (data.estimated_wait_time !== undefined) {
            document.getElementById('wait-time').textContent = data.estimated_wait_time + ' min';
        }
        if (data.status !== undefined) {
            document.getElementById('token-status-badge').textContent = data.status;
            document.getElementById('token-status-badge').className = 'badge ' + getStatusBadgeClass(data.status);

            const cancelBtn = document.getElementById('cancel-btn');
            if (data.status === 'waiting' || data.status === 'serving') {
                cancelBtn.disabled = false;
            } else {
                cancelBtn.disabled = true;
            }
        }
    } catch (error) {
        console.error('Failed to refresh status:', error);
    } finally {
        refreshBtn.disabled = false;
        refreshBtn.innerHTML = '<i class="bi bi-arrow-clockwise me-1"></i>Refresh Status';
    }
}

async function cancelToken() {
    if (!window.tokenUuid) return;

    if (!confirm('Are you sure you want to cancel your token? This cannot be undone.')) {
        return;
    }

    const cancelBtn = document.getElementById('cancel-btn');
    cancelBtn.disabled = true;
    cancelBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Cancelling...';

    try {
        const response = await fetch(`/api/token/${window.tokenUuid}/cancel/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken'),
            },
        });

        const data = await response.json();

        if (data.success) {
            // Reset UI to join form
            document.getElementById('token-section').classList.add('d-none');
            document.getElementById('join-form-section').classList.remove('d-none');
            document.getElementById('join-form').reset();
            window.tokenUuid = '';

            alert('Token cancelled successfully');
        } else {
            alert('Error: ' + data.error);
        }
    } catch (error) {
        alert('Network error. Please try again.');
        console.error(error);
    } finally {
        cancelBtn.disabled = false;
        cancelBtn.innerHTML = '<i class="bi bi-x-circle me-1"></i>Cancel Token';
    }
}

function copyTokenLink() {
    const linkElement = document.getElementById('token-link');
    const text = linkElement.textContent.trim();

    navigator.clipboard.writeText(text).then(() => {
        const btn = document.querySelector('button[onclick="copyTokenLink()"]');
        const originalText = btn.innerHTML;
        btn.innerHTML = '<i class="bi bi-check me-1"></i>Copied!';
        btn.classList.remove('btn-outline-secondary');
        btn.classList.add('btn-success');
        setTimeout(() => {
            btn.innerHTML = originalText;
            btn.classList.remove('btn-success');
            btn.classList.add('btn-outline-secondary');
        }, 2000);
    }).catch(err => {
        console.error('Failed to copy:', err);
        alert('Failed to copy link. Please copy manually.');
    });
}

function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}