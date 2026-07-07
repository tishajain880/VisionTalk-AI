import os
import re
import cv2
import numpy as np
from flask import Flask, render_template, request, jsonify, redirect, url_for
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from PIL import Image
import json
import base64
import mimetypes
from io import BytesIO
from datetime import datetime, timedelta, timezone
from functools import wraps
import jwt
from config import Config
import requests

app = Flask(__name__)
app.config.from_object(Config)

# Create upload directory
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('static/processed', exist_ok=True)

# Simple JSON user store helpers
def load_users():
    if not os.path.exists(app.config['USERS_DB_PATH']):
        return {}
    try:
        with open(app.config['USERS_DB_PATH'], 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def save_users(users):
    with open(app.config['USERS_DB_PATH'], 'w', encoding='utf-8') as f:
        json.dump(users, f, indent=2)


def ensure_demo_user():
    users = load_users()
    demo_email = app.config['DEMO_USER_EMAIL'].lower()
    if demo_email not in users:
        users[demo_email] = {
            'name': demo_email.split('@')[0] or 'User',
            'password': generate_password_hash(app.config['DEMO_USER_PASSWORD'])
        }
        save_users(users)


ensure_demo_user()

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def is_valid_email(email: str) -> bool:
    return bool(EMAIL_REGEX.match(email or ''))


def is_valid_password(password: str) -> bool:
    return password is not None and len(password) >= 8

def generate_jwt(user_id, email, name):
    now = datetime.now(timezone.utc)
    payload = {
        'sub': user_id,
        'email': email,
        'name': name,
        'exp': now + timedelta(hours=12),
        'iat': now
    }
    return jwt.encode(payload, app.config['SECRET_KEY'], algorithm='HS256')


def jwt_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get('Authorization', '')
        if not auth_header.startswith('Bearer '):
            return jsonify({'error': 'Missing or invalid Authorization header'}), 401
        token = auth_header.split(' ', 1)[1]
        try:
            payload = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
            request.user = payload
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Invalid token'}), 401
        return fn(*args, **kwargs)
    return wrapper

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def is_image(filename):
    return filename.rsplit('.', 1)[1].lower() in ['png', 'jpg', 'jpeg', 'gif']

def is_video(filename):
    return filename.rsplit('.', 1)[1].lower() in ['mp4', 'mov', 'avi', 'mkv']

def _save_binary_response(content_type, content, action_type, source_filename):
    """Persist binary response from Queen3 and return public path."""
    guessed_ext = mimetypes.guess_extension(content_type.split(';')[0]) or ''
    base_name = os.path.splitext(os.path.basename(source_filename))[0]
    output_filename = f"queen3_{action_type}_{base_name}{guessed_ext or os.path.splitext(source_filename)[1]}"
    output_path = os.path.join('static/processed', output_filename)
    with open(output_path, 'wb') as f:
        f.write(content)
    return f"/static/processed/{output_filename}"


def call_queen3_model(file_path, action_type, file_type):
    """Call Queen3 model API. Expects Queen3 to accept multipart/form-data with file.

    Returns either JSON from Queen3 or a dict containing a saved processed_file path.
    Falls back to None on any error, letting the caller decide on backup logic.
    """
    try:
        url = f"{app.config['QUEEN3_API_URL'].rstrip('/')}/{action_type}"
        mime = mimetypes.guess_type(file_path)[0] or 'application/octet-stream'
        with open(file_path, 'rb') as f:
            resp = requests.post(
                url,
                files={'file': (os.path.basename(file_path), f, mime)},
                data={'action': action_type, 'file_type': file_type},
                timeout=60
            )

        if not resp.ok:
            print(f"Queen3 error {resp.status_code}: {resp.text[:200]}")
            return None

        content_type = resp.headers.get('Content-Type', '').lower()
        if 'application/json' in content_type:
            data = resp.json()
            base64_blob = data.get('processed_base64') or data.get('processed_file_base64')
            if base64_blob:
                try:
                    binary = base64.b64decode(base64_blob)
                    processed_path = _save_binary_response(data.get('content_type', 'application/octet-stream'), binary, action_type, os.path.basename(file_path))
                    data['processed_file'] = processed_path
                except Exception:
                    pass
            return data

        if content_type.startswith('image/') or content_type.startswith('video/'):
            processed_path = _save_binary_response(content_type, resp.content, action_type, os.path.basename(file_path))
            return {'processed_file': processed_path, 'content_type': content_type}

        # Unknown content-type; try json fallback
        try:
            return resp.json()
        except Exception:
            return None

    except Exception as e:
        print(f"Error calling Queen3 model: {e}")
        return None


def build_summary_text(result, file_type):
    """Compose a concise summary string, folding in OCR when present."""
    if not result:
        return "No summary returned. Try again with a clearer file."

    summary = (result.get('summary') or result.get('message') or '').strip()
    ocr_text = (result.get('ocr_text') or result.get('ocr') or '').strip()
    if ocr_text:
        trimmed_ocr = (ocr_text[:180] + '…') if len(ocr_text) > 180 else ocr_text
        if summary:
            return f"{summary} | OCR: {trimmed_ocr}"
        return f"OCR: {trimmed_ocr}"

    return summary or "No summary returned. Try again with a clearer file."


def build_detection_message(action, count=None, source='queen3'):
    label = 'Humans' if action == 'human_detection' else 'Objects'
    parts = []
    if count is not None:
        parts.append(f"{label}: {count}")
    if source == 'fallback':
        parts.append('OpenCV fallback—may miss small/fast items')
    if source == 'queen3' and not parts:
        parts.append('Processed via Queen3')
    return " | ".join(parts) if parts else "Processed"


def detect_humans_opencv(image_path):
    """Detect humans using OpenCV's HOG descriptor (placeholder until Queen3 is integrated)"""
    image = cv2.imread(image_path)
    if image is None:
        return None, 0
    
    # Initialize HOG descriptor/person detector
    hog = cv2.HOGDescriptor()
    hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
    
    # Detect humans
    boxes, weights = hog.detectMultiScale(image, winStride=(8, 8), padding=(32, 32), scale=1.05)
    
    # Draw green bounding boxes
    human_count = len(boxes)
    for (x, y, w, h) in boxes:
        cv2.rectangle(image, (x, y), (x + w, y + h), (0, 255, 0), 2)
    
    # Add count label
    label = f"[HUMAN COUNT: {human_count}]"
    cv2.putText(image, label, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
    
    return image, human_count

def detect_objects_opencv(image_path):
    """Detect objects using OpenCV (placeholder until Queen3 is integrated)"""
    image = cv2.imread(image_path)
    if image is None:
        return None, 0
    
    # Load YOLO or use a simple object detector
    # For now, we'll use a slightly refined contour-based approach as placeholder
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    _, thresh = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    # Filter contours by area
    object_count = 0
    for contour in contours:
        area = cv2.contourArea(contour)
        if area > 500:  # Lower threshold to catch mid-size objects
            x, y, w, h = cv2.boundingRect(contour)
            cv2.rectangle(image, (x, y), (x + w, y + h), (0, 0, 255), 2)
            object_count += 1
    
    # Add count label
    label = f"[OBJECT COUNT: {object_count}]"
    cv2.putText(image, label, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
    
    return image, object_count

def process_video_humans(video_path, output_path):
    """Process video for human detection frame by frame"""
    cap = cv2.VideoCapture(video_path)
    fps = int(cap.get(cv2.CAP_PROP_FPS))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
    
    hog = cv2.HOGDescriptor()
    hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
    
    total_humans = 0
    frame_count = 0
    
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
        
        boxes, _ = hog.detectMultiScale(frame, winStride=(8, 8), padding=(32, 32), scale=1.05)
        
        for (x, y, w, h) in boxes:
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
        
        human_count = len(boxes)
        total_humans = max(total_humans, human_count)
        label = f"[HUMAN COUNT: {human_count}]"
        cv2.putText(frame, label, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        
        out.write(frame)
        frame_count += 1
    
    cap.release()
    out.release()
    
    return total_humans

def process_video_objects(video_path, output_path):
    """Process video for object detection frame by frame"""
    cap = cv2.VideoCapture(video_path)
    fps = int(cap.get(cv2.CAP_PROP_FPS))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
    
    total_objects = 0
    
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
        
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        object_count = 0
        for contour in contours:
            area = cv2.contourArea(contour)
            if area > 1000:
                x, y, w, h = cv2.boundingRect(contour)
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 0, 255), 2)
                object_count += 1
        
        total_objects = max(total_objects, object_count)
        label = f"[OBJECT COUNT: {object_count}]"
        cv2.putText(frame, label, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        
        out.write(frame)
    
    cap.release()
    out.release()
    
    return total_objects

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/login')
def login():
    return render_template('login.html')


@app.route('/register')
def register():
    return render_template('register.html')


@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.json or {}
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')

    if not is_valid_email(email):
        return jsonify({'error': 'Invalid email address'}), 400
    if not password:
        return jsonify({'error': 'Password is required'}), 400

    users = load_users()
    user_record = users.get(email)
    if user_record and check_password_hash(user_record.get('password', ''), password):
        name = user_record.get('name') or email.split('@')[0] or 'User'
        token = generate_jwt(email, email, name)
        return jsonify({'token': token, 'user': {'email': email, 'name': name}})

    return jsonify({'error': 'Invalid credentials'}), 401


@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.json or {}
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
    confirm = data.get('confirm', '')
    name = data.get('name', '').strip() or (email.split('@')[0] if email else '')

    if not is_valid_email(email):
        return jsonify({'error': 'Invalid email address'}), 400
    if not is_valid_password(password):
        return jsonify({'error': 'Password must be at least 8 characters'}), 400
    if password != confirm:
        return jsonify({'error': 'Passwords do not match'}), 400

    users = load_users()
    if email in users:
        return jsonify({'error': 'Email already registered'}), 409

    users[email] = {
        'name': name or 'User',
        'password': generate_password_hash(password)
    }
    save_users(users)
    return jsonify({'message': 'Registration successful. Please sign in.'})


@app.route('/api/me')
@jwt_required
def api_me():
    user = getattr(request, 'user', {})
    return jsonify({'user': {'id': user.get('sub'), 'email': user.get('email'), 'name': user.get('name')}})

@app.route('/upload', methods=['POST'])
@jwt_required
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    action = request.form.get('action', 'summarize')
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        file_type = 'image' if is_image(filename) else 'video'
        
        try:
            if action == 'summarize':
                result = call_queen3_model(filepath, 'summarize', file_type)
                summary = build_summary_text(result, file_type)

                return jsonify({
                    'success': True,
                    'type': 'text',
                    'action': 'summarize',
                    'file_type': file_type,
                    'filename': filename,
                    'message': summary
                })
            
            elif action == 'human_detection':
                queen_result = call_queen3_model(filepath, 'human_detection', file_type)

                if queen_result and queen_result.get('processed_file'):
                    count_val = queen_result.get('count') or queen_result.get('human_count')
                    message = queen_result.get('message') or build_detection_message('human_detection', count_val, 'queen3')
                    return jsonify({
                        'success': True,
                        'type': 'video' if file_type == 'video' else 'image',
                        'action': 'human_detection',
                        'file_type': file_type,
                        'filename': filename,
                        'processed_file': queen_result.get('processed_file'),
                        'count': count_val,
                        'message': message
                    })

                # Fallback to local OpenCV processing
                if file_type == 'image':
                    processed_image, count = detect_humans_opencv(filepath)
                    if processed_image is not None:
                        output_filename = f"processed_{filename}"
                        output_path = os.path.join('static/processed', output_filename)
                        cv2.imwrite(output_path, processed_image)
                        
                        return jsonify({
                            'success': True,
                            'type': 'image',
                            'action': 'human_detection',
                            'file_type': file_type,
                            'filename': filename,
                            'processed_file': f'/static/processed/{output_filename}',
                            'count': count,
                            'message': build_detection_message('human_detection', count, 'fallback')
                        })
                else:
                    output_filename = f"processed_{filename}"
                    output_path = os.path.join('static/processed', output_filename)
                    count = process_video_humans(filepath, output_path)
                    
                    return jsonify({
                        'success': True,
                        'type': 'video',
                        'action': 'human_detection',
                        'file_type': file_type,
                        'filename': filename,
                        'processed_file': f'/static/processed/{output_filename}',
                        'count': count,
                        'message': build_detection_message('human_detection', count, 'fallback')
                    })
            
            elif action == 'object_detection':
                queen_result = call_queen3_model(filepath, 'object_detection', file_type)

                if queen_result and queen_result.get('processed_file'):
                    count_val = queen_result.get('count') or queen_result.get('object_count') or (len(queen_result.get('detections', [])) if queen_result.get('detections') else None)
                    message = queen_result.get('message') or build_detection_message('object_detection', count_val, 'queen3')
                    return jsonify({
                        'success': True,
                        'type': 'video' if file_type == 'video' else 'image',
                        'action': 'object_detection',
                        'file_type': file_type,
                        'filename': filename,
                        'processed_file': queen_result.get('processed_file'),
                        'count': count_val,
                        'message': message
                    })

                # Fallback to local OpenCV processing
                if file_type == 'image':
                    processed_image, count = detect_objects_opencv(filepath)
                    if processed_image is not None:
                        output_filename = f"processed_{filename}"
                        output_path = os.path.join('static/processed', output_filename)
                        cv2.imwrite(output_path, processed_image)
                        
                        return jsonify({
                            'success': True,
                            'type': 'image',
                            'action': 'object_detection',
                            'file_type': file_type,
                            'filename': filename,
                            'processed_file': f'/static/processed/{output_filename}',
                            'count': count,
                            'message': build_detection_message('object_detection', count, 'fallback')
                        })
                else:
                    output_filename = f"processed_{filename}"
                    output_path = os.path.join('static/processed', output_filename)
                    count = process_video_objects(filepath, output_path)
                    
                    return jsonify({
                        'success': True,
                        'type': 'video',
                        'action': 'object_detection',
                        'file_type': file_type,
                        'filename': filename,
                        'processed_file': f'/static/processed/{output_filename}',
                        'count': count,
                        'message': build_detection_message('object_detection', count, 'fallback')
                    })
            
            return jsonify({'error': 'Invalid action'}), 400
            
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    
    return jsonify({'error': 'Invalid file type'}), 400

if __name__ == '__main__':
    # Allow overriding host/port via environment variables for flexibility during dev
    host = os.environ.get('HOST', '0.0.0.0')
    port = int(os.environ.get('PORT', 5000))
    print(f"Starting Tisha Project on {host}:{port} - JWT auth enabled")
    app.run(debug=True, host=host, port=port)

