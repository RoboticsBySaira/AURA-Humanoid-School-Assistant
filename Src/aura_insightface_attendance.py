import cv2
import csv
import time
import threading
import numpy as np
from pathlib import Path
from insightface.app import FaceAnalysis
from aura_attendance_recorder import mark_attendance

BASE = Path(__file__).resolve().parent.parent
KNOWN_FACES = BASE / "Known_Faces"
ROSTER = BASE / "Attendance" / "roster.csv"

CAMERA = 0
MIN_FACE_WIDTH = 100
CONFIRM_FRAMES = 25
ATTENDANCE_ENABLED = True

SIMILARITY_THRESHOLD = 0.42
MINIMUM_MARGIN = 0.08

BLUE = (255, 0, 0)
GREEN = (0, 255, 0)
YELLOW = (0, 255, 255)
RED = (0, 0, 255)
WHITE = (255, 255, 255)
PURPLE = (255, 0, 255)

lock = threading.Lock()
stop_event = threading.Event()

latest_frame = None
latest_result = []
frame_number = 0


def normalize(vector):
    vector = np.asarray(vector, dtype=np.float32)
    return vector / (np.linalg.norm(vector) + 1e-10)


def load_active_names():
    with ROSTER.open(newline="", encoding="utf-8") as f:
        people = list(csv.DictReader(f))
    return {
        p["name"].strip()
        for p in people
        if p.get("active", "").strip().casefold() == "yes"
    }


def build_database(model):
    active = load_active_names()
    database = {}

    print("\nBuilding face database...")

    for folder in sorted(KNOWN_FACES.iterdir()):
        if not folder.is_dir() or folder.name not in active:
            continue

        samples = []

        for photo in folder.iterdir():
            if photo.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                continue

            image = cv2.imread(str(photo))
            if image is None:
                continue

            faces = model.get(image)
            if faces:
                face = max(
                    faces,
                    key=lambda f: (f.bbox[2] - f.bbox[0]) *
                                  (f.bbox[3] - f.bbox[1])
                )
                samples.append(normalize(face.normed_embedding))

        if samples:
            database[folder.name] = samples
            print(f"{folder.name}: {len(samples)} photos")

    if not database:
        raise RuntimeError("No registered face photos found.")

    return database


def recognize(embedding, database):
    scores = {}

    for name, samples in database.items():
        scores[name] = max(float(np.dot(embedding, s)) for s in samples)

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    name, score = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else -1.0

    if score < SIMILARITY_THRESHOLD:
        return None, score
    if score - second < MINIMUM_MARGIN:
        return None, score

    return name, score


def camera_reader(camera):
    global latest_frame, frame_number

    while not stop_event.is_set():
        ok, frame = camera.read()
        if not ok:
            time.sleep(0.02)
            continue

        with lock:
            latest_frame = frame
            frame_number += 1


