import {
  ALIGNMENT_OPTIONS,
  FONT_FAMILIES,
  FONT_SIZE_MAX,
  FONT_SIZE_MIN,
  LINE_HEIGHT_MAX,
  LINE_HEIGHT_MIN,
  MARGIN_PRESETS,
  READER_THEMES,
} from './readerSettings.js';

export default function ReaderSettingsPanel({
  isOpen,
  settings,
  theme,
  onUpdate,
  onReset,
  onClose,
}) {
  if (!isOpen) return null;

  return (
    <aside
      aria-label="Reader settings"
      data-testid="reader-settings-panel"
      className="fixed right-4 top-16 z-40 w-[calc(100vw-2rem)] max-w-sm rounded-xl border p-5 shadow-xl"
      style={{
        backgroundColor: theme.surface,
        borderColor: theme.border,
        color: theme.text,
      }}
    >
      <div className="flex items-center justify-between border-b pb-3" style={{ borderColor: theme.border }}>
        <h2 className="text-sm font-semibold">Reading Settings</h2>
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onReset}
            className="text-xs font-medium underline underline-offset-2 opacity-80 hover:opacity-100"
          >
            Reset
          </button>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close settings"
            className="rounded px-1.5 py-0.5 text-sm opacity-75 hover:opacity-100"
          >
            ✕
          </button>
        </div>
      </div>

      <div className="mt-4 space-y-5 text-xs">
        {/* Theme */}
        <div>
          <p className="mb-2 font-medium opacity-80">Theme</p>
          <div className="grid grid-cols-3 gap-2">
            {Object.values(READER_THEMES).map((option) => {
              const active = settings.theme === option.id;
              return (
                <button
                  key={option.id}
                  type="button"
                  onClick={() => onUpdate('theme', option.id)}
                  aria-pressed={active}
                  className="flex items-center justify-center gap-1.5 rounded-lg border px-2 py-2 font-medium transition-colors"
                  style={{
                    backgroundColor: option.pageBg,
                    color: option.text,
                    borderColor: active ? theme.accent : option.border,
                    boxShadow: active ? `0 0 0 1px ${theme.accent}` : 'none',
                  }}
                >
                  {option.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Font family */}
        <div>
          <p className="mb-2 font-medium opacity-80">Font</p>
          <div className="grid grid-cols-4 gap-1.5">
            {Object.values(FONT_FAMILIES).map((font) => {
              const active = settings.fontFamily === font.id;
              return (
                <button
                  key={font.id}
                  type="button"
                  onClick={() => onUpdate('fontFamily', font.id)}
                  aria-pressed={active}
                  className="rounded-lg border px-2 py-2 font-medium transition-colors"
                  style={{
                    fontFamily: font.stack,
                    backgroundColor: active ? theme.accent : theme.chipBg,
                    color: active ? theme.accentText : theme.text,
                    borderColor: active ? theme.accent : theme.border,
                  }}
                >
                  {font.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Font size */}
        <div>
          <div className="mb-2 flex items-center justify-between">
            <label htmlFor="reader-font-size" className="font-medium opacity-80">
              Font size
            </label>
            <span className="tabular-nums font-semibold" data-testid="font-size-value">
              {settings.fontSize}px
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              aria-label="Decrease font size"
              disabled={settings.fontSize <= FONT_SIZE_MIN}
              onClick={() => onUpdate('fontSize', settings.fontSize - 1)}
              className="rounded-lg border px-2.5 py-1 text-sm font-semibold disabled:opacity-40"
              style={{ borderColor: theme.border, backgroundColor: theme.chipBg }}
            >
              A-
            </button>
            <input
              id="reader-font-size"
              type="range"
              min={FONT_SIZE_MIN}
              max={FONT_SIZE_MAX}
              step={1}
              value={settings.fontSize}
              onChange={(e) => onUpdate('fontSize', Number(e.target.value))}
              className="w-full accent-amber-700"
            />
            <button
              type="button"
              aria-label="Increase font size"
              disabled={settings.fontSize >= FONT_SIZE_MAX}
              onClick={() => onUpdate('fontSize', settings.fontSize + 1)}
              className="rounded-lg border px-2.5 py-1 text-sm font-semibold disabled:opacity-40"
              style={{ borderColor: theme.border, backgroundColor: theme.chipBg }}
            >
              A+
            </button>
          </div>
        </div>

        {/* Line spacing */}
        <div>
          <div className="mb-2 flex items-center justify-between">
            <label htmlFor="reader-line-height" className="font-medium opacity-80">
              Line spacing
            </label>
            <span className="tabular-nums font-semibold">
              {settings.lineHeight.toFixed(2)}
            </span>
          </div>
          <input
            id="reader-line-height"
            type="range"
            min={LINE_HEIGHT_MIN}
            max={LINE_HEIGHT_MAX}
            step={0.05}
            value={settings.lineHeight}
            onChange={(e) => onUpdate('lineHeight', Number(e.target.value))}
            className="w-full accent-amber-700"
          />
        </div>

        {/* Text alignment */}
        <div>
          <p className="mb-2 font-medium opacity-80">Alignment</p>
          <div className="grid grid-cols-2 gap-2">
            {ALIGNMENT_OPTIONS.map((option) => {
              const active = settings.textAlign === option.id;
              return (
                <button
                  key={option.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => onUpdate('textAlign', option.id)}
                  className="rounded-lg border px-3 py-1.5 font-medium"
                  style={{
                    backgroundColor: active ? theme.accent : theme.chipBg,
                    color: active ? theme.accentText : theme.text,
                    borderColor: active ? theme.accent : theme.border,
                  }}
                >
                  {option.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Margins */}
        <div>
          <p className="mb-2 font-medium opacity-80">Margins</p>
          <div className="grid grid-cols-3 gap-2">
            {Object.values(MARGIN_PRESETS).map((preset) => {
              const active = settings.margins === preset.id;
              return (
                <button
                  key={preset.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => onUpdate('margins', preset.id)}
                  className="rounded-lg border px-2 py-1.5 font-medium"
                  style={{
                    backgroundColor: active ? theme.accent : theme.chipBg,
                    color: active ? theme.accentText : theme.text,
                    borderColor: active ? theme.accent : theme.border,
                  }}
                >
                  {preset.label}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      <p className="mt-4 border-t pt-3 text-[11px] opacity-65" style={{ borderColor: theme.border }}>
        Shortcuts: ← / → chapters · S settings · C chapters · F fullscreen · Esc close
      </p>
    </aside>
  );
}
