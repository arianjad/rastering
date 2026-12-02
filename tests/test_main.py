"""Start-up as main_rastering.main does it (build: controller, camera thread, window), simulated,
offscreen, with every file the GUI writes in a temporary folder. No port, no camera, no Kinesis;
the theme preference is never written."""
from __future__ import annotations

import dataclasses
import json
import os
import socket
import subprocess
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5 import QtCore, QtWidgets  # noqa: E402

APP = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

from rig import write_calibration  # noqa: E402

import config  # noqa: E402
import main_rastering  # noqa: E402


def _sim_cfg() -> config.AppConfig:
    c = config.APP_CONFIG
    return dataclasses.replace(c, hardware=dataclasses.replace(c.hardware, simulate=True),
                               network=dataclasses.replace(c.network, zmq_bind="", pub_bind=""))


def _files(folder) -> dict:
    return {p.name: p.read_bytes() for p in folder.iterdir() if p.is_file()}


def test_a_simulated_copy_neither_loads_nor_writes_the_lab_guis_files(tmp_path):
    """Harm stopped: a --simulate copy run from the lab's folder loaded the lab's calibration, then
    wrote back into it (user home or backlash Set) the fake motors' backlash, and saved its
    fake-camera fits and its defaults over the lab's files; the next real start loaded them and
    sent that backlash to the KCubes. A simulated copy keeps its own files in sim/."""
    lab_cal = write_calibration(tmp_path / "calibration_data.json", backlash={"x": 0.02, "y": 0.02})
    (tmp_path / "last_calibration_state.json").write_text(json.dumps({"last_calibration_path": lab_cal}))
    (tmp_path / "settings_defaults.json").write_text(json.dumps({"jog": {"step_mm": 0.5}}))
    lab = _files(tmp_path)

    ctl, cam, win = main_rastering.build(_sim_cfg(), here=str(tmp_path))
    try:
        loaded = ctl.calibration_file
        win.setup.user_home_set_btn.click()          # saves the calibration file in use
        win._save_defaults()
        assert ctl.load_calibration(write_calibration(tmp_path / "elsewhere.json")).ok   # moves the pointer
        assert loaded is None
        assert os.path.dirname(ctl.calibration_path) == str(tmp_path / "sim")
    finally:
        win.close()
        ctl.close()
    os.remove(tmp_path / "elsewhere.json")
    assert _files(tmp_path) == lab
    assert sorted(_files(tmp_path / "sim")) == ["last_calibration_state.json", "settings_defaults.json"]


def test_an_error_in_a_button_handler_is_logged_and_the_gui_goes_on(tmp_path, monkeypatch):
    """Harm stopped: any error nobody caught in a Qt slot (one found: a calibration file whose
    camera rotation is null, then "Use the calibration's camera settings") made PyQt5 abort the
    whole GUI, mid-raster, BLACS link and all. main's hook logs one red line and the GUI goes on."""
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)       # put back after the test
    ctl, cam, win = main_rastering.build(_sim_cfg(), here=str(tmp_path))
    try:
        main_rastering.install_excepthook(win)

        def broken():
            raise TypeError("int() argument must be a string, not 'NoneType'")

        QtCore.QTimer.singleShot(0, broken)
        t = time.monotonic()
        while not win.log._lines[-1][1].startswith("Unexpected error") and time.monotonic() - t < 2:
            APP.processEvents()
        _stamp, text, error = win.log._lines[-1]
        assert error and "TypeError: int() argument must be a string" in text
    finally:
        win.close()
        ctl.close()


def test_a_failed_save_of_the_defaults_leaves_the_old_file_whole(tmp_path):
    """Harm stopped: Save settings as defaults wrote the file in place; a failure half way (a value
    JSON cannot hold, a full disk) left it cut short, so the next start lost every saved setting.
    The file is written whole or not at all: the old one stays."""
    path = str(tmp_path / "settings_defaults.json")
    config.save_settings_defaults({"jog": {"step_mm": 0.5}}, path)
    with open(path) as f:
        before = f.read()
    try:
        config.save_settings_defaults({"jog": {"step_mm": 0.25}, "bad": object()}, path)
    except (TypeError, ValueError, OSError):
        pass
    with open(path) as f:
        assert f.read() == before



# Runs in its own process: main() makes the QApplication, so it cannot share this one. The BLACS
# link is on, as in the lab's launch, on the free ports given; the event loop is replaced by what
# BLACS does first: a PING on the request port, then a wait for the heartbeat on the live port.
_RUN_MAIN = """
import dataclasses, sys, time
import zmq
from PyQt5 import QtWidgets
from bbx_zmq.zmq_v2 import ZmqReqTransport, encode_request, parse_envelope
import main_rastering

here, req_port, pub_port = sys.argv[1], sys.argv[2], sys.argv[3]
real_app_config, real_build = main_rastering.app_config, main_rastering.build
main_rastering.app_config = lambda args: dataclasses.replace(
    real_app_config(args), network=dataclasses.replace(
        real_app_config(args).network, zmq_bind="tcp://127.0.0.1:" + req_port,
        pub_bind="tcp://127.0.0.1:" + pub_port))
main_rastering.build = lambda cfg, **kw: real_build(cfg, here=here, **kw)

def blacs_first_contact(app):
    req = ZmqReqTransport("tcp://127.0.0.1:" + req_port)
    req.send(encode_request("PING", request_id=1))
    print("PING", parse_envelope(req.recv(timeout_ms=5000)).get("status"))
    sub = zmq.Context.instance().socket(zmq.SUB)
    sub.setsockopt(zmq.RCVTIMEO, 5000)
    sub.setsockopt_string(zmq.SUBSCRIBE, "heartbeat")
    sub.connect("tcp://127.0.0.1:" + pub_port)
    print("LIVE", sub.recv_string())
    req.close(); sub.close(0)
    return 0

QtWidgets.QApplication.exec_ = blacs_first_contact
sys.exit(main_rastering.main(["--simulate"]))
"""


def _free_port() -> str:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return str(s.getsockname()[1])


def test_main_starts_the_simulated_gui_and_serves_blacs(tmp_path):
    """Harm stopped: main() used a name it never imported (DEFAULT_SIZE, imported only in build), so
    the GUI crashed at every launch while every test passed: the tests call build(), never main(),
    and never make the link's real sockets. This runs main() itself in a new process, simulated,
    with the BLACS link on real sockets (free ports, not the lab's), its files in tmp_path."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    done = subprocess.run([sys.executable, "-c", _RUN_MAIN, str(tmp_path), _free_port(), _free_port()],
                          cwd=root, env=env, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-2000:]
    assert done.stdout.splitlines() == ["PING SUCCESS", "LIVE heartbeat"], done.stdout + done.stderr[-2000:]
