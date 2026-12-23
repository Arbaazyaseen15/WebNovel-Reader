export const READER_THEMES = {
  light: {
    id: 'light',
    label: 'Light',
    outerBg: '#F5F3EE',
    pageBg: '#FFFFFF',
    text: '#1C1917',
    muted: '#6B6560',
    surface: '#FFFFFF',
    border: '#E6E1D8',
    accent: '#8B3F24',
    accentText: '#FFFFFF',
    chipBg: '#F3EFE8',
  },
  sepia: {
    id: 'sepia',
    label: 'Sepia',
    outerBg: '#EFE5D3',
    pageBg: '#F7F0E3',
    text: '#3B2F23',
    muted: '#725F4B',
    surface: '#FBF6EC',
    border: '#DFD2BC',
    accent: '#8C4B27',
    accentText: '#FFFFFF',
    chipBg: '#EDE2CE',
  },
  dark: {
    id: 'dark',
    label: 'Dark',
    outerBg: '#11110F',
    pageBg: '#1A1917',
    text: '#E4DFD7',
    muted: '#9C948A',
    surface: '#23211E',
    border: '#36322D',
    accent: '#D98A63',
    accentText: '#1A1917',
    chipBg: '#2D2A26',
  },
};

export const FONT_FAMILIES = {
  serif: {
    id: 'serif',
    label: 'Serif',
    stack: 'Georgia, "Times New Roman", Times, serif',
  },
  book: {
    id: 'book',
    label: 'Book',
    stack: '"Palatino Linotype", "Book Antiqua", Palatino, Cambria, serif',
  },
  sans: {
    id: 'sans',
    label: 'Sans',
    stack: '"Segoe UI", system-ui, -apple-system, BlinkMacSystemFont, sans-serif',
  },
  mono: {
    id: 'mono',
    label: 'Mono',
    stack: 'Consolas, "Cascadia Code", ui-monospace, monospace',
  },
};

export const MARGIN_PRESETS = {
  narrow: {
    id: 'narrow',
    label: 'Narrow',
    maxWidth: '58ch',
    paddingX: 'clamp(1.25rem, 5vw, 3.5rem)',
  },
  medium: {
    id: 'medium',
    label: 'Medium',
    maxWidth: '72ch',
    paddingX: 'clamp(1.25rem, 4vw, 2.75rem)',
  },
  wide: {
    id: 'wide',
    label: 'Wide',
    maxWidth: '92ch',
    paddingX: 'clamp(1rem, 2.5vw, 1.75rem)',
  },
};

export const ALIGNMENT_OPTIONS = [
  { id: 'left', label: 'Left' },
  { id: 'justify', label: 'Justify' },
];

export const DEFAULT_READER_SETTINGS = {
  theme: 'light',
  fontFamily: 'serif',
  fontSize: 19,
  lineHeight: 1.75,
  textAlign: 'left',
  margins: 'medium',
};

export const FONT_SIZE_MIN = 14;
export const FONT_SIZE_MAX = 30;
export const LINE_HEIGHT_MIN = 1.4;
export const LINE_HEIGHT_MAX = 2.2;
