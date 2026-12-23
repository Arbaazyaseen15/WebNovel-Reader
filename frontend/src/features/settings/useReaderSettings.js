import { useCallback, useEffect, useState } from 'react';
import {
  DEFAULT_READER_SETTINGS,
  FONT_FAMILIES,
  FONT_SIZE_MAX,
  FONT_SIZE_MIN,
  LINE_HEIGHT_MAX,
  LINE_HEIGHT_MIN,
  MARGIN_PRESETS,
  READER_THEMES,
} from './readerSettings.js';

export const READER_SETTINGS_STORAGE_KEY = 'webnovel_reader.settings.v1';

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

function sanitizeSettings(raw) {
  if (!raw || typeof raw !== 'object') {
    return { ...DEFAULT_READER_SETTINGS };
  }

  const next = { ...DEFAULT_READER_SETTINGS };
  if (typeof raw.theme === 'string' && raw.theme in READER_THEMES) {
    next.theme = raw.theme;
  }
  if (typeof raw.fontFamily === 'string' && raw.fontFamily in FONT_FAMILIES) {
    next.fontFamily = raw.fontFamily;
  }
  if (Number.isFinite(Number(raw.fontSize))) {
    next.fontSize = clamp(Number(raw.fontSize), FONT_SIZE_MIN, FONT_SIZE_MAX);
  }
  if (Number.isFinite(Number(raw.lineHeight))) {
    next.lineHeight = Number(
      clamp(Number(raw.lineHeight), LINE_HEIGHT_MIN, LINE_HEIGHT_MAX).toFixed(2),
    );
  }
  if (raw.textAlign === 'left' || raw.textAlign === 'justify') {
    next.textAlign = raw.textAlign;
  }
  if (typeof raw.margins === 'string' && raw.margins in MARGIN_PRESETS) {
    next.margins = raw.margins;
  }
  return next;
}

function loadSavedSettings(initialOverride) {
  try {
    const stored = window.localStorage.getItem(READER_SETTINGS_STORAGE_KEY);
    if (stored) {
      return sanitizeSettings(JSON.parse(stored));
    }
  } catch {
    // Ignore corrupted JSON or restricted storage access.
  }
  return sanitizeSettings(initialOverride ?? DEFAULT_READER_SETTINGS);
}

export function useReaderSettings(initialSettings) {
  const [settings, setSettings] = useState(() => loadSavedSettings(initialSettings));

  useEffect(() => {
    try {
      window.localStorage.setItem(
        READER_SETTINGS_STORAGE_KEY,
        JSON.stringify(settings),
      );
    } catch {
      // Ignore quota or restricted storage errors.
    }
  }, [settings]);

  const updateSetting = useCallback((key, value) => {
    setSettings((prev) => sanitizeSettings({ ...prev, [key]: value }));
  }, []);

  const resetSettings = useCallback(() => {
    setSettings({ ...DEFAULT_READER_SETTINGS });
  }, []);

  return {
    settings,
    theme: READER_THEMES[settings.theme] ?? READER_THEMES.light,
    fontFamily: FONT_FAMILIES[settings.fontFamily] ?? FONT_FAMILIES.serif,
    marginPreset: MARGIN_PRESETS[settings.margins] ?? MARGIN_PRESETS.medium,
    updateSetting,
    resetSettings,
  };
}
