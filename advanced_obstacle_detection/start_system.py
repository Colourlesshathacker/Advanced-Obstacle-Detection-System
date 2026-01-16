#!/usr/bin/env python3
"""
Complete Launcher for Advanced Obstacle Detection System
This script handles everything from dependency checking to system startup
"""

import sys
import os
import subprocess
import time
import webbrowser
from pathlib import Path


def print_header():
    """Print system header"""
    print("🚀 ADVANCED OBSTACLE DETECTION SYSTEM")
    print("=" * 60)
    print("🎯 Multi-Feature AI-Powered Obstacle Detection")
    print("📊 Real-time Tracking | 🌐 Web Dashboard | 🔊 Audio Alerts")
    print("=" * 60)


def check_python_version():
    """Check if Python version is compatible"""
    if sys.version_info < (3, 7):
        print("❌ Python 3.7+ required. Current version:", sys.version)
        return False
    print(f"✅ Python {sys.version_info.major}.{sys.version_info.minor} detected")
    return True


def install_dependencies():
    """Install required packages"""
    packages = [
        "ultralytics>=8.0.0",
        "opencv-python>=4.5.0",
        "numpy>=1.21.0",
        "pygame>=2.0.0",
        "flask>=2.0.0",
        "matplotlib>=3.5.0"
    ]

    print("📦 Installing dependencies...")
    for package in packages:
        try:
            print(f"   Installing {package.split('>=')[0]}...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", package],
                                  stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL)
        except subprocess.CalledProcessError:
            print(f"   ⚠️  Failed to install {package}")
            return False

    print("✅ All dependencies installed successfully!")
    return True


def check_dependencies():
    """Check if all required packages are available"""
    required = {
        'ultralytics': 'ultralytics',
        'cv2': 'opencv-python',
        'numpy': 'numpy',
        'pygame': 'pygame',
        'flask': 'flask',
        'matplotlib': 'matplotlib'
    }

    missing = []
    for import_name, package_name in required.items():
        try:
            __import__(import_name)
            print(f"✅ {package_name}")
        except ImportError:
            print(f"❌ {package_name} - MISSING")
            missing.append(package_name)

    if missing:
        print(f"\n📦 {len(missing)} packages need to be installed")
        choice = input("Install missing packages automatically? (y/n): ").lower().strip()
        if choice in ['y', 'yes']:
            return install_dependencies()
        else:
            print("❌ Cannot proceed without required packages")
            return False

    return True


def check_camera():
    """Test camera availability"""
    try:
        import cv2
        print("📷 Testing camera access...")

        # Test primary camera
        cap = cv2.VideoCapture(0)
        if cap.isOpened():
            ret, frame = cap.read()
            cap.release()
            if ret:
                print("✅ Primary camera (ID: 0) working")
                return True

        # Test backup cameras
        for cam_id in range(1, 4):
            cap = cv2.VideoCapture(cam_id)
            if cap.isOpened():
                ret, frame = cap.read()
                cap.release()
                if ret:
                    print(f"✅ Backup camera (ID: {cam_id}) working")
                    return True

        print("⚠️  No working cameras found. System will try to continue...")
        return True  # Continue anyway, might work

    except Exception as e:
        print(f"⚠️  Camera test failed: {e}")
        return True


def create_project_structure():
    """Create necessary directories"""
    directories = ['recordings', 'screenshots', 'logs', 'data']

    for directory in directories:
        Path(directory).mkdir(exist_ok=True)

    print("📁 Project structure created")


def download_yolo_model():
    """Download YOLO model if needed"""
    try:
        from ultralytics import YOLO
        print("🤖 Checking YOLO model...")

        # This will download the model if it doesn't exist
        model = YOLO("yolov8n.pt")
        print("✅ YOLO model ready")
        return True
    except Exception as e:
        print(f"❌ YOLO model download failed: {e}")
        return False


def start_web_browser():
    """Open web dashboard in browser"""

    def open_browser():
        time.sleep(3)  # Wait for server to start
        try:
            webbrowser.open('http://localhost:5000')
            print("🌐 Web dashboard opened in browser")
        except:
            print("🌐 Web dashboard available at: http://localhost:5000")

    import threading
    browser_thread = threading.Thread(target=open_browser, daemon=True)
    browser_thread.start()


def main():
    """Main launcher function"""
    print_header()

    # Step 1: Check Python version
    if not check_python_version():
        input("Press Enter to exit...")
        return

    # Step 2: Check/install dependencies
    print("\n🔍 Checking dependencies...")
    if not check_dependencies():
        input("Press Enter to exit...")
        return

    # Step 3: Create project structure
    print("\n📁 Setting up project...")
    create_project_structure()

    # Step 4: Test camera
    print("\n📷 Hardware check...")
    check_camera()

    # Step 5: Download AI model
    print("\n🤖 AI Model setup...")
    if not download_yolo_model():
        choice = input("Continue without model download? (y/n): ").lower().strip()
        if choice not in ['y', 'yes']:
            return

    # Step 6: Start web browser
    print("\n🌐 Preparing web interface...")
    start_web_browser()

    # Step 7: Start main system
    print("\n" + "=" * 60)
    print("🚀 STARTING ADVANCED OBSTACLE DETECTION SYSTEM")
    print("=" * 60)
    print("📊 Web Dashboard: http://localhost:5000")
    print("🎮 Controls:")
    print("   • Press 'q' to quit system")
    print("   • Press 's' to save screenshot")
    print("   • Press 'r' to reset statistics")
    print("   • Close this window to stop system")
    print("=" * 60)

    try:
        # Import the main detection class
        from advanced_obstacle_detection import AdvancedObstacleDetection

        # Create and run system
        system = AdvancedObstacleDetection()
        system.run()

    except ImportError as e:
        print(f"❌ Could not import main system: {e}")
        print("Make sure 'advanced_obstacle_detection.py' is in the same folder")
        input("Press Enter to exit...")

    except KeyboardInterrupt:
        print("\n\n👋 System shutdown by user")

    except Exception as e:
        print(f"\n❌ System error: {e}")
        print("Check the error message above for troubleshooting")
        input("Press Enter to exit...")

    finally:
        print("🔄 Cleaning up resources...")
        print("✅ System shutdown complete")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"Fatal error: {e}")
        input("Press Enter to exit...")