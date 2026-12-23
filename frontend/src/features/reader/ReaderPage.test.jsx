import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { READER_SETTINGS_STORAGE_KEY } from '../settings/useReaderSettings.js';
import ReaderPage from './ReaderPage.jsx';

const NOVEL_DETAIL = {
  novel: {
    id: 1,
    title: 'Pride and Prejudice',
    author: 'Austen, Jane',
  },
  chapters: [
    { id: 10, novel_id: 1, chapter_number: 1, title: 'Chapter I.', is_cached: true },
    { id: 11, novel_id: 1, chapter_number: 2, title: 'CHAPTER II.', is_cached: false },
  ],
};

const CHAPTERS = {
  10: {
    id: 10,
    novel_id: 1,
    novel_title: 'Pride and Prejudice',
    chapter_number: 1,
    title: 'Chapter I.',
    paragraphs: ['IT is a truth universally acknowledged.', '<script>literal text</script>'],
    content: 'IT is a truth universally acknowledged.',
    from_cache: true,
    cache_stale: false,
    prev_chapter_id: null,
    next_chapter_id: 11,
  },
  11: {
    id: 11,
    novel_id: 1,
    novel_title: 'Pride and Prejudice',
    chapter_number: 2,
    title: 'CHAPTER II.',
    paragraphs: ['MR. BENNET was among the earliest.'],
    content: 'MR. BENNET was among the earliest.',
    from_cache: false,
    cache_stale: false,
    prev_chapter_id: 10,
    next_chapter_id: null,
  },
};

function setupFetchMock(savedProgress = null) {
  return vi.fn().mockImplementation(async (url, options = {}) => {
    const method = (options.method || 'GET').toUpperCase();
    if (url.endsWith('/api/novels/1')) {
      return { ok: true, json: async () => NOVEL_DETAIL };
    }
    if (url.endsWith('/api/progress/1') && method === 'GET') {
      return { ok: true, json: async () => savedProgress };
    }
    if (url.endsWith('/api/progress/1') && method === 'PUT') {
      return { ok: true, json: async () => JSON.parse(options.body) };
    }
    const chMatch = url.match(/\/api\/chapters\/(\d+)/);
    if (chMatch) {
      return { ok: true, json: async () => CHAPTERS[chMatch[1]] };
    }
    throw new Error(`Unexpected fetch: ${method} ${url}`);
  });
}

