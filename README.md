# Hand Control

A standalone webcam controller with pluggable Python modes. In Docker mode the host reads the
camera and sends JPEG frames over standard input to a local Docker worker.
The worker returns landmarks and handedness scores over standard output. The host tracks hand identity, resolves competing gestures and sends desktop input. It runs without
network access, camera mounts or desktop permissions. Frames are not saved.
Use a local Docker context so frames stay on your computer.

## Start

Install Docker, Make and Python 3.11 with venv and pip. Linux may need Python
development headers and a compiler for evdev. From the project directory run

```sh
make setup
make build
make run
```

The build downloads MediaPipe and a checksum-verified model. The image targets
Linux amd64. ARM machines need Docker's amd64 emulation and may run slower.
The first launch can take a while. Start with hands open. With the preview
focused press Space to enable or pause output and Q or Escape to quit.
Ctrl+C in the terminal also stops control. Preview keys are local to the window,
so a click in another app can take focus away.

Use `make run ARGS="--camera 1 --gain 2"` to change cameras or sensitivity.
Add `--enable` to start active. On Linux grant the user access to the camera.
X11 uses pynput in the logged-in graphical session. Wayland uses evdev and
requires the uinput module and permission to write to /dev/uinput. That permission
allows input injection, so restrict it to trusted users. Avoid running as root.
Select explicitly with `--backend pynput` or `--backend uinput`. On macOS
allow camera and Accessibility access for the launching app as needed.

## Faster tracking on Apple Silicon

Run `make native-setup` with Python 3.11 installed to reuse the Docker model
in an isolated native environment. Once installed, `make run` selects native
inference automatically. This skips Intel emulation and JPEG transport.
Use `make run-docker` to force the container. Native mode reads local code
and bindings directly. Rebuild Docker when changing worker code or dependencies. Host settings reload while running.

The camera requests 640 by 480 and retains only the latest frame. The preview
shows live processing FPS. To benchmark without a camera, supply a two-hand
photo to `.native/bin/python -m tools.benchmark photo.jpg --engine native` or
`.venv/bin/python -m tools.benchmark photo.jpg --engine docker`. The benchmark
excludes startup, camera capture, pointer output and preview rendering.

## Desktop dashboard

For one-handed use, limited reach, tremor support or alternative inputs, start with the [Accessibility guide](docs/accessibility.md). Choose **Accessibility → Guided setup** to create a separate profile and try it in **Practice** before enabling desktop control.

After setting up your preferred engine, run the following from the project root.

```sh
make dashboard-setup
make dashboard
```

1. Choose a camera index and click **Start camera**. Check the skeletons and left/right labels. Confidence refers to the model's handedness estimate.
2. Click **Calibrate**. Use **Capture pose** for each prompt. Hold the pose through sampling. The wizard measures an open left hand, a left index pinch, relaxed right pointing and the two edges of your comfortable wrist range.
3. Review the suggested settings and click **Apply & save**. Calibration leaves input paused. Check the preview before clicking **Enable input**.
4. Turn on the optional cursor ring for pinch progress and gesture feedback. Press Escape with the dashboard focused to pause. Use `make run ARGS="--overlay"` to launch with the camera and ring on.

The dashboard runs camera capture, hand detection and audio playback outside the UI thread. If the detector stalls, you can still stop the camera. Frames older than 400 ms are discarded to avoid applying stale movement. Tracking timeouts pause input.

For a steadier pointer, increase smoothing gradually. Reduce prediction if you overshoot small targets. Hand identity uses recent motion and handedness to handle crossings. Uncertain matches can pause movement briefly. A short tracking gap preserves a hold without inventing pointer movement.

### Animated gesture library

