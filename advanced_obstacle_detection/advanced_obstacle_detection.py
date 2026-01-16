from ultralytics import YOLO
import cv2
import numpy as np
import threading
import time
import json
import os
from datetime import datetime
import sqlite3
import pygame
from collections import defaultdict, deque
import math
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import tkinter as tk
from tkinter import ttk
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
import socket
from flask import Flask, render_template_string, jsonify
import logging


# Configuration
class Config:
    # Camera settings
    CAMERA_ID = 0
    BACKUP_CAMERA_ID = 1
    FRAME_WIDTH = 640
    FRAME_HEIGHT = 480


    # Detection settings
    KNOWN_WIDTH = 50  # cm
    FOCAL_LENGTH = 500
    CONFIDENCE_THRESHOLD = 0.5

    # Distance zones (cm)
    CRITICAL_DISTANCE = 30
    WARNING_DISTANCE = 100
    SAFE_DISTANCE = 200

    # Tracking settings
    MAX_TRACKING_HISTORY = 30
    TRACKING_THRESHOLD = 50

    # Alert settings
    ENABLE_AUDIO = True
    ENABLE_EMAIL = False
    EMAIL_SETTINGS = {
        'smtp_server': 'smtp.gmail.com',
        'port': 587,
        'sender_email': 'your_email@gmail.com',
        'sender_password': 'your_password',
        'recipient_email': 'alert@example.com'
    }

    # Recording settings
    RECORD_ON_DETECTION = True
    RECORDING_DURATION = 10  # seconds
    OUTPUT_DIR = 'recordings'

    # Web server settings
    WEB_PORT = 5000
    ENABLE_WEB_INTERFACE = True


