/**
 * Main JavaScript functionality for the Deferral Management System
 */

// Global utility functions
window.DeferralApp = {
    // Show confirmation dialog
    confirm: function(message, callback) {
        if (confirm(message)) {
            callback();
        }
    },

    // Show loading state
    showLoading: function(element) {
        if (element) {
            element.innerHTML = '<i data-feather="loader" class="animate-spin h-4 w-4"></i> Loading...';
            feather.replace();
        }
    },

    // Hide loading state
    hideLoading: function(element, originalText) {
        if (element) {
            element.innerHTML = originalText;
            feather.replace();
        }
    },

    // Format date
    formatDate: function(dateString) {
        return new Date(dateString).toLocaleDateString();
    },

    // Show toast notification
    showToast: function(message, type = 'info') {
        // Simple toast implementation
        const toast = document.createElement('div');
        toast.className = `fixed top-4 right-4 p-4 rounded-md shadow-lg z-50 ${
            type === 'success' ? 'bg-green-500' : 
            type === 'error' ? 'bg-red-500' : 'bg-blue-500'
        } text-white`;
        toast.textContent = message;
        document.body.appendChild(toast);

        setTimeout(() => {
            toast.remove();
        }, 3000);
    }
};

// Deferral management functions
window.DeferralActions = {
    // Approve deferral
    approve: function(deferralId, action, comments = '') {
        const data = {
            action: action,
            comments: comments
        };

        fetch(`/deferrals/${deferralId}/approve`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(data)
        })
        .then(response => response.json())
        .then(data => {
            if (data.error) {
                DeferralApp.showToast(data.error, 'error');
            } else {
                DeferralApp.showToast('Action completed successfully', 'success');
                location.reload();
            }
        })
        .catch(error => {
            DeferralApp.showToast('An error occurred', 'error');
            console.error('Error:', error);
        });
    },

    // Extend deferral
    extend: function(deferralId, days, reason) {
        const data = {
            extension_days: days,
            reason: reason
        };

        fetch(`/deferrals/${deferralId}/extend`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(data)
        })
        .then(response => response.json())
        .then(data => {
            if (data.error) {
                DeferralApp.showToast(data.error, 'error');
            } else {
                DeferralApp.showToast('Deferral extended successfully', 'success');
                location.reload();
            }
        })
        .catch(error => {
            DeferralApp.showToast('An error occurred', 'error');
            console.error('Error:', error);
        });
    },

    // Upload document
    uploadDocument: function(deferralId, fileInput) {
        const formData = new FormData();
        formData.append('file', fileInput.files[0]);

        fetch(`/deferrals/${deferralId}/upload`, {
            method: 'POST',
            body: formData
        })
        .then(response => response.json())
        .then(data => {
            if (data.error) {
                DeferralApp.showToast(data.error, 'error');
            } else {
                DeferralApp.showToast('Document uploaded successfully', 'success');
                location.reload();
            }
        })
        .catch(error => {
            DeferralApp.showToast('An error occurred', 'error');
            console.error('Error:', error);
        });
    }
};

// Chart utilities
window.ChartUtils = {
    // Common chart options
    defaultOptions: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: {
                position: 'bottom'
            }
        }
    },

    // Color schemes
    colors: {
        primary: ['#3B82F6', '#1D4ED8', '#1E40AF', '#1E3A8A'],
        status: {
            'Active': '#10B981',
            'Pending': '#F59E0B', 
            'Expired': '#EF4444',
            'Regularized': '#6B7280'
        },
        aging: ['#10B981', '#F59E0B', '#F97316', '#EF4444']
    }
};

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    console.log('Chart utilities loaded');

    // Initialize feather icons
    if (typeof feather !== 'undefined') {
        feather.replace();
    }
});

// Type-specific form handling
function handleTypeChange(selectElement) {
    const selectedType = selectElement.value;
    console.log('Selected type changed:', selectedType);

    // Hide all type-specific sections
    const sections = document.querySelectorAll('[id$="-fields"]');
    sections.forEach(section => {
        section.style.display = 'none';
    });

    // Show the selected type section
    if (selectedType) {
        const targetSection = document.getElementById(`type-${selectedType}-fields`);
        if (targetSection) {
            targetSection.style.display = 'block';
        }
    }
}

