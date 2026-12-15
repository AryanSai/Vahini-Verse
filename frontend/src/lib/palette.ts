export const VAHINI_PALETTE = [
  "#fbbf24", // Golden Amber
  "#38bdf8", // Celestial Cyan
  "#c084fc", // Amethyst
  "#34d399", // Emerald
  "#fb7185", // Rose Quartz
  "#f59e0b", // Saffron Gold
  "#60a5fa", // Sapphire
  "#e879f9", // Magenta Star
  "#2dd4bf", // Aquamarine
  "#f472b6", // Lotus Pink
  "#facc15", // Solar Gold
  "#818cf8", // Indigo
  "#4ade80", // Jade
  "#fb923c", // Marigold
  "#22d3ee", // Ice Cyan
] as const;

export function getVahiniSpectralColor(index: number): string {
  return VAHINI_PALETTE[((index % VAHINI_PALETTE.length) + VAHINI_PALETTE.length) % VAHINI_PALETTE.length];
}
