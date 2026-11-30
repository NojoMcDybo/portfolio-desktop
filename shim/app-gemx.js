// GemX-Vergleich im Portfolio: die echte Programmseite, aber statt des Python-Servers beantwortet diese Attrappe die api/-Aufrufe.
// Die Aufnahmen sind erfunden und vorab mit dem echten Vergleichscode gerechnet (tools/gemx-demo/gen.py): library.json, rec/<key>.json.
(() => {
  const real = window.fetch.bind(window);
  let groups = null;
  const json = (v) => new Response(JSON.stringify(v), { headers: { "content-type": "application/json" } });
  const fail = (msg) => new Response(msg, { status: 400 });
  const ONLY = "Geht nur im installierten Programm. Die Aufnahmen hier sind erfunden und schon verglichen.";
  window.fetch = async (input, opt = {}) => {
    const url = typeof input === "string" ? input : input.url;
    if (!url.startsWith("api/")) return real(input, opt);
    const [path, q] = url.slice(4).split("?");
    const p = new URLSearchParams(q);
    const post = (opt.method || "GET").toUpperCase() === "POST";
    switch (path) {
      case "ping": return json({ app: "GemX-Vergleich", version: "2026.11.25.1134" });
      case "update": return post ? fail(ONLY) : json({ current: "2026.11.25.1134", latest: "2026.11.25.1134", available: false });
      case "library": return real("library.json");
      case "rec": return real(`rec/${encodeURIComponent(p.get("key"))}.json`);
      case "groups":
        if (post) { groups = JSON.parse(opt.body); return json({ ok: true }); } // nur im Speicher dieser Seite
        return groups ? json(groups) : real("groups.json");
      default: return fail(ONLY); // Ordner wählen, Dateien vergleichen, Export, Video
    }
  };
})();
