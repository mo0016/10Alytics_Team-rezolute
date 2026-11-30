import {
  StrictMode,
  useEffect,
  useLayoutEffect,
  useState,
  type FormEvent,
} from 'react';
import { createRoot } from 'react-dom/client';
import '../../../docs/design/tokens.css';
import './workspace.css';
import { RecoveryInsights } from './recovery';
import { ScenarioImpact } from './scenario-impact';

type Status = 'Ready' | 'Blocked' | 'Needs information';
type Option = {
  id: 'none' | 'buy4' | 'transfer';
  supply_status: Status;
  session_status: Status;
  missing_quantity: number;
  reason: string;
  session_reason: string;
  next_owner: string;
  supply_cost: number;
  total_cost: number;
};
type Case = {
  case_id: string;
  session_at: string;
  eligible: number;
  capacity: number;
  per_patient: number;
  staff: boolean | null;
  room: boolean | null;
  budget: number;
  session_cost: number;
  on_hand: number;
  protected: number;
  batch_id: string;
  batch_expiry: string;
  transfer_at: string;
  purchase_at: string;
  reservation: 'offered' | 'reserved' | 'received';
  options: Option[];
};
type User = { role: 'coordinator' | 'stores'; hospital: string };
type DemoTokens = Record<User['role'], string>;
type DemoSession = { case: Case; tokens: DemoTokens };
type Account = { actor: User; auth: string; demoTokens?: DemoTokens };
const demoEndpoint = '/api/demo';
const endpoint = '/api/cases/THU-001';
const names = {
  none: 'Local stock only',
  buy4: 'Purchase four packs',
  transfer: 'Transfer four packs',
};
const source = {
  none: 'Hospital A stores',
  buy4: 'Supplier',
  transfer: 'Hospital B stores',
};
const sections = [
  { id: 'overview', label: 'Overview', icon: 'overview' },
  { id: 'supply', label: 'Supply options', icon: 'box' },
  { id: 'transfer', label: 'Transfer activity', icon: 'transfer' },
  { id: 'recovery', label: 'Recovery insights', icon: 'trend' },
] as const;
const currency = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
});
const wat = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Africa/Lagos',
  weekday: 'short',
  day: 'numeric',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
});
const when = (s: string) => `${wat.format(new Date(s))} WAT`;
const localInput = (s: string) =>
  new Date(Date.parse(s) + 60 * 60 * 1000).toISOString().slice(0, 16);
const states = ['offered', 'reserved', 'received'] as const;
const badgeStyles: Record<Status, string> = {
  Ready: 'bg-ready-tint text-ready',
  Blocked: 'bg-blocked-tint text-blocked',
  'Needs information': 'bg-unknown-tint text-unknown',
};
const glyphs = {
  overview: (
    <>
      <rect x="3.5" y="3.5" width="17" height="17" rx="3" />
      <path d="M3.5 9h17M10 9v11.5" />
    </>
  ),
  box: (
    <>
      <path d="M3.5 7.5 12 3l8.5 4.5v9L12 21l-8.5-4.5zM3.5 7.5 12 12l8.5-4.5M12 12v9M8 5.2l8.5 4.5" />
    </>
  ),
  transfer: <path d="M4 8h15m-4-4 4 4-4 4m5 4H5m4-4-4 4 4 4" />,
  clock: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M12 7.5v5l3 2" />
    </>
  ),
  arrow: <path d="M5 12h14m-5-5 5 5-5 5" />,
  check: <path d="m5 12 4 4 10-9" />,
  trend: <path d="M4 5v15h16M7 15l4-5 4 2 4-6" />,
};

function Icon({ name }: { name: keyof typeof glyphs }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.65"
      strokeLinecap="round"
      strokeLinejoin="round"
      className="size-5 shrink-0"
    >
      {glyphs[name]}
    </svg>
  );
}

