from time import monotonic

from .audio import GestureAudio
from .sound import AudioChannel, Chimes


class Announcer:
    def __init__(self, error=print):
        self.speech = AudioChannel(True, error)
        self.tone = AudioChannel(False, error)
        self.chimes = Chimes()
        self.active = None
        self.seen = -10
        self.last_cue = {}

    def announce(self, text, prefs, sound="Profile default"):
        mode = prefs["Feedback"]
        if not text or mode == "Off":
            return
        if mode in ("Tone", "Tone and speech") and sound != "Silent":
            self.tone.play(self.chimes.path(prefs["Chime"] if sound == "Profile default" else sound))
        if mode in ("Speech", "Tone and speech"):
            self.speech.play(text)

    def observe(self, pipeline, event):
        prefs = pipeline.access
        if prefs["Feedback"] == "Off" or event.get("feedback") == "Physical mouse in use":
            return
        text, key = GestureAudio.identify(pipeline, event)
        now = monotonic()
        sounds = (pipeline.settings or {}).get("Gesture chimes", {})
        if not text:
            return
        # Ordinary pointing and lifting never interrupt speech. An explicitly
        # chosen movement sound can still play once when the movement starts.
        if text in ("Move pointer", "Reposition"):
            if key in sounds and prefs["Feedback"] in ("Tone", "Tone and speech"):
                if now - self.last_cue.get(key, -10) >= 2:
                    self.announce(text, prefs | {"Feedback":"Tone"}, sounds[key])
                self.last_cue[key] = now
            return
        if "hold" in event and text == "Left click" and self.active == "mouse|Drag":
            self.seen = now
            return
        # A continuous action can have long gaps between individual OS ticks.
        continuous = ("scroll" in event or "hold" in event or text in (
            "Zoom in", "Zoom out", "Rotate left", "Rotate right",
            "Volume up", "Volume down", "Media wheel"))
        repeat = key == self.active and now-self.seen < (2 if continuous else .65)
        self.active, self.seen = key, now
        if repeat or (continuous and now-self.last_cue.get(key, -10) < 1.5):
            return
        self.last_cue[key] = now
        self.announce(text, prefs, sounds.get(key, "Profile default"))

    def poll(self):
        self.speech.poll()
        self.tone.poll()

    def close(self):
        self.speech.close()
        self.tone.close()
        self.chimes.folder.cleanup()

