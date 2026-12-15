
def introduce_self(self):

    # 1. Turn head and raise right arm for Salam
    self.move_to(
        neck=0.25,
        shoulder=-2.0,
        elbow=-2.5,
        wrist=0.0
    )

    time.sleep(1.0)

    # 2. Speak greeting
    intro_speech = "Assalamu Alaikum! I am AURA, your school assistant. Nice to meet you!"

    speech_process = self.speak(intro_speech)

    # 3. Wait until greeting is completely finished
    if speech_process:
        speech_process.wait()

    # 4. Immediately return head and arm to neutral
    self.move_to(
        neck=0.0,
        shoulder=0.0,
        elbow=0.0,
        wrist=0.0
    )
