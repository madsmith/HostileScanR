"""Tests for the scanner engine (mocked camera, temp resource manager)."""

from __future__ import annotations

import numpy as np
import pytest

from hostile_scanner.scanner import engine as engine_mod
from hostile_scanner.scanner.engine import ScannerEngine
from hostile_scanner.scanner.resources import ResourceManager


class FakeSettings:
    capture_monitor = 1


class FakeCamera:
    def __init__(self, monitor_index: int = 1) -> None:
        self.monitor_index = monitor_index
        self.captures = 0

    def capture(self) -> np.ndarray:
        self.captures += 1
        return np.zeros((4, 4, 3), dtype=np.uint8)


@pytest.fixture
def manager(tmp_path) -> ResourceManager:
    return ResourceManager(root=tmp_path)


@pytest.fixture
def fake_camera(monkeypatch):
    monkeypatch.setattr(engine_mod, "Camera", FakeCamera)
    return FakeCamera


def _install_models(manager: ResourceManager, *names: str) -> None:
    for name in names:
        path = manager.resource_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")


def make_engine(manager: ResourceManager) -> ScannerEngine:
    return ScannerEngine(FakeSettings(), manager=manager)


def test_start_with_resources_runs(qapp, manager, fake_camera):
    _install_models(manager, "scanner", "digit_reader")
    eng = make_engine(manager)
    events: list[bool] = []
    eng.running_changed.connect(events.append)

    eng.start()

    assert eng.is_running()
    assert events == [True]
    assert isinstance(eng._camera, FakeCamera)
    assert eng._camera.monitor_index == 1
    assert eng._timer.isActive()


def test_start_missing_resources_fails(qapp, manager, fake_camera):
    eng = make_engine(manager)
    fails: list[str] = []
    runs: list[bool] = []
    eng.failed.connect(fails.append)
    eng.running_changed.connect(runs.append)

    eng.start()

    assert not eng.is_running()
    assert eng._camera is None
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


def test_stop_releases_camera(qapp, manager, fake_camera):
    _install_models(manager, "scanner", "digit_reader")
    eng = make_engine(manager)
    eng.start()
    events: list[bool] = []
    eng.running_changed.connect(events.append)

    eng.stop()

    assert not eng.is_running()
    assert eng._camera is None
    assert not eng._timer.isActive()
    assert events == [False]


def test_tick_runs_pipeline(qapp, manager, fake_camera):
    _install_models(manager, "scanner", "digit_reader")
    eng = make_engine(manager)
    eng.start()
    camera = eng._camera

    eng._tick()
    eng._tick()

    assert camera.captures == 2
    assert eng._frame_count == 2


def test_tick_is_noop_when_not_running(qapp, manager, fake_camera):
    eng = make_engine(manager)
    eng._tick()
    assert eng._frame_count == 0


def test_set_fps_applies_live(qapp, manager, fake_camera):
    _install_models(manager, "scanner", "digit_reader")
    eng = make_engine(manager)
    eng.start()
    assert eng._timer.interval() == 250  # default 4 fps

    eng.set_fps(10)

    assert eng._fps == 10
    assert eng._timer.interval() == 100


def test_set_fps_while_stopped_does_not_start_timer(qapp, manager, fake_camera):
    eng = make_engine(manager)
    eng.set_fps(20)
    assert eng._fps == 20
    assert not eng._timer.isActive()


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


def test_set_running_toggles(qapp, manager, fake_camera):
    _install_models(manager, "scanner", "digit_reader")
    eng = make_engine(manager)

    eng.set_running(True)
    assert eng.is_running()
    eng.set_running(False)
    assert not eng.is_running()