Run `make dashboard` and select the **Gesture library** tab beside **Tracking**. The library works with the camera off. Search by action, finger, hand or motion. Select a card to see the larger animation and its binding. Blue shows your left hand, green shows your right, and gold marks fingertip contact. **Pause animations** freezes the gallery for inspection. [See the illustrated menus and modifier preview](docs/accessibility.md#explore-controls-visually).

![Animated gesture builder showing how to add individual fingers to a pose](docs/gesture-builder.gif)

Choose **Practice** on a card to start the camera and try that gesture with desktop input paused. Follow the animation and live hand hints until **Recognized** appears. Choose **Try again** to reset, or **Done** or Escape to return. Practice uses the staged library, so you can choose **Add gesture** and practice before saving. Uncommitted editor changes stay in the editor. If practice started the camera, finishing stops it.

Click any card to edit it, or choose **New gesture**. Both use the same controls. Changes apply to the current mode and profile.

Open **Gesture library → Finger modifiers → Two hands** and choose **Use Shift + Ctrl**, then **Save bindings**. The preset is optional. Right ring adds Shift and right pinky adds Control to your left-hand buttons. Pinch on the right to steer, then use the left index to drag, ring to pan, or middle to right-click with the default bindings. Release the left pinch before changing buttons. Releasing the right pinch ends the drag. Both pinkies still control volume. Existing scroll, zoom and custom bindings reserve their right-hand pinches. You can assign the same key to several free right pinches.

For sequential input, enable **Sticky**. Hold the right pinch briefly without steering, release it, then click within five seconds. The key stays down through that click or drag. Repeat the same pinch to cancel. The tracking preview shows the pending key. **Learn a comfortable pair** checks a right pinch and left button together in camera practice for 0.65 seconds. Choose **Use this right pinch** to stage it for all left clicks. The camera test checks recognition stability. You decide which pair feels comfortable.

In **Gesture library → Finger modifiers → Extra left fingertip**, choose which extra fingertips touching the left thumb add Shift, Control, Option/Alt or Command/Super. The default uses the middle fingertip for Shift. Touch **index + middle to thumb** for Shift + Left click or **ring + middle to thumb** for Shift + Middle click. Bring both fingertips in together. Keep the button finger touching to drag and steer with the right hand. Lift the button finger to finish. A single fingertip keeps its original action, including middle alone for right click. Extended fingers have no effect. Each chord needs one ordinary button finger and one or two assigned modifier fingers. Set a finger to **Off** to use it as a button in chords.

For a modifier on its own, choose **+ New gesture → Hold a key**. Try **left ring pinch + right index pinch → Hold Control**. Pinch with the right hand first, then add the left. Move your right pinch to steer while holding the key. If only the left hand is bound, point normally with the right. Release either pinch to release Control, then relax both to reset. The left ring pinch alone still middle-clicks.

For a modified click, open a single-pinch click card and choose **+ Add a modified click**. Pick a free second pinch and check Shift, Control, Option/Alt or Command/Super. This creates a separate binding and leaves the original click available. For both **Shift + Left click** and **Shift + Middle click**, use **+ Add a modified click** on each card. Both suggest Shift and a right ring pinch when available. Keep the right ring pinch closed and steer with it. Pinch the left index for the left button or the left ring for the middle button. Release the left pinch before switching buttons. For a single tap regardless of hold duration, choose **Advanced options → Activation → Once**.

Choose a single finger in either hand menu, then use **+** to add another. Select **×** on an added finger to remove it. Open palm and pinches are complete poses. Each hand offers all 31 nonempty combinations of raised fingers, including the thumb. Extend only the named fingers. Keep the thumb tucked unless it is listed or you are showing an open palm. For example, **Index + Ring + Pinky** and **Index + Middle + Ring** can trigger separate actions. Pinches use their own contact detection. Existing two-, three- and four-finger swipe settings map to the exact fingers shown below.

1. Choose a pose for each hand. **Not used** leaves a hand free. For example, open **Move pointer**, set the left hand to **Open palm**, keep the right hand on **Index** and choose **Update gesture**. The pointer will move only while both poses match.
2. Choose **Pull apart**, **Bring together**, **Right higher**, **Right lower**, a turn, a directional swipe, or **No movement**. Relative movements require two hands. **No movement** activates a control based on the poses alone. Separation measures the change in distance from the starting pose. Height measures the vertical gap between the two pinch points. A pinch point is halfway between the thumb tip and the pinching fingertip. For mixed poses, the unpinched hand uses the center of its extended fingertips, or the knuckles for an open palm. Both use palm lengths. Turns use degrees.
3. Set the threshold, then choose an action category and a command. For example, choose two ring pinches, **Pull apart**, **0.80 palms** and **Media → Play pause**. You can add **Bring together** for the same pair with a different action.
4. Use **Add gesture** to stage multiple edits, or **Save bindings** to save the current edit and dashboard settings to the selected profile. **Discard changes** resets library edits. Click the **×** in the upper-right corner of a gesture card to remove a custom gesture or disable a built-in binding. Hover over the × to see which actions share the binding. Use **Undo delete** before the next edit or **Save bindings** to keep the change. Restore disabled bindings under **Bindings** or **Commands**. The editor warns when converting a shared binding would remove other actions. Disabling Move pointer also stops cursor travel during a drag.
5. Try the gesture in preview before enabling input. A matching pair takes priority over its individual pinches. Discrete actions fire once per pose, swipes can repeat after a cooldown, and pointer movement, holds and height-controlled scrolling or volume remain continuous. Brief tracking gaps reset the distance reference to avoid jumps.

The builder blocks duplicate pose and movement combinations, even with different actions or thresholds. It also blocks overlapping pointer poses such as One finger and Index only. A no-movement rule owns the whole pose pair. Disable an existing two-hand binding before reusing that pair. For the left pinky, disable the media wheel first. Custom commands are stored under `Gestures` or `Mode gestures` in the profile and use the same recognizer during recording and replay.

### Modes and profiles

Choose a mode in the dashboard or use `make run ARGS="--mode navigation"`. Edit the swipe assignments in the dashboard. These are the defaults outside mouse mode.

| Mode | Index + middle left / right | Index + middle + ring left / right | Index + middle + ring up / down |
| --- | --- | --- | --- |
| Media | Previous / next track | Mute / play or pause | Volume up / down |
| Presentation | Previous / next slide | First / last slide | Start / end slides |
| Navigation | Back / forward | Previous / next tab | Page up / down |

Shortcut support depends on the active application. For automatic switching, create a profile named for the macOS bundle identifier, X11 WM_CLASS or Windows executable and select **Auto profiles**. Save changes with **Apply & save**. For Wayland or a fixed profile, select it manually with automatic switching off or pass `--profile NAME`. Profiles live in [profiles.json](config/profiles.json). The `*` entry holds default overrides.

### Recording and diagnostics

Recording is opt-in. Click **Record landmarks**, press R in the compact preview or pass `--record`. Local JSONL files in `recordings/` contain hand coordinates, scores, settings, timings and recognized events. They contain no video. Treat motion traces as personal data. Stop the camera and select **Replay file** to review a trace without sending desktop input.

For a report, use the Python environment for your engine. Replace the sample path with your recording.

```sh
.venv/bin/python -m tools.replay recordings/example.jsonl --events
.venv/bin/python -m tools.replay recordings/example.jsonl --settings config/bindings.json --labels labels.json
```

The first command shows individual events. The second compares current bindings with recorded events. Changed frames alone do not establish accuracy. Supply expected labels by zero-based frame number, for example `{"0":"idle","1":"stationary","45":"hold:left"}`. Label consecutive idle and stationary stretches to measure unintended commands and jitter. Reports also include recovery after occlusions. Latency runs from frame delivery to dispatch and excludes camera exposure and display response.

## Mouse mode

| Gesture | Default action |
| --- | --- |
| Index only | Move pointer |
| Index + middle left / right | Back / Forward |
| Pinch both index fingers to thumbs, right pinch above / below left pinch | Scroll up / down continuously |
| Index + middle + ring left / right | Mac next / previous full-screen app or desktop, Linux previous / next window |
| Index + middle + ring up / down | Mac Mission Control / App Exposé |
| Open palm | Lift and reposition |
| Left thumb to index | Press and hold the left button until separated |
| Left thumb to middle | Right click on release |
| Left thumb to ring | Tap for middle click, hold and move the right index to middle-drag |

### Advanced mouse gestures

| Gesture | Action |
| --- | --- |
| Right hand, four fingers extended and thumb tucked toward the index knuckle, long swipe left or right | Previous or next application |
| Same four fingers, long swipe down | Show desktop |
| Pinch each middle fingertip to its thumb and spread the pinch points or bring them together | Zoom in or out |
| Same two middle pinches, turn your hands like a steering wheel | Rotate clockwise or counterclockwise |
| Left pinky to thumb | Open the media wheel |
| Both pinkies to thumbs | Adjust volume by pinch height |

Keep your thumb spread for an open-palm lift. Four-finger swipes use the same distance setting as two- and three-finger swipes. The first deliberate spread or turn locks the gesture until you release both pinches. A left middle pinch alone still right-clicks on release. Both index pinches remain reserved for scrolling.

Pinch both pinkies to their respective thumbs. Hold your right pinch above your left pinch to raise volume or below it to lower volume. Greater height differences increase the rate up to five steps per second. Level pinch points pause within the same 24-pixel neutral zone as scrolling. Release either pinch to stop, then release both to reset. For a track change, hold the left pinky pinch steady and make a long horizontal swipe with your **right index and middle fingers**. Swipe left for previous or right for next. The track changes during the swipe. The first command locks the pinch to volume or tracks until you release. Sideways left-hand motion and releasing the pinch never skip a track. The wheel appears in the preview and on the optional cursor overlay.

Rotation checks the foreground application on each turn. Only apps listed in **Accessibility → App rotation** receive rotation shortcuts. Browsers are excluded by default. Unknown focus, including unsupported Wayland sessions, sends no rotation keys. [Configure rotation per app](docs/accessibility.md#app-rotation).

Zoom still uses Command or Control with = and -. Show Desktop uses F11 on macOS and Super-D elsewhere. Check desktop shortcut settings if it does not respond.

### Two-hand scrolling

Start with both hands visible and fingertips separated. Pinch each index
finger to its own thumb together, or start with the right pinch. Keep both
pinches closed. Raise your right pinch above the left pinch to scroll up or lower
it to scroll down. Greater separation increases speed up to 36 ticks per
second. Level pinch points pause scrolling within a 24-pixel neutral zone.

Release either pinch to stop. Release both before clicking or swiping again.
No pointer movement, clicks or swipes are emitted while scrolling. Changing wrist height while holding the pinch points still does not change the scroll rate.

### Comfort settings

Edit the Comfort group in [bindings.json](config/bindings.json) and save.
The defaults use these controls.

- Move your wrist at least 1.25 palm lengths for a swipe. A 75-pixel
  minimum filters jitter. Finger movement alone does not trigger a swipe.
- Slow pointing uses 0.55 times the normal gain. Fast movements ramp up to
  1.7 times the normal gain. The `--gain` option scales both.
- Partly extend your index finger to point. Extension is measured relative to hand
  size. A finger enters at 0.10 and stays active down to 0.05, so small bends
  do not switch modes. Increase hysteresis to tolerate more bending.
- Lowering your hands never disables input. Leave the frame and return at
  any height. No wake gesture is needed.
- During an established pinch, marginal separation or ambiguous contact gets
  up to 110 ms to settle. Clear separation releases immediately. A custom hold
  tolerates a missing raised finger for up to 90 ms without moving the cursor.
  A different finger combination still requires a new gesture. Movement-triggered
  holds stay pressed until the configured release condition is met.
- Occlusion grace milliseconds defaults to 250. During a brief tracking gap,
  a held button stays down, scrolling pauses without accumulating ticks, and
  a swipe can continue within its normal time window. The pointer reanchors
  on return. Longer losses clear the gesture. Set the grace period to 0 for
  immediate cancellation. A visible release still ends the hold immediately.

The thumb does not count toward swipes. Extend the fingers together and
watch for 2 FINGERS or 3 FINGERS. The swipe detection window is
0.36 seconds for two fingers and 0.52 seconds for three.
Move horizontally with two fingers or in any cardinal direction with three. Keep your pinky folded and the left hand unpinched. A 0.65 second cooldown suppresses the return stroke.
Fold and re-extend fingers to change modes. Swipe directions follow the
mirrored preview. Change the Swipes entries in [bindings.json](config/bindings.json)
to Back, Forward, Previous window, Next window or Disabled.

On Mac, the **Mac swipes** group overrides **Swipes**. Swipe left to pull
the next desktop or full-screen app in from the right. Move the whole right hand with three fingers extended. Swipe right to go
back. Vertical swipes open Mission Control or show the active app’s windows.
These commands send Control plus an arrow key. Enable those shortcuts under
System Settings → Keyboard → Keyboard Shortcuts → Mission Control. Horizontal
switching needs an adjacent Space. The preview shows the recognized command.
Linux sends Alt+Tab or Alt+Shift+Tab to the desktop window switcher.
Back and Forward use Command+[ and Command+] on macOS, Alt+Left and
Alt+Right on X11, and mouse side buttons on uinput.

### Click and drag

Touch your left index fingertip to your thumb for at least two tracked frames.
With both hands visible, the app waits 150 ms for a second pinch before
pressing the left button. A quicker release clicks once. Once a drag starts,
it cannot turn into scrolling until you release the left pinch. The
preview shows LEFT HELD when the button goes down. Separate the fingertips
to release. A brief pinch clicks once. Keep the pinch closed and point with
one right-hand finger to drag. Open the right palm to reposition without
dropping the item. Scrolling and swiping pause during a drag.

Pausing, quitting or losing the pinching hand beyond the grace period releases the button. After a
pause, separate the fingertips before starting another drag. Right clicks fire on release.

For a middle click, pinch your left thumb and ring finger briefly. Hold for
150 ms and at least two tracked frames to press the middle button. When the
preview shows MIDDLE HELD, move your right index finger to drag. Separate
the pinch to release without an extra click. Sticky drag applies only to the
left button. For a custom gesture, choose **Middle click** and set **Advanced
options → Activation → Hold**.

The focused app decides what middle-drag does. In [Blender’s 3D viewport](https://docs.blender.org/manual/en/4.5/editors/3dview/navigate/navigation.html),
middle-drag orbits and Shift plus middle-drag pans. Only the right hand moves the cursor
by default. Change `"Cursor hand"` in the bindings to switch sides.

### Hold keys during clicks and drags

Open **Gesture library**, select a click or drag, and check one or more keys under **Hold keys**. Save with **Update gesture → Save bindings**. Use Shift, Control, Option and Command on macOS or Shift, Control, Alt and Super on Linux. To remove the modifiers, uncheck them and save again.

For example, open **Middle click**, select **Shift**, and save. Pinch the left thumb and ring finger together, hold, then move the right index finger for Shift + middle-drag. The same pinch also applies Shift on a quick tap. Built-in left click and its drag share a pinch and use the same keys. To keep an ordinary click alongside a modified one, create another click binding with a different pose.

Keys go down before the mouse press and come up after the button release. Practice shows the combination without sending input to the desktop.

### Change pinch controls

Save [bindings.json](config/bindings.json) to reload controls in either engine. Invalid changes leave the last working configuration active.

- **Left hand** contains the default pinch controls. The optional **Either hand** group enables both hands. Use Thumb to index, Thumb to middle,
  Thumb to ring or Thumb to pinky.
- **Left hand** and **Right hand** override individual defaults. For example,
  use `"Left hand": {"Thumb to pinky": "Right click"}`.
- **Both hands** combines simultaneous touches. For example,
  `"Left thumb to index + Right thumb to middle": "Middle click"`.
- Actions are `Left click`, `Right click`, `Middle click` or `Disabled`.

Start with the thumb separated, touch its tip to one fingertip, then separate
them to click. The tracker estimates contact from 3D landmarks. A fist or
multiple fingertips crowded against the thumb cancels the pinch.

## Project layout

| Directory | Contents |
| --- | --- |
| config/ | Editable gesture bindings |
| hand_control/desktop/ | Camera, preview and pointer backends |
| hand_control/gestures/ | Pinch, open palm and trackpad detectors |
| hand_control/modes/mouse/ | Mouse controller, bindings parser and cursor motion |
| hand_control/tracking/ | Hand detection, session state, frame stream and Docker worker |
| hand_control/tracking/engines/ | Native and Docker clients |
| assets/ | Downloaded native model |
| docker/ | Dockerfile and build context rules |
| requirements/ | Desktop and native dependencies |
| tests/ | Unit and integration tests |
| hand_control/core/ | Gesture arbitration, configuration, calibration, metrics and replay |
| hand_control/interface/ | Dashboard, visual bindings, preview and cursor overlay |
| hand_control/actions/ | Named keyboard shortcuts |
| hand_control/platforms/ | Foreground application lookup |
| hand_control/modes/ | Mode registry, mouse, media, presentation and navigation |
| tools/ | Tracking benchmark and offline replay reports |

## Extend and test

Run commands from the project root. The application entry point is
`python -m hand_control` in the selected environment.

- Add a mode package under `hand_control/modes/`. Implement the Mode protocol
  and register the class in [MODES](hand_control/modes/__init__.py). Select
  it with `--mode NAME`. Modes run on the host in both engines.
- The mode's `update` method receives 21 mirrored (x, y, z) landmarks per
  detected hand, keyed by Left and Right. Coordinates use a 640-pixel-wide
  frame with depth scaled by width. Return an empty dictionary or an event
  with move, hold, click, scroll, navigate, window or lifted. Implement `reset` to clear
  state after a tracking gap.
- Add pointer classes with `emit` and `close` to
  [BACKENDS](hand_control/desktop/pointers/__init__.py).
- Run `make test` for unit tests and `make smoke` for a Docker round trip
  with blank frames. Neither test accesses the webcam or moves the pointer.
