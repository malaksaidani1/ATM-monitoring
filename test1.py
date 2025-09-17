import cv2
from ultralytics import YOLO

# Capture and save a test frame
cap = cv2.VideoCapture("http://192.168.1.93:8080/video")
ret, frame = cap.read()
cap.release()

if ret:
    # Save the raw frame
    cv2.imwrite("raw_frame.jpg", frame)
    
    # Convert color space (YOLO expects RGB)
    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    cv2.imwrite("converted_frame.jpg", frame_rgb)
    
    print("Frames saved successfully")
else:
    print("Failed to capture frame")