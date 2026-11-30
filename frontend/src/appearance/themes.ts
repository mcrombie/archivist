/**
 * Plain language: List the visual themes that change how the conversation looks,
 * independently of the perspective used to answer a question.
 *
 * Technical role: Define theme IDs, labels, the default, and an ID type guard.
 * Keep existing IDs and the legacy event string stable; CSS still uses data-vibe.
 * These definitions contain no React UI and do not change answer settings.
 */
export const THEME_CHANGE_EVENT = "archivist:vibe-change";

// Every theme restyles the same interface. None changes answers, evidence, or the perspective.
export const THEMES = [
  { id: "cradle", label: "Cradle of the Empire", description: "The book's own cover: ivory parchment, engraved sepia, pine, and slate." },
  { id: "professional", label: "Professional", description: "A crisp editorial reading room in slate and ivory." },
  { id: "minimal", label: "Essential", description: "Quiet monochrome with almost no ornament." },
  { id: "forest", label: "Forest Folio", description: "Deep greens, vellum, and botanical warmth." },
  { id: "codex", label: "Illuminated Codex", description: "Archivist's original dark brass and old-paper style." },
  { id: "ember", label: "Ember & Ink", description: "Charcoal, oxblood, and burnished copper." },
  { id: "ocean", label: "Tidal Archive", description: "Deep ocean blue with sea-glass highlights." },
  { id: "whimsical", label: "Cosmic Almanac", description: "Midnight blue, lavender, and celestial gold." },
  { id: "princess", label: "Pretty Pink Princess", description: "Blush parchment, pearl light, and a little royal sparkle." },
  { id: "baron", label: "Baleful Black Baron", description: "Oxblood, iron, and a severe gothic reading chamber." },
  { id: "rose", label: "Rose & Ruin", description: "Dusty rose and black velvet finished in champagne gold." },
  { id: "cromb", label: "Cromb Coo Coo", description: "Plum twilight, goblin green, cloud cream, and cheerful disorder." }
] as const;

export type ThemeId = (typeof THEMES)[number]["id"];

// Archivist is one book's reading room, so every visit opens in that book's own theme.
export const DEFAULT_THEME: ThemeId = "cradle";

export function isThemeId(value: unknown): value is ThemeId {
  return THEMES.some((theme) => theme.id === value);
}
