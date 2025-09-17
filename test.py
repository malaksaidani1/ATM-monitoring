from ultralytics import YOLO
import cv2

model = YOLO("best.pt")

# Test with a static image
img = cv2.imread("raw_frame.jpg")  # Use a known good test image
results = model(img)
print(results[0].boxes.cls)