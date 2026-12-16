"""Traces golden (shared/traces/README.md): roda `decide()` real sobre cada `.jsonl`
e exige igualdade exata com o `.expected.jsonl`. Congela o contrato Python ↔ Dart
antes do port (ADR-001, ADR-002)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pytest

from visao.config import load_classes, load_params
from visao.core.decide import decide
from visao.core.state import CoreState
from visao.core.types import AlertPlan, Band, BeepSpec, Mode, Perception, Side, SpeechSpec

TRACES_DIR = Path(__file__).resolve().parents[2] / "shared" / "traces"
TRACES = sorted(p for p in TRACES_DIR.glob("*.jsonl") if not p.name.endswith(".expected.jsonl"))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def _perception_from_json(data: dict[str, Any]) -> Perception:
    return Perception(
        track_id=data["track_id"],
        cls=data["cls"],
        conf=data["conf"],
        distance_m=data["distance_m"],
        lateral_m=data["lateral_m"],
        top_m=data["top_m"],
        bottom_m=data["bottom_m"],
        truncated=data["truncated"],
        truncated_top=data["truncated_top"],
        source=data["source"],
        t_capture=data["t_capture"],
    )


def _plan_from_json(data: dict[str, Any]) -> AlertPlan:
    beep_data = data["beep"]
    beep = None
    if beep_data is not None:
        beep = BeepSpec(
            rate_hz=beep_data["rate_hz"],
            band=Band(beep_data["band"]),
            side=cast(Side, beep_data["side"]),
        )
    speech_data = data["speech"]
    speech = None
    if speech_data is not None:
        speech = SpeechSpec(
            clip_keys=tuple(speech_data["clip_keys"]),
            priority=speech_data["priority"],
        )
    return AlertPlan(beep=beep, speech=speech, t_capture=data["t_capture"])


def test_ha_pelo_menos_um_trace():
    assert TRACES, f"nenhum trace em {TRACES_DIR}"


@pytest.mark.parametrize("trace_path", TRACES, ids=lambda p: p.stem)
def test_trace_golden_bate_com_decide(trace_path: Path):
    expected_path = trace_path.with_name(f"{trace_path.stem}.expected.jsonl")
    frames = _read_jsonl(trace_path)
    expected_frames = _read_jsonl(expected_path)
    assert len(frames) == len(expected_frames) > 0

    params = load_params()
    classes = load_classes()
    state = CoreState()
    for i, (frame, expected) in enumerate(zip(frames, expected_frames, strict=True)):
        perceptions = [_perception_from_json(p) for p in frame["perceptions"]]
        plan, state = decide(perceptions, state, Mode(frame["mode"]), frame["now"], params, classes)
        assert plan == _plan_from_json(expected), f"{trace_path.name} frame {i}"
