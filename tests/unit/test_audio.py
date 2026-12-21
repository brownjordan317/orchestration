import unittest
import wave
from threading import Event, get_ident
from unittest.mock import Mock, patch

from hand_control.accessibility.announcer import Announcer
from hand_control.accessibility.audio import GestureAudio
from hand_control.accessibility.sound import AudioChannel
from hand_control.core.pipeline import Pipeline


class AudioTests(unittest.TestCase):
    def setUp(self):
        self.audio = Announcer()
        self.addCleanup(self.audio.close)
        self.audio.speech.play = Mock()
        self.audio.tone.play = Mock()
        self.pipeline = Pipeline("mouse", {"Accessibility":{"Feedback":"Tone and speech"}})

    def test_each_chime_is_distinct_audio(self):
        buffers = set()
        for name in GestureAudio.SOUNDS:
            with wave.open(self.audio.chimes.path(name)) as stream:
                data = stream.readframes(stream.getnframes())
                self.assertTrue(any(data))
                buffers.add(data)
        self.assertEqual(len(buffers), len(GestureAudio.SOUNDS))

    def test_scroll_and_spaces_use_friendly_names(self):
        for _ in range(30):
            self.audio.observe(self.pipeline, {"scroll": -2})
        self.audio.speech.play.assert_called_once_with("Scroll down")
        self.audio.observe(self.pipeline, {"mac":"right"})
        self.audio.speech.play.assert_called_with("Next Space")

    def test_silent_chime_preserves_speech(self):
        self.audio.announce("Zoom in", self.pipeline.access, "Silent")
        self.audio.tone.play.assert_not_called()
        self.audio.speech.play.assert_called_once_with("Zoom in")

    def test_distinct_custom_triggers_with_same_action(self):
        rules = [{"Left":pose,"Right":"","Motion":"No movement","Action":"Mute"} for pose in ("Point","Ring only")]
        self.pipeline.settings["Gesture chimes"] = {GestureAudio.key("mouse", rules[1]):"Rise"}
        for rule in rules:
            self.pipeline.mode.custom.fired = rule
            self.audio.observe(self.pipeline, {"shortcut":"mute"})
        self.assertEqual(self.audio.speech.play.call_count, 2)
        self.assertTrue(self.audio.tone.play.call_args.args[0].endswith("Rise.wav"))

    @patch("hand_control.accessibility.sound.shutil.which", return_value="/usr/bin/say")
    @patch("hand_control.accessibility.sound.subprocess.Popen")
    def test_busy_speaker_keeps_latest_command(self, spawn, _):
        channel = AudioChannel(True, self.fail)
        self.addCleanup(channel.close)
        started, release, finished = Event(), Event(), Event()
        thread = get_ident()
        calls = []

        def start(args, **kwargs):
            calls.append((args[-1], get_ident()))
            if len(calls) == 1:
                started.set()
                release.wait(1)
            else:
                finished.set()
            return Mock(returncode=0, poll=Mock(return_value=0))

        spawn.side_effect = start
        channel.play("Left click")
        self.assertTrue(started.wait(1))
        channel.play("Drag")
        channel.play("Scroll up")
        release.set()
        self.assertTrue(finished.wait(1))
        self.assertEqual([name for name, _ in calls], ["Left click", "Scroll up"])
        self.assertTrue(all(worker != thread for _, worker in calls))

    @patch("hand_control.accessibility.announcer.monotonic")
    def test_movement_and_lift_do_not_speak_after_pauses(self, clock):
        for now in (0, 1, 5, 10, 11):
            clock.return_value = now
            self.audio.observe(self.pipeline, {"move":[1, 2]})
            self.audio.observe(self.pipeline, {"lifted":True})
        self.audio.speech.play.assert_not_called()
        self.audio.tone.play.assert_not_called()
        self.audio.announce("Move pointer", self.pipeline.access)
        self.audio.speech.play.assert_called_once_with("Move pointer")

    @patch("hand_control.accessibility.announcer.monotonic")
    def test_slow_scroll_and_pointer_jitter_do_not_repeat(self, clock):
        for now in (0, .8, 1.6, 2.4, 3.2):
            clock.return_value = now
            self.audio.observe(self.pipeline, {"scroll":1})
            self.audio.observe(self.pipeline, {"move":[1, 2]})
        self.audio.speech.play.assert_called_once_with("Scroll up")
        clock.return_value = 6
        self.audio.observe(self.pipeline, {"scroll":1})
        self.assertEqual(self.audio.speech.play.call_count, 2)