function renderReader(initialEntry = '/novels/1/chapters/10') {
  return render(
    <MemoryRouter
      initialEntries={[initialEntry]}
      future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
    >
      <Routes>
        <Route path="/novels/:novelId/chapters/:chapterId" element={<ReaderPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('ReaderPage', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.useRealTimers();
  });

  it('changes theme, font family, font size, alignment, line spacing, and margins without reloading chapter', async () => {
    const fetchMock = setupFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    renderReader();

    await waitFor(() => {
      expect(screen.getByText('IT is a truth universally acknowledged.')).toBeInTheDocument();
    });

    const chapterFetchesBefore = fetchMock.mock.calls.filter(([url]) =>
      url.includes('/api/chapters/10'),
    ).length;
    expect(chapterFetchesBefore).toBe(1);

    fireEvent.click(screen.getByRole('button', { name: /toggle reader settings/i }));
    fireEvent.click(screen.getByRole('button', { name: 'Dark' }));
    expect(screen.getByTestId('reader-shell')).toHaveAttribute('data-theme', 'dark');
    fireEvent.click(screen.getByRole('button', { name: 'Sepia' }));
    expect(screen.getByTestId('reader-shell')).toHaveAttribute('data-theme', 'sepia');

    fireEvent.click(screen.getByRole('button', { name: 'Sans' }));
    expect(screen.getByTestId('reader-content').style.fontFamily).toContain('Segoe UI');

    fireEvent.click(screen.getByRole('button', { name: /increase font size/i }));
    expect(screen.getByTestId('font-size-value')).toHaveTextContent('20px');
    expect(screen.getByTestId('reader-content').style.fontSize).toBe('20px');

    fireEvent.click(screen.getByRole('button', { name: 'Justify' }));
    expect(screen.getByTestId('reader-content').style.textAlign).toBe('justify');

    fireEvent.change(screen.getByLabelText(/line spacing/i), { target: { value: '2' } });
    expect(screen.getByTestId('reader-content').style.lineHeight).toBe('2');

    fireEvent.click(screen.getByRole('button', { name: 'Wide' }));
    expect(screen.getByTestId('reader-article').style.maxWidth).toContain('92ch');

    // Settings persisted to LocalStorage
    const saved = JSON.parse(window.localStorage.getItem(READER_SETTINGS_STORAGE_KEY));
    expect(saved.theme).toBe('sepia');
    expect(saved.fontSize).toBe(20);
    expect(saved.margins).toBe('wide');

    fireEvent.click(screen.getByRole('button', { name: 'Reset' }));
    expect(screen.getByTestId('reader-shell')).toHaveAttribute('data-theme', 'light');
    expect(screen.getByTestId('font-size-value')).toHaveTextContent('19px');

    const chapterFetchesAfter = fetchMock.mock.calls.filter(([url]) =>
      url.includes('/api/chapters/10'),
    ).length;
    expect(chapterFetchesAfter).toBe(1);
  });

  it('restores saved reader settings from LocalStorage and survives corrupt JSON', async () => {
    window.localStorage.setItem(
      READER_SETTINGS_STORAGE_KEY,
      JSON.stringify({ theme: 'dark', fontSize: 24, fontFamily: 'book' }),
    );
    vi.stubGlobal('fetch', setupFetchMock());

    const { unmount } = renderReader();
    await waitFor(() => {
      expect(screen.getByTestId('reader-shell')).toHaveAttribute('data-theme', 'dark');
    });
    expect(screen.getByTestId('reader-content').style.fontSize).toBe('24px');
    unmount();

    window.localStorage.setItem(READER_SETTINGS_STORAGE_KEY, '{not-valid-json');
    renderReader();
    await waitFor(() => {
      expect(screen.getByTestId('reader-shell')).toHaveAttribute('data-theme', 'light');
    });
  });

  it('restores scroll position when reopening a saved chapter and debounces scroll saves', async () => {
    const scrollToSpy = vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
    const fetchMock = setupFetchMock({
      novel_id: 1,
      chapter_id: 10,
      scroll_offset: 420,
      completion_percentage: 55,
    });
    vi.stubGlobal('fetch', fetchMock);

    renderReader();

    await waitFor(() => {
      expect(scrollToSpy).toHaveBeenCalledWith({ top: 420, behavior: 'auto' });
    });
    expect(screen.getByTestId('reading-progress-badge')).toHaveTextContent('55%');

    // Trigger rapid scroll events -> only one PUT after debounce
    Object.defineProperty(window, 'scrollY', { value: 500, configurable: true });
    fireEvent.scroll(window);
    Object.defineProperty(window, 'scrollY', { value: 650, configurable: true });
    fireEvent.scroll(window);

    await waitFor(
      () => {
        const puts = fetchMock.mock.calls.filter(
          ([url, opts]) => url.endsWith('/api/progress/1') && opts?.method === 'PUT',
        );
        expect(puts.length).toBe(1);
        expect(JSON.parse(puts[0][1].body).scroll_offset).toBe(650);
      },
      { timeout: 2000 },
    );
  });

  it('supports keyboard shortcuts for settings, drawer, escape, and next/prev chapter navigation', async () => {
    vi.stubGlobal('fetch', setupFetchMock());

    renderReader();

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Chapter I.' })).toBeInTheDocument();
    });

    fireEvent.keyDown(window, { key: 's' });
    expect(screen.getByTestId('reader-settings-panel')).toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.queryByTestId('reader-settings-panel')).not.toBeInTheDocument();

    fireEvent.keyDown(window, { key: 'c' });
    expect(screen.getByTestId('chapter-drawer')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /CHAPTER II\./i })).toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'Escape' });

    fireEvent.keyDown(window, { key: 'ArrowRight' });
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'CHAPTER II.' })).toBeInTheDocument();
    });

    fireEvent.keyDown(window, { key: 'ArrowLeft' });
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Chapter I.' })).toBeInTheDocument();
    });
  });

  it('renders HTML-like strings safely as literal text nodes', async () => {
    vi.stubGlobal('fetch', setupFetchMock());

    renderReader();

    await waitFor(() => {
      expect(screen.getByText('<script>literal text</script>')).toBeInTheDocument();
    });
  });

  it('toggles fullscreen via the browser API when available', async () => {
    vi.stubGlobal('fetch', setupFetchMock());
    const requestFs = vi.fn().mockResolvedValue(undefined);
    document.documentElement.requestFullscreen = requestFs;

    renderReader();

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Chapter I.' })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Fullscreen' }));
    await waitFor(() => {
      expect(requestFs).toHaveBeenCalledTimes(1);
    });
  });
});
