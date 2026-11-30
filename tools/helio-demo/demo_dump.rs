//! Nur für die Portfolio-Demo (nicht im Helio-Repo): erfundene Health-Dateien mit Helios eigenem Import einlesen
//! und jede Ansicht als JSON ablegen. HELIO_DEMO_IN = Ordner mit JJJJ-MM-TT.jsonl (+ _sick.json), HELIO_DEMO_OUT = Zieldatei.
#[cfg(test)]
mod tests {
    use crate::{daily, forecast, health, load, longterm, normal, rhythm, signal};
    use rusqlite::{params, Connection};
    use serde_json::{json, Map, Value};
    use std::path::Path;

    #[test]
    #[ignore]
    fn dump() {
        let inp = std::env::var("HELIO_DEMO_IN").unwrap();
        let out = std::env::var("HELIO_DEMO_OUT").unwrap();
        let today = std::env::var("HELIO_DEMO_TODAY").unwrap();
        let mut c = Connection::open_in_memory().unwrap();
        health::migrate(&c).unwrap();
        let r = health::import_dir(&mut c, Path::new(&inp)).unwrap();
        let sick: Vec<String> = serde_json::from_str(&std::fs::read_to_string(Path::new(&inp).join("_sick.json")).unwrap()).unwrap();
        for d in &sick {
            c.execute("INSERT OR REPLACE INTO mark (day, kind) VALUES (?1, 'krank')", params![d]).unwrap();
        }
        let range = daily::range_of(&c).unwrap();
        let mut days = Map::new();
        if let Some((a, b)) = &range {
            let (a, b) = (daily::day_num(a).unwrap(), daily::day_num(b).unwrap());
            for z in a..=b {
                let d = daily::day_str(z);
                days.insert(d.clone(), serde_json::to_value(daily::day_of(&c, &d).unwrap()).unwrap());
            }
        }
        let mut status = serde_json::to_value(health::status_of(&c, Path::new(r"C:\Users\Demo\Documents\Notch\Health")).unwrap()).unwrap();
        status["exists"] = json!(true);
        let v: Value = json!({
            "today": today,
            "import": serde_json::to_value(&r).unwrap(),
            "status": status,
            "range": range,
            "marks": sick,
            "today_view": serde_json::to_value(normal::today_of(&c, &today).unwrap()).unwrap(),
            "load_view": serde_json::to_value(load::load_of(&c, &today).unwrap()).unwrap(),
            "rhythm_view": serde_json::to_value(rhythm::rhythm_of(&c, &today).unwrap()).unwrap(),
            "longterm_view": serde_json::to_value(longterm::longterm_of(&c, &today).unwrap()).unwrap(),
            "forecast_view": serde_json::to_value(forecast::forecasts(&c, &today).unwrap()).unwrap(),
            "signal": serde_json::to_value(signal::signal_of(&c, &today).unwrap()).unwrap(),
            "days": days,
        });
        std::fs::write(&out, serde_json::to_string(&v).unwrap()).unwrap();
        println!("{} Werte, Bereich {:?}", r.added, range);
    }
}