function Badge({ value }: { value: Status }) {
  return (
    <span
      className={`inline-flex w-fit items-center gap-2 rounded-button px-2.5 py-1 text-xs font-medium ${badgeStyles[value]}`}
    >
      <span aria-hidden="true" className="size-1.5 rounded-full bg-current" />
      {value}
    </span>
  );
}

class RequestError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(
  url: string,
  auth = '',
  method = 'GET',
  body?: unknown,
): Promise<T> {
  const headers: Record<string, string> = {};
  if (auth) headers.Authorization = auth;
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const res = await fetch(url, {
    method,
    headers,
    credentials: 'omit',
    cache: 'no-store',
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => null);
    throw new RequestError(
      res.status,
      typeof error?.detail === 'string'
        ? error.detail
        : `Request failed (${res.status}).`,
    );
  }
  return res.json();
}
type Change = (
  suffix: string,
  method: 'PATCH' | 'POST',
  body: unknown,
  message: string,
) => Promise<boolean>;

function Brand() {
  return (
    <>
      <span
        aria-hidden="true"
        className="grid size-9 place-items-center rounded-button bg-brand text-paper"
      >
        <svg
          viewBox="0 0 24 24"
          className="size-6"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.7"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M3.5 12h4.2l2.5-5.5 3.3 11 2.4-5.5h4.6" />
        </svg>
      </span>
      <span>
        <span className="block text-lg leading-tight font-semibold tracking-display">
          Care<span className="text-brand">Loop</span>
        </span>
        <span className="block text-xs text-muted">Hospital operations</span>
      </span>
    </>
  );
}

type Session = { account: Account; snapshot: Case };

function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [message, setMessage] = useState('');
  const signedIn = session !== null;

  useLayoutEffect(() => {
    function syncEntry() {
      const path = signedIn ? '/' : '/login';
      if (location.pathname !== path) history.replaceState(null, '', path);
    }
    syncEntry();
    document.title = signedIn
      ? 'Session planning | CareLoop'
      : 'Sign in | CareLoop';
    document.querySelector<HTMLElement>('h1')?.focus();
    window.scrollTo(0, 0);
    window.addEventListener('popstate', syncEntry);
    return () => window.removeEventListener('popstate', syncEntry);
  }, [signedIn]);

  return session ? (
    <Workspace
      initial={session}
      onExit={(reason = '') => {
        setMessage(reason);
        setSession(null);
      }}
    />
  ) : (
    <LoginPage notice={message} onLogin={setSession} />
  );
}

