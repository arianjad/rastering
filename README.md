# Laser ablation rastering GUI

Steers the ablation laser spot over a target: a Thorlabs Zelux camera shows the target, two
Thorlabs Z912 stages (KCube controllers) move it. You calibrate image px to stage mm, draw a
pattern on the image, then run it from this window or arm it so BLACS (labscript) steps it: one
point each time a shot asks for it.

## Run

```
py -3.13 main_rastering.py                         real camera, real stages, BLACS link on
py -3.13 main_rastering.py --simulate --no-blacs   fake camera and stages, no network port
```

`--simulate` (or `RASTER_SIMULATE=1`) never loads the camera SDK or Kinesis. `--no-blacs` leaves
the BLACS ports (55535, 55536) free, so a simulated copy can run next to the lab's GUI.

## The window

The window is 1500 x 1000 at start (`window.DEFAULT_SIZE`): a 600 px column of controls on the
left, the camera image on the right (it takes any room the window gains). At that size the lab's
600 x 500 region and the full sensor (1080 x 1440 shown) both show at least as large as in the
older 420 px layout at 1280 x 900, and no step scrolls while no move warning shows. The keyboard
focus starts on the Setup step.

- **Control bar** (top, one line): who moves the stage (OFF, RUNNING, ARMED FOR BLACS, HELD AT GUI),
  the stage position [mm], the point, the calibration, a "Pattern edited. Re-arm" notice when the
  armed path is not the one on the image, camera frames per second.
- **Move stage** (top of the left column, the same place in every step): the inner arrows move the
  spot on the image by the fine step, the outer double arrows by the coarse step [mm], one step per
  click; Go to x, y; Go to user home (Tab: Fine, Coarse, x, y). A move's warning shows under the
  arrows, the whole width, red when red. Live in every state: a move while BLACS has the raster armed, or outside the
  0-12 mm travel, is done and logged in red; a jog past the travel edge stops at the edge.
- **Setup**: calibration (Calibrate: jog the beam to a spot and click the laser spot, once per spot;
  Spots to click is 3 by default, with 4 or more the log shows the fit error in um; Load…, Save as…,
  Use last, Clear; the fit's matrix M [mm/px], offset b [mm] and scale), device home, user home and
  backlash (kept in the calibration file; under each name the value in use: stored, and what the
  motors report), camera exposure, gain, gamma, region, rotation and mirror, and the camera settings
  file (region, display and file start folded: click a heading to open it).
- **Pattern**: square (rows along x or columns along y), inward spiral, or a hull of corners you
  click on the image, visited column by column (down one, up the next); steps and bounds in image px. The points show on the image as you edit.
- **Run**: How to run (first) picks how the raster moves at the GUI: "Move on Step click" (one point per Step
  click; the period box is greyed out) or "By itself, every T s" (T from the start of one point's
  move to the start of the next; a move longer than T starts the next point as soon as it ends; a
  Step click still moves to the next point at once, and the next timed move comes T after it).
  Picked while the GUI holds or runs the raster, it acts at once: the click choice holds the raster
  after the move under way, the timer choice runs it on from its point. Pause and Continue set it
  too. While BLACS has the raster it moves nothing; Take back then follows it. With nothing armed
  it sets what Start / Arm here does.
  The raster buttons, in two groups. At this GUI: Start (by itself) or Arm here (on Step click),
  Step, Pause, Continue. With BLACS: Arm for BLACS (the stage moves one point each time a BLACS shot
  asks for it, nothing moves until then), Hand to BLACS, Take back. Under both: Stop (ends either;
  Esc stops the GUI's own run, not BLACS's), and Re-arm with edited pattern when the pattern was
  edited. Then go to a point, position history.
- File > Save settings as defaults keeps the pattern, run options, jog steps and number of calibration
  spots for the next start; File > Revert to saved defaults puts them back.

## BLACS link

RaX's protocol (`blacs_link.py`; envelope from RaX's `zmq_v2.py`, beambox-daq `bbx_zmq.zmq_v2`):
BLACS sends requests to port 55535 (REQ/REP) and listens to the live state on port 55536
(PUB/SUB). Requests: move to x, y [px] (`laser_raster_xy`), arm (`arm_raster`: the pattern set up
in the window), next point (`move_to_next`: sent before each shot whose sequence asks for a step), disarm,
and read the position. A request the GUI
can do is done; what it cost (a move outside the travel, off BLACS's armed path) comes back in the
reply's `warning`.
Published: the position [px] about 4 times a second; heartbeat, raster mode, owner, calibration
and progress about once a second. `stage.py` is the one check for every move.

## Requirements

- Python 3.13 with PyQt5, pyqtgraph, numpy, scipy, pyzmq; beambox-daq `bbx_zmq.zmq_v2` on the path.
- Thorlabs Kinesis (for the stages) and the Thorlabs camera DLLs (in `dlls/`, SDK in `thorlabs_tsi_sdk/`).
- Motor serials, Kinesis folder and stage travel: `config.py` (`HardwareConfig`).

## Tests

```
QT_QPA_PLATFORM=offscreen QT_QPA_FONTDIR=C:/Windows/Fonts ZMQ_V2_REQUIRED=1 py -3.13 -m pytest -q -p no:cacheprovider tests
```

No hardware, no camera, no network port: safe to run while the lab's GUI runs.
