
import subprocess
import time
import threading
import os
from PIL import Image, ImageDraw, ImageFont

# ==========================================
# AURA JOINT TOPICS
# ==========================================

JOINT_TOPICS = {
    "right_shoulder_joint": "/model/aura_school_assistant/joint/right_shoulder_joint/0/cmd_pos",
    "right_elbow_joint": "/model/aura_school_assistant/joint/right_elbow_joint/0/cmd_pos",
    "right_wrist_joint": "/model/aura_school_assistant/joint/right_wrist_joint/0/cmd_pos",
    "neck_joint": "/model/aura_school_assistant/joint/neck_joint/0/cmd_pos",
}

# ==========================================
# AURA RGB EAR CONFIGURATION
# ==========================================

RGB_SERVICE = "/world/aura_school_world/visual_config/blocking"

RGB_EARS = {
    "left_ear": 35,
    "right_ear": 36,
}

RGB_COLORS = [
    (1, 0, 0),       # Red
    (0, 1, 0),       # Green
    (0, 0, 1),       # Blue
    (1, 0, 1),       # Purple
    (0, 0.9, 1),     # Cyan
]

rgb_stop = threading.Event()


# ==========================================
# JOINT MOVEMENT
# ==========================================

def move_joint(joint_name, angle_rad):
    print(f"MOVING: {joint_name} = {angle_rad}", flush=True)
    topic = JOINT_TOPICS[joint_name]

    # Publish the same target several times to reduce missed one-shot commands.
    for attempt in range(3):
        print(
            f"Sending {joint_name} target {angle_rad} "
            f"(attempt {attempt + 1}/3)",
            flush=True
        )

        subprocess.run(
            [
                "gz", "topic", "-t", topic,
                "-m", "gz.msgs.Double",
                "-p", f"data: {angle_rad}"
            ],
            check=True,
            timeout=5
        )

        if attempt < 2:
            time.sleep(0.15)


# ==========================================
# RGB EAR CONTROLLER
# ==========================================

def set_ear_color(name, visual_id, color):
    r, g, b = color

    request = (
        f'name: "{name}" '
        f'id: {visual_id} '
        'parent_name: "aura_school_assistant::head" '
        'parent_id: 25 '
        'type: VISUAL '
        f'material: {{'
        f'ambient: {{r: {r} g: {g} b: {b} a: 1}} '
        f'diffuse: {{r: {r} g: {g} b: {b} a: 1}} '
        f'emissive: {{r: {r} g: {g} b: {b} a: 1}}'
        f'}}'
    )

    subprocess.run(
        [
            "gz", "service",
            "-s", RGB_SERVICE,
            "--reqtype", "gz.msgs.Visual",
            "--reptype", "gz.msgs.Boolean",
            "--timeout", "5000",
            "--req", request
        ],
        check=True,
        timeout=7
    )


def rgb_ear_controller():
    try:
        print("AURA RGB ears started!")

        while not rgb_stop.is_set():
            for color in RGB_COLORS:

                if rgb_stop.is_set():
                    break

                for name, visual_id in RGB_EARS.items():
                    set_ear_color(name, visual_id, color)

                print("AURA ear colour:", color)

                if rgb_stop.wait(2):
                    break

    except Exception as error:
        print("RGB ear controller error:", error)


