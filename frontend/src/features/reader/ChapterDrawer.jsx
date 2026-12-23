import { Link } from 'react-router-dom';

export default function ChapterDrawer({
  isOpen,
  novelId,
  novelTitle,
  chapters,
  activeChapterId,
  theme,
  onClose,
}) {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex">
      <button
        type="button"
        aria-label="Close chapters backdrop"
        onClick={onClose}
        className="fixed inset-0 bg-black/40"
      />
      <aside
        aria-label="Chapter directory"
        data-testid="chapter-drawer"
        className="relative z-10 flex h-full w-80 max-w-[85vw] flex-col border-r shadow-2xl"
        style={{
          backgroundColor: theme.surface,
          borderColor: theme.border,
          color: theme.text,
        }}
      >
        <div
          className="flex items-center justify-between border-b px-4 py-3.5"
          style={{ borderColor: theme.border }}
        >
          <div className="min-w-0">
            <p className="truncate text-[11px] font-semibold uppercase tracking-wider opacity-70">
              {novelTitle || 'Chapters'}
            </p>
            <h2 className="text-sm font-semibold">
              Table of Contents ({chapters.length})
            </h2>
          </div>
          <button
            type="button"
            aria-label="Close chapter list"
            onClick={onClose}
            className="rounded px-2 py-1 text-sm opacity-75 hover:opacity-100"
          >
            ✕
          </button>
        </div>

        <ul className="flex-1 space-y-1 overflow-y-auto p-3">
          {chapters.map((chapter) => {
            const isActive = Number(activeChapterId) === chapter.id;
            return (
              <li key={chapter.id}>
                <Link
                  to={`/novels/${novelId}/chapters/${chapter.id}`}
                  onClick={onClose}
                  aria-current={isActive ? 'page' : undefined}
                  className="flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs font-medium no-underline transition-colors"
                  style={{
                    backgroundColor: isActive ? theme.accent : 'transparent',
                    color: isActive ? theme.accentText : theme.text,
                    borderColor: isActive ? theme.accent : 'transparent',
                  }}
                >
                  <span className="truncate">{chapter.title}</span>
                  {chapter.is_cached && !isActive && (
                    <span
                      className="shrink-0 rounded-full px-1.5 py-0.5 text-[9px] font-semibold"
                      style={{ backgroundColor: theme.chipBg, color: theme.muted }}
                    >
                      Cached
                    </span>
                  )}
                </Link>
              </li>
            );
          })}
        </ul>
      </aside>
    </div>
  );
}
