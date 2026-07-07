# Quick Start Guide

## ✅ Application Status: RUNNING

The Flask application is currently running and accessible at:

**http://localhost:5000**

## How to Access

1. **Open your web browser** and navigate to:
   ```
   http://localhost:5000
   ```

2. **Login Page**: You'll be redirected to the login page where you can sign in with Google.

3. **Note**: Since Google OAuth credentials are not configured yet, the app will use a mock user for testing.

## Testing the Application

### Without Google OAuth Setup:
- The app will automatically log you in as a test user
- You can immediately start using the chat interface

### With Google OAuth Setup:
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create OAuth 2.0 credentials
3. Update `config.py` with your credentials:
   ```python
   GOOGLE_CLIENT_ID = 'your-actual-client-id'
   GOOGLE_CLIENT_SECRET = 'your-actual-client-secret'
   ```
4. Restart the application

## Using the Application

1. **Upload Files**: Click the 📎 (paperclip) icon to upload images or videos
2. **Select Action**: Click the ➕ (plus) icon to choose:
   - **Summarize**: Get text summary
   - **Human Detection**: Detect humans with green boxes
   - **Object Detection**: Detect objects with red boxes
3. **View Results**: Results appear in the chat interface

## Stopping the Application

To stop the running server, press `Ctrl+C` in the terminal where it's running, or:

```bash
pkill -f "python3 app.py"
```

## Restarting the Application

```bash
cd /home/stuti/Desktop/tishaproject
python3 app.py
```

Or use the run script:
```bash
./run.sh
```

## Troubleshooting

- **Port 5000 already in use**: Change the port in `app.py` (last line)
- **Import errors**: Make sure all dependencies are installed: `pip3 install -r requirements.txt`
- **File upload errors**: Check that `uploads/` and `static/processed/` directories exist

