import cv2
import time
import threading
import subprocess
from insightface.app import FaceAnalysis

CAMERA = "/dev/video0"
NECK_TOPIC = "/model/aura_school_assistant/joint/neck_joint/0/cmd_pos"

MAX_ANGLE = 0.45
DEAD_ZONE = 0.08
SMOOTHING = 0.45

stop_event = threading.Event()
lock = threading.Lock()

latest_frame = None
frame_number = 0
latest_box = None
target_offset = 0.0
person_status = "STARTING"
last_detection_time = 0.0


def camera_worker(camera):
    global latest_frame, frame_number

    while not stop_event.is_set():
        ok, frame = camera.read()

        if not ok:
            time.sleep(0.01)
            continue

        with lock:
            latest_frame = frame
            frame_number += 1


def detection_worker():
    global latest_box, target_offset
    global person_status, last_detection_time

    print("Loading InsightFace model...")
    model = FaceAnalysis(
        name="buffalo_l",
        providers=["CPUExecutionProvider"]
    )
    model.prepare(ctx_id=-1, det_size=(160, 160))

    print("Face detection thread ready.")

    processed_number = -1

    while not stop_event.is_set():

        with lock:
            if latest_frame is None or frame_number == processed_number:
                frame = None
            else:
                frame = latest_frame.copy()
                processed_number = frame_number

        if frame is None:
            time.sleep(0.01)
            continue

        try:
            faces = model.get(frame)

            if len(faces) == 1:
                face = max(
                    faces,
                    key=lambda f: (f.bbox[2] - f.bbox[0]) *
                                  (f.bbox[3] - f.bbox[1])
                )

                x1, y1, x2, y2 = map(int, face.bbox)
                height, width = frame.shape[:2]

                center = (x1 + x2) / 2
                offset = (center - width / 2) / (width / 2)
                offset = max(-1.0, min(1.0, offset))

                with lock:
                    target_offset = offset
                    latest_box = (x1, y1, x2, y2)
                    person_status = "PERSON DETECTED"
                    last_detection_time = time.monotonic()

            else:
                with lock:
                    target_offset = 0.0
                    latest_box = None
                    person_status = (
                        "NO PERSON" if len(faces) == 0
                        else "ONE PERSON AT A TIME"
                    )
                    last_detection_time = time.monotonic()

        except Exception as error:
            print("Detection error:", error)
            time.sleep(0.1)


def move_neck(angle):
    subprocess.run(
        [
            "gz", "topic",
            "-t", NECK_TOPIC,
            "-m", "gz.msgs.Double",
            "-p", f"data: {angle:.4f}"
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=8
    )


def neck_worker():
    smooth_offset = 0.0
    last_angle = None
    last_publish = 0.0

    while not stop_event.is_set():

        with lock:
            offset = target_offset
            detected_at = last_detection_time

        # If detection becomes stale, return toward center.
        if time.monotonic() - detected_at > 2.5:
            offset = 0.0

        smooth_offset += SMOOTHING * (offset - smooth_offset)

        if abs(smooth_offset) < DEAD_ZONE:
            angle = 0.0
        else:
            angle = max(
                -MAX_ANGLE,
                min(MAX_ANGLE, smooth_offset * MAX_ANGLE)
            )

        now = time.monotonic()

        if (last_angle is None
                or abs(angle - last_angle) >= 0.02
                or now - last_publish >= 1.0):

            try:
                move_neck(angle)
                last_angle = angle
                last_publish = now
            except Exception as error:
                print("Neck movement error:", error)

        time.sleep(0.08)


def main():
    global latest_frame

    print("Opening camera...")

    camera = cv2.VideoCapture(CAMERA, cv2.CAP_V4L2)
    camera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    if not camera.isOpened():
        raise RuntimeError("Camera could not be opened.")

    threading.Thread(
        target=camera_worker,
        args=(camera,),
        daemon=True
    ).start()

    threading.Thread(
        target=detection_worker,
        daemon=True
    ).start()

    threading.Thread(
        target=neck_worker,
        daemon=True
    ).start()

    print("AURA neck tracking started. Press Q to stop.")

    try:
        while not stop_event.is_set():

            with lock:
                frame = (
                    latest_frame.copy()
                    if latest_frame is not None else None
                )
                box = latest_box
                status = person_status

            if frame is None:
                time.sleep(0.01)
                continue

            if box is not None:
                x1, y1, x2, y2 = box
                cv2.rectangle(
                    frame, (x1, y1), (x2, y2), (255, 0, 0), 2
                )

            color = (0, 255, 0) if status == "PERSON DETECTED" else (0, 255, 255)

            cv2.putText(
                frame, status, (20, 35),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2
            )

            cv2.imshow("AURA Humanoid Neck Tracking", frame)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    finally:
        stop_event.set()
        camera.release()
        cv2.destroyAllWindows()

        try:
            move_neck(0.0)
        except Exception:
            pass

        print("AURA neck returned to center. Tracking stopped.")


if __name__ == "__main__":
    main()
