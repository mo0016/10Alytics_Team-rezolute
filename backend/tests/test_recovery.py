from fastapi.testclient import TestClient
import pytest

from careloop.api.main import app


def test_recovery_keeps_history_forecasts_and_baselines_distinct():
    # Both endpoints serve public synthetic evidence without a hospital database.
    client = TestClient(app)
    response = client.get('/api/evidence/recovery')
    assert response.status_code == 200
    evidence = response.json()
    assert (evidence['history_through'], evidence['forecast_quarter']) == ('2024 Q4', '2025 Q1')
    annual = {entry['year']: entry for entry in evidence['annual']}
    assert annual[2019]['uk_wait'] == pytest.approx(7.80, abs=0.01)
    assert annual[2024]['uk_wait'] == pytest.approx(15.49, abs=0.01)
    assert annual[2024]['eu_wait'] == pytest.approx(11.49, abs=0.01)
    assert annual[2024]['uk_icu'] - annual[2024]['eu_icu'] == pytest.approx(6.4, abs=0.05)
    region = next(region for region in evidence['regions'] if region['code'] == 'GBR-R01')
    assert region['estimates']['elective_wait_weeks']['forecast'] == pytest.approx(15.38, abs=0.01)
    assert region['estimates']['elective_wait_weeks']['baseline'] == 16.3
    icu = evidence['evaluation']['icu_occupancy_pct']
    assert icu['mae'] == pytest.approx(3.003, abs=0.001)
    assert icu['baseline_mae'] == pytest.approx(3.477, abs=0.001)

    report = client.get('/api/evidence/board-report')
    assert report.status_code == 200
    assert report.headers['content-type'] == 'application/pdf'
    assert report.content.startswith(b'%PDF-')
