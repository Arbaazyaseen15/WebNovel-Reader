import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App.jsx';

function mockFetch(routes) {
  return vi.fn().mockImplementation(async (url, options = {}) => {
    const method = (options.method || 'GET').toUpperCase();
    for (const route of routes) {
      if (route.match(url, method)) {
        return route.response();
      }
    }
    throw new Error(`Unexpected fetch: ${method} ${url}`);
  });
}

const HEALTH_OK = {
  match: (url) => url.endsWith('/api/health'),
  response: () => ({
    ok: true,
    json: async () => ({
      status: 'ok',
      service: 'WebNovel Reader API',
      version: '0.1.0',
      environment: 'development',
    }),
  }),
};

const SITES_OK = {
  match: (url) => url.endsWith('/api/supported-sites'),
  response: () => ({
    ok: true,
    json: async () => ({
      sites: [
        {
          name: 'gutenberg',
          display_name: 'Project Gutenberg',
          domains: ['www.gutenberg.org', 'gutenberg.org'],
          example_url: 'https://www.gutenberg.org/ebooks/1342',
        },
      ],
    }),
  }),
};

const EMPTY_PROGRESS = {
  match: (url, method) => url.includes('/api/progress') && method === 'GET',
  response: () => ({ ok: true, json: async () => [] }),
};

const ROUTER_FUTURE = { v7_startTransition: true, v7_relativeSplatPath: true };

function renderApp() {
  return render(
    <MemoryRouter future={ROUTER_FUTURE}>
      <App />
    </MemoryRouter>,
  );
}

