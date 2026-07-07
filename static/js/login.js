document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('loginForm');
    const errorBox = document.getElementById('loginError');
    const successBox = document.getElementById('loginSuccess');

    const params = new URLSearchParams(window.location.search);
    if (params.get('registered')) {
        successBox.style.display = 'block';
        successBox.textContent = 'Account created. Please sign in.';
    }

    form.addEventListener('submit', function(e) {
        e.preventDefault();
        const email = document.getElementById('email').value.trim();
        const password = document.getElementById('password').value;

        const emailRegex = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
        if (!emailRegex.test(email)) {
            errorBox.style.display = 'block';
            errorBox.textContent = 'Please enter a valid email address';
            return;
        }
        if (!password) {
            errorBox.style.display = 'block';
            errorBox.textContent = 'Password is required';
            return;
        }

        fetch('/api/login', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ email, password })
        })
        .then(res => res.json().then(body => ({ status: res.status, body })))
        .then(({ status, body }) => {
            if (status === 200 && body.token) {
                localStorage.setItem('jwt', body.token);
                window.location.href = '/';
            } else {
                errorBox.style.display = 'block';
                errorBox.textContent = body.error || 'Login failed';
            }
        })
        .catch(err => {
            errorBox.style.display = 'block';
            errorBox.textContent = err.message;
        });
    });
});

