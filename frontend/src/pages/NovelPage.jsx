import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import Header from '../components/Header.jsx';
import {
  deleteNovel,
  fetchHealth,
  getNovelDetail,
  getNovelProgress,
  refreshNovelChapters,
} from '../services/api.js';

export default function NovelPage() {
  const { novelId } = useParams();
  const navigate = useNavigate();
  const [apiStatus, setApiStatus] = useState('loading');
  const [novel, setNovel] = useState(null);
  const [chapters, setChapters] = useState([]);
  const [progress, setProgress] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setError('');
      try {
        const health = await fetchHealth(controller.signal);
        setApiStatus(health.status === 'ok' ? 'connected' : 'error');
      } catch {
        setApiStatus('error');
      }

      try {
        const detail = await getNovelDetail(novelId, controller.signal);
        setNovel(detail.novel);
        setChapters(detail.chapters);
      } catch (err) {
        if (err.name !== 'AbortError') {
          setError(err.message || 'Could not load this novel.');
        }
      } finally {
        setLoading(false);
      }

      try {
        const savedProgress = await getNovelProgress(novelId, controller.signal);
        setProgress(savedProgress);
      } catch {
        // Non-fatal
      }
    }

    load();
    return () => controller.abort();
  }, [novelId]);

  async function handleRefresh() {
    setRefreshing(true);
    setError('');
    setMessage('');
    try {
      const result = await refreshNovelChapters(novelId);
      setNovel(result.novel);
      setChapters(result.chapters);
      setMessage(
        result.added_count > 0
          ? `Refreshed directory: added ${result.added_count} new chapter(s).`
          : 'Chapter directory is up to date. Cached chapters were preserved.',
      );
    } catch (err) {
      setError(err.message || 'Could not refresh chapters.');
    } finally {
      setRefreshing(false);
    }
  }

  async function handleRemove() {
    setError('');
    try {
      await deleteNovel(novelId);
      navigate('/');
    } catch (err) {
      setError(err.message || 'Could not remove novel.');
    }
  }

  return (
    <div className="min-h-screen bg-paper text-ink">
      <Header apiStatus={apiStatus} />

      <main className="mx-auto max-w-5xl px-6 py-10">
        <Link
          to="/"
          className="text-xs font-medium text-accent no-underline hover:underline"
        >
          ← Back to library
        </Link>

        {loading && (
          <p className="mt-6 text-sm text-ink-muted">Loading novel directory...</p>
        )}

        {error && (
          <div
            role="alert"
            className="mt-6 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
          >
            {error}
          </div>
        )}

        {message && (
          <div className="mt-6 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
            {message}
          </div>
        )}

        {!loading && novel && (
          <section className="mt-6 rounded-xl border border-border-soft bg-surface p-6 shadow-xs sm:p-8">
            <div className="flex flex-col justify-between gap-6 sm:flex-row">
              <div className="flex flex-col gap-5 sm:flex-row">
                {novel.cover_url && (
                  <img
                    src={novel.cover_url}
                    alt={`Cover for ${novel.title}`}
                    className="h-44 w-32 shrink-0 rounded-md border border-border-soft object-cover"
                  />
                )}
                <div>
                  <h1 className="font-serif text-3xl font-semibold text-ink">
                    {novel.title}
                  </h1>
                  {novel.author && (
                    <p className="mt-1 text-sm text-ink-muted">
                      By {novel.author}
                    </p>
                  )}
                  {novel.description && (
                    <p className="mt-3 max-w-2xl text-sm leading-relaxed text-ink-muted">
                      {novel.description}
                    </p>
                  )}
                  <p className="mt-4 text-xs text-ink-muted">
                    {novel.chapter_count} chapters · {novel.cached_count} cached
                    locally
                  </p>
                </div>
              </div>

              <div className="flex shrink-0 flex-row flex-wrap gap-2 sm:flex-col">
                {progress && (
                  <Link
                    to={`/novels/${novel.id}/chapters/${progress.chapter_id}`}
                    className="rounded-lg bg-accent px-4 py-2 text-center text-xs font-medium text-white no-underline hover:bg-accent-hover"
                  >
                    Resume ({Math.round(progress.completion_percentage)}%)
                  </Link>
                )}
                <button
                  type="button"
                  disabled={refreshing}
                  onClick={handleRefresh}
                  className="rounded-lg border border-border-soft bg-paper px-4 py-2 text-xs font-medium text-ink hover:border-accent disabled:opacity-55"
                >
                  {refreshing ? 'Refreshing...' : 'Refresh chapter list'}
                </button>
                <button
                  type="button"
                  onClick={handleRemove}
                  className="rounded-lg border border-border-soft px-4 py-2 text-xs font-medium text-ink-muted hover:border-red-200 hover:bg-red-50 hover:text-red-800"
                >
                  Remove novel
                </button>
              </div>
            </div>

            <div className="mt-8 border-t border-border-soft pt-6">
              <h2 className="font-serif text-xl font-semibold text-ink">
                Chapters ({chapters.length})
              </h2>
              <ul className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {chapters.map((chapter) => {
                  const isLastRead = progress?.chapter_id === chapter.id;
                  return (
                    <li key={chapter.id}>
                      <Link
                        to={`/novels/${novel.id}/chapters/${chapter.id}`}
                        className={`flex items-center justify-between gap-2 rounded-lg border px-3.5 py-2.5 text-sm text-ink no-underline transition-colors hover:border-accent hover:bg-white ${
                          isLastRead
                            ? 'border-accent bg-amber-50/40'
                            : 'border-border-soft bg-paper'
                        }`}
                      >
                        <span className="truncate">{chapter.title}</span>
                        <span className="flex shrink-0 items-center gap-1">
                          {isLastRead && (
                            <span className="rounded-full bg-accent/15 px-2 py-0.5 text-[10px] font-semibold text-accent">
                              Last read
                            </span>
                          )}
                          {chapter.is_cached && (
                            <span
                              className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                                chapter.is_cache_expired
                                  ? 'bg-amber-100 text-amber-800'
                                  : 'bg-emerald-100 text-emerald-800'
                              }`}
                            >
                              {chapter.is_cache_expired ? 'Expired' : 'Cached'}
                            </span>
                          )}
                        </span>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
