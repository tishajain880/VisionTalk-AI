from fastapi import FastAPI, File, UploadFile, Form
from fastapi.responses import JSONResponse, FileResponse
import cv2
import numpy as np
from PIL import Image
import io
import os
from typing import Optional

# Try to import OCR, make it optional
try:
    import pytesseract
    OCR_AVAILABLE = True
    print("Tesseract OCR available")
except ImportError:
    OCR_AVAILABLE = False
    print("Tesseract OCR not available - install pytesseract and Tesseract for text detection")

app = FastAPI()

# YOLO setup for Queen3
YOLO_NET = None
YOLO_CLASSES = []
YOLO_OUTPUT_LAYERS = []

def load_yolo():
    global YOLO_NET, YOLO_CLASSES, YOLO_OUTPUT_LAYERS
    if YOLO_NET is not None:
        return
    
    try:
        weights_path = 'yolov4-tiny.weights'
        cfg_path = 'yolov4-tiny.cfg'
        names_path = 'coco.names'
        
        # Download if missing
        if not os.path.exists(weights_path):
            print('Downloading YOLOv4-tiny weights...')
            import urllib.request
            urllib.request.urlretrieve(
                'https://github.com/AlexeyAB/darknet/releases/download/darknet_yolo_v4_pre/yolov4-tiny.weights',
                weights_path
            )
        
        if not os.path.exists(cfg_path):
            print('Downloading YOLOv4-tiny config...')
            import urllib.request
            urllib.request.urlretrieve(
                'https://raw.githubusercontent.com/AlexeyAB/darknet/master/cfg/yolov4-tiny.cfg',
                cfg_path
            )
        
        if not os.path.exists(names_path):
            print('Downloading COCO class names...')
            import urllib.request
            urllib.request.urlretrieve(
                'https://raw.githubusercontent.com/pjreddie/darknet/master/data/coco.names',
                names_path
            )
        
        with open(names_path, 'r') as f:
            YOLO_CLASSES = [line.strip() for line in f.readlines()]
        
        YOLO_NET = cv2.dnn.readNet(weights_path, cfg_path)
        YOLO_NET.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
        YOLO_NET.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
        
        layer_names = YOLO_NET.getLayerNames()
        YOLO_OUTPUT_LAYERS = [layer_names[i - 1] for i in YOLO_NET.getUnconnectedOutLayers()]
        print('Queen3 YOLO model loaded successfully')
    except Exception as e:
        print(f'Error loading YOLO: {e}')
        YOLO_NET = None


@app.on_event("startup")
async def startup_event():
    load_yolo()


@app.post("/summarize")
async def summarize(file: UploadFile = File(...), action: Optional[str] = Form(None), file_type: Optional[str] = Form(None)):
    """Comprehensive image summary with object detection, OCR, and activity inference"""
    load_yolo()
    contents = await file.read()
    
    # Convert to numpy array
    nparr = np.frombuffer(contents, np.uint8)
    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    if image is None or YOLO_NET is None:
        return JSONResponse(content={"summary": "Unable to process the file.", "message": "Unable to process the file."})
    
    # YOLO object detection
    height, width = image.shape[:2]
    blob = cv2.dnn.blobFromImage(image, 1/255.0, (416, 416), swapRB=True, crop=False)
    YOLO_NET.setInput(blob)
    outputs = YOLO_NET.forward(YOLO_OUTPUT_LAYERS)
    
    detected_objects = {}
    
    for output in outputs:
        for detection in output:
            scores = detection[5:]
            class_id = np.argmax(scores)
            confidence = scores[class_id]
            
            if confidence > 0.5 and class_id < len(YOLO_CLASSES):
                class_name = YOLO_CLASSES[class_id]
                detected_objects[class_name] = detected_objects.get(class_name, 0) + 1
    
    # OCR text detection (optional)
    detected_text = []
    if OCR_AVAILABLE:
        try:
            # Convert BGR to RGB for pytesseract
            rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(rgb_image)
            text = pytesseract.image_to_string(pil_image)
            # Filter out empty lines and short noise
            detected_text = [line.strip() for line in text.split('\n') if line.strip() and len(line.strip()) > 2]
        except Exception as e:
            print(f"OCR error: {e}")
    
    # Build comprehensive summary
    summary_parts = []
    
    # 1. People count and activity inference
    people_count = detected_objects.get('person', 0)
    if people_count > 0:
        if people_count == 1:
            summary_parts.append("There is 1 person in the image")
        else:
            summary_parts.append(f"There are {people_count} people in the image")
        
        # Infer activity from objects
        activity = infer_activity(detected_objects)
        if activity:
            summary_parts.append(f"They appear to be {activity}")
    
    # 2. Main objects and scene description
    if detected_objects:
        # Filter out person since we already mentioned it
        other_objects = {k: v for k, v in detected_objects.items() if k != 'person'}
        
        if other_objects:
            items = []
            for obj, count in sorted(other_objects.items(), key=lambda x: x[1], reverse=True)[:5]:
                if count > 1:
                    items.append(f"{count} {obj}s")
                else:
                    items.append(f"a {obj}")
            
            if items:
                summary_parts.append(f"The image contains {', '.join(items)}")
    
    # 3. Setting/environment inference
    setting = infer_setting(detected_objects)
    if setting:
        summary_parts.append(f"The setting appears to be {setting}")
    
    # 4. Text content
    if detected_text:
        if len(detected_text) == 1:
            summary_parts.append(f'Visible text reads: "{detected_text[0]}"')
        elif len(detected_text) <= 3:
            text_list = ", ".join([f'"{t}"' for t in detected_text])
            summary_parts.append(f'Visible text includes: {text_list}')
        else:
            text_list = ", ".join([f'"{t}"' for t in detected_text[:3]])
            summary_parts.append(f'Multiple text elements are visible, including: {text_list}...')
    
    # Combine all parts
    if not summary_parts:
        summary = "This image appears to be abstract or contains no clearly identifiable objects or text."
    else:
        summary = ". ".join(summary_parts) + "."
    
    return JSONResponse(content={"summary": summary, "message": summary})


