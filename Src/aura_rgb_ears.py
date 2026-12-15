
import subprocess
import time

SERVICE = "/world/aura_school_world/visual_config/blocking"

EARS = {
    "left_ear": (35, 24),
    "right_ear": (36, 24),
}

COLORS = [
    (1, 0, 0),       # Red
    (0, 1, 0),       # Green
    (0, 0, 1),       # Blue
    (1, 0, 1),       # Purple
    (0, 0.9, 1),     # Cyan
]

def set_ear_color(name, visual_id, parent_id, color):
    r, g, b = color

    request = (
        f'name: "{name}" '
        f'id: {visual_id} '
        f'parent_name: "aura_school_assistant::head" '
        f'parent_id: {parent_id} '
        'type: VISUAL '
        f'material: {{'
        f'ambient: {{r: {r} g: {g} b: {b} a: 1}} '
        f'diffuse: {{r: {r} g: {g} b: {b} a: 1}} '
        f'emissive: {{r: {r} g: {g} b: {b} a: 1}}'
        f'}}'
    )

    subprocess.run([
        "gz", "service",
        "-s", SERVICE,
        "--reqtype", "gz.msgs.Visual",
        "--reptype", "gz.msgs.Boolean",
        "--timeout", "5000",
        "--req", request
    ], check=True)

print("AURA RGB ears starting...")

try:
    while True:
        for color in COLORS:
            for name, (visual_id, parent_id) in EARS.items():
                set_ear_color(name, visual_id, parent_id, color)

            print(f"Ear colour: {color}")
            time.sleep(2)

except KeyboardInterrupt:
    print("\nAURA RGB ears stopped.")
