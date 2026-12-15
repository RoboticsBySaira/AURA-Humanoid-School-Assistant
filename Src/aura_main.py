import cv2
import os
import sys
import time
import threading
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

os.environ["GZ_SIM_RESOURCE_PATH"] = str(BASE / "Models")
os.environ["PYTHONPATH"] = str(BASE / "Src") + os.pathsep + os.environ.get("PYTHONPATH", "")
sys.path.insert(0, str(BASE / "Src"))

import aura_insightface_attendance as attendance
import aura_neck_tracking as neck
import aura_wave_greet as greeting

processes = []
camera = None
running = True


def start_background_process(command, name):
    try:
        process = subprocess.Popen(command)
        processes.append(process)
        print(f"{name} started. PID: {process.pid}")
    except Exception as error:
        print(f"{name} could not start: {error}")


def shared_camera_worker():
    global running

    while running:
        ok, frame = camera.read()

        if not ok:
            time.sleep(0.02)
            continue

        with attendance.lock:
            attendance.latest_frame = frame.copy()
            attendance.frame_number += 1

        with neck.lock:
            neck.latest_frame = frame.copy()
            neck.frame_number += 1


def stop_processes():
    for process in processes:
        if process.poll() is None:
            process.terminate()

    for process in processes:
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()


def main():
    global camera, running

    print("\n===== AURA CENTRAL LAUNCHER =====")


    print("\nChecking AURA Gazebo world...")
    try:
        topics = subprocess.run(
            ["gz", "topic", "-l"],
            capture_output=True, text=True, timeout=4
        ).stdout
    except Exception:
        topics = ""

    world_clock = "/world/aura_school_world/clock"
    if world_clock not in topics:
        start_background_process(
            ["gz", "sim", "-r", str(BASE / "aura_school.sdf")],
            "Gazebo AURA world"
        )
        for attempt in range(30):
            time.sleep(1)
            try:
                topics = subprocess.run(
                    ["gz", "topic", "-l"],
                    capture_output=True, text=True, timeout=4
                ).stdout
                if world_clock in topics:
                    print("AURA Gazebo world is responding.")
                    break
            except Exception:
                pass
        else:
            raise RuntimeError("AURA Gazebo world did not become ready within 30 seconds.")
    else:
        print("AURA Gazebo world is already running.")

    bridge_config = BASE / "config" / "aura_ros_gz_bridge.yaml"

    start_background_process(
        [
            "ros2", "run", "ros_gz_bridge", "parameter_bridge",
            "--ros-args", "-p", f"config_file:={bridge_config}"
        ],
        "ROS-Gazebo bridge"
    )

    time.sleep(2)
    start_background_process(
        [sys.executable, str(BASE / "Src" / "aura_expression_subscriber.py")],
        "AURA expression subscriber"
    )

    start_background_process(
        [sys.executable, str(BASE / "Src" / "aura_attendance_dashboard.py")],
        "Attendance dashboard"
    )

    time.sleep(2)
    subprocess.Popen([
        "cmd.exe", "/c", "start", "",
        "http://localhost:8765"
    ])

    print("\nLoading attendance recognition model...")
    model = attendance.FaceAnalysis(
        name="buffalo_l",
        providers=["CPUExecutionProvider"]
    )
    model.prepare(ctx_id=-1, det_size=(320, 320))
    database = attendance.build_database(model)

    print("\nOpening shared AURA camera...")
    camera = cv2.VideoCapture(0, cv2.CAP_V4L2)
    camera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    if not camera.isOpened():
        raise RuntimeError("AURA camera could not be opened.")

    attendance.stop_event.clear()
    neck.stop_event.clear()

    attendance.latest_frame = None
    attendance.latest_result = []
    attendance.frame_number = 0

    neck.latest_frame = None
    neck.frame_number = 0
    neck.latest_box = None
    neck.target_offset = 0.0
    neck.person_status = "STARTING"
    neck.last_detection_time = 0.0

    threading.Thread(
        target=shared_camera_worker,
        daemon=True
    ).start()

    threading.Thread(
        target=attendance.recognition_worker,
        args=(model, database),
        daemon=True
    ).start()

    threading.Thread(
        target=neck.detection_worker,
        daemon=True
    ).start()

    threading.Thread(
        target=neck.neck_worker,
        daemon=True
    ).start()

    def run_greeting():
        try:
            greeting.wave_and_greet()
        except Exception as error:
            print("Greeting error:", error)

    threading.Thread(
        target=run_greeting,
        daemon=True
    ).start()

    print("\nAURA systems running:")
    print("- Shared camera")
    print("- Face recognition and attendance")
    print("- Neck tracking")
    print("- Attendance dashboard: http://localhost:8765")
    print("- Salam greeting")
    print("\nPress Q to stop AURA.")

    try:
        while True:
            with attendance.lock:
                frame = (
                    attendance.latest_frame.copy()
                    if attendance.latest_frame is not None else None
                )
                results = list(attendance.latest_result)

            with neck.lock:
                box = neck.latest_box
                status = neck.person_status

            if frame is None:
                time.sleep(0.01)
                continue

            for x1, y1, x2, y2, label, color, score in results:
                if label not in (
                    "LOOK AT AURA CAMERA",
                    "ONE STUDENT AT A TIME"
                ):
                    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                    text_y = max(25, y1 - 10)
                else:
                    text_y = y1

                cv2.putText(
                    frame, label, (x1, text_y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2
                )

                if score is not None:
                    cv2.putText(
                        frame, f"Match: {score:.2f}",
                        (x1, y2 + 22),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (255, 255, 255), 1
                    )

            cv2.putText(
                frame, "ATTENDANCE: ON", (12, 460),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1
            )

            neck_text = f"NECK: {status}"
            neck_size = cv2.getTextSize(neck_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
            neck_x = frame.shape[1] - neck_size[0] - 12
            cv2.putText(
                frame, neck_text, (neck_x, 35),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2
            )

            cv2.imshow("AURA - Attendance and Neck Tracking", frame)

            if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                break

    finally:
        running = False
        attendance.stop_event.set()
        neck.stop_event.set()

        if camera is not None:
            camera.release()

        cv2.destroyAllWindows()

        try:
            neck.move_neck(0.0)
        except Exception:
            pass

        stop_processes()
        print("\nAURA launcher stopped.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nAURA interrupted.")
        running = False
        attendance.stop_event.set()
        neck.stop_event.set()
        if camera is not None:
            camera.release()
        cv2.destroyAllWindows()
        stop_processes()
