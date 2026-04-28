"""Tests for coupling module."""

from pathlib import Path

from cellpredict.coupling.pipeline import SimulationPipeline
from cellpredict.utils.config import ScenarioConfig


def test_pipeline_normal_cycling(tmp_path: Path) -> None:
    config = ScenarioConfig(
        name="test_normal",
        scenario_type="normal_cycling",
        output_dir=tmp_path,
    )
    pipeline = SimulationPipeline(config)
    outputs = pipeline.run()
    assert outputs["electrochem"].exists()
    assert outputs["mesh"].exists()
