from ultralytics import YOLO
import cv2
import numpy as np

model = YOLO("yolov8n.pt")

cap = cv2.VideoCapture(0)


KNOWN_WIDTH = 50
FOCAL_LENGTH = 500

def calculate_distance(bbox_width):
    """ Estimate distance in cm using a simple depth formula. """
    if bbox_width == 0:
        return float("inf")  # Avoid division by zero
    return (KNOWN_WIDTH * FOCAL_LENGTH) / bbox_width

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break

    results = model(frame)

    for r in results:
        for box in r.boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            confidence = box.conf[0]
            label = model.names[int(box.cls[0])]
            bbox_width = abs(x2 - x1)


            distance_cm = calculate_distance(bbox_width)


            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(frame, f"{label} {distance_cm:.1f} cm", (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)


            if distance_cm < 30:
                cv2.putText(frame, "⚠️ OBSTACLE IS NEAR!", (50, 50),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)


    cv2.imshow("Obstacle Detection Test", frame)


    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()
