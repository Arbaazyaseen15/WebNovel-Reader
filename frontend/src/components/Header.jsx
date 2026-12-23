import { Link } from 'react-router-dom';

function StatusBadge({ status }) {
  if (status === 'connected') {
    return (
      <span
        className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-800"
        data-testid="backend-status"
      >
        <span className="h-2 w-2 rounded-full bg-emerald-500" aria-hidden="true" />
        API Connected
      </span>
    );
  }

  if (status === 'error') {
    return (
      <span
        className="inline-flex items-center gap-2 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-medium text-amber-900"
        data-testid="backend-status"
      >
        <span className="h-2 w-2 rounded-full bg-amber-500" aria-hidden="true" />
        API Unreachable
      </span>
    );
  }

  return (
    <span
      className="inline-flex items-center gap-2 rounded-full border border-border-soft bg-surface px-3 py-1 text-xs font-medium text-ink-muted"
      data-testid="backend-status"
    >
      <span className="h-2 w-2 rounded-full bg-stone-400" aria-hidden="true" />
      Checking API...
    </span>
  );
}

export default function Header({ apiStatus }) {
  return (
    <header className="border-b border-border-soft bg-paper/90 backdrop-blur-sm">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
        <Link to="/" className="flex items-center gap-2.5 text-ink no-underline">
          <span
            className="flex h-8 w-8 items-center justify-center rounded-md bg-accent font-serif text-sm font-semibold text-white"
            aria-hidden="true"
          >
            W
          </span>
          <span className="font-serif text-lg font-semibold tracking-tight">
            WebNovel Reader
          </span>
        </Link>

        <StatusBadge status={apiStatus} />
      </div>
    </header>
  );
}
