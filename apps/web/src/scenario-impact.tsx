import comparison from '../../../reports/option_comparison.json';

const currency = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
});
const purchase = comparison.options.find(
  ({ option_id }) => option_id === 'buy4',
);
const transfer = comparison.options.find(
  ({ option_id }) => option_id === 'transfer_thu',
);

export function ScenarioImpact({ caseId }: { caseId: string }) {
  if (caseId !== comparison.case_id) return null;
  if (
    purchase?.total_cost_if_session_runs == null ||
    transfer?.total_cost_if_session_runs == null
  ) {
    return (
      <p className="border-t border-line px-4 py-3 text-sm text-muted sm:px-6">
        The fixed Thursday comparison is unavailable.
      </p>
    );
  }
  const difference =
    purchase.total_cost_if_session_runs - transfer.total_cost_if_session_runs;
  const expiryDifference =
    purchase.projected_expired_at_A +
    purchase.projected_expired_at_B -
    transfer.projected_expired_at_A -
    transfer.projected_expired_at_B;
  return (
    <aside
      className="border-t border-line bg-fill p-4 sm:p-6"
      aria-labelledby="impact-title"
    >
      <p className="text-xs font-medium text-muted">Fixed Thursday scenario</p>
      <h3
        id="impact-title"
        className="mt-1 text-lg font-semibold tracking-section"
      >
        Cost and stock expiry
      </h3>
      <p className="mt-2 text-sm text-muted">
        Both options cover the same ten bookings when the transfer arrives
        Thursday at 08:00 WAT.
      </p>
      <dl className="mt-4 grid gap-3 sm:grid-cols-2">
        <div className="rounded-button border border-line bg-paper px-4 py-3">
          <dt className="text-sm text-muted">Lower projected session cost</dt>
          <dd className="mt-1 text-2xl font-semibold tabular-nums">
            {currency.format(difference)}
          </dd>
          <dd className="mt-1 text-xs text-muted tabular-nums">
            {currency.format(transfer.total_cost_if_session_runs)} transfer vs{' '}
            {currency.format(purchase.total_cost_if_session_runs)} purchase
          </dd>
        </div>
        <div className="rounded-button border border-line bg-paper px-4 py-3">
          <dt className="text-sm text-muted">
            Fewer unopened packs projected to expire
          </dt>
          <dd className="mt-1 text-2xl font-semibold tabular-nums">
            {expiryDifference}
          </dd>
          <dd className="mt-1 text-xs text-muted">
            Network-wide unused-stock expiry · SDG 12.5
          </dd>
        </div>
      </dl>
      <p className="mt-3 text-xs text-muted">
        Projections from the original sample inputs. Delivery edits,
        reservations and receipts above do not change these figures.
      </p>
    </aside>
  );
}
