from datetime import date
from pathlib import Path

from adpulse.data.sqlite_repo import SQLiteRepository

DATASET = Path(__file__).resolve().parents[2] / "dataset"


def test_sql_injection_like_inputs_are_treated_as_data():
    repo = SQLiteRepository(DATASET)
    malicious = "case_01' OR '1'='1"
    assert repo.get_case_scopes(malicious) == []
    assert repo.get_ads_for_campaign("campaign_01' OR 1=1 --") == []
    assert repo.get_delivery_performance([malicious], date(2026, 12, 31)) == []
