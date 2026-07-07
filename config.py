import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'your-secret-key-change-in-production'

    # Demo JWT auth credentials (replace with real user management in production)
    DEMO_USER_EMAIL = os.environ.get('DEMO_USER_EMAIL') or 'user@example.com'
    DEMO_USER_PASSWORD = os.environ.get('DEMO_USER_PASSWORD') or 'changeme123'

    # Simple user store (JSON file)
    USERS_DB_PATH = os.environ.get('USERS_DB_PATH') or 'users.json'

    # Queen3 model configuration
    QUEEN3_API_URL = os.environ.get('QUEEN3_API_URL') or 'http://localhost:8000'

    # Upload configuration
    UPLOAD_FOLDER = 'uploads'
    MAX_CONTENT_LENGTH = 500 * 1024 * 1024  # 500MB max file size
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'mp4', 'mov', 'avi', 'mkv'}