class DatabaseManager:
    def __init__(self):
        self.conn = sqlite3.connect('obstacle_detection.db', check_same_thread=False)
        self.create_tables()

    def create_tables(self):
        self.conn.execute('''
            CREATE TABLE IF NOT EXISTS detections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME,
                object_type TEXT,
                distance REAL,
                confidence REAL,
                bbox_x1 INTEGER,
                bbox_y1 INTEGER,
                bbox_x2 INTEGER,
                bbox_y2 INTEGER,
                threat_level TEXT,
                camera_id INTEGER
            )
        ''')

        self.conn.execute('''
            CREATE TABLE IF NOT EXISTS tracking_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                track_id INTEGER,
                timestamp DATETIME,
                x_position REAL,
                y_position REAL,
                speed REAL,
                direction REAL
            )
        ''')
        self.conn.commit()

    def log_detection(self, obj_type, distance, confidence, bbox, threat_level, camera_id=0):
        self.conn.execute('''
            INSERT INTO detections (timestamp, object_type, distance, confidence, 
                                  bbox_x1, bbox_y1, bbox_x2, bbox_y2, threat_level, camera_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (datetime.now(), obj_type, distance, confidence,
              bbox[0], bbox[1], bbox[2], bbox[3], threat_level, camera_id))
        self.conn.commit()


class ObjectTracker:
    def __init__(self):
        self.tracks = {}
        self.next_id = 0
        self.max_history = Config.MAX_TRACKING_HISTORY

    def update(self, detections):
        current_tracks = {}

        for detection in detections:
            x1, y1, x2, y2 = detection['bbox']
            center_x = (x1 + x2) / 2
            center_y = (y1 + y2) / 2

            # Find closest existing track
            best_match_id = None
            min_distance = float('inf')

            for track_id, track_data in self.tracks.items():
                if len(track_data['positions']) > 0:
                    last_pos = track_data['positions'][-1]
                    dist = math.sqrt((center_x - last_pos[0]) ** 2 + (center_y - last_pos[1]) ** 2)
                    if dist < min_distance and dist < Config.TRACKING_THRESHOLD:
                        min_distance = dist
                        best_match_id = track_id

            if best_match_id is not None:
                # Update existing track
                track_id = best_match_id
                current_tracks[track_id] = self.tracks[track_id]
            else:
                # Create new track
                track_id = self.next_id
                self.next_id += 1
                current_tracks[track_id] = {
                    'positions': deque(maxlen=self.max_history),
                    'speeds': deque(maxlen=self.max_history),
                    'timestamps': deque(maxlen=self.max_history),
                    'object_type': detection['label']
                }

            # Add current position
            current_tracks[track_id]['positions'].append((center_x, center_y))
            current_tracks[track_id]['timestamps'].append(time.time())

            # Calculate speed
            if len(current_tracks[track_id]['positions']) >= 2:
                pos1 = current_tracks[track_id]['positions'][-2]
                pos2 = current_tracks[track_id]['positions'][-1]
                time1 = current_tracks[track_id]['timestamps'][-2]
                time2 = current_tracks[track_id]['timestamps'][-1]

                pixel_distance = math.sqrt((pos2[0] - pos1[0]) ** 2 + (pos2[1] - pos1[1]) ** 2)
                time_diff = time2 - time1
                speed = pixel_distance / time_diff if time_diff > 0 else 0
                current_tracks[track_id]['speeds'].append(speed)

            detection['track_id'] = track_id

        self.tracks = current_tracks
        return detections


class AlertSystem:
    def __init__(self):
        if Config.ENABLE_AUDIO:
            try:
                pygame.mixer.init()
                self.alert_sound = None
                # Create a simple beep sound
                sample_rate = 22050
                duration = 0.5
                frequency = 800
                frames = int(duration * sample_rate)
                arr = np.zeros((frames, 2))
                for i in range(frames):
                    wave = np.sin(2 * np.pi * frequency * i / sample_rate)
                    arr[i] = [wave, wave]
                sound = np.array(arr * 32767, dtype=np.int16)
                self.alert_sound = pygame.sndarray.make_sound(sound)
            except:
                self.alert_sound = None

        self.last_alert_time = 0
        self.alert_cooldown = 2  # seconds

    def trigger_alert(self, threat_level, object_type, distance):
        current_time = time.time()
        if current_time - self.last_alert_time < self.alert_cooldown:
            return

        if threat_level == "CRITICAL" and self.alert_sound:
            try:
                self.alert_sound.play()
            except:
                pass

        if Config.ENABLE_EMAIL and threat_level == "CRITICAL":
            threading.Thread(target=self.send_email_alert,
                             args=(object_type, distance), daemon=True).start()

        self.last_alert_time = current_time

        # Log alert
        logging.warning(f"ALERT: {threat_level} - {object_type} at {distance:.1f}cm")

    def send_email_alert(self, object_type, distance):
        try:
            msg = MIMEMultipart()
            msg['From'] = Config.EMAIL_SETTINGS['sender_email']
            msg['To'] = Config.EMAIL_SETTINGS['recipient_email']
            msg['Subject'] = "CRITICAL OBSTACLE DETECTED"

            body = f"""
            CRITICAL OBSTACLE ALERT

            Object Type: {object_type}
            Distance: {distance:.1f} cm
            Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

            Immediate attention required!
            """

            msg.attach(MIMEText(body, 'plain'))

            server = smtplib.SMTP(Config.EMAIL_SETTINGS['smtp_server'], Config.EMAIL_SETTINGS['port'])
            server.starttls()
            server.login(Config.EMAIL_SETTINGS['sender_email'], Config.EMAIL_SETTINGS['sender_password'])
            server.send_message(msg)
            server.quit()

            logging.info("Email alert sent successfully")
        except Exception as e:
            logging.error(f"Failed to send email alert: {e}")


class VideoRecorder:
    def __init__(self):
        self.is_recording = False
        self.writer = None
        self.recording_start_time = 0
        os.makedirs(Config.OUTPUT_DIR, exist_ok=True)

    def start_recording(self, frame_shape):
        if not self.is_recording and Config.RECORD_ON_DETECTION:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = os.path.join(Config.OUTPUT_DIR, f"detection_{timestamp}.avi")

            fourcc = cv2.VideoWriter_fourcc(*'XVID')
            self.writer = cv2.VideoWriter(filename, fourcc, 20.0,
                                          (frame_shape[1], frame_shape[0]))

            self.is_recording = True
            self.recording_start_time = time.time()
            logging.info(f"Started recording: {filename}")

    def write_frame(self, frame):
        if self.is_recording and self.writer:
            self.writer.write(frame)

            # Stop recording after duration
            if time.time() - self.recording_start_time > Config.RECORDING_DURATION:
                self.stop_recording()

    def stop_recording(self):
        if self.is_recording:
            self.is_recording = False
            if self.writer:
                self.writer.release()
                self.writer = None
            logging.info("Recording stopped")


class WebInterface:
    def __init__(self, detection_system):
        self.app = Flask(__name__)
        self.detection_system = detection_system
        self.setup_routes()

    def setup_routes(self):
        @self.app.route('/')
        def index():
            return render_template_string("""
            <!DOCTYPE html>
            <html>
            <head>
                <title>Obstacle Detection Dashboard</title>
                <style>
                    body { font-family: Arial, sans-serif; margin: 20px; background: #1a1a1a; color: white; }
                    .dashboard { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
                    .card { background: #2d2d2d; padding: 20px; border-radius: 10px; }
                    .status { font-size: 24px; font-weight: bold; }
                    .safe { color: #4CAF50; }
                    .warning { color: #FF9800; }
                    .critical { color: #F44336; }
                    .stats { margin: 10px 0; }
                </style>
                <script>
                    function updateDashboard() {
                        fetch('/api/stats')
                            .then(response => response.json())
                            .then(data => {
                                document.getElementById('threat-level').textContent = data.threat_level;
                                document.getElementById('threat-level').className = 'status ' + data.threat_level.toLowerCase();
                                document.getElementById('active-objects').textContent = data.active_objects;
                                document.getElementById('total-detections').textContent = data.total_detections;
                                document.getElementById('closest-object').textContent = data.closest_distance + ' cm';
                            });
                    }
                    setInterval(updateDashboard, 1000);
                    updateDashboard();
                </script>
            </head>
            <body>
                <h1>🛡️ Advanced Obstacle Detection System</h1>
                <div class="dashboard">
                    <div class="card">
                        <h2>System Status</h2>
                        <div id="threat-level" class="status safe">SAFE</div>
                        <div class="stats">Active Objects: <span id="active-objects">0</span></div>
                        <div class="stats">Total Detections: <span id="total-detections">0</span></div>
                        <div class="stats">Closest Object: <span id="closest-object">∞ cm</span></div>
                    </div>
                    <div class="card">
                        <h2>System Features</h2>
                        <ul>
                            <li>✅ Real-time Object Detection</li>
                            <li>✅ Multi-object Tracking</li>
                            <li>✅ Distance Estimation</li>
                            <li>✅ Audio/Visual Alerts</li>
                            <li>✅ Automatic Recording</li>
                            <li>✅ Database Logging</li>
                            <li>✅ Web Dashboard</li>
                            <li>✅ Speed Estimation</li>
                        </ul>
                    </div>
                </div>
            </body>
            </html>
            """)

        @self.app.route('/api/stats')
        def stats():
            return jsonify(self.detection_system.get_web_stats())

    def run(self):
        self.app.run(host='0.0.0.0', port=Config.WEB_PORT, debug=False,
                     use_reloader=False, threaded=True)


class AdvancedObstacleDetection:
    def __init__(self):
        # Initialize components
        self.model = YOLO("yolov8n.pt")
        self.db = DatabaseManager()
        self.tracker = ObjectTracker()
        self.alert_system = AlertSystem()
        self.recorder = VideoRecorder()

        # Statistics
        self.stats = {
            'total_detections': 0,
            'active_objects': 0,
            'threat_level': 'SAFE',
            'closest_distance': float('inf'),
            'session_start_time': time.time()
        }

        # Setup logging
        logging.basicConfig(level=logging.INFO,
                            format='%(asctime)s - %(levelname)s - %(message)s')

        # Initialize cameras
        self.cameras = []
        self.init_cameras()

        # Heat map for danger zones
        self.heat_map = np.zeros((Config.FRAME_HEIGHT, Config.FRAME_WIDTH), dtype=np.float32)

        # Web interface
        if Config.ENABLE_WEB_INTERFACE:
            self.web_interface = WebInterface(self)
            self.web_thread = threading.Thread(target=self.web_interface.run, daemon=True)
            self.web_thread.start()
            logging.info(f"Web interface started at http://localhost:{Config.WEB_PORT}")

    def init_cameras(self):
        # Try primary camera
        cap = cv2.VideoCapture(Config.CAMERA_ID)
        if cap.isOpened():
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, Config.FRAME_WIDTH)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, Config.FRAME_HEIGHT)
            self.cameras.append({'cap': cap, 'id': Config.CAMERA_ID})
            logging.info(f"Camera {Config.CAMERA_ID} initialized")

        # Try backup camera
        if len(self.cameras) == 0:
            cap = cv2.VideoCapture(Config.BACKUP_CAMERA_ID)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, Config.FRAME_WIDTH)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, Config.FRAME_HEIGHT)
                self.cameras.append({'cap': cap, 'id': Config.BACKUP_CAMERA_ID})
                logging.info(f"Backup camera {Config.BACKUP_CAMERA_ID} initialized")

        if len(self.cameras) == 0:
            raise RuntimeError("No cameras available!")

    def calculate_distance(self, bbox_width):
        if bbox_width == 0:
            return float("inf")
        return (Config.KNOWN_WIDTH * Config.FOCAL_LENGTH) / bbox_width

    def get_threat_level(self, distance):
        if distance <= Config.CRITICAL_DISTANCE:
            return "CRITICAL"
        elif distance <= Config.WARNING_DISTANCE:
            return "WARNING"
        elif distance <= Config.SAFE_DISTANCE:
            return "CAUTION"
        else:
            return "SAFE"

    def update_heat_map(self, detections):
        # Decay existing heat
        self.heat_map *= 0.95

        # Add heat for current detections
        for detection in detections:
            x1, y1, x2, y2 = detection['bbox']
            center_x, center_y = int((x1 + x2) / 2), int((y1 + y2) / 2)

            # Add heat based on threat level
            heat_value = {'CRITICAL': 1.0, 'WARNING': 0.7, 'CAUTION': 0.4, 'SAFE': 0.1}.get(
                detection['threat_level'], 0.1)

            # Create heat zone around object
            radius = max(20, int((x2 - x1) / 2))
            y, x = np.ogrid[:Config.FRAME_HEIGHT, :Config.FRAME_WIDTH]
            mask = (x - center_x) ** 2 + (y - center_y) ** 2 <= radius ** 2
            self.heat_map[mask] += heat_value

        # Clamp values
        self.heat_map = np.clip(self.heat_map, 0, 1)

    def draw_enhanced_visualization(self, frame, detections):
        # Draw heat map overlay
        heat_colored = cv2.applyColorMap((self.heat_map * 255).astype(np.uint8), cv2.COLORMAP_JET)
        frame = cv2.addWeighted(frame, 0.8, heat_colored, 0.2, 0)

        # Draw detection boxes and info
        for detection in detections:
            x1, y1, x2, y2 = detection['bbox']
            label = detection['label']
            distance = detection['distance']
            confidence = detection['confidence']
            threat_level = detection['threat_level']
            track_id = detection.get('track_id', 'N/A')

            # Color based on threat level
            colors = {
                'CRITICAL': (0, 0, 255),  # Red
                'WARNING': (0, 165, 255),  # Orange
                'CAUTION': (0, 255, 255),  # Yellow
                'SAFE': (0, 255, 0)  # Green
            }
            color = colors.get(threat_level, (128, 128, 128))

            # Draw bounding box
            thickness = 3 if threat_level == 'CRITICAL' else 2
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, thickness)

            # Draw info box
            info_text = [
                f"{label} (ID:{track_id})",
                f"{distance:.1f}cm | {confidence:.2f}",
                f"{threat_level}"
            ]

            # Calculate text background size
            text_height = 20
            max_width = max([cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)[0][0]
                             for text in info_text])

            # Draw background rectangle
            cv2.rectangle(frame, (x1, y1 - len(info_text) * text_height - 5),
                          (x1 + max_width + 10, y1), color, -1)

            # Draw text
            for i, text in enumerate(info_text):
                cv2.putText(frame, text, (x1 + 5, y1 - (len(info_text) - i - 1) * text_height - 5),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

            # Draw tracking trail
            if track_id != 'N/A' and track_id in self.tracker.tracks:
                positions = list(self.tracker.tracks[track_id]['positions'])
                for i in range(1, len(positions)):
                    pt1 = tuple(map(int, positions[i - 1]))
                    pt2 = tuple(map(int, positions[i]))
                    alpha = i / len(positions)
                    trail_color = tuple(int(c * alpha) for c in color)
                    cv2.line(frame, pt1, pt2, trail_color, 2)

        # Draw status overlay
        status_y = 30
        cv2.rectangle(frame, (10, 10), (400, 120), (0, 0, 0), -1)

        status_info = [
            f"System Status: {self.stats['threat_level']}",
            f"Active Objects: {self.stats['active_objects']}",
            f"Total Detections: {self.stats['total_detections']}",
            f"Closest: {self.stats['closest_distance']:.1f}cm"
        ]

        for i, text in enumerate(status_info):
            cv2.putText(frame, text, (15, status_y + i * 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

        # Draw critical alert
        if self.stats['threat_level'] == 'CRITICAL':
            alert_text = "⚠️ CRITICAL OBSTACLE DETECTED! ⚠️"
            text_size = cv2.getTextSize(alert_text, cv2.FONT_HERSHEY_SIMPLEX, 1, 3)[0]
            x = (frame.shape[1] - text_size[0]) // 2
            y = frame.shape[0] - 50

            # Blinking effect
            if int(time.time() * 3) % 2:
                cv2.putText(frame, alert_text, (x, y),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)

        return frame

    def process_frame(self, frame, camera_id=0):
        # Run detection
        results = self.model(frame, conf=Config.CONFIDENCE_THRESHOLD)

        detections = []
        for r in results:
            if r.boxes is not None:
                for box in r.boxes:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    confidence = float(box.conf[0])
                    label = self.model.names[int(box.cls[0])]
                    bbox_width = abs(x2 - x1)

                    distance = self.calculate_distance(bbox_width)
                    threat_level = self.get_threat_level(distance)

                    detection = {
                        'bbox': (x1, y1, x2, y2),
                        'confidence': confidence,
                        'label': label,
                        'distance': distance,
                        'threat_level': threat_level
                    }

                    detections.append(detection)

                    # Log to database
                    self.db.log_detection(label, distance, confidence,
                                          (x1, y1, x2, y2), threat_level, camera_id)

        # Update tracking
        detections = self.tracker.update(detections)

        # Update statistics
        self.update_statistics(detections)

        # Update heat map
        self.update_heat_map(detections)

        # Process alerts
        for detection in detections:
            if detection['threat_level'] in ['CRITICAL', 'WARNING']:
                self.alert_system.trigger_alert(
                    detection['threat_level'],
                    detection['label'],
                    detection['distance']
                )

        # Start recording if needed
        if any(d['threat_level'] == 'CRITICAL' for d in detections):
            self.recorder.start_recording(frame.shape)

        # Record frame
        self.recorder.write_frame(frame)

        # Draw visualization
        frame = self.draw_enhanced_visualization(frame, detections)

        return frame, detections

    def update_statistics(self, detections):
        self.stats['active_objects'] = len(detections)
        self.stats['total_detections'] += len(detections)

        if detections:
            distances = [d['distance'] for d in detections]
            self.stats['closest_distance'] = min(distances)

            threat_levels = [d['threat_level'] for d in detections]
            if 'CRITICAL' in threat_levels:
                self.stats['threat_level'] = 'CRITICAL'
            elif 'WARNING' in threat_levels:
                self.stats['threat_level'] = 'WARNING'
            elif 'CAUTION' in threat_levels:
                self.stats['threat_level'] = 'CAUTION'
            else:
                self.stats['threat_level'] = 'SAFE'
        else:
            self.stats['closest_distance'] = float('inf')
            self.stats['threat_level'] = 'SAFE'

    def get_web_stats(self):
        return {
            'threat_level': self.stats['threat_level'],
            'active_objects': self.stats['active_objects'],
            'total_detections': self.stats['total_detections'],
            'closest_distance': self.stats['closest_distance'] if self.stats['closest_distance'] != float(
                'inf') else '∞'
        }

    def run(self):
        logging.info("Starting Advanced Obstacle Detection System...")
        logging.info("Press 'q' to quit, 's' to save screenshot, 'r' to reset stats")

        try:
            while True:
                for camera_info in self.cameras:
                    cap = camera_info['cap']
                    camera_id = camera_info['id']

                    ret, frame = cap.read()
                    if not ret:
                        logging.warning(f"Failed to read from camera {camera_id}")
                        continue

                    # Process frame
                    processed_frame, detections = self.process_frame(frame, camera_id)

                    # Display
                    window_name = f"Advanced Obstacle Detection - Camera {camera_id}"
                    cv2.imshow(window_name, processed_frame)

                # Handle key presses
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q'):
                    break
                elif key == ord('s'):
                    # Save screenshot
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    filename = f"screenshot_{timestamp}.jpg"
                    cv2.imwrite(filename, processed_frame)
                    logging.info(f"Screenshot saved: {filename}")
                elif key == ord('r'):
                    # Reset statistics
                    self.stats['total_detections'] = 0
                    self.stats['session_start_time'] = time.time()
                    logging.info("Statistics reset")

        except KeyboardInterrupt:
            logging.info("Shutting down...")

        finally:
            # Cleanup
            for camera_info in self.cameras:
                camera_info['cap'].release()
            cv2.destroyAllWindows()
            self.recorder.stop_recording()
            self.db.conn.close()
            logging.info("System shutdown complete")


if __name__ == "__main__":
    # Create and run the advanced system
    system = AdvancedObstacleDetection()
    system.run()