def recognition_worker(model, database):
    global latest_result

    last_frame_number = -1
    current_name = None
    confirm_count = 0
    marked_this_session = set()
    attendance_status_by_name = {}
    waiting_for_next = False
    completed_name = ""
    completed_status = ""
    present_until = 0.0

    while not stop_event.is_set():
        with lock:
            if latest_frame is None or frame_number == last_frame_number:
                frame = None
            else:
                frame = latest_frame.copy()
                last_frame_number = frame_number

        if frame is None:
            time.sleep(0.01)
            continue

        faces = model.get(frame)
        results = []

        if waiting_for_next:
            if len(faces) == 0:
                waiting_for_next = False
                current_name = None
                confirm_count = 0
                results = [(20, 40, 500, 80, "LOOK AT AURA CAMERA", WHITE, None)]
            elif len(faces) == 1:
                x1, y1, x2, y2 = map(int, faces[0].bbox)
                if time.monotonic() < present_until:
                    label = f"{completed_name} | {completed_status}"
                    color = GREEN
                else:
                    label = "NEXT STUDENT PLEASE"
                    color = PURPLE
                results.append((x1, y1, x2, y2, label, color, None))
            else:
                results = [(20, 40, 500, 80, "NEXT STUDENT PLEASE", PURPLE, None)]

        elif len(faces) > 1:
            current_name = None
            confirm_count = 0
            results = [(20, 40, 500, 80, "ONE STUDENT AT A TIME", YELLOW, None)]

        elif len(faces) == 1:
            face = faces[0]
            x1, y1, x2, y2 = map(int, face.bbox)
            width = x2 - x1

            if width < MIN_FACE_WIDTH:
                current_name = None
                confirm_count = 0
                label, color, score = "COME CLOSER", YELLOW, None
            else:
                name, score = recognize(
                    normalize(face.normed_embedding), database
                )

                if name is None:
                    current_name = None
                    confirm_count = 0
                    label, color = "UNKNOWN", RED
                else:
                    if name == current_name:
                        confirm_count += 1
                    else:
                        current_name = name
                        confirm_count = 1

                    if confirm_count >= CONFIRM_FRAMES:
                        label, color = name, GREEN

                        if ATTENDANCE_ENABLED:
                            if name not in marked_this_session:
                                attendance_result = mark_attendance(
                                    name, recognition_method="InsightFace"
                                )
                                marked_this_session.add(name)

                                if attendance_result.startswith("RECORDED:"):
                                    saved_status = attendance_result.split("—", 1)[-1].split(" at ", 1)[0].strip().upper()
                                    attendance_status_by_name[name] = (
                                        saved_status if saved_status in ("PRESENT", "LATE")
                                        else "NOT SAVED"
                                    )
                                elif attendance_result.startswith("ALREADY MARKED:"):
                                    attendance_status_by_name[name] = "ALREADY PRESENT"
                                else:
                                    attendance_status_by_name[name] = "NOT SAVED"
                            else:
                                attendance_status_by_name[name] = "ALREADY PRESENT"

                            saved_status = attendance_status_by_name.get(name, "NOT SAVED")
                            if saved_status in ("PRESENT", "LATE", "ALREADY PRESENT"):
                                completed_name = name
                                completed_status = saved_status
                                present_until = time.monotonic() + 2.0
                                waiting_for_next = True
                                label, color = f"{name} | {saved_status}", GREEN
                            else:
                                label, color = f"{name} | NOT SAVED", RED
                    else:
                        label, color = f"VERIFYING: {name}", BLUE

            results.append((x1, y1, x2, y2, label, color, score))

        else:
            current_name = None
            confirm_count = 0
            results = [(20, 40, 500, 80, "LOOK AT AURA CAMERA", WHITE, None)]

        with lock:
            latest_result = results

        time.sleep(0.01)


def main():
    global latest_frame, latest_result

    print("Loading InsightFace buffalo_l...")
    model = FaceAnalysis(
        name="buffalo_l",
        providers=["CPUExecutionProvider"]
    )
    model.prepare(ctx_id=-1, det_size=(320, 320))

    database = build_database(model)

    print("\nOpening camera...")
    camera = cv2.VideoCapture(CAMERA, cv2.CAP_V4L2)
    camera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    if not camera.isOpened():
        raise RuntimeError("AURA camera could not be opened.")

    with lock:
        latest_frame = None
        latest_result = []

    reader = threading.Thread(target=camera_reader, args=(camera,), daemon=True)
    recognizer = threading.Thread(
        target=recognition_worker, args=(model, database), daemon=True
    )

    reader.start()
    recognizer.start()

    print("AURA camera and recognition running separately.")
    print("Attendance: ON. Press Q to close.")

    try:
        while True:
            with lock:
                frame = None if latest_frame is None else latest_frame.copy()
                results = list(latest_result)

            if frame is None:
                time.sleep(0.01)
                continue

            for x1, y1, x2, y2, label, color, score in results:
                if label not in ("LOOK AT AURA CAMERA", "ONE STUDENT AT A TIME"):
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
                        (x1, y2 + 22), cv2.FONT_HERSHEY_SIMPLEX,
                        0.5, WHITE, 1
                    )

            cv2.putText(
                frame, "ATTENDANCE: ON", (12, 460),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, GREEN, 1
            )

            cv2.imshow("AURA InsightFace Attendance", frame)

            if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                break

    finally:
        stop_event.set()
        camera.release()
        cv2.destroyAllWindows()
        print("AURA camera stopped.")


if __name__ == "__main__":
    main()
