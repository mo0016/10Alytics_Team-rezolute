import { useEffect, useMemo, useState } from 'react';

type Metric = 'elective_wait_weeks' | 'icu_occupancy_pct';
type Year = {
  year: number;
  uk_wait: number;
  eu_wait: number;
  uk_icu: number;
  eu_icu: number;
};
type Estimate = { forecast: number; baseline: number };
type Region = {
  code: string;
  country: string;
  estimates: Record<Metric, Estimate>;
};
type Evidence = {
  annual: Year[];
  regions: Region[];
  evaluation: Record<
    Metric,
    { method: string; mae: number; baseline_mae: number; n: number }
  >;
  history_through: string;
  forecast_quarter: string;
};
const metrics = [
  {
    key: 'elective_wait_weeks',
    label: 'Elective waiting time',
    unit: 'weeks',
    errorUnit: 'weeks',
  },
  {
    key: 'icu_occupancy_pct',
    label: 'ICU occupancy',
    unit: '%',
    errorUnit: 'percentage points',
  },
] as const;
const methodNames: Record<string, string> = {
  damped_trend: 'Damped trend',
  mean_last4: 'Mean of the last four quarters',
};

type Result =
  | { status: 'loading' }
  | { status: 'failed' }
  | { status: 'ready'; data: Evidence };

export function RecoveryInsights() {
  const [result, setResult] = useState<Result>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    void fetch('/api/evidence/recovery', { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('Recovery evidence unavailable');
        return response.json() as Promise<Evidence>;
      })
      .then((data) => setResult({ status: 'ready', data }))
      .catch(() => {
        if (!controller.signal.aborted) setResult({ status: 'failed' });
      });
    return () => controller.abort();
  }, [attempt]);

  return (
    <section
      id="recovery"
      className="space-y-5"
      aria-labelledby="recovery-title"
    >
      <header className="flex flex-wrap items-end justify-between gap-4 pb-1">
        <div>
          <p className="mb-1 text-sm font-medium text-muted">
            Regional evidence
          </p>
          <h1
            id="recovery-title"
            tabIndex={-1}
            className="text-page-title leading-tight font-medium tracking-display"
          >
            Recovery insights
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-muted">
            Compare regional recovery, then open a separate local case to check
            what a hospital can actually do.
          </p>
        </div>
        <a href="#overview" className="button button-primary">
          Open session case
        </a>
      </header>
      {result.status === 'loading' && (
        <p role="status" className="panel p-5 text-sm text-muted">
          Loading regional evidence…
        </p>
      )}
      {result.status === 'failed' && (
        <div className="panel grid justify-items-start gap-3 p-5">
          <p role="alert" className="text-sm text-blocked">
            Recovery evidence is unavailable. The session workspace is still
            available.
          </p>
          <button
            className="button button-secondary"
            onClick={() => {
              setResult({ status: 'loading' });
              setAttempt(attempt + 1);
            }}
          >
            Retry evidence
          </button>
        </div>
      )}
      {result.status === 'ready' && <RecoveryEvidence data={result.data} />}
    </section>
  );
}

