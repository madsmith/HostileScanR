"""Tests for the scanner engine and its worker loop (mocked camera)."""

from __future__ import annotations

import logging
import time

import numpy as np
import pytest

from hostile_scanner.analyzer import PingUnknown
from hostile_scanner.scanner import detector as detector_mod
from hostile_scanner.scanner import engine as engine_mod
from hostile_scanner.scanner import reader as reader_mod
from hostile_scanner.scanner.engine import ScannerEngine, _ScanLoop, _is_new_persistent
from hostile_scanner.scanner.resources import ResourceManager
from hostile_scanner.scanner.tracker import ObjectTracker
from hostile_scanner.scanner.types import DetectedObject, TrackedObject
from hostile_scanner.utils.geometry import OrientedBoundingBox


class FakeSettings:
    capture_monitor = 1
    overlay_monitor = 1
    fps = 4.0
    confidence = 0.5
    device = "auto"
    profiler_enabled = False
    save_digits = False
    save_frames = False
    frame_save_dir = ""
    digit_save_dir = ""
    capture_interval = 3.0


class FakeYolo:
    """Stand-in for a loaded YOLO model; detects nothing."""

    def __init__(self, path) -> None:
        self.path = path

    def __call__(self, frame, verbose: bool = False):
        return []


class FakeCRNN:
    """Stand-in for a loaded CRNN reader model."""

    config = {"vocabulary": "0123456789,"}

    def __init__(self, path) -> None:
        self.path = path


@pytest.fixture(autouse=True)
def fake_models(monkeypatch):
    # Avoid loading real models (and the torch/ultralytics stack) during
    # start-lifecycle tests. Presence checks still gate on the dummy files.
    monkeypatch.setattr(
        detector_mod, "_build_detector_model", lambda path, device=None: FakeYolo(path)
    )
    monkeypatch.setattr(
        reader_mod,
        "_build_reader_model",
        lambda path, device=None: (FakeCRNN(path), None, "cpu"),
    )


class FakeCamera:
    instances: list["FakeCamera"] = []

    def __init__(self, monitor_index: int = 1) -> None:
        self.monitor_index = monitor_index
        self.captures = 0
        FakeCamera.instances.append(self)

    def capture(self) -> np.ndarray:
        self.captures += 1
        return np.zeros((4, 4, 3), dtype=np.uint8)


@pytest.fixture
def manager(tmp_path) -> ResourceManager:
    return ResourceManager(root=tmp_path)


@pytest.fixture
def fake_camera(monkeypatch):
    FakeCamera.instances = []
    monkeypatch.setattr(engine_mod, "Camera", FakeCamera)
    return FakeCamera


def _install_models(manager: ResourceManager, *names: str) -> None:
    for name in names:
        path = manager.resource_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")


def make_engine(manager: ResourceManager) -> ScannerEngine:
    return ScannerEngine(FakeSettings(), manager=manager)


def make_loop(eng: ScannerEngine, fps: float = 4.0) -> _ScanLoop:
    eng._ensure_components()  # detector/reader are created lazily at scan start
    return _ScanLoop(
        settings=eng._settings,
        detector=eng._detector,
        reader=eng._reader,
        tracker=eng._tracker,
        analyzer=eng._analyzer,
        display=eng._display,
        fps=fps,
        confidence=0.5,
    )


def test_start_runs_worker_and_stop_joins(qapp, manager, fake_camera):
    _install_models(manager, "scanner", "digit_reader")
    eng = make_engine(manager)
    events: list[bool] = []
    eng.running_changed.connect(events.append)

    eng.start()
    assert eng.is_running()
    assert eng._loop is not None and eng._loop.isRunning()

    assert eng._overlay is not None  # HUD overlay shown while scanning

    eng.stop()
    assert not eng.is_running()
    assert eng._loop is None
    assert eng._overlay is None  # overlay torn down on stop
    assert events == [True, False]
    # The worker (now joined) created a camera for the configured monitor.
    assert fake_camera.instances and fake_camera.instances[0].monitor_index == 1


def test_start_missing_resources_fails(qapp, manager, fake_camera):
    eng = make_engine(manager)
    fails: list[str] = []
    runs: list[bool] = []
    eng.failed.connect(fails.append)
    eng.running_changed.connect(runs.append)

    eng.start()

    assert not eng.is_running()
    assert eng._loop is None
    assert fails and "Scanner model" in fails[0]
    assert runs == [False]


