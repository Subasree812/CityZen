/* ============================================
   CityZen — Client-Side JavaScript
   ============================================ */

/**
 * Toggle password visibility for a given input field
 */
function togglePassword(inputId, btn) {
    const input = document.getElementById(inputId);
    if (!input) return;

    if (input.type === 'password') {
        input.type = 'text';
        btn.innerHTML = `
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/>
                <line x1="1" y1="1" x2="23" y2="23"/>
            </svg>`;
    } else {
        input.type = 'password';
        btn.innerHTML = `
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
                <circle cx="12" cy="12" r="3"/>
            </svg>`;
    }
}

/**
 * Password match validation for registration form
 */
document.addEventListener('DOMContentLoaded', function () {
    const password = document.getElementById('reg-password');
    const confirmPassword = document.getElementById('confirm_password');
    const matchMsg = document.getElementById('password-match-msg');

    if (password && confirmPassword && matchMsg) {
        function checkMatch() {
            if (confirmPassword.value === '') {
                matchMsg.textContent = '';
                matchMsg.className = 'password-match-msg';
                return;
            }
            if (password.value === confirmPassword.value) {
                matchMsg.textContent = '✓ Passwords match';
                matchMsg.className = 'password-match-msg match';
            } else {
                matchMsg.textContent = '✗ Passwords do not match';
                matchMsg.className = 'password-match-msg no-match';
            }
        }

        confirmPassword.addEventListener('input', checkMatch);
        password.addEventListener('input', checkMatch);
    }

    // Auto-dismiss flash messages after 5 seconds
    const flashMessages = document.querySelectorAll('.flash-message');
    flashMessages.forEach(function (msg) {
        setTimeout(function () {
            msg.style.animation = 'slideOutRight 0.3s ease forwards';
            setTimeout(function () {
                msg.remove();
            }, 300);
        }, 5000);
    });

    // Add input focus animation
    const inputs = document.querySelectorAll('.input-wrapper input, .input-wrapper select');
    inputs.forEach(function (input) {
        input.addEventListener('focus', function () {
            this.closest('.input-wrapper').classList.add('focused');
        });
        input.addEventListener('blur', function () {
            this.closest('.input-wrapper').classList.remove('focused');
        });
    });
});

// Add slideOutRight animation via JS since it's dynamic
const styleSheet = document.createElement('style');
styleSheet.textContent = `
    @keyframes slideOutRight {
        to {
            transform: translateX(120%);
            opacity: 0;
        }
    }
`;
document.head.appendChild(styleSheet);
