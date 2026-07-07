let selectedAction = null;
let selectedFile = null;

document.addEventListener('DOMContentLoaded', function() {
    const token = localStorage.getItem('jwt');
    if (!token) {
        window.location.href = '/login';
        return;
    }

    const uploadBtn = document.getElementById('uploadBtn');
    const fileInput = document.getElementById('fileInput');
    const actionMenuBtn = document.getElementById('actionMenuBtn');
    const actionMenu = document.getElementById('actionMenu');
    const selectedActionDiv = document.getElementById('selectedAction');
    const actionNameSpan = document.getElementById('actionName');
    const clearActionBtn = document.getElementById('clearActionBtn');
    const chatMessages = document.getElementById('chatMessages');
    const logoutBtn = document.getElementById('logoutBtn');
    const userDisplay = document.getElementById('userDisplay');

    if (userDisplay) {
        userDisplay.textContent = 'Logged in';
    }

    if (logoutBtn) {
        logoutBtn.addEventListener('click', function() {
            localStorage.removeItem('jwt');
            window.location.href = '/login';
        });
    }

    // Upload button click
    uploadBtn.addEventListener('click', function() {
        fileInput.click();
    });

    // File input change
    fileInput.addEventListener('change', function(e) {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            handleFileUpload(file);
        }
    });

    // Action menu button click
    actionMenuBtn.addEventListener('click', function(e) {
        e.stopPropagation();
        actionMenu.classList.toggle('show');
    });

    // Close action menu when clicking outside
    document.addEventListener('click', function(e) {
        if (!actionMenu.contains(e.target) && e.target !== actionMenuBtn) {
            actionMenu.classList.remove('show');
        }
    });

    // Action option selection
    const actionOptions = document.querySelectorAll('.action-option');
    actionOptions.forEach(option => {
        option.addEventListener('click', function() {
            selectedAction = this.dataset.action;
            const actionText = this.textContent;
            actionNameSpan.textContent = actionText;
            selectedActionDiv.style.display = 'flex';
            actionMenu.classList.remove('show');
            
            // If file is already selected, process it
            if (selectedFile) {
                processFile(selectedFile, selectedAction);
            }
        });
    });

    // Clear action
    clearActionBtn.addEventListener('click', function() {
        selectedAction = null;
        selectedActionDiv.style.display = 'none';
    });

    function handleFileUpload(file) {
        // Display uploaded file in chat
        displayUserMessage(file);
        
        // If action is already selected, process immediately
        if (selectedAction) {
            processFile(file, selectedAction);
        } else {
            // Show message to select action
            displayAssistantMessage('File uploaded! Please select an action (Summarize, Human Detection, or Object Detection) using the + button.');
        }
    }

    function displayUserMessage(file) {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message user';
        
        const isImage = file.type.startsWith('image/');
        const isVideo = file.type.startsWith('video/');
        
        let content = '';
        if (isImage) {
            const reader = new FileReader();
            reader.onload = function(e) {
                content = `<div class="message-content">
                    <img src="${e.target.result}" alt="Uploaded image">
                    <div class="message-meta">${file.name}</div>
                </div>`;
                messageDiv.innerHTML = `<div class="message-avatar">U</div>${content}`;
            };
            reader.readAsDataURL(file);
        } else if (isVideo) {
            const reader = new FileReader();
            reader.onload = function(e) {
                content = `<div class="message-content">
                    <video controls>
                        <source src="${e.target.result}" type="${file.type}">
                    </video>
                    <div class="message-meta">${file.name}</div>
                </div>`;
                messageDiv.innerHTML = `<div class="message-avatar">U</div>${content}`;
            };
            reader.readAsDataURL(file);
        }
        
        chatMessages.appendChild(messageDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    function displayAssistantMessage(text, imageUrl = null, videoUrl = null) {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message assistant';
        
        let content = `<div class="message-content">`;
        
        if (imageUrl) {
            content += `<img src="${imageUrl}" alt="Processed image">`;
        } else if (videoUrl) {
            content += `<video controls>
                <source src="${videoUrl}" type="video/mp4">
            </video>`;
        }
        
        if (text) {
            content += `<p>${text}</p>`;
        }
        
        content += `</div>`;
        
        messageDiv.innerHTML = `<div class="message-avatar">AI</div>${content}`;
        chatMessages.appendChild(messageDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    function displayLoadingMessage() {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message assistant';
        messageDiv.id = 'loadingMessage';
        messageDiv.innerHTML = `
            <div class="message-avatar">AI</div>
            <div class="message-content">
                <div class="loading"></div>
                <p>Processing...</p>
            </div>
        `;
        chatMessages.appendChild(messageDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    function removeLoadingMessage() {
        const loadingMsg = document.getElementById('loadingMessage');
        if (loadingMsg) {
            loadingMsg.remove();
        }
    }

    function processFile(file, action) {
        displayLoadingMessage();
        
        const formData = new FormData();
        formData.append('file', file);
        formData.append('action', action);
        
        fetch('/upload', {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${token}`
            },
            body: formData
        })
        .then(response => response.json().then(body => ({ status: response.status, body })))
        .then(({ status, body }) => {
            removeLoadingMessage();
            
            if (status === 401) {
                localStorage.removeItem('jwt');
                displayAssistantMessage('Session expired. Redirecting to login...');
                setTimeout(() => window.location.href = '/login', 1200);
                return;
            }

            if (body.success) {
                let message = body.message || '';
                
                if (body.type === 'image' && body.processed_file) {
                    displayAssistantMessage(message, body.processed_file, null);
                } else if (body.type === 'video' && body.processed_file) {
                    displayAssistantMessage(message, null, body.processed_file);
                } else {
                    displayAssistantMessage(message);
                }
            } else {
                displayAssistantMessage(`Error: ${body.error || 'Unknown error occurred'}`, null, null);
            }
        })
        .catch(error => {
            removeLoadingMessage();
            displayAssistantMessage(`Error: ${error.message}`, null, null);
        });
        
        // Reset file input
        fileInput.value = '';
        selectedFile = null;
    }
});