def test_simulate_load_failure(qapp, manager, fake_camera):
    _install_models(manager, "scanner", "digit_reader")
    eng = make_engine(manager)
    eng.set_simulate_load_failure(True)
    fails: list[str] = []
    eng.failed.connect(fails.append)

    eng.start()

    assert not eng.is_running()
    assert "Simulated" in fails[0]


def test_process_frame_runs_pipeline(qapp, manager):
    eng = make_engine(manager)
    loop = make_loop(eng)
    camera = FakeCamera()

    loop._process_frame(camera)
    loop._process_frame(camera)

    assert camera.captures == 2
    assert loop.frame_count == 2


def test_set_fps_applies_live(qapp, manager, fake_camera):
    _install_models(manager, "scanner", "digit_reader")
    eng = make_engine(manager)
    eng.start()

    eng.set_fps(10)

    assert eng._fps == 10
    assert eng._loop is not None and eng._loop._fps == 10
    eng.stop()


def test_set_fps_while_stopped(qapp, manager):
    eng = make_engine(manager)
    eng.set_fps(20)
    assert eng._fps == 20
    assert eng._loop is None


def test_set_confidence_applies_live(qapp, manager, fake_camera):
    _install_models(manager, "scanner", "digit_reader")
    eng = make_engine(manager)
    eng.start()

    eng.set_confidence(0.8)

    assert eng._confidence == 0.8
    assert eng._loop is not None and eng._loop._confidence == 0.8
    eng.stop()


def test_start_and_stop_are_idempotent(qapp, manager, fake_camera):
    _install_models(manager, "scanner", "digit_reader")
    eng = make_engine(manager)
    events: list[bool] = []
    eng.running_changed.connect(events.append)

    eng.start()
    eng.start()  # already running -> no-op
    eng.stop()
    eng.stop()  # already stopped -> no-op

    assert events == [True, False]


def test_models_loading_emitted_only_on_first_start(qapp, manager, fake_camera):
    _install_models(manager, "scanner", "digit_reader")
    eng = make_engine(manager)
    msgs: list[str] = []
    eng.models_loading.connect(msgs.append)

    eng.start()  # first enable: components not yet imported -> announce
    eng.stop()
    eng.start()  # second enable: already imported -> no announcement
    eng.stop()

    assert len(msgs) == 1
    assert "Loading scanner models" in msgs[0]


class RecordingReader:
    def __init__(self, result) -> None:
        self._result = result
        self.crops: list = []

    def read(self, crop):
        self.crops.append(crop)
        return self._result


class RecordingAnalyzer:
    def __init__(self, result) -> None:
        self._result = result
        self.values: list[int] = []

    def analyze(self, rs_value: int):
        self.values.append(rs_value)
        return self._result


class RecordingDisplay:
    def __init__(self) -> None:
        self.updates: list = []

    def update_prediction(self, ping, confidence) -> None:
        self.updates.append((ping, confidence))

    def tick(self) -> None:
        pass


def _ping_loop(reader, analyzer, display) -> _ScanLoop:
    return _ScanLoop(
        settings=FakeSettings(),
        detector=None,
        reader=reader,
        tracker=ObjectTracker(),
        analyzer=analyzer,
        display=display,
        fps=4.0,
        confidence=0.5,
    )


def _tracked(label: str, obj_id: int = 0) -> TrackedObject:
    obb = OrientedBoundingBox(50, 50, 40, 16, 0.0)
    return TrackedObject(
        label=label,
        confidence=0.9,
        bounding_box=obb,
        id=obj_id,
        time_detected=0.0,
        time_seen=0.0,
    )


def _blank_frame() -> np.ndarray:
    return np.zeros((100, 100, 3), dtype=np.uint8)


def test_process_ping_scans_reads_analyzes_and_displays(qapp):
    result = object()  # analyzer-result sentinel
    reader = RecordingReader(("1,234", 0.9))
    analyzer = RecordingAnalyzer(result)
    display = RecordingDisplay()
    loop = _ping_loop(reader, analyzer, display)

    loop._process_ping_scans([_tracked("Ping - Scan")], _blank_frame())

    assert reader.crops and reader.crops[0].shape == (16, 40, 3)
    assert analyzer.values == [1234]  # comma stripped, parsed
    assert display.updates == [(result, 0.9)]


def test_process_ping_scans_invalid_text_is_unknown(qapp):
    reader = RecordingReader(("garbage", 0.5))
    analyzer = RecordingAnalyzer(object())
    display = RecordingDisplay()
    loop = _ping_loop(reader, analyzer, display)

    loop._process_ping_scans([_tracked("Ping - Scan")], _blank_frame())

    assert analyzer.values == []  # never analyzed
    assert len(display.updates) == 1
    ping, confidence = display.updates[0]
    assert isinstance(ping, PingUnknown)
    assert confidence == 0.5


