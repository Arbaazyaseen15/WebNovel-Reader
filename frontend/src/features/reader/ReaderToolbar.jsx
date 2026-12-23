import { Link } from 'react-router-dom';

export default function ReaderToolbar({
  novelId,
  novelTitle,
  chapterTitle,
  cacheState,
  completionPercentage,
  isFullscreen,
  isSettingsOpen,
  isDrawerOpen,
  refreshing,
  theme,
  onToggleDrawer,
  onToggleSettings,
  onToggleFullscreen,
  onRefresh,
}) {
  return (
    <header
      className="sticky top-0 z-30 border-b backdrop-blur-sm"
      style={{
        backgroundColor: `${theme.surface}EE`,
        borderColor: theme.border,
        color: theme.text,
      }}
    >
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-2 px-3 py-2.5 sm:px-5">
        <div className="flex min-w-0 items-center gap-2 sm:gap-3">
          <Link
            to={`/novels/${novelId}`}
            className="shrink-0 rounded-lg border px-2.5 py-1.5 text-xs font-medium no-underline"
            style={{ borderColor: theme.border, color: theme.text }}
          >
            ← <span className="hidden sm:inline">Library</span>
          </Link>
          <div className="min-w-0">
            <p className="truncate text-[11px] opacity-65">{novelTitle}</p>
            <p className="truncate text-xs font-semibold sm:text-sm">
              {chapterTitle}
            </p>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
          {typeof completionPercentage === 'number' && (
            <span
              data-testid="reading-progress-badge"
              className="hidden tabular-nums rounded-full px-2 py-1 text-[10px] font-semibold sm:inline-block"
              style={{ backgroundColor: theme.chipBg, color: theme.muted }}
            >
              {Math.round(completionPercentage)}%
            </span>
          )}
          {cacheState && (
            <span
              data-testid="cache-status"
              className="hidden rounded-full px-2.5 py-1 text-[10px] font-semibold md:inline-block"
              style={{ backgroundColor: theme.chipBg, color: theme.muted }}
            >
              {cacheState}
            </span>
          )}

          <button
            type="button"
            onClick={onToggleDrawer}
            aria-expanded={isDrawerOpen}
            className="rounded-lg border px-2.5 py-1.5 text-xs font-medium"
            style={{ borderColor: theme.border, backgroundColor: theme.chipBg }}
          >
            Chapters
          </button>

          <button
            type="button"
            onClick={onToggleSettings}
            aria-expanded={isSettingsOpen}
            aria-label="Toggle reader settings"
            className="rounded-lg border px-2.5 py-1.5 text-xs font-medium"
            style={{
              borderColor: isSettingsOpen ? theme.accent : theme.border,
              backgroundColor: isSettingsOpen ? theme.accent : theme.chipBg,
              color: isSettingsOpen ? theme.accentText : theme.text,
            }}
          >
            Aa
          </button>

          <button
            type="button"
            onClick={onToggleFullscreen}
            aria-pressed={isFullscreen}
            className="hidden rounded-lg border px-2.5 py-1.5 text-xs font-medium sm:inline-block"
            style={{ borderColor: theme.border, backgroundColor: theme.chipBg }}
          >
            {isFullscreen ? 'Exit' : 'Fullscreen'}
          </button>

          <button
            type="button"
            disabled={refreshing}
            onClick={onRefresh}
            className="rounded-lg border px-2.5 py-1.5 text-xs font-medium disabled:opacity-45"
            style={{ borderColor: theme.border, backgroundColor: theme.chipBg }}
          >
            {refreshing ? '...' : '↻'}
          </button>
        </div>
      </div>
    </header>
  );
}