function RecoveryEvidence({ data }: { data: Evidence }) {
  const { annual, regions, evaluation, history_through, forecast_quarter } =
    data;
  const last = annual[annual.length - 1];
  const pre = annual.find(({ year }) => year === 2019)!;
  const [selected, setSelected] = useState(
    regions.find(({ code }) => code === 'GBR-R01')?.code ?? regions[0].code,
  );
  const region = regions.find(({ code }) => code === selected)!;
  const groups = useMemo(() => {
    const byCountry = new Map<string, Region[]>();
    for (const member of regions) {
      const group = byCountry.get(member.country);
      if (group) group.push(member);
      else byCountry.set(member.country, [member]);
    }
    return byCountry;
  }, [regions]);
  const findings = [
    {
      label: 'UK elective wait',
      value: `${last.uk_wait.toFixed(2)} weeks`,
      note: `${(last.uk_wait - pre.uk_wait).toFixed(2)} weeks above 2019`,
    },
    {
      label: 'EU peer elective wait',
      value: `${last.eu_wait.toFixed(2)} weeks`,
      note: `${(last.eu_wait - pre.eu_wait).toFixed(2)} weeks above 2019`,
    },
    {
      label: 'UK–EU ICU occupancy gap',
      value: `${(last.uk_icu - last.eu_icu).toFixed(1)} pp`,
      note: `${last.uk_icu.toFixed(1)}% UK vs ${last.eu_icu.toFixed(1)}% EU`,
    },
  ];

  return (
    <>
      <article className="panel overflow-hidden" aria-labelledby="trend-title">
        <div className="p-4 sm:p-6">
          <p className="text-xs font-medium text-muted">
            Synthetic observations · {annual[0].year}–{last.year}
          </p>
          <h2 id="trend-title" className="section-title mt-1">
            Elective recovery in the UK and EU peers
          </h2>
          <p className="mt-2 text-sm text-muted">
            UK waits remained {(last.uk_wait - last.eu_wait).toFixed(2)} weeks
            above the EU peer average in {last.year}. That gap warrants a closer
            look, but does not identify its cause.
          </p>
          <Trend years={annual} />
        </div>
        <dl className="grid gap-px border-t border-line bg-line sm:grid-cols-3">
          {findings.map(({ label, value, note }) => (
            <div key={label} className="bg-fill px-4 py-3 sm:px-6">
              <dt className="text-sm text-muted">{label}</dt>
              <dd className="mt-1 font-semibold tabular-nums">{value}</dd>
              <dd className="mt-1 text-xs text-muted tabular-nums">{note}</dd>
            </div>
          ))}
        </dl>
        <p className="px-4 py-3 text-xs text-muted sm:px-6">
          Unweighted means of region-quarter values. Wait figures average
          regional medians, not individual patients. The EU group contains the
          ten member countries in the dataset.
        </p>
      </article>
      <article className="panel p-4 sm:p-6" aria-labelledby="forecast-title">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-medium text-muted">
              Historical forecast · Synthetic data
            </p>
            <h2 id="forecast-title" className="section-title mt-1">
              {forecast_quarter} regional outlook
            </h2>
          </div>
          <label className="grid min-w-0 gap-1 text-sm font-medium">
            Region
            <select
              className="field max-w-full"
              value={selected}
              onChange={(e) => setSelected(e.target.value)}
            >
              {Array.from(groups, ([country, members]) => (
                <optgroup key={country} label={country}>
                  {members.map(({ code }) => (
                    <option key={code}>{code}</option>
                  ))}
                </optgroup>
              ))}
            </select>
          </label>
        </div>
        <div className="mt-4 grid gap-3 sm:grid-cols-2" aria-live="polite">
          {metrics.map(({ key, label, unit, errorUnit }) => {
            const estimate = region.estimates[key];
            const score = evaluation[key];
            return (
              <div
                key={key}
                className="rounded-button border border-line bg-fill p-4"
              >
                <h3 className="text-sm font-medium">{label}</h3>
                <p className="mt-1 text-2xl font-semibold tabular-nums">
                  {estimate.forecast.toFixed(2)}
                  {unit === '%' ? '%' : ` ${unit}`}
                </p>
                <p className="mt-1 text-xs text-muted tabular-nums">
                  {methodNames[score.method]} · Baseline estimate:{' '}
                  {estimate.baseline.toFixed(2)}
                  {unit === '%' ? '%' : ` ${unit}`}
                </p>
                <p className="mt-3 text-sm text-muted tabular-nums">
                  Backtest error:{' '}
                  <strong className="font-semibold text-ink">
                    {score.mae.toFixed(2)}
                  </strong>{' '}
                  vs {score.baseline_mae.toFixed(2)} for the latest-value
                  baseline ({errorUnit}).
                </p>
                <p className="mt-1 text-xs text-muted">
                  Mean absolute error across {score.n.toLocaleString('en-US')}{' '}
                  region-quarter predictions in 2023–2024.
                </p>
              </div>
            );
          })}
        </div>
        <p className="mt-4 text-sm text-muted">
          Estimates for {region.country} use history through {history_through}.
          They are point estimates, not current alerts or purchase
          recommendations.
        </p>
      </article>
      <p className="text-sm text-muted">
        Methods and findings:{' '}
        <a
          href="/api/evidence/board-report"
          target="_blank"
          rel="noreferrer"
          className="font-medium text-brand underline underline-offset-4"
        >
          Open the board report (PDF)
        </a>
        .
      </p>
    </>
  );
}

function Trend({ years }: { years: Year[] }) {
  const ceiling =
    Math.ceil(
      Math.max(
        ...years.map(({ uk_wait, eu_wait }) => Math.max(uk_wait, eu_wait)),
      ) / 4,
    ) * 4;
  const plot = years.map((row, index) => ({
    ...row,
    x: 36 + (660 * index) / (years.length - 1),
  }));
  const y = (value: number) => 181 - (165 * value) / ceiling;
  return (
    <figure className="mt-5">
      <svg
        viewBox="0 0 728 222"
        role="img"
        aria-labelledby="wait-chart-title wait-chart-description"
        className="h-auto w-full overflow-visible text-muted"
      >
        <title id="wait-chart-title">Annual elective waits in weeks</title>
        <desc id="wait-chart-description">
          {years
            .map(
              ({ year, uk_wait, eu_wait }) =>
                `${year}: UK ${uk_wait.toFixed(2)}, EU peers ${eu_wait.toFixed(2)} weeks`,
            )
            .join('; ')}
          .
        </desc>
        {[0, 1, 2, 3, 4].map((tick) => {
          const value = (ceiling * tick) / 4;
          return (
            <g key={tick}>
              <line
                x1="36"
                x2="696"
                y1={y(value)}
                y2={y(value)}
                stroke="var(--line)"
              />
              <text
                x="26"
                y={y(value) + 4}
                textAnchor="end"
                fill="currentColor"
                fontSize="15"
              >
                {value}
              </text>
            </g>
          );
        })}
        {plot.map(({ year, x }) => (
          <text
            key={year}
            x={x}
            y="209"
            textAnchor="middle"
            fill="currentColor"
            fontSize="15"
          >
            {year}
          </text>
        ))}
        <polyline
          points={plot.map(({ x, eu_wait }) => `${x},${y(eu_wait)}`).join(' ')}
          fill="none"
          stroke="var(--muted)"
          strokeWidth="3"
          strokeDasharray="7 5"
          strokeLinejoin="round"
        />
        <polyline
          points={plot.map(({ x, uk_wait }) => `${x},${y(uk_wait)}`).join(' ')}
          fill="none"
          stroke="var(--action)"
          strokeWidth="3"
          strokeLinejoin="round"
        />
      </svg>
      <figcaption className="mt-1 flex flex-wrap gap-x-5 gap-y-2 text-xs text-muted">
        <span className="inline-flex items-center gap-2">
          <span aria-hidden="true" className="w-5 border-t-2 border-brand" />
          UK
        </span>
        <span className="inline-flex items-center gap-2">
          <span
            aria-hidden="true"
            className="w-5 border-t-2 border-dashed border-muted"
          />
          EU peers
        </span>
        <span>Waiting time (weeks)</span>
      </figcaption>
    </figure>
  );
}