def test_is_new_persistent_true_for_aged_unprocessed_object():
    obj = _tracked("Ping - Scan")  # time_detected = 0.0 (well in the past)
    assert _is_new_persistent(obj, {}) is True


def test_is_new_persistent_false_when_fresh():
    obj = _tracked("Ping - Scan")
    obj.time_detected = time.time()  # just appeared -> not yet persistent
    assert _is_new_persistent(obj, {}) is False


def test_is_new_persistent_false_once_processed():
    obj = _tracked("Ping - Scan")
    assert _is_new_persistent(obj, {"time_processed": time.time()}) is False


def test_log_new_detections_logs_ping_scan_once(qapp, manager, caplog):
    eng = make_engine(manager)
    eng._ensure_components()
    loop = make_loop(eng)
    tracker = loop._tracker

    obb = OrientedBoundingBox(50, 50, 40, 16, 0.0)
    tracked = tracker.update([DetectedObject("Ping - Scan", 0.9, obb)])
    tracked[0].time_detected = 0.0  # make it persistent

    with caplog.at_level(logging.INFO, logger="hostile_scanner.scanner.engine"):
        loop._log_new_detections(_blank_frame())
    assert sum("Detected new object" in r.message for r in caplog.records) == 1

    # Marked processed -> not logged again on the next frame.
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="hostile_scanner.scanner.engine"):
        loop._log_new_detections(_blank_frame())
    assert not any("Detected new object" in r.message for r in caplog.records)


def test_log_new_detections_ignores_other_labels(qapp, manager, caplog):
    eng = make_engine(manager)
    eng._ensure_components()
    loop = make_loop(eng)
    tracker = loop._tracker

    obb = OrientedBoundingBox(50, 50, 40, 16, 0.0)
    tracked = tracker.update([DetectedObject("Ping - Ship", 0.9, obb)])
    tracked[0].time_detected = 0.0

    with caplog.at_level(logging.INFO, logger="hostile_scanner.scanner.engine"):
        loop._log_new_detections(_blank_frame())
    assert not any("Detected new object" in r.message for r in caplog.records)


def _save_settings(tmp_path, *, save_digits=False, save_frames=False, capture_interval=0.0):
    settings = FakeSettings()
    settings.save_digits = save_digits
    settings.save_frames = save_frames
    settings.digit_save_dir = str(tmp_path / "digits")
    settings.frame_save_dir = str(tmp_path / "frames")
    settings.capture_interval = capture_interval
    return settings


def test_process_ping_scans_saves_digit_crop(qapp, tmp_path):
    settings = _save_settings(tmp_path, save_digits=True)
    loop = _ScanLoop(
        settings=settings,
        detector=None,
        reader=RecordingReader(("1,234", 0.9)),
        tracker=ObjectTracker(),
        analyzer=RecordingAnalyzer(object()),
        display=RecordingDisplay(),
        fps=4.0,
        confidence=0.5,
    )

    loop._process_ping_scans([_tracked("Ping - Scan")], _blank_frame())

    assert len(list((tmp_path / "digits").glob("*.png"))) == 1


def test_saving_off_writes_nothing(qapp, tmp_path):
    settings = _save_settings(tmp_path)  # both save modes off
    loop = _ScanLoop(
        settings=settings,
        detector=None,
        reader=RecordingReader(("1,234", 0.9)),
        tracker=ObjectTracker(),
        analyzer=RecordingAnalyzer(object()),
        display=RecordingDisplay(),
        fps=4.0,
        confidence=0.5,
    )

    loop._process_ping_scans([_tracked("Ping - Scan")], _blank_frame())

    assert not (tmp_path / "digits").exists()


def test_save_toggle_applies_live_without_restart(qapp, tmp_path):
    settings = _save_settings(tmp_path)  # digits off, dir set
    loop = _ScanLoop(
        settings=settings,
        detector=None,
        reader=RecordingReader(("1,234", 0.9)),
        tracker=ObjectTracker(),
        analyzer=RecordingAnalyzer(object()),
        display=RecordingDisplay(),
        fps=4.0,
        confidence=0.5,
    )

    loop._process_ping_scans([_tracked("Ping - Scan")], _blank_frame())
    assert not (tmp_path / "digits").exists()  # off -> nothing saved

    settings.save_digits = True  # flip live, mid-scan
    loop._process_ping_scans([_tracked("Ping - Scan")], _blank_frame())
    assert len(list((tmp_path / "digits").glob("*.png"))) == 1  # next save honors it


