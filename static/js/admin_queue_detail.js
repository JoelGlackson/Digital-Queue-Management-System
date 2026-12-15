// Admin Queue Detail Page - Interaction Logic

document.addEventListener('DOMContentLoaded', () => {
    const queueId = window.queueId;
    if (!queueId) return;

    // Refresh token table periodically
    document.getElementById('refresh-tokens').addEventListener('click', () => {
        window.location.reload();
    });

    // Filter tokens
    document.getElementById('status-filter').addEventListener('change', (e) => {
        const filter = e.target.value;
        const rows = document.querySelectorAll('#tokens-table tbody tr');
        rows.forEach(row => {
            if (filter === '' || row.dataset.status === filter) {
                row.style.display = '';
            } else {
                row.style.display = 'none';
            }
        });
    });

    // Call Next Modal setup
    const callNextModal = document.getElementById('callNextModal');
    if (callNextModal) {
        callNextModal.addEventListener('show.bs.modal', () => {
            // Find first waiting token
            const firstWaitingRow = document.querySelector('.token-row.waiting');
            const info = document.getElementById('next-token-info');
            if (firstWaitingRow) {
                const tokenNumber = firstWaitingRow.querySelector('strong').textContent;
                info.textContent = tokenNumber;
            } else {
                info.textContent = 'No tokens waiting';
                document.getElementById('confirm-call-next').disabled = true;
            }
        });
    }

    // Call Next action
    document.getElementById('confirm-call-next').addEventListener('click', async () => {
        const firstWaitingRow = document.querySelector('.token-row.waiting');
        if (firstWaitingRow) {
            const tokenUuid = firstWaitingRow.dataset.tokenUuid;
            await performTokenAction(tokenUuid, 'call');
        }
    });

    // Individual Token Actions
    document.querySelectorAll('.call-btn').forEach(btn => {
        btn.addEventListener('click', () => performTokenAction(btn.dataset.tokenUuid, 'call'));
    });
    document.querySelectorAll('.serve-btn').forEach(btn => {
        btn.addEventListener('click', () => performTokenAction(btn.dataset.tokenUuid, 'serve'));
    });
    document.querySelectorAll('.complete-btn').forEach(btn => {
        btn.addEventListener('click', () => performTokenAction(btn.dataset.tokenUuid, 'complete'));
    });
    document.querySelectorAll('.cancel-btn').forEach(btn => {
        btn.addEventListener('click', () => performTokenAction(btn.dataset.tokenUuid, 'no_show'));
    });
});

async function performTokenAction(tokenUuid, action) {
    try {
        const response = await fetch(`/api/admin/token/${tokenUuid}/${action}/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCsrfToken()
            }
        });

        const data = await response.json();

        if (data.success) {
            window.location.reload();
        } else {
            alert(data.error || 'Failed to perform action');
        }
    } catch (error) {
        console.error('Action error:', error);
        alert('An error occurred. Please try again.');
    }
}

// Helper to get CSRF token
function getCsrfToken() {
    const cookie = document.cookie.split('; ').find(row => row.startsWith('csrftoken='));
    return cookie ? cookie.split('=')[1] : '';
}