function LoginPage({
  notice,
  onLogin,
}: {
  notice: string;
  onLogin: (session: Session) => void;
}) {
  const [demoEnabled, setDemoEnabled] = useState(false);
  const [busy, setBusy] = useState<'signin' | 'demo' | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    void request<{ enabled: boolean }>(demoEndpoint).then(
      ({ enabled }) => {
        if (active) setDemoEnabled(enabled);
      },
      () => {
        /* Regular sign-in stays available if demo discovery fails. */
      },
    );
    return () => {
      active = false;
    };
  }, []);

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const data = new FormData(event.currentTarget);
    setBusy('signin');
    setError('');
    try {
      const bytes = new TextEncoder().encode(
        `${data.get('user')}:${data.get('password')}`,
      );
      const auth =
        'Basic ' +
        btoa(Array.from(bytes, (byte) => String.fromCharCode(byte)).join(''));
      const actor = await request<User>('/api/me', auth);
      const snapshot = await request<Case>(endpoint, auth);
      onLogin({ account: { actor, auth }, snapshot });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  async function startDemo() {
    if (busy) return;
    setBusy('demo');
    setError('');
    try {
      const { case: snapshot, tokens } = await request<DemoSession>(
        demoEndpoint,
        '',
        'POST',
      );
      onLogin({
        account: {
          actor: { role: 'coordinator', hospital: 'A' },
          auth: `Bearer ${tokens.coordinator}`,
          demoTokens: tokens,
        },
        snapshot,
      });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  return (
    <main className="min-h-dvh bg-paper lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <div className="flex min-h-dvh flex-col lg:min-h-0">
        <div className="flex items-center gap-3 px-6 pt-6 sm:px-10 sm:pt-8">
          <Brand />
        </div>
        <div className="mx-auto grid w-full max-w-md flex-1 content-center gap-6 px-6 py-12 sm:px-8">
          <div>
            <h1
              tabIndex={-1}
              className="text-[2rem] leading-tight font-medium tracking-display sm:text-[2.5rem]"
            >
              Sign in to CareLoop
            </h1>
            <p className="mt-2 text-sm text-muted">
              Access your hospital operations workspace.
            </p>
          </div>
          {(error || notice) && (
            <p
              role={error ? 'alert' : 'status'}
              className="rounded-button bg-blocked-tint px-4 py-3 text-sm text-blocked"
            >
              {error || notice}
            </p>
          )}
          <form onSubmit={signIn} className="grid gap-4">
            <label className="grid gap-1.5 text-sm font-medium">
              Username
              <input
                className="field"
                name="user"
                required
                autoComplete="username"
                autoCapitalize="none"
                spellCheck={false}
                disabled={!!busy}
              />
            </label>
            <label className="grid gap-1.5 text-sm font-medium">
              Password
              <input
                className="field"
                type="password"
                name="password"
                required
                autoComplete="current-password"
                disabled={!!busy}
              />
            </label>
            <button className="button button-primary" disabled={!!busy}>
              {busy === 'signin' ? 'Signing in…' : 'Sign in'}
            </button>
          </form>
          {demoEnabled && (
            <div className="grid gap-3 border-t border-line pt-5">
              <p className="text-sm text-muted">
                Explore a sample workspace without an account.
              </p>
              <button
                className="button button-secondary"
                onClick={startDemo}
                disabled={!!busy}
              >
                {busy === 'demo' ? 'Opening demo…' : 'Try demo'}
              </button>
            </div>
          )}
        </div>
      </div>
      <div className="m-4 hidden items-center rounded-[var(--radius-feature)] bg-fill lg:flex lg:p-12 xl:p-20">
        <div className="max-w-md border-l-2 border-brand pl-6">
          <p className="text-sm font-medium text-brand">Session planning</p>
          <p className="mt-4 text-4xl leading-tight font-medium tracking-display xl:text-5xl">
            Plan treatment sessions with the supplies you have.
          </p>
          <p className="mt-4 text-muted">
            Check readiness, compare supply options and coordinate transfers
            across hospitals.
          </p>
        </div>
      </div>
    </main>
  );
}

function Workspace({
  initial,
  onExit,
}: {
  initial: Session;
  onExit: (reason?: string) => void;
}) {
  const [c, setCase] = useState(initial.snapshot);
  const [account, setAccount] = useState(initial.account);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [choice, setChoice] = useState<Option['id']>('transfer');
  const [section, setSection] = useState(location.hash.slice(1));
  const { auth, actor, demoTokens } = account;
  const coordinator = actor.role === 'coordinator';
  const stores = actor.role === 'stores';

  useEffect(() => {
    const readSection = () => setSection(location.hash.slice(1));
    window.addEventListener('hashchange', readSection);
    return () => window.removeEventListener('hashchange', readSection);
  }, []);

  useLayoutEffect(() => {
    if (section === 'supply' || section === 'transfer') {
      document.getElementById(section)?.scrollIntoView();
      return;
    }
    if (section !== 'recovery' && section !== 'overview') return;
    const heading = document.getElementById(
      section === 'recovery' ? 'recovery-title' : 'session-title',
    );
    heading?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }, [section]);

  function handleCaseError(e: unknown): boolean {
    if (e instanceof RequestError && e.status === 401) {
      onExit(
        demoTokens
          ? 'Demo access ended. Start a new demo to continue.'
          : 'Sign in again to continue.',
      );
      return false;
    }
    setError(e instanceof Error ? e.message : 'The request failed.');
    return true;
  }

  async function reload() {
    setBusy(true);
    setError('');
    try {
      setCase(await request<Case>(endpoint, auth));
    } catch (e) {
      handleCaseError(e);
    } finally {
      setBusy(false);
    }
  }

  async function switchDemoRole() {
    if (!demoTokens || busy) return;
    const role = coordinator ? 'stores' : 'coordinator';
    const key = `Bearer ${demoTokens[role]}`;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const latest = await request<Case>(endpoint, key);
      setCase(latest);
      setAccount({
        actor: { role, hospital: role === 'stores' ? 'B' : 'A' },
        auth: key,
        demoTokens,
      });
    } catch (e) {
      handleCaseError(e);
    } finally {
      setBusy(false);
    }
  }

  const change: Change = async (suffix, method, body, message) => {
    if (busy) return false;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      setCase(await request<Case>(endpoint + suffix, auth, method, body));
      setNotice(message);
      return true;
    } catch (e) {
      if (handleCaseError(e)) {
        try {
          setCase(await request<Case>(endpoint, auth));
        } catch (refreshError) {
          if (
            refreshError instanceof RequestError &&
            refreshError.status === 401
          ) {
            handleCaseError(refreshError);
          }
        }
      }
      return false;
    } finally {
      setBusy(false);
    }
  };

  const option = c.options.find((o) => o.id === choice);
  const transfer = c.options.find((o) => o.id === 'transfer');

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[224px_minmax(0,1fr)]">
      <a
        href={section === 'recovery' ? '#recovery-title' : '#workspace'}
        onClick={(event) => {
          event.preventDefault();
          document
            .getElementById(
              section === 'recovery' ? 'recovery-title' : 'session-title',
            )
            ?.focus();
        }}
        className="sr-only focus:not-sr-only focus:fixed focus:z-10 focus:m-4 focus:rounded-button focus:bg-paper focus:p-3"
      >
        Skip to content
      </a>
      <aside className="border-b border-line bg-paper lg:sticky lg:top-0 lg:h-dvh lg:border-r lg:border-b-0">
        <div className="flex items-center gap-3 px-4 pt-4 pb-3 sm:px-6 lg:pt-6 lg:pb-7">
          <Brand />
        </div>
        <nav
          aria-label="CareLoop workspace"
          className="flex flex-wrap gap-1 px-3 pb-2 lg:grid lg:px-4"
        >
          {sections.map(({ id, label, icon }) => {
            const active =
              section === id ||
              (id === 'overview' &&
                !sections.some((item) => item.id === section));
            return (
              <a
                key={id}
                href={`#${id}`}
                aria-current={active ? 'location' : undefined}
                className={`inline-flex min-h-touch items-center gap-2.5 rounded-button px-2.5 text-sm font-medium lg:px-3 ${active ? 'bg-fill text-brand' : 'text-muted hover:bg-fill hover:text-ink'}`}
              >
                <Icon name={icon} />
                {label}
              </a>
            );
          })}
        </nav>
      </aside>
      <div className="min-w-0">
        <header className="border-b border-line bg-paper">
          <div className="mx-auto flex max-w-[1240px] flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3 sm:px-8 lg:px-10">
            <p className="flex items-center gap-2 text-sm text-muted">
              {section === 'recovery' ? 'Evidence' : 'Sessions'}
              <span aria-hidden="true">/</span>
              <span className="font-medium text-ink tabular-nums">
                {section === 'recovery' ? 'Recovery' : c.case_id}
              </span>
            </p>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
              <span className="rounded-button bg-fill px-2 py-1 text-xs text-muted">
                Sample workspace
              </span>
              <span aria-live="polite" className="text-sm text-ink">
                Hospital {actor.hospital} ·{' '}
                {stores ? 'Stores lead' : 'Coordinator'}
              </span>
              {demoTokens && (
                <button
                  className="button button-secondary"
                  disabled={busy}
                  onClick={switchDemoRole}
                >
                  {coordinator
                    ? 'Switch to stores lead'
                    : 'Switch to coordinator'}
                </button>
              )}
              <button
                className="button button-secondary"
                disabled={busy}
                onClick={() => onExit()}
              >
                {demoTokens ? 'Leave demo' : 'Sign out'}
              </button>
            </div>
          </div>
        </header>

        <main
          id="workspace"
          className="mx-auto max-w-[1240px] space-y-6 px-4 py-6 sm:px-8 sm:py-8 lg:px-10"
        >
          {error && (
            <div
              role="alert"
              className="sticky top-2 z-10 flex flex-wrap items-center justify-between gap-2 rounded-panel border border-line bg-blocked-tint px-4 py-2 text-sm text-blocked shadow-lift"
            >
              {error}
              <button
                className="min-h-touch px-2 font-medium underline underline-offset-4"
                onClick={reload}
                disabled={busy}
              >
                Refresh case
              </button>
            </div>
          )}
          <div
            role="status"
            className={
              notice
                ? 'rounded-button bg-ready-tint px-4 py-3 text-sm text-ready'
                : 'sr-only'
            }
          >
            {notice}
          </div>
          {section === 'recovery' ? (
            <RecoveryInsights />
          ) : (
            option &&
            transfer && (
              <>
                <Overview
                  key={`overview:${actor.role}`}
                  c={c}
                  option={option}
                  coordinator={coordinator}
                  busy={busy}
                  change={change}
                />
                <SupplyOptions c={c} choice={choice} onChoose={setChoice} />
                <TransferActivity
                  key={`transfer:${actor.role}`}
                  c={c}
                  transfer={transfer}
                  coordinator={coordinator}
                  stores={stores}
                  busy={busy}
                  change={change}
                />
              </>
            )
          )}
        </main>
      </div>
    </div>
  );
}

