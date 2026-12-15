/**
 * Clean PDF-extracted passage text into well-aligned paragraphs:
 * - Rejoins hyphenated line-wraps (e.g. "in-\nstitutions" -> "institutions")
 * - Splits on double newlines for true paragraph breaks
 * - Collapses mid-sentence single newlines into spaces so prose wraps naturally
 */
export function formatPassageParagraphs(raw: string): string[] {
  if (!raw) return [];

  const dehyphenated = raw.replace(/([a-zA-Z])-\s*\n\s*([a-zA-Z])/g, "$1$2");

  return dehyphenated
    .split(/\n\s*\n+/)
    .map((para) => para.replace(/\s*\n\s*/g, " ").replace(/\s{2,}/g, " ").trim())
    .filter(Boolean);
}

export function cleanInlineText(raw: string): string {
  if (!raw) return "";
  return raw
    .replace(/([a-zA-Z])-\s*\n\s*([a-zA-Z])/g, "$1$2")
    .replace(/\s*\n\s*/g, " ")
    .replace(/\s{2,}/g, " ")
    .trim();
}
