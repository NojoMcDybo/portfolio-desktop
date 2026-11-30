# Helio-Demo: erfundene Daten, echte Auswertung

`shim/helio-demo.json` enthält die Ansichten der Health-Seiten (Heute, Schlaf, Körper, Training, Verlauf, Tage).
Sie sind von Helios eigener Rust-Auswertung aus erfundenen Apple-Health-Werten gerechnet. Es sind keine echten Gesundheitsdaten.

1. `gen.py` schreibt die Werte einer ausgedachten Person im Tagesdatei-Format der Notch (`notch/docs/health-export.md`).
   Dazu gehören 400 Tage Schlaf, Puls, HRV, Schritte, Training, Waage und Essen sowie zwei erfundene Infekte für die Frühzeichen.
   Der Seed ist fest, jeder Lauf ergibt dieselben Werte.
2. `demo_dump.rs` kommt als Test in eine Kopie von Helio (Tag, nicht der Arbeitsordner).
   Er liest die Dateien mit `health::import_dir`, markiert die Infekttage und schreibt jede Ansicht als JSON.

```bash
S=<Scratch-Ordner>
python tools/helio-demo/gen.py "$S/health" 2026-11-30 400
git -C D:/Dev/helio archive v0.15.0 | tar -x -C "$S/src"
cp tools/helio-demo/demo_dump.rs "$S/src/src-tauri/src/" && sed -i 's/^mod daily;/mod daily;\nmod demo_dump;/' "$S/src/src-tauri/src/lib.rs"
cd "$S/src/src-tauri" && HELIO_DEMO_IN="$S/health" HELIO_DEMO_OUT=<portfolio>/shim/helio-demo.json HELIO_DEMO_TODAY=2026-11-30 \
  cargo test --lib demo_dump -- --ignored --nocapture
```

Der Demo-Tag (`2026-11-30`) steht auch in `shim/app-helio.js` (`DEMO_TODAY`). Die Seite verschiebt ihre Uhr um ganze Tage,
damit „heute“ der Demo-Tag ist. Den Live-Puls des Bands rechnet die Attrappe selbst.