// Form validation
function validateForm(formId) {
    const form = document.getElementById(formId);
    if (!form) return false;

    const requiredFields = form.querySelectorAll('[required]');
    let isValid = true;

    requiredFields.forEach(field => {
        if (!field.value.trim()) {
            isValid = false;
            field.classList.add('border-red-500');
        } else {
            field.classList.remove('border-red-500');
        }
    });

    return isValid;
}

// Initialize AJAX handlers
function initializeAjaxHandlers() {
    // Handle approval/rejection buttons
    const actionButtons = document.querySelectorAll('[data-action]');
    actionButtons.forEach(button => {
        button.addEventListener('click', function() {
            const action = this.dataset.action;
            const deferralId = this.dataset.deferralId;
            let comments = '';

            if (action === 'reject') {
                const commentsInput = document.getElementById('approval-comments');
                if (commentsInput) {
                    comments = commentsInput.value;
                    if (!comments.trim()) {
                        DeferralApp.showToast('Comments are required for rejection', 'error');
                        return;
                    }
                }
            }

            // Call the appropriate deferral action
            if (action === 'approve' || action === 'reject') {
                DeferralActions.approve(deferralId, action, comments);
            }
        });
    });

    // Handle extension request buttons
    const extensionButtons = document.querySelectorAll('[data-action="extend"]');
    extensionButtons.forEach(button => {
        button.addEventListener('click', function() {
            const deferralId = this.dataset.deferralId;
            const daysInput = document.getElementById('extension-days');
            const reasonInput = document.getElementById('extension-reason');

            const days = daysInput ? daysInput.value : 14;
            const reason = reasonInput ? reasonInput.value : '';

            if (!reason.trim()) {
                DeferralApp.showToast('Reason for extension is required', 'error');
                return;
            }

            DeferralActions.extend(deferralId, days, reason);
        });
    });

    // Handle document uploads
    const uploadButtons = document.querySelectorAll('[data-action="upload"]');
    uploadButtons.forEach(button => {
        button.addEventListener('click', function() {
            const deferralId = this.dataset.deferralId;
            const fileInput = document.getElementById(`file-upload-${deferralId}`);
            if (fileInput && fileInput.files.length > 0) {
                DeferralActions.uploadDocument(deferralId, fileInput);
            } else {
                DeferralApp.showToast('Please select a file to upload', 'error');
            }
        });
    });
}

// Initialize AJAX handlers when the DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    // Initialize feather icons
    if (typeof feather !== 'undefined') {
        feather.replace();
    }

    initializeAjaxHandlers();

    // Initialize file uploads
    const fileInputs = document.querySelectorAll('input[type="file"]');
    fileInputs.forEach(input => {
        input.addEventListener('change', function(e) {
            const file = e.target.files[0];
            if (file) {
                // Find associated display element for file name
                const fileNameDisplay = document.querySelector(`[data-file-name="${e.target.id}"]`);
                if (fileNameDisplay) {
                    fileNameDisplay.textContent = file.name;
                }
            }
        });
    });

    // Handle type change for forms
    const typeSelectors = document.querySelectorAll('select[data-type-selector]');
    typeSelectors.forEach(selector => {
        selector.addEventListener('change', function() {
            handleTypeChange(this);
        });
    });

    // Initialize form validation
    const forms = document.querySelectorAll('form[data-validate]');
    forms.forEach(form => {
        form.addEventListener('submit', function(e) {
            const formId = this.id;
            if (!validateForm(formId)) {
                e.preventDefault(); // Prevent submission if validation fails
                DeferralApp.showToast('Please fix the errors in the form', 'error');
            }
        });
    });
});

// Alpine.js integration
document.addEventListener('alpine:init', () => {
    Alpine.data('deferralForm', () => ({
        selectedType: '1',
        init() {
            this.$watch('selectedType', value => {
                console.log('Selected type changed:', value);
                this.updateFormFields();
            });
            this.updateFormFields(); // Initial call to set visibility
        },
        updateFormFields() {
            // Hide all type-specific sections
            const sections = document.querySelectorAll('[data-type-section]');
            sections.forEach(section => {
                section.style.display = 'none';
            });

            // Show the selected type section
            const selectedSection = document.querySelector(`[data-type-section="${this.selectedType}"]`);
            if (selectedSection) {
                selectedSection.style.display = 'block';
            }
        }
    }));

    Alpine.data('modal', () => ({
        open: false,
        toggle() {
            this.open = !this.open;
        },
        close() {
            this.open = false;
        }
    }));
});