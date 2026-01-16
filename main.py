import threading
import face_tracking
import object_detection
import reaction_time

if __name__ == "__main__":
    thread1 = threading.Thread(target=face_tracking)
    thread2 = threading.Thread(target=object_detection)
    thread3 = threading.Thread(target=reaction_time)

    thread1.start()
    thread2.start()
    thread3.start()

    thread1.join()
    thread2.join()
    thread3.join()
