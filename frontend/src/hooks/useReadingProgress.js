import { useEffect, useRef, useState } from 'react';
import { getNovelProgress, saveNovelProgress } from '../services/api.js';

export const PROGRESS_DEBOUNCE_MS = 600;

function computeCompletionPercentage(scrollY) {
  const docHeight = document.documentElement.scrollHeight;
  const viewHeight = window.innerHeight;
  const maxScroll = Math.max(0, docHeight - viewHeight);
  if (maxScroll <= 0) {
    return 100;
  }
  const pct = (Math.max(0, scrollY) / maxScroll) * 100;
  return Number(Math.min(100, Math.max(0, pct)).toFixed(1));
}

export function useReadingProgress({ novelId, chapterId, isReady }) {
  const [completion, setCompletion] = useState(0);
  const restoredRef = useRef(false);
  const timerRef = useRef(null);
  const latestPayloadRef = useRef(null);

  useEffect(() => {
    restoredRef.current = false;
    latestPayloadRef.current = null;
  }, [novelId, chapterId]);

  useEffect(() => {
    if (!isReady) return undefined;

    let cancelled = false;
    const controller = new AbortController();

    async function restoreAndSeed() {
      let initialScroll = 0;
      let initialCompletion = 0;

      try {
        const saved = await getNovelProgress(novelId, controller.signal);
        if (cancelled) return;
        if (saved && Number(saved.chapter_id) === Number(chapterId)) {
          initialScroll = Math.max(0, Number(saved.scroll_offset) || 0);
          initialCompletion = Math.min(
            100,
            Math.max(0, Number(saved.completion_percentage) || 0),
          );
          if (initialScroll > 0) {
            window.scrollTo({ top: initialScroll, behavior: 'auto' });
          } else {
            window.scrollTo({ top: 0, behavior: 'auto' });
          }
        } else {
          window.scrollTo({ top: 0, behavior: 'auto' });
          initialCompletion = computeCompletionPercentage(0);
          await saveNovelProgress(
            novelId,
            {
              chapter_id: Number(chapterId),
              scroll_offset: 0,
              completion_percentage: initialCompletion,
            },
            controller.signal,
          );
        }
      } catch {
        // Non-fatal: reading still works if progress lookup/write fails.
      } finally {
        if (!cancelled) {
          setCompletion(initialCompletion);
          restoredRef.current = true;
        }
      }
    }

    restoreAndSeed();

    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [novelId, chapterId, isReady]);

  useEffect(() => {
    if (!isReady) return undefined;

    function handleScroll() {
      if (!restoredRef.current) return;

      const scrollY = Math.max(0, window.scrollY || 0);
      const pct = computeCompletionPercentage(scrollY);
      setCompletion(pct);

      const payload = {
        chapter_id: Number(chapterId),
        scroll_offset: Number(scrollY.toFixed(1)),
        completion_percentage: pct,
      };
      latestPayloadRef.current = payload;

      if (timerRef.current) {
        clearTimeout(timerRef.current);
      }
      timerRef.current = setTimeout(() => {
        timerRef.current = null;
        const pending = latestPayloadRef.current;
        latestPayloadRef.current = null;
        if (pending) {
          saveNovelProgress(novelId, pending).catch(() => {
            // Keep UI smooth if a background save fails.
          });
        }
      }, PROGRESS_DEBOUNCE_MS);
    }

    window.addEventListener('scroll', handleScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', handleScroll);
      if (timerRef.current) {
        clearTimeout(timerRef.current);
        timerRef.current = null;
      }
      if (latestPayloadRef.current) {
        const pending = latestPayloadRef.current;
        latestPayloadRef.current = null;
        saveNovelProgress(novelId, pending).catch(() => {});
      }
    };
  }, [novelId, chapterId, isReady]);

  return { completionPercentage: completion };
}
