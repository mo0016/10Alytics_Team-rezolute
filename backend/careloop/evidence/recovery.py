"""Read-only recovery evidence derived from the checked-in synthetic artifacts."""

import csv
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WAIT = 'elective_wait_weeks'
ICU = 'icu_occupancy_pct'
MODELS = {WAIT: 'damped_trend', ICU: 'mean_last4'}


@lru_cache(maxsize=1)
def recovery_evidence() -> dict:
    groups = defaultdict(lambda: [0.0, 0.0, 0])
    regions = {}
    quarters = {}
    with (ROOT / 'data/processed/cleaned_region_by_quarter.csv').open(encoding='utf-8-sig', newline='') as source:
        for row in csv.DictReader(source):
            system = int(row['system_id'])
            if system not in regions:
                regions[system] = {'code': row['system_code'], 'country': row['country_name'], 'estimates': {}}
            quarters[int(row['date_id'])] = row['year_quarter']
            peer = 'uk' if row['country_name'] == 'United Kingdom' else 'eu' if row['is_eu_member'] == 'True' else None
            if peer:
                group = groups[(int(row['year_quarter'][:4]), peer)]
                group[0] += float(row[WAIT])
                group[1] += float(row[ICU])
                group[2] += 1

    years = sorted({year for year, _ in groups})
    if len(years) < 2 or 2019 not in years:
        raise ValueError('Recovery evidence requires the 2019 baseline and comparison years.')
    annual = []
    for year in years:
        uk, eu = groups.get((year, 'uk')), groups.get((year, 'eu'))
        if uk is None or eu is None:
            raise ValueError(f'Missing a UK or EU peer group for {year}.')
        annual.append({
            'year': year,
            'uk_wait': uk[0] / uk[2],
            'eu_wait': eu[0] / eu[2],
            'uk_icu': uk[1] / uk[2],
            'eu_icu': eu[1] / eu[2],
        })

    scores = {}
    with (ROOT / 'reports/forecast_evaluation.csv').open(encoding='utf-8-sig', newline='') as source:
        for row in csv.DictReader(source):
            metric, method = row['column'], row['method']
            if row['horizon'] == '1' and metric in MODELS and method in (MODELS[metric], 'latest_value'):
                scores[(metric, method)] = (float(row['MAE']), int(row['n']))
    evaluation = {}
    for metric, method in MODELS.items():
        error, count = scores[(metric, method)]
        evaluation[metric] = {'method': method, 'mae': error,
                              'baseline_mae': scores[(metric, 'latest_value')][0], 'n': count}

    target = max(quarters) + 1
    with (ROOT / 'reports/sample_forecast.csv').open(encoding='utf-8-sig', newline='') as source:
        for row in csv.DictReader(source):
            metric = row['column']
            if int(row['date_id']) == target and MODELS.get(metric) == row['method']:
                region = regions[int(row['system_id'])]
                region['estimates'][metric] = {'forecast': float(row['forecast']),
                                                'baseline': float(row['latest_value'])}
    if any(portion['estimates'].keys() != MODELS.keys() for portion in regions.values()):
        raise ValueError('Forecast artifacts do not cover every region and metric.')

    year, quarter = quarters[target - 1].split(' Q')
    year, quarter = int(year), int(quarter)
    return {'annual': annual, 'regions': sorted(regions.values(), key=lambda region: (region['country'], region['code'])),
            'evaluation': evaluation, 'history_through': quarters[target - 1],
            'forecast_quarter': f'{year + (quarter == 4)} Q{quarter % 4 + 1}'}