def test_log_new_detections_saves_frame(qapp, tmp_path):
    settings = _save_settings(tmp_path, save_frames=True)
    tracker = ObjectTracker()
    loop = _ScanLoop(
        settings=settings,
        detector=None,
        reader=None,
        tracker=tracker,
        analyzer=None,
        display=None,
        fps=4.0,
        confidence=0.5,
    )
    obb = OrientedBoundingBox(50, 50, 40, 16, 0.0)
    tracked = tracker.update([DetectedObject("Ping - Scan", 0.9, obb)])
    tracked[0].time_detected = 0.0  # make it persistent

    loop._log_new_detections(_blank_frame())

    assert len(list((tmp_path / "frames").glob("*.png"))) == 1


class FakeOverlay:
    def __init__(self) -> None:
        self.drawables = None

    def surface_width(self) -> int:
        return 1920

    def surface_height(self) -> int:
        return 1080

    def set_drawables(self, drawables) -> None:
        self.drawables = drawables


def test_on_hud_updated_sets_and_clears_drawables(qapp, manager):
    eng = make_engine(manager)
    eng._overlay = FakeOverlay()

    eng._on_hud_updated("1,234")
    assert eng._overlay.drawables  # text box + labeled box

    eng._on_hud_updated(None)
    assert eng._overlay.drawables == []


def test_on_hud_updated_without_overlay_is_noop(qapp, manager):
    eng = make_engine(manager)
    eng._overlay = None
    eng._on_hud_updated("1,234")  # must not raise


def test_build_detection_drawables_makes_box_pair_per_object(qapp):
    from hostile_scanner.scanner.scan_display import build_detection_drawables
    from hostile_scanner.ui.components import LabeledBox, OrientedBox

    obb = OrientedBoundingBox(50, 50, 40, 16, 0.0)
    obj = TrackedObject(
        label="Ping - Scan", confidence=0.9, bounding_box=obb,
        id=0, time_detected=0.0, time_seen=0.0,
    )
    drawables = build_detection_drawables([obj])
    kinds = {type(d) for d in drawables}
    assert kinds == {LabeledBox, OrientedBox}
    assert len(drawables) == 2


def test_process_frame_emits_preview_when_enabled(qapp, manager):
    eng = make_engine(manager)
    eng._ensure_components()
    loop = _ScanLoop(
        settings=eng._settings,
        detector=eng._detector,
        reader=eng._reader,
        tracker=eng._tracker,
        analyzer=eng._analyzer,
        display=eng._display,
        fps=4.0,
        confidence=0.5,
        preview_enabled=True,
    )
    payloads: list = []
    loop.frame_updated.connect(payloads.append)

    loop._process_frame(FakeCamera())

    assert len(payloads) == 1
    frame, drawables = payloads[0]
    assert drawables == []  # mock detector -> no detections


def test_process_frame_no_preview_when_disabled(qapp, manager):
    eng = make_engine(manager)
    loop = make_loop(eng)  # preview disabled by default
    payloads: list = []
    loop.frame_updated.connect(payloads.append)

    loop._process_frame(FakeCamera())

    assert payloads == []


def test_dump_profile_logs_stats_not_stdout(qapp, manager, caplog):
    from hostile_scanner.utils.debug.profiler import Profiler

    eng = make_engine(manager)
    loop = make_loop(eng)
    Profiler.enable(True)
    try:
        with Profiler("section"):
            pass
        with caplog.at_level(logging.INFO, logger="hostile_scanner.scanner.engine"):
            loop._dump_profile()
        assert any("Profiler stats" in r.message for r in caplog.records)
    finally:
        Profiler.enable(False)
        Profiler.reset()


def test_set_preview_enabled_forwards_to_loop(qapp, manager, fake_camera):
    _install_models(manager, "scanner", "digit_reader")
    eng = make_engine(manager)
    eng.start()

    eng.set_preview_enabled(True)
    assert eng._loop is not None and eng._loop._preview_enabled is True

    eng.stop()


def test_process_ping_scans_ignores_non_scan_labels(qapp):
    reader = RecordingReader(("1,234", 0.9))
    display = RecordingDisplay()
    loop = _ping_loop(reader, RecordingAnalyzer(object()), display)

    loop._process_ping_scans([_tracked("Ping - Ship", obj_id=1)], _blank_frame())

    assert reader.crops == []
    assert display.updates == []


def test_set_running_toggles(qapp, manager, fake_camera):
    _install_models(manager, "scanner", "digit_reader")
    eng = make_engine(manager)

    eng.set_running(True)
    assert eng.is_running()
    eng.set_running(False)
    assert not eng.is_running()
