# Set up comfortable controls

Run `make dashboard-setup` once after installing Hand Control, then launch with `make dashboard`. Leave desktop input off while setting up. Press **Escape** with the dashboard focused to pause desktop input. From the project folder, `make pause` also requests a pause.

![Guided setup with choices for hands, contact, reach and individual fingers](accessibility.png)

## First session

1. Open **Accessibility → Guided setup**. Choose the hands you want to use, a comfortable contact and how far you can move. Mark any fingers to ignore. Select **Create starter profile** to generate bindings separately from your current profile. **Save profile** saves adjustments to the named profile.
2. Start the camera and choose **Go to calibration**. Use a movement you can repeat comfortably. Review the assigned actions in **Gesture library**.
3. Select **Practice → Start practice**. Try reaching a target, clicking, dragging and scrolling. Practice uses saved settings and a simulated cursor. Stop practice and return to **Tracking → Enable input** when ready.
4. To recover a previous configuration, use **Safety → Restore previous settings**. The app keeps up to 12 recent snapshots in `config/.history`. These can include personal gesture samples.

## Explore controls visually

Open **Gesture library** and choose a card. The left and right hand menus show illustrated poses. Hover or focus a choice to see a tip. Use **Space** to open a menu, **arrow keys** to explore, **Enter** to select and **Escape** to dismiss it. Narrow windows switch from side-by-side panels to tabs. Selecting a card opens **Editing**.

![Hand pose choices with a drawing and label for each pinch and raised finger](pose-picker.png)

Open **Finger modifiers** to try a combination without sending desktop input. Select **Two hands** or **Extra left fingertip**. Select a finger illustration to preview it, then choose a mouse button finger under the animation. The diagram shows each contact and the resulting action. Use **Pause animations** to study a pose or **Accessibility → Display & audio → Reduced motion** to keep demonstrations still. On a narrow screen, open **Preview** to see the diagram.

![Right ring pinch for Shift and left ring pinch for Middle click, shown in the modifier preview](modifier-preview.png)

## Choose gestures

The standard two-hand layout uses right-hand pointing and left-hand clicks. Hold the click pinch to drag. For scrolling, pinch both index fingers to their thumbs. The right pinch point below the left scrolls down, above scrolls up, and greater vertical separation increases speed.

A single-hand starter profile uses available contacts for clicks and vertical swipes for scrolling. With **No pinch**, two fingers click, three right-click and an open palm swipes. If a pose needs more fingers than you can use, assign its action to a switch. Check the library for the exact bindings generated for your profile.

Select a gesture card or **New gesture** to combine hand poses and movement. **Advanced options** includes activation, repeat, movement reference, release, tracking grace, priority and a preceding pose. Resolve conflicting combinations before saving. Use **×** to remove a binding.

## Tune one setting at a time

- **Movement** lets you reduce jitter with a small dead zone or smoothing. Increase the click guard for unintended repeat clicks. Try an axis lock for straight lines. Sticky drag lets you hold briefly, release and pinch again to drop.
- **Display & audio** offers larger text and controls, contrast, reduced motion, simplified controls and sound or spoken feedback. With dashboard scanning enabled, press Space to select the highlighted control. Press again to finish cycling a value.
- **Safety** includes a hold timeout, mouse takeover where pointer position is available, and optional launch at login. If tracking stalls during a held click, the watchdog releases the button and pauses input. After a camera retry, check the preview before enabling input again.
- **Learn a gesture** takes three short demonstrations of the same movement. Start each from the same position. The profile stores normalized hand landmarks locally. Choose the movement under **Saved movements** and select **Practice selected movement** to check recognition. Test both the intended gesture and similar everyday movements. Remove unreliable gestures from the saved movements list.

## App rotation

Pinch each middle finger to its thumb and turn both hands like a steering wheel. Rotation uses the app in focus, independently of automatic profile selection. Zoom remains separate.

| Default app | Turn left | Turn right |
| --- | --- | --- |
| Preview on Mac, images and PDFs | Cmd+L | Cmd+R |
| [Apple Maps](https://support.apple.com/en-mz/guide/maps/mps36380d1ed/3.0/mac/27) | Option+Left | Option+Right |
| [Blender](https://docs.blender.org/manual/en/latest/editors/3dview/navigate/navigation.html) on Mac and X11 | Num4 | Num6 |
| [Evince](https://github.com/GNOME/evince/blob/master/shell/ev-application.c) on X11 | Ctrl+Left | Ctrl+Right |
| [Eye of GNOME](https://github.com/GNOME/eog/blob/master/src/eog-application.c) on X11 | Ctrl+Shift+R | Ctrl+R |

In Blender, place the pointer over the 3D viewport to orbit the view. In Preview, rotation may edit your document. The app cannot tell which pane, document or browser tab has focus inside an application.

Open **Accessibility → App rotation**. Use **Detect app in 3s** and switch to your app, or enter its bundle ID or X11 window class with **+ Add app**. Select a preset or enter a shortcut for each direction. Use Cmd, Ctrl, Shift or Alt (Option on Mac) with a letter, digit, arrow, bracket, minus, equals, Num4 or Num6. Choose **Save profile**. The × removes an app. Removing all entries disables rotation for that profile. **Restore presets** resets this list before saving.

Unlisted apps and sessions with unavailable focus information receive no rotation shortcuts. This includes Wayland without foreground detection. Practice still recognizes the gesture with desktop output paused.

## Spoken gestures and chimes

Open **Display & audio** and select **Speech**, **Tone**, **Tone and speech**, or **Off**. Choose a profile chime and press **Try appearance and feedback** to preview “Scroll up”. Select **Save profile** to apply the settings. The default profile uses speech. The microphone is unnecessary for feedback.

Live pointing and repositioning stay quiet, even after a pause. If you want an audible cue for either one, assign a specific chime and enable **Tone** or **Tone and speech**. Practice still speaks the name on success. Continuous actions such as scrolling suppress repeated announcements.

For a different sound on one gesture, open its card in **Gesture library**, choose **Chime**, and press **Listen**. Choose **Silent** to suppress only that chime. Select **Update gesture** and **Save bindings**. Chimes play during use when the profile includes Tone. Individual practice announces a successful match once per attempt. **Try again** resets the attempt.

Both the dashboard and compact preview use the host audio output. On macOS the app uses `say` and `afplay`. On Linux, install one of `spd-say`, `espeak-ng`, or `espeak` for speech and one of `pw-play`, `paplay`, or `aplay` for chimes.

## Other inputs

Select a pointer source and save the profile before testing. Head and eye controls are experimental. Start centered and face the camera. Eye direction is approximate. A smile can trigger a separate action. Magnification may require screen recording permission. Target assistance depends on the desktop and the application exposing accessible controls.

A keyboard-style switch or foot pedal can send F8, F9, F10 or F12. Assign a single action or choose **Scan actions**. Global key capture and F7 emergency pause depend on host permissions. Where global capture is unavailable, bind desktop shortcuts to `make -C /absolute/path/to/hand_control_ui switch` and `make -C /absolute/path/to/hand_control_ui pause`. Test pause before relying on it.

For optional offline speech, run `make voice-setup` in the project directory. On a fresh installation, unpack the [small US English Vosk model](https://alphacephei.com/vosk/models) into `assets/voice/vosk-model-small-en-us-0.15`. Choose the folder containing `am/final.mdl` in **Other inputs**, enable **Offline commands**, save and start Practice. Allow microphone access when prompted. Try “click”, “right click”, “drag”, “scroll up”, “scroll down”, “back”, “forward”, “undo” or “pause”. Audio is processed on the host. Leave voice off when it is not needed.