function Overview({
  c,
  option,
  coordinator,
  busy,
  change,
}: {
  c: Case;
  option: Option;
  coordinator: boolean;
  busy: boolean;
  change: Change;
}) {
  const available = c.on_hand - c.protected;
  const gap = Math.max(0, c.eligible * c.per_patient - available);
  const metrics = [
    {
      label: 'Booked treatments',
      value: c.eligible,
      detail: `${c.capacity} approved slots`,
    },
    {
      label: 'Usable packs',
      value: available,
      detail: `${c.protected} protected packs excluded`,
    },
    {
      label: 'Physical shortfall',
      value: gap,
      detail: 'Packs still needed on site',
    },
  ];
  return (
    <section
      id="overview"
      aria-labelledby="session-title"
      className="space-y-4"
    >
      <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-3 pb-1">
        <div>
          <p className="mb-1 text-sm font-medium text-muted">
            Hospital A · Elective care
          </p>
          <h1
            tabIndex={-1}
            id="session-title"
            className="text-page-title leading-tight font-medium tracking-display"
          >
            Treatment session
          </h1>
        </div>
        <p className="inline-flex items-center gap-2 rounded-button border border-line bg-paper px-3 py-2 text-sm text-muted tabular-nums">
          <Icon name="clock" />
          {when(c.session_at)}
        </p>
      </div>
      <div className="panel grid overflow-hidden lg:grid-cols-[minmax(0,1fr)_minmax(250px,34%)]">
        <div className="p-4 sm:p-6" aria-live="polite">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
            <h2 className="text-sm font-medium text-muted">
              Projected session readiness
            </h2>
            <Badge value={option.session_status} />
          </div>
          <p className="mt-3 text-xl leading-snug font-semibold tracking-section">
            {option.session_reason}
          </p>
          <p className="mt-2 text-sm text-muted">
            Supply plan: {names[option.id]}
          </p>
          <a
            href={option.id === 'transfer' ? '#transfer' : '#supply'}
            className="mt-2 inline-flex min-h-touch items-center gap-1.5 text-sm font-medium text-brand underline-offset-4 hover:underline"
          >
            {option.id === 'transfer'
              ? 'View transfer'
              : 'Review supply options'}
            <Icon name="arrow" />
          </a>
        </div>
        <dl className="grid content-center gap-3 border-t border-line bg-fill p-4 text-sm sm:p-6 lg:border-t-0 lg:border-l">
          <div>
            <dt className="text-muted">Next owner for this plan</dt>
            <dd className="mt-0.5 font-semibold">{option.next_owner}</dd>
          </div>
          <div>
            <dt className="text-muted">Uncovered under this plan</dt>
            <dd className="mt-0.5 font-semibold tabular-nums">
              {option.missing_quantity} packs
            </dd>
          </div>
        </dl>
      </div>
      <dl className="panel grid grid-cols-1 sm:grid-cols-3 sm:divide-x sm:divide-line">
        {metrics.map(({ label, value, detail }) => (
          <div
            className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 border-b border-line px-4 py-3 last:border-b-0 sm:block sm:border-b-0 sm:px-6 sm:py-4"
            key={label}
          >
            <dt className="text-sm font-medium text-muted">{label}</dt>
            <dd className="row-span-2 text-2xl leading-tight font-semibold tracking-section tabular-nums sm:mt-1">
              {value}
            </dd>
            <dd className="col-start-1 row-start-2 text-xs text-muted sm:mt-1">
              {detail}
            </dd>
          </div>
        ))}
      </dl>
      <Confirmations
        c={c}
        coordinator={coordinator}
        busy={busy}
        change={change}
      />
    </section>
  );
}

