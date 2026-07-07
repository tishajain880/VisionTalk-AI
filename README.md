# Tisha Project - AI-Powered Media Analysis

A Flask-based web application with Google OAuth authentication that provides AI-powered analysis of images and videos using the Queen3 model.

## Features

- **Google OAuth Authentication**: Secure login with Google accounts
- **ChatGPT-style Interface**: Modern, intuitive chat interface
- **File Upload**: Upload images and videos via paperclip icon
- **Three Analysis Actions**:
  - **Summarize**: Generate text summaries of images/videos
  - **Human Detection**: Detect humans with green bounding boxes
  - **Object Detection**: Detect objects with red bounding boxes
- **Video Processing**: Frame-by-frame processing for videos
- **Real-time Results**: Instant display of processed results in chat

## Setup Instructions

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Google OAuth

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Enable Google+ API
4. Create OAuth 2.0 credentials
5. Add authorized redirect URIs: `http://localhost:5000/auth/google/callback`
6. Update `config.py` with your credentials:
   ```python
   GOOGLE_CLIENT_ID = 'your-client-id'
   GOOGLE_CLIENT_SECRET = 'your-client-secret'
   ```

If you see a Google error page saying "Access blocked: Authorization Error" with "Error 401: invalid_client", it usually means the OAuth Client ID is wrong, missing, or not a Web application type. Common fixes:

- Verify the client ID ends with `.apps.googleusercontent.com`.
- Make sure you created an OAuth Client ID of type "Web application" (not OAuth client for other platforms).
- In the Cloud Console, under Credentials -> OAuth 2.0 Client IDs, ensure the Authorized redirect URIs includes:
   `http://localhost:5000/auth/google/callback`
- Export the values to your environment instead of editing files directly:

```bash
export GOOGLE_CLIENT_ID="your-actual-client-id.apps.googleusercontent.com"
export GOOGLE_CLIENT_SECRET="your-actual-client-secret"
```

Then run the app in the same shell so Flask picks up the env vars:

```bash
python app.py
```

### 3. Configure Queen3 Model

Update the `QUEEN3_API_URL` in `config.py` with your Queen3 model endpoint, or modify the `call_queen3_model()` function in `app.py` to integrate with your model.

### 4. Run the Application

```bash
python app.py
```

The application will be available at `http://localhost:5000`

## Project Structure

```
tishaproject/
├── app.py                 # Main Flask application
├── config.py             # Configuration settings
├── requirements.txt      # Python dependencies
├── templates/
│   ├── index.html       # Main chat interface
│   └── login.html      # Login page
├── static/
│   ├── css/
│   │   └── style.css   # Stylesheet
│   └── js/
│       ├── main.js     # Main JavaScript logic
│       └── login.js    # Login page JavaScript
├── uploads/            # Uploaded files (created automatically)
└── static/processed/   # Processed files (created automatically)
```

## Usage

1. **Login**: Sign in with your Google account
2. **Upload File**: Click the paperclip icon to upload an image or video
3. **Select Action**: Click the "+" icon and choose:
   - Summarize
   - Human Detection
   - Object Detection
4. **View Results**: Results appear in the chat interface

## Notes

- The current implementation uses OpenCV's HOG descriptor for human detection as a placeholder. Replace with actual Queen3 model integration.
- Object detection uses a simple contour-based approach as a placeholder. Replace with Queen3 model integration.
- File uploads are limited to 500MB by default (configurable in `config.py`).
- Supported formats: PNG, JPG, JPEG, GIF, MP4, MOV, AVI, MKV

## Development

To integrate with the actual Queen3 model, modify the `call_queen3_model()` function in `app.py` to make API calls to your Queen3 endpoint.

## License

MIT License


