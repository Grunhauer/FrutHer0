#!/usr/bin/python3
from ultralytics import YOLO
import cv2
model_path = '/home/NW/NVV/GreenLib/NN/Yolov8/weights/best.pt'
image_path = '/home/NW/NVV/GreenLib/NN/L0.jpg'
#model = YOLO('yolov8n.pt')
model=YOLO(model_path)
img = cv2.imread(image_path)
model.predict(source=0, show=True)
"""results = model(img)

for result in results:
	# boxes = result.boxes
	# masks = result.masks
	# keypoints = result.keypoints
	# probs = result.probs
	# obb = result.obb
	result.show()
	result.save(filename='yolo_result_test.jpg')"""
