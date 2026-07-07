document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('registerForm');
    const errorBox = document.getElementById('registerError');

    function showError(msg) {
        errorBox.style.display = 'block';
        errorBox.textContent = msg;
    }

    form.addEventListener('submit', function(e) {
        e.preventDefault();
        const name = document.getElementById('name').value.trim();
        const email = document.getElementById('email').value.trim();
        const password = document.getElementById('password').value;
        const confirm = document.getElementById('confirm').value;

        const emailRegex = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
        if (!emailRegex.test(email)) {
            return showError('Please enter a valid email address');
        }
        if (!password || password.length < 8) {
            return showError('Password must be at least 8 characters');
        }
        if (password !== confirm) {
            return showError('Passwords do not match');
        }

        fetch('/api/register', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, email, password, confirm })
        })
        .then(res => res.json().then(body => ({ status: res.status, body })))
        .then(({ status, body }) => {
            if (status === 200) {
                window.location.href = '/login?registered=1';
            } else {
                showError(body.error || 'Registration failed');
            }
        })
        .catch(err => showError(err.message));
    });
});
