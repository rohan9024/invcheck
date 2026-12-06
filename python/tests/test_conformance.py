import json
from pathlib import Path
import invcheck

CASES = sorted((Path(__file__).parents[2] / "fixtures" / "cases").glob("*.json"))

def test_shared_fixture_corpus_has_500_cases():
    assert len(CASES) == 500

def test_shared_fixtures_match_expected_validity():
    for path in CASES:
        payload = json.loads(path.read_text(encoding="utf-8"))
        result = invcheck.verify(payload)
        assert result.is_valid is payload["expected"]["is_valid"], path.name