function Confirmations({
  c,
  coordinator,
  busy,
  change,
}: {
  c: Case;
  coordinator: boolean;
  busy: boolean;
  change: Change;
}) {
  const [draft, setDraft] = useState<Partial<Pick<Case, 'staff' | 'room'>>>({});
  const dirty = (Object.keys(draft) as ('staff' | 'room')[]).some(
    (key) => draft[key] !== c[key],
  );
  return (
    <form
      className="panel p-4 sm:p-6"
      onSubmit={async (event) => {
        event.preventDefault();
        if (
          dirty &&
          (await change('', 'PATCH', draft, 'Session confirmations updated.'))
        )
          setDraft({});
      }}
    >
      <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_auto_auto_auto] md:items-end">
        <div>
          <h2 className="font-semibold">Session confirmations</h2>
          <p className="mt-1 text-sm text-muted">
            {coordinator
              ? 'Confirm staff and room availability.'
              : 'Managed by Hospital A’s coordinator.'}
          </p>
        </div>
        {(['staff', 'room'] as const).map((key) => {
          const current = draft[key] === undefined ? c[key] : draft[key];
          return (
            <label key={key} className="grid gap-1 text-sm font-medium">
              {key === 'staff' ? 'Staff availability' : 'Treatment room'}
              <select
                className="field"
                disabled={!coordinator || busy}
                value={String(current)}
                onChange={(e) => {
                  const value = e.target.value;
                  setDraft((previous) => ({
                    ...previous,
                    [key]: value === 'null' ? null : value === 'true',
                  }));
                }}
              >
                <option value="true">Confirmed</option>
                <option value="false">Unavailable</option>
                <option value="null">Unconfirmed</option>
              </select>
            </label>
          );
        })}
        {coordinator && (
          <button className="button button-secondary" disabled={!dirty || busy}>
            Save confirmations
          </button>
        )}
      </div>
    </form>
  );
}