# ==========================================
# CHEST LCD
# ==========================================
def show_lcd(line1, line2, expression="happy"):
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # Use a separate texture filename for each expression.
    # Gazebo may keep the previous image cached when the same file path is overwritten.
    lcd_path = os.path.join(
        base, "Models", "Aura_humanoid",
        "materials", "textures", f"aura_lcd_{expression}.png"
    )

    image = Image.new("RGB", (720, 520), (3, 5, 18))
    draw = ImageDraw.Draw(image)

    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    title_font = ImageFont.truetype(font_path, 43)
    text_font = ImageFont.truetype(font_path, 27)
    small_font = ImageFont.truetype(font_path, 19)

    cyan = (40, 225, 255)
    purple = (185, 75, 255)
    white = (245, 250, 255)

    draw.rounded_rectangle((15, 15, 705, 505), radius=28,
                           outline=cyan, width=4)
    draw.rounded_rectangle((28, 28, 692, 492), radius=22,
                           outline=(45, 75, 125), width=2)

    draw.text((360, 65), "AURA", fill=cyan,
              font=title_font, anchor="mm")
    draw.text((360, 112), "SCHOOL ASSISTANT",
              fill=white, font=small_font, anchor="mm")

    if expression == "happy":
        draw.arc((235, 155, 315, 220), 200, 340, fill=white, width=7)
        draw.arc((405, 155, 485, 220), 200, 340, fill=white, width=7)
        draw.arc((315, 205, 405, 270), 15, 165, fill=purple, width=7)

    elif expression == "blinking":
        draw.line((245, 190, 305, 190), fill=white, width=8)
        draw.line((415, 190, 475, 190), fill=white, width=8)
        draw.arc((315, 205, 405, 270), 15, 165, fill=purple, width=6)

    else:
        draw.ellipse((235, 155, 315, 220), fill=purple)
        draw.ellipse((405, 155, 485, 220), fill=purple)

        if expression == "thinking":
            draw.ellipse((275, 165, 300, 190), fill=white)
            draw.ellipse((445, 165, 470, 190), fill=white)
            draw.line((340, 242, 380, 232), fill=white, width=5)

        elif expression == "speaking":
            draw.ellipse((260, 170, 290, 205), fill=white)
            draw.ellipse((430, 170, 460, 205), fill=white)
            draw.ellipse((338, 222, 382, 265), outline=purple, width=7)

        else:
            draw.ellipse((260, 170, 290, 205), fill=white)
            draw.ellipse((430, 170, 460, 205), fill=white)
            draw.line((335, 245, 385, 245), fill=purple, width=6)

    draw.text((360, 280), str(line1), fill=white,
              font=text_font, anchor="mm")
    draw.text((360, 335), str(line2), fill=cyan,
              font=text_font, anchor="mm")

    draw.line((100, 390, 620, 390), fill=purple, width=3)
    draw.text((360, 435), "READY TO HELP YOU",
              fill=white, font=small_font, anchor="mm")

    image.save(lcd_path)

    request = (
        'name: "chest_lcd_texture" '
        'id: 12 '
        'parent_name: "aura_school_assistant::aura_body" '
        'parent_id: 9 '
        'type: VISUAL '
        'material: { pbr: { type: METAL albedo_map: "file://'
        + lcd_path + '" roughness: 1 } }'
    )

    result = subprocess.run(
        [
            "gz", "service",
            "-s", "/world/aura_school_world/visual_config",
            "--reqtype", "gz.msgs.Visual",
            "--reptype", "gz.msgs.Boolean",
            "--timeout", "10000",
            "--req", request
        ],
        capture_output=True,
        text=True
    )

    print("AURA expression:", expression, "returncode:", result.returncode, "stdout:", result.stdout.strip(), "stderr:", result.stderr.strip(), flush=True)


def set_expression(expression):
    expressions = {
        "listening": ("I am listening", "Tell me something"),
        "thinking": ("Let me think", "One moment please"),
        "speaking": ("I am speaking", "Please listen"),
        "happy": ("Hello everyone!", "I am happy to help"),
        "blinking": ("AURA", "Eyes blinking"),
    }

    if expression not in expressions:
        print("Unknown expression:", expression)
        return

    line1, line2 = expressions[expression]
    show_lcd(line1, line2, expression)


# ==========================================
# AURA SPEECH
# ==========================================

def speak(message):
    print("[AURA SPEAKING]:", message)

    safe_message = message.replace("'", "''")

    command = (
        "Add-Type -AssemblyName System.Speech; "
        "$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$speaker.Speak('{safe_message}')"
    )

    return subprocess.Popen(
        ["powershell.exe", "-NoProfile", "-Command", command]
    )


def speak_urdu(message):
    print("[AURA URDU SPEAKING]:", message, flush=True)
    audio_file = "/tmp/aura_urdu_intro.mp3"

    subprocess.run(
        [
            os.path.expanduser("~/.local/bin/edge-tts"),
            "--voice", "ur-PK-AsadNeural",
            "--text", message,
            "--write-media", audio_file
        ],
        check=True
    )

    return subprocess.Popen(
        ["ffplay", "-nodisp", "-autoexit", "-loglevel", "error", audio_file]
    )



