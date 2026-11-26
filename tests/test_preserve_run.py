import pytest

from forgeai.factory import Factory
from forgeai.llm import Budget


def test_build_preserves_existing_scorecard(tmp_path):
    directory = tmp_path / "review"
    directory.mkdir()
    scorecard = directory / "scorecard.json"
    scorecard.write_text("previously measured", encoding="utf-8")
    builder = Factory("New brief", tmp_path / "docs", directory, model="test", judge_model=None,
                      ask=None, approve=None, budget=Budget())
    with pytest.raises(SystemExit, match="not empty"):
        builder.build()
    assert scorecard.read_text(encoding="utf-8") == "previously measured"
    assert not (directory / "brief.txt").exists()