def infer_activity(objects):
    """Infer human activity from detected objects"""
    activities = []
    
    # Sports activities
    sports = ['sports ball', 'baseball bat', 'baseball glove', 'skateboard', 'surfboard', 
              'tennis racket', 'frisbee', 'skis', 'snowboard', 'kite']
    if any(obj in objects for obj in sports):
        if 'sports ball' in objects or 'tennis racket' in objects:
            activities.append("playing sports")
        elif 'skateboard' in objects:
            activities.append("skateboarding")
        elif 'surfboard' in objects:
            activities.append("surfing")
        else:
            activities.append("engaged in recreational activities")
    
    # Eating/dining
    food_items = ['fork', 'knife', 'spoon', 'bowl', 'cup', 'bottle', 'wine glass', 
                  'pizza', 'donut', 'cake', 'sandwich', 'hot dog', 'banana', 'apple', 'orange']
    dining = ['dining table', 'chair']
    if any(obj in objects for obj in food_items) or any(obj in objects for obj in dining):
        activities.append("dining or having a meal")
    
    # Work/computer use
    if 'laptop' in objects or 'keyboard' in objects or 'mouse' in objects:
        activities.append("working on a computer")
    
    # Relaxation
    if 'couch' in objects or 'bed' in objects:
        activities.append("relaxing")
    
    # Transportation
    vehicles = ['car', 'motorcycle', 'bus', 'train', 'truck', 'boat', 'airplane']
    if 'bicycle' in objects:
        activities.append("cycling")
    elif any(obj in objects for obj in vehicles):
        activities.append("traveling")
    
    # Reading
    if 'book' in objects:
        activities.append("reading")
    
    # Phone use
    if 'cell phone' in objects:
        activities.append("using a mobile phone")
    
    return activities[0] if activities else None


def infer_setting(objects):
    """Infer the setting/location from detected objects"""
    # Indoor settings
    if 'couch' in objects or 'bed' in objects or 'tv' in objects:
        return "an indoor living space"
    if 'dining table' in objects and 'chair' in objects:
        return "a dining area"
    if 'toilet' in objects or 'sink' in objects:
        return "a bathroom"
    if 'oven' in objects or 'refrigerator' in objects or 'microwave' in objects:
        return "a kitchen"
    
    # Outdoor settings
    outdoor_items = ['bench', 'potted plant', 'traffic light', 'stop sign', 'parking meter']
    vehicles = ['car', 'motorcycle', 'bus', 'train', 'truck']
    if any(obj in objects for obj in outdoor_items) or any(obj in objects for obj in vehicles):
        return "an outdoor location"
    
    # Office
    if 'laptop' in objects and 'keyboard' in objects and 'mouse' in objects:
        return "an office or workspace"
    
    return None