# ==========================================
# AURA PURPLE EYE BLINKING
# ==========================================

def set_eye_brightness(value):
    for visual_id in (26, 27):
        request = (
            f"id: {visual_id} material {{ "
            f"ambient: {{ r: {value} g: 0 b: {value * 1.43} a: 1 }} "
            f"diffuse: {{ r: {value} g: 0 b: {value * 1.43} a: 1 }} "
            f"emissive: {{ r: {value} g: 0 b: {value * 1.43} a: 1 }} "
            "}"
        )

        subprocess.run(
            [
                "gz", "service",
                "-s", "/world/aura_school_world/visual_config",
                "--reqtype", "gz.msgs.Visual",
                "--reptype", "gz.msgs.Boolean",
                "--timeout", "3000",
                "--req", request
            ],
            capture_output=True,
            text=True
        )


def aura_blink_controller():
    print("AURA blinking controller started!", flush=True)

    while not rgb_stop.wait(4.5):
        set_eye_brightness(0.1)

        if rgb_stop.wait(0.18):
            break

        set_eye_brightness(0.7)

    set_eye_brightness(0.7)

# ==========================================
# AURA SALAM GREETING
# ==========================================

def wave_and_greet():

    print("AURA is starting...")

    rgb_stop.clear()

    rgb_thread = threading.Thread(
        target=rgb_ear_controller,
        daemon=True
    )

    rgb_thread.start()

    blink_thread = threading.Thread(
        target=aura_blink_controller,
        daemon=True
    )
    blink_thread.start()

    try:

        show_lcd(
            "Assalam-o-Alaikum!",
            "Welcome to our school!"
        )

        # 1. Raise right arm into Salam position

        shoulder_thread = threading.Thread(target=move_joint, args=("right_shoulder_joint", -2.0))
        elbow_thread = threading.Thread(target=move_joint, args=("right_elbow_joint", -2.5))

        shoulder_thread.start()
        elbow_thread.start()
        shoulder_thread.join()
        elbow_thread.join()

        time.sleep(0.5)


        # 2. Speak the greeting

        set_expression("speaking")
        speech_process = speak(
            "Assalam o Alaikum! Welcome to school. "
            "I am AURA, your school assistant."
        )
        speech_process.wait()
        set_expression("happy")

        # Return the right arm to neutral after Salam
        shoulder_thread = threading.Thread(target=move_joint, args=("right_shoulder_joint", 0.0))
        elbow_thread = threading.Thread(target=move_joint, args=("right_elbow_joint", 0.0))

        shoulder_thread.start()
        elbow_thread.start()
        shoulder_thread.join()
        elbow_thread.join()

        time.sleep(2.0)

        # Urdu introduction
        set_expression("speaking")
        speech_process = speak_urdu(
            "میں AURA ہوں، آپ کا اے آئی اسکول اسسٹنٹ۔ "
            "مجھے ٹیچر سائرہ سجاد نے تیار کیا ہے۔ "
            "میں جی بی ایچ ایس ایس تھوف چوسول میں طلبہ اور اساتذہ کی مدد کے لیے حاضر ہوں۔"
        )
        speech_process.wait()
        set_expression("happy")

        # English introduction
        set_expression("speaking")
        speech_process = speak(
            "Hello everyone! I am AURA, an AI-powered humanoid "
            "school assistant. I was developed by Teacher Saira Sajjad "
            "to support students and teachers through smart assistance "
            "and interactive learning. Thank you!"
        )
        speech_process.wait()
        set_expression("happy")

        set_expression("happy")
        print("AURA has completed the Salam greeting!")

    finally:

        # Stop RGB controller cleanly

        rgb_stop.set()
        rgb_thread.join(timeout=15)
        blink_thread.join(timeout=5)

        # Silent standby mode
        set_eye_brightness(0.1)

        for name, visual_id in RGB_EARS.items():
            set_ear_color(name, visual_id, (0, 0.15, 0.25))

        print("AURA is now in silent standby mode.")


# ==========================================
# MAIN PROGRAM
# ==========================================

if __name__ == "__main__":

    try:
        wave_and_greet()

    except Exception as error:
        print("AURA movement error:", error)