const optionColumns =
  'md:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)_minmax(0,.85fr)_minmax(0,.55fr)_minmax(0,.55fr)]';

function SupplyOptions({
  c,
  choice,
  onChoose,
}: {
  c: Case;
  choice: Option['id'];
  onChoose: (id: Option['id']) => void;
}) {
  return (
    <section
      id="supply"
      aria-labelledby="supply-title"
      className="panel overflow-hidden"
    >
      <div className="p-4 sm:p-6">
        <h2 id="supply-title" className="section-title">
          Supply options
        </h2>
        <p className="mt-1 text-sm text-muted">
          Compare each option against opening stock. Choose one to update the
          session projection.
        </p>
      </div>
      <fieldset>
        <legend className="sr-only">
          Supply plan for the session projection
        </legend>
        <div
          className={`hidden gap-3 border-y border-line bg-fill px-6 py-2.5 text-xs font-medium text-muted md:grid ${optionColumns}`}
          aria-hidden="true"
        >
          <span>Option</span>
          <span>Planned arrival</span>
          <span>Supply coverage</span>
          <span className="text-right">Supply cost</span>
          <span className="text-right">Session total</span>
        </div>
        <div className="divide-y divide-line border-t border-line md:border-t-0">
          {c.options.map((option) => (
            <div
              key={option.id}
              className={`grid grid-cols-2 gap-3 px-4 py-4 sm:px-6 md:items-start ${optionColumns} ${choice === option.id ? 'bg-brand/5' : ''}`}
            >
              <label className="col-span-2 flex min-h-touch cursor-pointer items-start gap-2.5 text-sm font-medium md:col-span-1 md:min-h-0">
                <input
                  aria-label={names[option.id]}
                  type="radio"
                  name="supply-plan"
                  value={option.id}
                  className="mt-1 size-4 shrink-0 accent-brand"
                  checked={choice === option.id}
                  onChange={() => onChoose(option.id)}
                />
                <span>
                  {names[option.id]}
                  <small className="mt-0.5 block text-xs font-normal text-muted">
                    {source[option.id]}
                  </small>
                </span>
              </label>
              <div className="col-span-2 text-sm text-ink tabular-nums md:col-span-1">
                <span className="mr-2 text-xs text-muted md:sr-only">
                  Planned arrival
                </span>
                {option.id === 'none'
                  ? 'No delivery'
                  : when(option.id === 'buy4' ? c.purchase_at : c.transfer_at)}
              </div>
              <div className="col-span-2 flex flex-wrap items-center gap-2 md:col-span-1 md:grid md:gap-1">
                <Badge value={option.supply_status} />
                <p className="text-xs text-muted tabular-nums">
                  {option.missing_quantity
                    ? `${option.missing_quantity} packs short`
                    : 'No packs short'}
                </p>
              </div>
              <div className="grid gap-1 text-sm font-medium tabular-nums md:block md:text-right">
                <span className="text-xs font-normal text-muted md:sr-only">
                  Supply cost
                </span>
                {currency.format(option.supply_cost)}
              </div>
              <div className="grid gap-1 text-sm font-semibold tabular-nums md:block md:text-right">
                <span className="text-xs font-normal text-muted md:sr-only">
                  Session total
                </span>
                {currency.format(option.total_cost)}
              </div>
            </div>
          ))}
        </div>
      </fieldset>
      <p className="border-t border-line px-4 py-3 text-xs text-muted tabular-nums sm:px-6">
        Totals include {currency.format(c.session_cost)} to run the session.
        Budget: USD {c.budget.toLocaleString('en-US')}. Quotes are not incurred
        costs.
      </p>
      <ScenarioImpact caseId={c.case_id} />
    </section>
  );
}

