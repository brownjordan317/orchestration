from queue import Empty
from time import monotonic
from ...gestures.combinations import Combinations
from .keys import SwitchKeys
from .face import FaceInput
from .voice import Voice


class InputRouter:
    SCAN = ("Left click","Right click","Toggle drag","Scroll up","Scroll down","Back","Forward")

    def __init__(self,prefs,pause):
        self.p,self.pause = prefs,pause
        self.face = self.voice = None
        self.present = False
        self.last_face = -10
        self.start = monotonic()
        self.keys = SwitchKeys(prefs,pause)
        if prefs["Pointer source"]!="Hand" or prefs["Smile"]!="Off":
            self.face = FaceInput()
        self.listening = False

    def listen(self, on):
        if on and not self.voice and self.p["Voice"]!="Off":
            self.voice = Voice(self.p["Voice model"])
        if not on and self.voice:
            self.voice.close()
            self.voice = None
        self.listening = on

    @property
    def error(self):
        return self.keys.error or (self.voice.error if self.voice else "")

    def process(self, frame, event):
        result = dict(event)
        now = monotonic()
        action = None
        if self.face:
            face, found = self.face.update(frame,self.p)
            if found:
                self.last_face = now
            self.present = now-self.last_face < .22
            source = self.p["Pointer source"]
            if source in ("Head","Eyes"):
                result.pop("move",None)
            if source != "Hand" and "move" in face and not any(k in result for k in ("move","scroll","click","shortcut","mac","window","navigate","lifted")):
                result["move"] = face["move"]
            action = face.get("action")
        scan = self.SCAN[int((now-self.start)*1000/self.p["Scan interval"])%len(self.SCAN)]
        if self.p["Switch action"]=="Scan actions" and self.p["Switch"]!="Off":
            result["feedback"] = "Switch · "+scan
        for src in (self.keys,self.voice):
            if src:
                try:
                    command = src.events.get_nowait()
                    if self.listening:
                        action = command
                except Empty:
                    pass
        if action == "Pause":
            self.pause("Voice pause")
            return {"feedback":"Paused"}
        if action and "hold" not in result:
            if action=="Scan actions":
                action = scan
            result = {"toggle_drag":True} if action=="Toggle drag" else dict(Combinations.ACTIONS[action])
            result["feedback"] = action
        return result

    def close(self):
        self.keys.close()
        self.listen(False)
