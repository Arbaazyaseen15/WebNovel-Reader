import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import Header from '../components/Header.jsx';
import {
  addNovelByUrl,
  deleteNovel,
  fetchHealth,
  fetchSupportedSites,
  listNovels,
  listRecentProgress,
} from '../services/api.js';

export default function HomePage() {
  const navigate = useNavigate();
  const [apiState, setApiState] = useState({ status: 'loading' });
  const [supportedSites, setSupportedSites] = useState([]);
  const [novels, setNovels] = useState([]);
  const [recentProgress, setRecentProgress] = useState([]);
  const [libraryLoading, setLibraryLoading] = useState(true);
  const [urlInput, setUrlInput] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');

  useEffect(() => {
    const controller = new AbortController();

    async function loadInitialData() {
      try {
        const health = await fetchHealth(controller.signal);
        setApiState({ status: health.status === 'ok' ? 'connected' : 'error' });
      } catch (err) {
        if (err.name !== 'AbortError') {
          setApiState({ status: 'error' });
        }
      }

      try {
        const sitesData = await fetchSupportedSites(controller.signal);
        setSupportedSites(sitesData.sites ?? []);
      } catch {
        // Non-fatal
      }

      try {
        const progress = await listRecentProgress(6, controller.signal);
        setRecentProgress(progress);
      } catch {
        // Non-fatal if progress is unavailable
      }

      try {
        const saved = await listNovels(controller.signal);
        setNovels(saved);
      } catch (err) {
        if (err.name !== 'AbortError') {
          setErrorMessage(err.message || 'Could not load local library.');
        }
      } finally {
        setLibraryLoading(false);
      }
    }

    loadInitialData();
    return () => controller.abort();
  }, []);

  async function handleSubmit(event) {
    event.preventDefault();
    const trimmed = urlInput.trim();
    if (!trimmed) {
      setErrorMessage('Please enter a novel homepage URL or direct chapter URL.');
      return;
    }

    setIsSubmitting(true);
    setErrorMessage('');

    try {
      const result = await addNovelByUrl(trimmed);
      if (result.url_type === 'chapter' && result.chapter) {
        navigate(`/novels/${result.novel.id}/chapters/${result.chapter.id}`);
      } else {
        navigate(`/novels/${result.novel.id}`);
      }
    } catch (err) {
      setErrorMessage(err.message || 'Could not add that URL to your library.');
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleRemoveNovel(novelId) {
    setErrorMessage('');
    try {
      await deleteNovel(novelId);
      setNovels((prev) => prev.filter((item) => item.id !== novelId));
      setRecentProgress((prev) => prev.filter((item) => item.novel_id !== novelId));
    } catch (err) {
      setErrorMessage(err.message || 'Could not remove novel from library.');
    }
  }

  const exampleUrl =
    supportedSites[0]?.example_url ?? 'https://www.gutenberg.org/ebooks/1342';
  const continueReading = recentProgress[0] ?? null;
  const otherRecent = recentProgress.slice(1);
  const progressByNovelId = new Map(
    recentProgress.map((item) => [item.novel_id, item]),
  );

  return (
    <div className="min-h-screen bg-paper text-ink">
      <Header apiStatus={apiState.status} />

      <main className="mx-auto max-w-5xl px-6 py-12 sm:py-16">
        <section className="max-w-2xl">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-accent">
            Local-First Ebook Reader
          </p>
          <h1 className="mt-3 font-serif text-4xl font-semibold tracking-tight text-ink sm:text-5xl">
            A calm, local-first space for reading webnovels.
          </h1>
          <p className="mt-4 text-base leading-relaxed text-ink-muted sm:text-lg">
            Save publicly accessible novels locally, cache chapters in SQLite,
            and resume exactly where you left off.
          </p>
        </section>

        <section
          aria-labelledby="novel-url-heading"
          className="mt-10 rounded-xl border border-border-soft bg-surface p-6 shadow-xs sm:p-8"
        >
          <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
            <h2
              id="novel-url-heading"
              className="font-serif text-xl font-semibold text-ink"
            >
              Open a novel by URL
            </h2>
            {supportedSites.length > 0 && (
              <span className="text-xs font-medium text-ink-muted">
                Supported: {supportedSites.map((s) => s.display_name).join(', ')}
              </span>
            )}
          </div>

          <form
            onSubmit={handleSubmit}
            className="mt-4 flex flex-col gap-3 sm:flex-row"
          >
            <label htmlFor="novel-url-input" className="sr-only">
              Novel or chapter URL
            </label>
            <input
              id="novel-url-input"
              type="url"
              value={urlInput}
              onChange={(e) => setUrlInput(e.target.value)}
              placeholder={exampleUrl}
              disabled={isSubmitting}
              className="w-full rounded-lg border border-border-soft bg-paper px-4 py-3 text-sm text-ink placeholder:text-stone-400 focus:border-accent focus:outline-none disabled:cursor-not-allowed disabled:opacity-75"
            />
            <button
              type="submit"
              disabled={isSubmitting}
              className="shrink-0 rounded-lg bg-accent px-6 py-3 text-sm font-medium text-white transition-colors hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-55"
            >
              {isSubmitting ? 'Saving...' : 'Read this novel'}
            </button>
          </form>

          <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-ink-muted">
            <span>Supports novel homepage URLs and direct chapter URLs.</span>
            <button
              type="button"
              onClick={() => setUrlInput(exampleUrl)}
              className="font-medium text-accent underline underline-offset-2 hover:text-accent-hover"
            >
              Use Pride and Prejudice example
            </button>
          </div>

          {errorMessage && (
            <div
              role="alert"
              className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
            >
              {errorMessage}
            </div>
          )}
        </section>

        {continueReading && (
          <section
            aria-labelledby="continue-reading-heading"
            className="mt-10 rounded-xl border border-border-soft bg-surface p-6 shadow-xs"
          >
            <p className="text-xs font-semibold uppercase tracking-wider text-accent">
              Continue Reading
            </p>
            <div className="mt-3 flex flex-col justify-between gap-5 sm:flex-row sm:items-center">
              <div className="flex items-center gap-4">
                {continueReading.novel_cover_url ? (
                  <img
                    src={continueReading.novel_cover_url}
                    alt={`Cover for ${continueReading.novel_title}`}
                    className="h-24 w-16 shrink-0 rounded border border-border-soft object-cover"
                  />
                ) : (
                  <div className="flex h-24 w-16 shrink-0 items-center justify-center rounded border border-border-soft bg-paper font-serif text-lg font-semibold text-accent">
                    {continueReading.novel_title.charAt(0)}
                  </div>
                )}
                <div>
                  <h2
                    id="continue-reading-heading"
                    className="font-serif text-2xl font-semibold text-ink"
                  >
                    {continueReading.novel_title}
                  </h2>
                  <p className="mt-1 text-sm text-ink-muted">
                    {continueReading.chapter_title} ·{' '}
                    {Math.round(continueReading.completion_percentage)}% read
                  </p>
                  <div className="mt-3 h-1.5 w-48 overflow-hidden rounded-full bg-paper">
                    <div
                      className="h-full rounded-full bg-accent transition-all"
                      style={{
                        width: `${Math.min(100, Math.max(0, continueReading.completion_percentage))}%`,
                      }}
                    />
                  </div>
                </div>
              </div>

              <Link
                to={`/novels/${continueReading.novel_id}/chapters/${continueReading.chapter_id}`}
                className="shrink-0 rounded-lg bg-accent px-5 py-2.5 text-center text-sm font-medium text-white no-underline hover:bg-accent-hover"
              >
                Resume reading
              </Link>
            </div>

            {otherRecent.length > 0 && (
              <div className="mt-6 border-t border-border-soft pt-4">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                  Recently Read
                </h3>
                <ul className="mt-3 grid gap-2 sm:grid-cols-2">
                  {otherRecent.map((item) => (
                    <li key={item.novel_id}>
                      <Link
                        to={`/novels/${item.novel_id}/chapters/${item.chapter_id}`}
                        className="flex items-center justify-between gap-2 rounded-lg border border-border-soft bg-paper px-3.5 py-2.5 text-sm text-ink no-underline hover:border-accent"
                      >
                        <span className="truncate font-medium">
                          {item.novel_title}
                        </span>
                        <span className="shrink-0 text-xs text-ink-muted">
                          {Math.round(item.completion_percentage)}%
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </section>
        )}

        <section aria-labelledby="library-heading" className="mt-10">
          <div className="flex items-center justify-between">
            <h2
              id="library-heading"
              className="font-serif text-2xl font-semibold text-ink"
            >
              Local Library
            </h2>
            <span className="text-xs font-medium text-ink-muted">
              {novels.length} {novels.length === 1 ? 'novel' : 'novels'} saved
            </span>
          </div>

          {libraryLoading ? (
            <p className="mt-4 text-sm text-ink-muted">Loading library...</p>
          ) : novels.length === 0 ? (
            <div className="mt-4 rounded-xl border border-dashed border-border-soft bg-surface/60 p-8 text-center">
              <p className="text-sm text-ink-muted">
                Your local library is empty. Paste a supported novel URL above
                to save it here.
              </p>
            </div>
          ) : (
            <div className="mt-5 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {novels.map((novel) => {
                const progress = progressByNovelId.get(novel.id);
                return (
                  <article
                    key={novel.id}
                    className="flex flex-col justify-between rounded-xl border border-border-soft bg-surface p-5 shadow-xs"
                  >
                    <div className="flex gap-4">
                      {novel.cover_url ? (
                        <img
                          src={novel.cover_url}
                          alt={`Cover for ${novel.title}`}
                          className="h-24 w-16 shrink-0 rounded border border-border-soft object-cover"
                        />
                      ) : (
                        <div className="flex h-24 w-16 shrink-0 items-center justify-center rounded border border-border-soft bg-paper font-serif text-lg font-semibold text-accent">
                          {novel.title.charAt(0)}
                        </div>
                      )}
                      <div className="min-w-0">
                        <h3 className="line-clamp-2 font-serif text-lg font-semibold text-ink">
                          {novel.title}
                        </h3>
                        {novel.author && (
                          <p className="mt-1 truncate text-xs text-ink-muted">
                            {novel.author}
                          </p>
                        )}
                        <p className="mt-2 text-xs text-ink-muted">
                          {novel.chapter_count} chapters · {novel.cached_count}{' '}
                          cached
                        </p>
                      </div>
                    </div>

                    <div className="mt-5 flex items-center gap-2 border-t border-border-soft pt-3.5">
                      <Link
                        to={
                          progress
                            ? `/novels/${novel.id}/chapters/${progress.chapter_id}`
                            : `/novels/${novel.id}`
                        }
                        className="flex-1 rounded-lg bg-accent px-3 py-2 text-center text-xs font-medium text-white no-underline hover:bg-accent-hover"
                      >
                        {progress ? 'Resume' : 'Open chapters'}
                      </Link>
                      {progress && (
                        <Link
                          to={`/novels/${novel.id}`}
                          className="rounded-lg border border-border-soft px-3 py-2 text-xs font-medium text-ink no-underline hover:border-accent"
                        >
                          Chapters
                        </Link>
                      )}
                      <button
                        type="button"
                        onClick={() => handleRemoveNovel(novel.id)}
                        className="rounded-lg border border-border-soft px-3 py-2 text-xs font-medium text-ink-muted hover:border-red-200 hover:bg-red-50 hover:text-red-800"
                      >
                        Remove
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
