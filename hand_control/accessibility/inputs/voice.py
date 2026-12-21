import json
from pathlib import Path
from queue import Queue, SimpleQueue, Empty, Full
from threading import Event, Thread


class Voice:
    """Offline, bounded audio queue. No files or network transport."""

    COMMANDS = {"click":"Left click","right click":"Right click","drag":"Toggle drag",
                "scroll up":"Scroll up","scroll down":"Scroll down","back":"Back","forward":"Forward",
                "undo":"Undo","pause":"Pause"}

    def __init__(self, folder):
        self.audio = Queue(12)
        self.events = SimpleQueue()
        self.stop = Event()
        self.error = ""
        self.thread = Thread(target=self.listen,args=(folder,),daemon=True)
        self.thread.start()

    def receive(self,data,*_):
        try:
            self.audio.put_nowait(bytes(data))
        except Full:
            pass

    def listen(self, folder):
        try:
            if not folder or not (Path(folder)/"am/final.mdl").is_file():
                raise ValueError("Choose an unpacked Vosk model folder first.")
            import sounddevice as audio
            from vosk import Model, KaldiRecognizer
            model = Model(folder)
            recognizer = KaldiRecognizer(model,16000,json.dumps([*self.COMMANDS,"[unk]"]))
            if self.stop.is_set():
                return
            with audio.RawInputStream(samplerate=16000,blocksize=3200,dtype="int16",channels=1,callback=self.receive):
                while not self.stop.is_set():
                    try:
                        chunk = self.audio.get(timeout=.2)
                    except Empty:
                        continue
                    if recognizer.AcceptWaveform(chunk):
                        action = self.COMMANDS.get(json.loads(recognizer.Result()).get("text"))
                        if action:
                            self.events.put(action)
        except Exception as error:
            self.error = f"Speech unavailable. {error}"

    def close(self):
        self.stop.set()
        self.thread.join(timeout=.5)