function TransferActivity({
  c,
  transfer,
  coordinator,
  stores,
  busy,
  change,
}: {
  c: Case;
  transfer: Option;
  coordinator: boolean;
  stores: boolean;
  busy: boolean;
  change: Change;
}) {
  const step = states.indexOf(c.reservation);
  const arrived = c.reservation === 'received';
  const canEdit = coordinator && c.reservation === 'offered';
  const canReserve =
    stores && c.reservation === 'offered' && transfer.supply_status === 'Ready';
  const [arrivalDraft, setArrivalDraft] = useState<string | null>(null);
  const publishedArrival = localInput(c.transfer_at);
  const arrival = arrivalDraft ?? publishedArrival;
  return (
    <section
      id="transfer"
      aria-labelledby="transfer-title"
      className="panel overflow-hidden"
    >
      <div className="border-b border-line p-4 sm:p-6">
        <h2 id="transfer-title" className="section-title">
          Transfer activity
        </h2>
        <p className="mt-1 text-sm text-muted">
          Hospital B stores to Hospital A · Batch {c.batch_id} · Expires{' '}
          {c.batch_expiry.slice(0, 10)}
        </p>
      </div>
      <div className="grid md:grid-cols-[minmax(0,1fr)_minmax(250px,35%)]">
        <div className="p-4 sm:p-6">
          <h3 className="text-sm font-semibold">Stock handoff</h3>
          <ol
            className="my-4 grid grid-cols-3 gap-2"
            aria-label="Transfer status"
          >
            {states.map((state, index) => (
              <li
                key={state}
                aria-current={step === index ? 'step' : undefined}
                className={`border-t-2 pt-2 text-sm capitalize ${step === index ? 'border-brand font-semibold text-brand' : step > index ? 'border-ready font-medium text-ink' : 'border-line text-muted'}`}
              >
                <span className="flex flex-wrap items-center gap-1.5">
                  {step > index && <Icon name="check" />}
                  {state}
                </span>
              </li>
            ))}
          </ol>
          <div aria-live="polite">
            <p className="text-sm text-muted">
              {arrived
                ? 'Hospital A recorded receipt. No treatment outcome is recorded here.'
                : c.reservation === 'reserved'
                  ? 'Reserved for this session and not yet received. The coordinator records receipt after delivery.'
                  : transfer.reason}
            </p>
            {c.reservation === 'offered' && (
              <>
                <p className="mt-2 text-sm text-muted">
                  {!stores
                    ? 'Hospital B’s stores lead approves and reserves the batch.'
                    : canReserve
                      ? 'Approval holds these packs for this session only.'
                      : 'This transfer cannot be approved under the current supply plan.'}
                </p>
                {stores && (
                  <button
                    className="button button-primary mt-4"
                    disabled={busy || !canReserve}
                    onClick={() =>
                      change(
                        '/reserve',
                        'POST',
                        undefined,
                        'Transfer reserved. Receipt is still outstanding.',
                      )
                    }
                  >
                    Approve transfer
                  </button>
                )}
              </>
            )}
            {c.reservation === 'reserved' && coordinator && (
              <button
                className="button button-primary mt-4"
                disabled={busy}
                onClick={() =>
                  change('/receive', 'POST', undefined, 'Receipt recorded.')
                }
              >
                Record receipt
              </button>
            )}
          </div>
        </div>
        <div className="border-t border-line bg-fill p-4 sm:p-6 md:border-t-0 md:border-l">
          <h3 className="text-sm font-semibold">Delivery schedule</h3>
          {canEdit ? (
            <form
              className="mt-2 grid gap-2"
              onSubmit={async (event) => {
                event.preventDefault();
                if (
                  arrival !== publishedArrival &&
                  (await change(
                    '',
                    'PATCH',
                    { transfer_at: `${arrival}:00+01:00` },
                    'Delivery schedule updated.',
                  ))
                )
                  setArrivalDraft(null);
              }}
            >
              <label className="grid gap-1 text-sm font-medium">
                Planned arrival (WAT)
                <input
                  className="field"
                  type="datetime-local"
                  value={arrival}
                  required
                  disabled={busy}
                  onChange={(event) => setArrivalDraft(event.target.value)}
                />
              </label>
              <button
                className="button button-secondary justify-self-start"
                disabled={busy || !arrival || arrival === publishedArrival}
              >
                Save arrival
              </button>
            </form>
          ) : (
            <p className="mt-2 text-sm tabular-nums">
              {when(c.transfer_at)}
              <span className="mt-1 block text-xs text-muted">
                {c.reservation === 'offered'
                  ? 'Edited by Hospital A’s coordinator.'
                  : 'Arrival is locked after reservation.'}
              </span>
            </p>
          )}
          <p className="mt-3 text-xs text-muted tabular-nums">
            Session starts {when(c.session_at)}.
          </p>
        </div>
      </div>
    </section>
  );
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
