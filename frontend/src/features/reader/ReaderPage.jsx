import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useReadingProgress } from '../../hooks/useReadingProgress.js';
import { getChapter, getNovelDetail } from '../../services/api.js';
import ReaderSettingsPanel from '../settings/ReaderSettingsPanel.jsx';
import { useReaderSettings } from '../settings/useReaderSettings.js';
import ChapterDrawer from './ChapterDrawer.jsx';
import ReaderToolbar from './ReaderToolbar.jsx';

function isTypingTarget(target) {
  if (!target) return false;
  const tag = target.tagName;
  return (
    tag === 'INPUT' ||
    tag === 'TEXTAREA' ||
    tag === 'SELECT' ||
    target.isContentEditable === true
  );
}

export default function ReaderPage() {
  const { novelId, chapterId } = useParams();
  const navigate = useNavigate();

  const {
    settings,
    theme,
    fontFamily,
    marginPreset,
    updateSetting,
    resetSettings,
  } = useReaderSettings();

  const [chapter, setChapter] = useState(null);
  const [novelTitle, setNovelTitle] = useState('');
  const [chapterList, setChapterList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);

  // Load novel chapter directory once per novelId (for chapter selector drawer)
  useEffect(() => {
    const controller = new AbortController();

    async function loadDirectory() {
      try {
        const detail = await getNovelDetail(novelId, controller.signal);
        setNovelTitle(detail.novel?.title ?? '');
        setChapterList(detail.chapters ?? []);
      } catch {
        // Non-fatal: chapter view still works via prev/next links
      }
    }

    loadDirectory();
    return () => controller.abort();
  }, [novelId]);

  const { completionPercentage } = useReadingProgress({
    novelId,
    chapterId,
    isReady: !loading && Boolean(chapter),
  });

  // Load chapter text only when chapterId changes (never when typography/theme changes)
  useEffect(() => {
    const controller = new AbortController();

    async function loadChapter() {
      setLoading(true);
      setError('');
      try {
        const data = await getChapter(chapterId, { signal: controller.signal });
        setChapter(data);
        setNovelTitle((prev) => data.novel_title || prev);
        setChapterList((prev) =>
          prev.map((item) =>
            item.id === data.id ? { ...item, is_cached: true } : item,
          ),
        );
      } catch (err) {
        if (err.name !== 'AbortError') {
          setError(err.message || 'Could not load this chapter.');
        }
      } finally {
        setLoading(false);
      }
    }

    loadChapter();
    return () => controller.abort();
  }, [chapterId]);

  // Keep fullscreen state synchronized with browser fullscreen changes
  useEffect(() => {
    function handleFullscreenChange() {
      setIsFullscreen(Boolean(document.fullscreenElement));
    }
    document.addEventListener('fullscreenchange', handleFullscreenChange);
    return () =>
      document.removeEventListener('fullscreenchange', handleFullscreenChange);
  }, []);

  const toggleFullscreen = useCallback(async () => {
    try {
      if (!document.fullscreenElement) {
        if (typeof document.documentElement.requestFullscreen === 'function') {
          await document.documentElement.requestFullscreen();
          setIsFullscreen(true);
        }
      } else if (typeof document.exitFullscreen === 'function') {
        await document.exitFullscreen();
        setIsFullscreen(false);
      }
    } catch {
      // Browser declined fullscreen request; leave UI usable.
    }
  }, []);

  // Keyboard shortcuts
  useEffect(() => {
    function handleKeyDown(event) {
      if (event.metaKey || event.ctrlKey || event.altKey) return;
      if (event.key === 'Escape') {
        setIsSettingsOpen(false);
        setIsDrawerOpen(false);
        return;
      }
      if (isTypingTarget(event.target)) return;

      if (event.key === 'ArrowLeft' && chapter?.prev_chapter_id) {
        navigate(`/novels/${novelId}/chapters/${chapter.prev_chapter_id}`);
      } else if (event.key === 'ArrowRight' && chapter?.next_chapter_id) {
        navigate(`/novels/${novelId}/chapters/${chapter.next_chapter_id}`);
      } else if (event.key.toLowerCase() === 's') {
        setIsSettingsOpen((prev) => !prev);
      } else if (event.key.toLowerCase() === 'c') {
        setIsDrawerOpen((prev) => !prev);
      } else if (event.key.toLowerCase() === 'f') {
        toggleFullscreen();
      }
    }

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [chapter, navigate, novelId, toggleFullscreen]);

  async function handleRefreshChapter() {
    setRefreshing(true);
    setError('');
    try {
      const data = await getChapter(chapterId, { refresh: true });
      setChapter(data);
    } catch (err) {
      setError(err.message || 'Could not refresh this chapter.');
    } finally {
      setRefreshing(false);
    }
  }

  const cacheLabel = chapter
    ? chapter.cache_stale
      ? 'Stale cache'
      : chapter.from_cache
        ? 'Loaded from cache'
        : 'Fetched & cached'
    : '';

  return (
    <div
      data-testid="reader-shell"
      data-theme={settings.theme}
      className="min-h-screen transition-colors duration-200"
      style={{
        backgroundColor: theme.outerBg,
        color: theme.text,
      }}
    >
      <ReaderToolbar
        novelId={novelId}
        novelTitle={novelTitle || chapter?.novel_title || ''}
        chapterTitle={chapter?.title || (loading ? 'Loading...' : 'Chapter')}
        cacheState={cacheLabel}
        completionPercentage={chapter ? completionPercentage : null}
        isFullscreen={isFullscreen}
        isSettingsOpen={isSettingsOpen}
        isDrawerOpen={isDrawerOpen}
        refreshing={refreshing}
        theme={theme}
        onToggleDrawer={() => {
          setIsSettingsOpen(false);
          setIsDrawerOpen((prev) => !prev);
        }}
        onToggleSettings={() => {
          setIsDrawerOpen(false);
          setIsSettingsOpen((prev) => !prev);
        }}
        onToggleFullscreen={toggleFullscreen}
        onRefresh={handleRefreshChapter}
      />

      <ReaderSettingsPanel
        isOpen={isSettingsOpen}
        settings={settings}
        theme={theme}
        onUpdate={updateSetting}
        onReset={resetSettings}
        onClose={() => setIsSettingsOpen(false)}
      />

      <ChapterDrawer
        isOpen={isDrawerOpen}
        novelId={novelId}
        novelTitle={novelTitle || chapter?.novel_title || ''}
        chapters={chapterList}
        activeChapterId={chapterId}
        theme={theme}
        onClose={() => setIsDrawerOpen(false)}
      />

      <main className="mx-auto py-6 sm:py-10" style={{ paddingLeft: '0.75rem', paddingRight: '0.75rem' }}>
        {loading && (
          <p className="py-12 text-center text-sm opacity-70">
            Loading chapter...
          </p>
        )}

        {error && (
          <div
            role="alert"
            className="mx-auto max-w-2xl rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800"
          >
            {error}
          </div>
        )}

        {!loading && chapter && (
          <article
            data-testid="reader-article"
            className="mx-auto rounded-xl border py-8 shadow-xs transition-colors duration-200 sm:py-12"
            style={{
              backgroundColor: theme.pageBg,
              borderColor: theme.border,
              color: theme.text,
              maxWidth: `calc(${marginPreset.maxWidth} + ${marginPreset.paddingX} * 2)`,
              paddingLeft: marginPreset.paddingX,
              paddingRight: marginPreset.paddingX,
            }}
          >
            <header className="mb-8 border-b pb-5" style={{ borderColor: theme.border }}>
              <p
                className="text-xs font-semibold uppercase tracking-widest"
                style={{ color: theme.accent }}
              >
                {chapter.novel_title}
              </p>
              <h1
                className="mt-2 font-semibold leading-tight"
                style={{
                  fontFamily: fontFamily.stack,
                  fontSize: 'clamp(1.5rem, 3vw, 2.15rem)',
                }}
              >
                {chapter.title}
              </h1>
            </header>

            <div
              data-testid="reader-content"
              className="space-y-5"
              style={{
                fontFamily: fontFamily.stack,
                fontSize: `${settings.fontSize}px`,
                lineHeight: settings.lineHeight,
                textAlign: settings.textAlign,
              }}
            >
              {chapter.paragraphs.map((paragraph, idx) => (
                <p key={idx}>{paragraph}</p>
              ))}
            </div>

            <nav
              aria-label="Chapter navigation"
              className="mt-12 flex flex-wrap items-center justify-between gap-3 border-t pt-6"
              style={{ borderColor: theme.border }}
            >
              {chapter.prev_chapter_id ? (
                <Link
                  to={`/novels/${novelId}/chapters/${chapter.prev_chapter_id}`}
                  className="rounded-lg border px-4 py-2 text-sm font-medium no-underline"
                  style={{
                    borderColor: theme.border,
                    backgroundColor: theme.chipBg,
                    color: theme.text,
                  }}
                >
                  ← Previous
                </Link>
              ) : (
                <span
                  className="rounded-lg border px-4 py-2 text-sm font-medium opacity-40"
                  style={{ borderColor: theme.border }}
                >
                  ← Previous
                </span>
              )}

              <button
                type="button"
                onClick={() => setIsDrawerOpen(true)}
                className="rounded-lg border px-4 py-2 text-xs font-medium"
                style={{
                  borderColor: theme.border,
                  color: theme.muted,
                }}
              >
                Chapter list
              </button>

              {chapter.next_chapter_id ? (
                <Link
                  to={`/novels/${novelId}/chapters/${chapter.next_chapter_id}`}
                  className="rounded-lg px-4 py-2 text-sm font-medium no-underline"
                  style={{
                    backgroundColor: theme.accent,
                    color: theme.accentText,
                  }}
                >
                  Next →
                </Link>
              ) : (
                <span
                  className="rounded-lg px-4 py-2 text-sm font-medium opacity-40"
                  style={{
                    backgroundColor: theme.accent,
                    color: theme.accentText,
                  }}
                >
                  Next →
                </span>
              )}
            </nav>
          </article>
        )}
      </main>
    </div>
  );
}