describe('WebNovel Reader Home & Library UI', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('shows Continue Reading and Recently Read sections from progress API', async () => {
    vi.stubGlobal(
      'fetch',
      mockFetch([
        HEALTH_OK,
        SITES_OK,
        {
          match: (url, method) => url.includes('/api/progress?') && method === 'GET',
          response: () => ({
            ok: true,
            json: async () => [
              {
                novel_id: 1,
                novel_title: 'Pride and Prejudice',
                chapter_id: 10,
                chapter_number: 1,
                chapter_title: 'Chapter I.',
                scroll_offset: 320,
                completion_percentage: 48,
                updated_at: '2026-12-23T01:00:00Z',
              },
              {
                novel_id: 2,
                novel_title: 'Moby Dick',
                chapter_id: 20,
                chapter_number: 1,
                chapter_title: 'Loomings',
                scroll_offset: 100,
                completion_percentage: 12,
                updated_at: '2026-12-23T00:00:00Z',
              },
            ],
          }),
        },
        {
          match: (url, method) => url.endsWith('/api/novels') && method === 'GET',
          response: () => ({ ok: true, json: async () => [] }),
        },
      ]),
    );

    renderApp();

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Pride and Prejudice' })).toBeInTheDocument();
    });
    expect(screen.getByText(/Chapter I\. · 48% read/i)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /resume reading/i })).toHaveAttribute(
      'href',
      '/novels/1/chapters/10',
    );
    expect(screen.getByText('Moby Dick')).toBeInTheDocument();
  });

  it('loads and displays saved novels in the local library and removes one', async () => {
    vi.stubGlobal(
      'fetch',
      mockFetch([
        HEALTH_OK,
        SITES_OK,
        EMPTY_PROGRESS,
        {
          match: (url, method) => url.endsWith('/api/novels') && method === 'GET',
          response: () => ({
            ok: true,
            json: async () => [
              {
                id: 1,
                title: 'Pride and Prejudice',
                author: 'Austen, Jane',
                description: 'Classic novel.',
                cover_url: null,
                source_url: 'https://www.gutenberg.org/ebooks/1342',
                chapter_count: 61,
                cached_count: 2,
                created_at: '2026-12-23T00:00:00Z',
                updated_at: '2026-12-23T00:00:00Z',
              },
            ],
          }),
        },
        {
          match: (url, method) => url.endsWith('/api/novels/1') && method === 'DELETE',
          response: () => ({ ok: true, status: 204 }),
        },
      ]),
    );

    renderApp();

    await waitFor(() => {
      expect(screen.getByText('Pride and Prejudice')).toBeInTheDocument();
    });
    expect(screen.getByText(/61 chapters · 2 cached/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Remove' }));

    await waitFor(() => {
      expect(screen.getByText(/your local library is empty/i)).toBeInTheDocument();
    });
  });

  it('adds a novel URL, navigates to its directory, and opens a cached chapter safely', async () => {
    vi.stubGlobal(
      'fetch',
      mockFetch([
        HEALTH_OK,
        SITES_OK,
        EMPTY_PROGRESS,
        {
          match: (url, method) => url.endsWith('/api/novels') && method === 'GET',
          response: () => ({ ok: true, json: async () => [] }),
        },
        {
          match: (url, method) => url.endsWith('/api/novels') && method === 'POST',
          response: () => ({
            ok: true,
            status: 201,
            json: async () => ({
              url_type: 'novel',
              novel: {
                id: 1,
                title: 'Pride and Prejudice',
                author: 'Austen, Jane',
                chapter_count: 1,
                cached_count: 0,
                source_url: 'https://www.gutenberg.org/ebooks/1342',
                created_at: '2026-12-23T00:00:00Z',
                updated_at: '2026-12-23T00:00:00Z',
              },
              chapters: [],
            }),
          }),
        },
        {
          match: (url, method) => url.endsWith('/api/novels/1') && method === 'GET',
          response: () => ({
            ok: true,
            json: async () => ({
              novel: {
                id: 1,
                title: 'Pride and Prejudice',
                author: 'Austen, Jane',
                description: 'Classic novel.',
                cover_url: null,
                source_url: 'https://www.gutenberg.org/ebooks/1342',
                chapter_count: 1,
                cached_count: 1,
                created_at: '2026-12-23T00:00:00Z',
                updated_at: '2026-12-23T00:00:00Z',
              },
              chapters: [
                {
                  id: 10,
                  novel_id: 1,
                  chapter_number: 1,
                  title: 'Chapter I.',
                  source_url: 'https://www.gutenberg.org/cache/epub/1342/pg1342-images.html#Chapter_I',
                  is_cached: true,
                  cached_at: '2026-12-23T00:00:00Z',
                  is_cache_expired: false,
                },
              ],
            }),
          }),
        },
        {
          match: (url, method) => url.endsWith('/api/chapters/10') && method === 'GET',
          response: () => ({
            ok: true,
            json: async () => ({
              id: 10,
              novel_id: 1,
              novel_title: 'Pride and Prejudice',
              chapter_number: 1,
              title: 'Chapter I.',
              source_url: 'https://www.gutenberg.org/cache/epub/1342/pg1342-images.html#Chapter_I',
              paragraphs: ['IT is a truth universally acknowledged.', '<script>safe</script>'],
              content: 'IT is a truth universally acknowledged.',
              from_cache: true,
              cache_stale: false,
              prev_chapter_id: null,
              next_chapter_id: null,
            }),
          }),
        },
        {
          match: (url, method) => url.endsWith('/api/progress/1') && method === 'PUT',
          response: () => ({ ok: true, json: async () => ({}) }),
        },
      ]),
    );

    renderApp();

    fireEvent.change(screen.getByLabelText(/novel or chapter url/i), {
      target: { value: 'https://www.gutenberg.org/ebooks/1342' },
    });
    fireEvent.click(screen.getByRole('button', { name: /read this novel/i }));

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Pride and Prejudice' })).toBeInTheDocument();
    });
    expect(screen.getByText('Cached')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('link', { name: /Chapter I\./i }));

    await waitFor(() => {
      expect(screen.getByTestId('cache-status')).toHaveTextContent('Loaded from cache');
    });
    expect(screen.getByText('<script>safe</script>')).toBeInTheDocument();
  });

  it('shows unreachable API state gracefully when backend is offline', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('Network error')));

    renderApp();

    await waitFor(() => {
      expect(screen.getByTestId('backend-status')).toHaveTextContent('API Unreachable');
    });
  });

  it('displays server error when adding an unsupported URL', async () => {
    vi.stubGlobal(
      'fetch',
      mockFetch([
        HEALTH_OK,
        SITES_OK,
        EMPTY_PROGRESS,
        {
          match: (url, method) => url.endsWith('/api/novels') && method === 'GET',
          response: () => ({ ok: true, json: async () => [] }),
        },
        {
          match: (url, method) => url.endsWith('/api/novels') && method === 'POST',
          response: () => ({
            ok: false,
            status: 422,
            json: async () => ({ detail: 'This website is not currently supported.' }),
          }),
        },
      ]),
    );

    renderApp();

    fireEvent.change(screen.getByLabelText(/novel or chapter url/i), {
      target: { value: 'https://example.com/unsupported' },
    });
    fireEvent.click(screen.getByRole('button', { name: /read this novel/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        'This website is not currently supported.',
      );
    });
  });
});
