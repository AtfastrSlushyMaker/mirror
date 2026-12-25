// Runs before anything is drawn, so the page never flashes in the wrong colors and nothing moves for people who asked for less motion.
{
  const kept = k => { try { return localStorage.getItem(k); } catch { return null; } }, root = document.documentElement, real = matchMedia.bind(window), night = real("(prefers-color-scheme: dark)");
  const DARK = ["cinema", "graphite", "cyanotype", "darkroom", "verdigris"], LIGHT = ["daylight", "stain", "silver"], one = (list, v) => list.find(t => t === v) ?? list[0];
  // Puts a theme on. "auto" follows the computer, with one theme for its dark mode and one for its light mode.
  window.dress = (v, dark = kept("dark"), light = kept("light")) => { const t = v === "auto" ? night.matches ? one(DARK, dark) : one(LIGHT, light) : one([...DARK, ...LIGHT], v); root.dataset.theme = t; root.dataset.tone = DARK.includes(t) ? "dark" : "light"; };
  Object.assign(dress, { DARK, LIGHT, night }); dress(kept("theme"));
  if (kept("motion") === "less") { root.classList.add("calm"); window.matchMedia = q => /prefers-reduced-motion:\s*reduce/.test(q) ? real("all") : real(q); }   // every page asks this one question
}