@app.post("/human_detection")
async def human_detection(file: UploadFile = File(...), action: Optional[str] = Form(None), file_type: Optional[str] = Form(None)):
    """Detect humans in image or video"""
    load_yolo()
    contents = await file.read()
    
    # Convert to numpy array
    nparr = np.frombuffer(contents, np.uint8)
    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    if image is None or YOLO_NET is None:
        return JSONResponse(content={"error": "Failed to process image"}, status_code=500)
    
    height, width = image.shape[:2]
    blob = cv2.dnn.blobFromImage(image, 1/255.0, (416, 416), swapRB=True, crop=False)
    YOLO_NET.setInput(blob)
    outputs = YOLO_NET.forward(YOLO_OUTPUT_LAYERS)
    
    boxes = []
    confidences = []
    
    for output in outputs:
        for detection in output:
            scores = detection[5:]
            class_id = np.argmax(scores)
            confidence = scores[class_id]
            
            # COCO class 0 is 'person'
            if class_id == 0 and confidence > 0.5:
                center_x = int(detection[0] * width)
                center_y = int(detection[1] * height)
                w = int(detection[2] * width)
                h = int(detection[3] * height)
                x = int(center_x - w / 2)
                y = int(center_y - h / 2)
                boxes.append([x, y, w, h])
                confidences.append(float(confidence))
    
    indices = cv2.dnn.NMSBoxes(boxes, confidences, 0.5, 0.4)
    flat_indices = [int(i[0] if isinstance(i, (list, tuple, np.ndarray)) else i) for i in indices] if len(indices) > 0 else []
    human_count = len(flat_indices)
    
    for i in flat_indices:
        x, y, w, h = boxes[i]
        cv2.rectangle(image, (x, y), (x + w, y + h), (0, 255, 0), 2)
    
    label = f"[HUMAN COUNT: {human_count}]"
    cv2.putText(image, label, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
    
    # Save processed image
    output_path = f"static/processed/queen3_human_{file.filename}"
    os.makedirs("static/processed", exist_ok=True)
    cv2.imwrite(output_path, image)
    
    return JSONResponse(content={
        "count": human_count,
        "human_count": human_count,
        "message": f"[HUMAN COUNT: {human_count}]",
        "processed_file": f"/{output_path}"
    })


@app.post("/object_detection")
async def object_detection(file: UploadFile = File(...), action: Optional[str] = Form(None), file_type: Optional[str] = Form(None)):
    """Detect objects in image or video"""
    load_yolo()
    contents = await file.read()
    
    # Convert to numpy array
    nparr = np.frombuffer(contents, np.uint8)
    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    if image is None or YOLO_NET is None:
        return JSONResponse(content={"error": "Failed to process image"}, status_code=500)
    
    height, width = image.shape[:2]
    blob = cv2.dnn.blobFromImage(image, 1/255.0, (416, 416), swapRB=True, crop=False)
    YOLO_NET.setInput(blob)
    outputs = YOLO_NET.forward(YOLO_OUTPUT_LAYERS)
    
    boxes = []
    confidences = []
    class_ids = []
    
    for output in outputs:
        for detection in output:
            scores = detection[5:]
            class_id = np.argmax(scores)
            confidence = scores[class_id]
            
            if confidence > 0.5:
                center_x = int(detection[0] * width)
                center_y = int(detection[1] * height)
                w = int(detection[2] * width)
                h = int(detection[3] * height)
                x = int(center_x - w / 2)
                y = int(center_y - h / 2)
                boxes.append([x, y, w, h])
                confidences.append(float(confidence))
                class_ids.append(class_id)
    
    indices = cv2.dnn.NMSBoxes(boxes, confidences, 0.5, 0.4)
    flat_indices = [int(i[0] if isinstance(i, (list, tuple, np.ndarray)) else i) for i in indices] if len(indices) > 0 else []
    object_count = len(flat_indices)
    
    for i in flat_indices:
        x, y, w, h = boxes[i]
        cv2.rectangle(image, (x, y), (x + w, y + h), (0, 0, 255), 2)
        if class_ids[i] < len(YOLO_CLASSES):
            label_text = YOLO_CLASSES[class_ids[i]]
            cv2.putText(image, label_text, (x, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
    
    label = f"[OBJECT COUNT: {object_count}]"
    cv2.putText(image, label, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
    
    # Save processed image
    output_path = f"static/processed/queen3_object_{file.filename}"
    os.makedirs("static/processed", exist_ok=True)
    cv2.imwrite(output_path, image)
    
    return JSONResponse(content={
        "count": object_count,
        "object_count": object_count,
        "message": f"[OBJECT COUNT: {object_count}]",
        "processed_file": f"/{output_path}"
    })


@app.get("/")
async def root():
    return {"status": "Queen3 API is running", "endpoints": ["/summarize", "/human_detection", "/object_detection"]}
