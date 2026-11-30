#!/usr/bin/env python3
"""Browser-Tests für das Cockpit, ohne echtes Supabase.

Ein nachgebautes Supabase (tests/mock-supabase.js) ersetzt im Test die Bibliothek. Die Testdaten sind erfunden
und werden hier erzeugt. Optional kann ein Ordner mit echten Exportdaten übergeben werden (--echt <Ordner>); der Ordner
bleibt lokal und gehört nicht ins Repo.

Aufruf:  python3 tests/run_tests.py [--echt ORDNER]
Voraussetzung: Python-Paket playwright mit Chromium.
"""
import argparse, datetime as dt, functools, glob, http.server, json, os, subprocess, sys, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIL, PW = "test@example.invalid", "richtig-123"

# ---------- erfundene Testdaten ----------
def synthetic():
    today = dt.date.today()
    iso = lambda d: d.isoformat()
    dow = ["mo", "di", "mi", "do", "fr", "sa", "so"]
    ex = lambda i, n, g: {"collection": "exercises", "id": i, "data": {"name": n, "group": g, "desc": "", "timed": False}}
    sets = lambda kg, reps, n=3: [{"kg": kg, "reps": reps} for _ in range(n)]
    def plan(d, kind, name, exercises):
        return {"day": dow[d.weekday()], "kind": kind, "name": name, "exercises": exercises, "updatedAt": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")}
    bench = {"exerciseId": "bank", "name": "Bankdrücken", "sets": sets(60, 8), "timed": False}
    rows = [
        {"collection": "profile", "id": "main", "data": {"sex": "male", "age": 30, "height": 180, "goalWeight": 85, "goal": "build", "updatedAt": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")}},
        {"collection": "targets", "id": "main", "data": {"waterGoalMl": 3000}},
        ex("bank", "Bankdrücken", "Brust"), ex("rudern", "Rudern", "Rücken"), ex("kniebeuge", "Kniebeuge", "Beine"),
        {"collection": "days", "id": iso(today), "data": {"date": iso(today), "plan": dict(plan(today, "training", "Push", [bench]), source="preset", presetId="push"), "targets": {"kcal": 2500, "protein": 150, "carbs": 300, "fat": 80}, "waterMl": 500,
            "meals": [{"id": "m1", "name": "Haferflocken", "at": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"), "kcal": 400, "protein": 15, "carbs": 60, "fat": 8},
            # so legt die Datenbankfunktion log_meal einen Eintrag mit Zutaten an (siehe supabase/migrations/0003)
            {"id": "m9f78c1bdeb", "name": "Kartoffeln mit Hähnchen", "at": "2026-10-23T21:14:43.614Z", "kcal": 394, "protein": 39, "carbs": 50, "fat": 3.8,
             "ingredients": [{"id": "i45c2a0487", "name": "Kartoffeln, 300 g", "kcal": 230, "protein": 6, "carbs": 50, "fat": 0.3},
                             {"id": "ia9b0464f7", "name": "Hähnchen, 150 g", "kcal": 164, "protein": 33, "carbs": 0, "fat": 3.5}]}]}},
        {"collection": "days", "id": iso(today - dt.timedelta(days=1)), "data": {"date": iso(today - dt.timedelta(days=1)), "plan": plan(today - dt.timedelta(days=1), "rest", "Ruhetag", []), "waterMl": 1500, "weight": 82.5}},
        {"collection": "days", "id": iso(today + dt.timedelta(days=1)), "data": {"date": iso(today + dt.timedelta(days=1)), "plan": None}},
        {"collection": "wissen", "id": "vorlieben", "data": {"title": "Vorlieben & Alltag", "intro": "Test", "order": 1, "updatedAt": "2026-01-01T00:00:00.000Z", "items": [
            {"group": "Ernährung", "key": "ernaehrung.alltagsfaktor", "kind": "number", "label": "Alltagsfaktor", "step": 0.025, "value": 1.375},
            {"group": "Training", "key": "training.sport_fest", "kind": "table", "label": "Sport", "editRows": True, "value": [{"name": "Tennis", "tag": "do", "von": "16:00", "bis": "17:00", "sicher": "fest", "hinweis": ""}],
             "columns": [{"k": "name", "kind": "text", "label": "Sport"}, {"k": "tag", "kind": "select", "label": "Tag", "options": [["do", "Donnerstag"]]}, {"k": "von", "kind": "time", "label": "von"}, {"k": "bis", "kind": "time", "label": "bis"}, {"k": "sicher", "kind": "select", "label": "Sicherheit", "options": [["fest", "fest"]]}, {"k": "hinweis", "kind": "text", "label": "Hinweis"}]}]}},
        {"collection": "wissen", "id": "regeln", "data": {"title": "Regeln", "intro": "Test", "order": 2, "updatedAt": "2026-01-01T00:00:00.000Z", "items": [
            {"group": "Training: Wochenaufbau", "key": "training.aufteilung", "kind": "text", "label": "Aufteilung der Einheiten", "value": "Bei 3 Einheiten Ganzkörper."},
            {"group": "Training: Volumen und Intensität", "key": "training.muskelversagen", "kind": "list", "label": "Nähe zum Muskelversagen", "value": ["Meist 1 bis 3 Wiederholungen Reserve.", "Letzter Satz darf näher ans Versagen."]}]}},
        {"collection": "wissen", "id": "spaeter", "data": {"title": "Später prüfen", "intro": "Test", "order": 3, "count": "rows", "updatedAt": "2026-01-01T00:00:00.000Z", "items": [
            {"key": "spaeter.zu_pruefen", "group": "", "kind": "table", "columns": [{"k": "thema", "kind": "text", "label": "Thema"}, {"k": "seit", "kind": "date", "label": "Eingetragen am"}],
             "value": [{"thema": "Erster Punkt", "seit": "24.10.2026"}, {"thema": "Zweiter Punkt", "seit": "25.10.2026"}]}]}},
        {"collection": "ki", "id": "systemprompt", "data": {"title": "Claude-Anweisung", "updatedAt": "2026-01-01T00:00:00.000Z", "text": "Testanweisung: Lies zuerst wissen/datenmodell."}},
        {"collection": "wissen", "id": "datenmodell", "data": {"title": "Datenmodell", "intro": "Test", "order": 4, "layout": "model", "updatedAt": "2026-01-01T00:00:00.000Z", "items": [
            {"group": "Profil", "key": "profile.age", "kind": "model", "label": "Alter", "typ": "zahl", "pflicht": True}]}},
    ]
    return rows, iso(today)

def echt(ordner):
    rows = []
    for f in sorted(glob.glob(os.path.join(ordner, "*", "*.json"))):
        rows.append({"collection": os.path.basename(os.path.dirname(f)), "id": os.path.splitext(os.path.basename(f))[0], "data": json.load(open(f, encoding="utf-8"))})
    return rows, dt.date.today().isoformat()

# ---------- Mini-Testrahmen ----------
results = []
def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("  ok   " if ok else "  FEHLT ") + name + (("  -> " + str(detail)) if (detail and not ok) else ""))

def wait_until(page, js, timeout=8000):
    """Wartet, bis der JavaScript-Ausdruck wahr ist. Fragt per evaluate ab (wait_for_function nutzt eval, das die strenge CSP der Seite verbietet)."""
    waited = 0
    while not page.evaluate("() => " + js):
        if waited >= timeout:
            raise TimeoutError("Bedingung nicht erfüllt: " + js)
        page.wait_for_timeout(100); waited += 100

def serve():
    class Leise(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k):
            pass
    handler = functools.partial(Leise, directory=ROOT)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"

def run(rows, today, label, full):
    print(f"\n=== {label} ===")
    srv, base = serve()
    mock_js = open(os.path.join(ROOT, "tests", "mock-supabase.js"), encoding="utf-8").read()
    problems = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(timezone_id="Europe/Berlin", locale="de-DE", viewport={"width": 390, "height": 844})
        ctx.route("**/js/vendor/supabase.js*", lambda r: r.fulfill(body=mock_js, content_type="application/javascript"))
        ctx.route(lambda u: not u.startswith(base) and not u.startswith("data:") and not u.startswith("blob:"), lambda r: r.abort())
        ctx.add_init_script("window.__FIXTURE__ = " + json.dumps(rows) + ";")
        page = ctx.new_page()
        page.on("pageerror", lambda e: problems.append("pageerror: " + str(e)))
        page.on("console", lambda m: problems.append("console." + m.type + ": " + m.text) if m.type in ("error",) and "fonts.g" not in m.text and "ERR_FAILED" not in m.text else None)
        page.goto(base + "index.html")
        page.wait_for_selector("#gate-form:not([hidden])")

        # 1. Ohne Anmeldung kein Inhalt, nur die Anmeldung
        check("Anmeldeseite sichtbar", page.is_visible("#gate"))
        check("kein „Passwort vergessen“ und keine Registrierung auf der Anmeldeseite", not any(w in page.inner_text("#gate").lower() for w in ("vergessen", "registr", "konto erstellen")))
        check("ohne Anmeldung keine Daten im Dokument", "Haferflocken" not in page.inner_text("body") and "Bankdrücken" not in page.inner_text("body"))
        page.fill("#gate-email", MAIL); page.fill("#gate-pw", "falsch"); page.click("#gate-submit")
        wait_until(page, "document.getElementById('gate-msg').textContent.length>0")
        check("falsches Passwort wird abgewiesen", "stimmt nicht" in page.inner_text("#gate-msg") and page.is_visible("#gate"), page.inner_text("#gate-msg"))
        check("nach Fehlversuch bleiben Daten unsichtbar", "Haferflocken" not in page.inner_text("body"))
        page.fill("#gate-pw", PW); page.click("#gate-submit")
        page.wait_for_selector("#gate", state="hidden")
        wait_until(page, "document.querySelector('#view .empty')===null || !/Lade deine Daten/.test(document.querySelector('#view').innerText)")
        check("nach Anmeldung verschwindet die Anmeldung", not page.is_visible("#gate"))

        # 2. Alle Reiter zeichnen ohne Fehler
        for tab, name in (("overview", "Übersicht"), ("training", "Training"), ("nutrition", "Ernährung"), ("body", "Wissen")):
            page.click(f'#nav button[data-tab="{tab}"]'); page.wait_for_timeout(250)
            txt = page.inner_text("#view")
            check(f"Reiter {name} zeichnet Inhalt", len(txt) > 40 and "Lade deine Daten" not in txt and "Keine Verbindung" not in txt, txt[:120])
        # 2b. Plan: keine Vorlagen mehr; ein alter Eintrag mit source "preset" ist ganz normal änderbar
        page.click('#nav button[data-tab="training"]')
        page.locator("#view .seg button", has_text="Plan").first.click(); page.wait_for_timeout(250)
        ptxt = page.inner_text("#view")
        check("Plan zeigt keine Vorlagen", "vorlage" not in ptxt.lower() and "preset" not in ptxt.lower() and page.locator("#presets-card").count() == 0, ptxt[:200])
        check("Plan: alter Vorlagen-Eintrag ist nicht gesperrt (Übungen bearbeitbar)", page.locator('#view [data-bind="pe-set"]').count() > 0 and not page.locator("#pe-name").is_disabled())
        check("Plan: keine Auswahl „Gilt für“ (nur diese Woche / wiederholen) mehr", not any(w in ptxt for w in ("Gilt für", "Nur diese Woche", "Wiederholen", "Wochen")) and page.locator('[data-act="plan-scope"],[data-act="rep-inc"],#rep-n').count() == 0, ptxt[:300])
        none_before = page.locator("#view .daychips .dc.none").count()
        page.fill("#pe-name", "Push neu"); page.wait_for_timeout(100)
        page.locator('#view [data-act="plan-save"]').click(); page.wait_for_timeout(300)
        check("Plan: Speichern wirkt nur auf den gewählten Tag (andere Tage unverändert)", page.locator("#view .daychips .dc.none").count() == none_before and page.locator("#view .daychips .dc", has_text="Push neu").count() == 1)
        check("Plan: Speichern ohne Vorlage klappt", "Push neu" in page.inner_text("#view"))
        # 2b2. Aufwärmsatz: kein Erklärtext mehr in Plan und Einheiten, die Zeile zeigt weiter „AW“
        page.locator('#view [data-act="pe-warm-add"]').first.click(); page.wait_for_timeout(200)
        check("Plan: Aufwärmsatz zeigt „AW“, aber keinen Erklärtext", page.locator("#view .sn.aw").count() > 0 and "Aufwärmsatz. Im Training" not in page.inner_text("#view") and page.locator(".awnote").count() == 0)
        page.locator('#view [data-act="plan-save"]').click(); page.wait_for_timeout(300)
        page.locator("#view .seg button", has_text="Einheiten").first.click(); page.wait_for_timeout(300)
        page.locator("#view .exh").first.click(); page.wait_for_timeout(300)
        check("Einheiten: Aufwärmsatz zeigt „AW“, aber keinen Erklärtext", page.locator("#view .sn.aw").count() > 0 and "AW = Aufwärmsatz" not in page.inner_text("#view") and page.locator(".awnote").count() == 0)
        page.locator("#view .seg button", has_text="Plan").first.click(); page.wait_for_timeout(300)
        page.locator('#view [data-act="pe-set-rm"]').first.click(); page.wait_for_timeout(200)
        page.locator('#view [data-act="plan-save"]').click(); page.wait_for_timeout(300)
        # 2b3. Ernährung: kein Einheiten-Hinweis mehr über der Liste
        page.click('#nav button[data-tab="nutrition"]'); page.wait_for_timeout(250)
        check("Ernährung: Hinweis „Alle Angaben in Gramm“ ist weg, die Einträge bleiben", "Alle Angaben in Gramm" not in page.inner_text("#view") and page.locator(".gram-hint").count() == 0 and "Haferflocken" in page.inner_text("#view"))
        page.click('#nav button[data-tab="training"]'); page.wait_for_timeout(200)
        # 2c. Plan: Reihenfolge der Übungen per Griff (Tastatur und Ziehen), wie in Einheiten
        names = lambda: page.evaluate("[...document.querySelectorAll('#pe-list .pex select')].map(s=>s.selectedOptions[0].textContent)")
        check("Plan: mit einer Übung gibt es keinen Griff", page.locator("#pe-list .exdrag").count() == 0 and page.locator('[data-act="pe-up"],[data-act="pe-down"]').count() == 0)
        page.locator('[data-act="pe-ex-add"]').click(); page.wait_for_timeout(200)
        check("Plan: jede Übung hat einen Griff, die ▲/▼-Knöpfe sind weg", page.locator("#pe-list .exdrag").count() == 2 and page.locator('[data-act="pe-up"],[data-act="pe-down"]').count() == 0, str(names()))
        first = names()
        page.locator("#pe-list .exdrag").first.focus(); page.keyboard.press("ArrowDown"); page.wait_for_timeout(300)
        check("Plan: Pfeil runter am Griff verschiebt die Übung", names() == first[::-1], str(names()))
        check("Plan: Fokus bleibt auf dem Griff", page.evaluate("document.activeElement.classList.contains('exdrag') && document.activeElement.dataset.drag==='1'"))
        h = page.locator("#pe-list .exdrag").nth(1).bounding_box(); t = page.locator("#pe-list .pex").first.bounding_box()
        page.mouse.move(h["x"] + h["width"] / 2, h["y"] + h["height"] / 2); page.mouse.down()
        page.mouse.move(h["x"] + h["width"] / 2, t["y"] + 4, steps=8)
        check("Plan: beim Ziehen werden die Karten kompakt", page.evaluate("document.querySelector('#pe-list').classList.contains('sorting')") and not page.locator("#pe-list .pex .pe-sets").first.is_visible())
        page.mouse.up(); page.wait_for_timeout(300)
        check("Plan: Ziehen am Griff stellt die Reihenfolge um", names() == first, str(names()))
        page.locator("#pe-list .exdrag").first.focus(); page.keyboard.press("ArrowDown"); page.wait_for_timeout(300)
        page.locator('#view [data-act="plan-save"]').click(); page.wait_for_timeout(300)
        page.locator("#view .seg button", has_text="Einheiten").first.click(); page.wait_for_timeout(300)
        order = page.evaluate("[...document.querySelectorAll('#exc-list .exc .h3')].map(e=>e.textContent)")
        check("Einheiten folgt der im Plan gespeicherten Reihenfolge", order == first[::-1], str(order))
        page.locator("#view .seg button", has_text="Plan").first.click(); page.wait_for_timeout(300)
        page.locator('#pe-list [data-act="pe-ex-rm"]').first.click(); page.wait_for_timeout(200)
        page.locator('#view [data-act="plan-save"]').click(); page.wait_for_timeout(300)
        page.locator("#view .seg button", has_text="Einheiten").first.click(); page.wait_for_timeout(200)
        if full:
            for sub in ("Heute", "Plan", "Übungen"):
                page.click('#nav button[data-tab="training"]')
                loc = page.locator("#view button", has_text=sub).first
                if loc.count():
                    loc.click(); page.wait_for_timeout(200)
                    check(f"Training/{sub} zeichnet ohne Fehler", len(page.inner_text("#view")) > 40)

        # 2b. Ein von log_meal angelegter Eintrag mit Zutaten wird in der Ernährung richtig gezeigt
        if not full:
            page.click('#nav button[data-tab="nutrition"]'); page.wait_for_timeout(300)
            check("Ernährung zeigt den Eintrag mit Zutaten", "Kartoffeln mit Hähnchen" in page.inner_text("#view"))
            check("Ernährung rechnet die Tagessumme aus beiden Einträgen (794 kcal)", "794" in page.inner_text("#view"), page.inner_text("#view")[:300].replace("\n", " "))
            tg = page.locator('[data-act="meal-toggle"]').first
            if tg.count():
                tg.click(); page.wait_for_timeout(300)
            check("Zutaten lassen sich aufklappen", "Kartoffeln, 300 g" in page.inner_text("#view") and "Hähnchen, 150 g" in page.inner_text("#view"))
            # Mahlzeiten trägt Claude ein und ändert sie (Datenbankfunktionen). In der Seite gibt es kein Formular und nichts zum Bearbeiten, nur Löschen
            meal_ui = ("#meal-form, #meal-card, #meal-edit-form, [data-act^='meal-edit'], [data-act='meal-split'], "
                       "[data-act^='ing-'], [data-act^='mf-'], [data-form^='ing-']")
            def to_today():
                t = page.locator('[data-act="nut-today"]')
                if not t.is_disabled():
                    t.click(); page.wait_for_timeout(150)
            only_nf = "[...document.querySelectorAll('#view input, #view textarea, #view select')].every(e=>e.id==='nf-note')"
            for lbl, nav in (("heute", None), ("gestern", "nut-prev"), ("in der Zukunft", "nut-next")):
                if nav:
                    to_today()
                    page.locator(f'[data-act="{nav}"]').click(); page.wait_for_timeout(250)
                txt = page.inner_text("#view")
                check(f"Ernährung {lbl}: kein Formular und keine Knöpfe zum Eintragen oder Bearbeiten",
                      page.locator(meal_ui).count() == 0 and "Essen eintragen" not in txt and page.evaluate(only_nf), txt[:200].replace("\n", " "))
            to_today()
            before_meals = page.evaluate("(d)=>JSON.stringify((window.__MOCK_STORE__.get('days',d)||{}).meals||[])", today)
            page.locator('[data-act="meal-toggle"]').first.click(); page.wait_for_timeout(200)
            check("Auf- und Zuklappen schreibt nichts in die Datenbank",
                  page.evaluate("(d)=>JSON.stringify((window.__MOCK_STORE__.get('days',d)||{}).meals||[])", today) == before_meals)
            # Eine von Claude geänderte oder gelöschte Mahlzeit verschwindet live aus der Ansicht
            page.evaluate("(d)=>{const cur=window.__MOCK_STORE__.get('days',d);cur.meals=cur.meals.filter(m=>m.name!=='Haferflocken');window.__MOCK_STORE__.remoteUpsert('days',d,cur);}", today)
            page.wait_for_timeout(500)
            check("Von Claude gelöschte Mahlzeit verschwindet ohne Neuladen", "Haferflocken" not in page.inner_text("#view") and "Kartoffeln mit Hähnchen" in page.inner_text("#view"))
            # Löschen in der Seite: nur ganze Mahlzeiten, mit Rückfrage („Löschen?“), Zutaten haben keinen Löschknopf
            meals_now = lambda: page.evaluate("(d)=>((window.__MOCK_STORE__.get('days',d)||{}).meals||[]).map(m=>m.name)", today)
            check("Jede Mahlzeit hat genau einen Löschknopf, Zutaten keinen",
                  page.locator("#view tr.mrow [data-act='meal-del']").count() == page.locator("#view tr.mrow").count() == 1
                  and page.locator("#view tr.ing [data-act]").count() == 0)
            page.locator("#view [data-act='meal-del']").first.click(); page.wait_for_timeout(250)
            check("Erster Klick auf Löschen fragt nur nach", page.locator("#view [data-act='meal-del'].armed").count() == 1 and "Kartoffeln mit Hähnchen" in meals_now())
            page.locator("#view .kicker").first.click(); page.wait_for_timeout(250)
            check("Klick daneben bricht das Löschen ab", page.locator("#view [data-act='meal-del'].armed").count() == 0 and "Kartoffeln mit Hähnchen" in meals_now())
            page.locator("#view [data-act='meal-del']").first.click(); page.wait_for_timeout(200)
            page.locator("#view [data-act='meal-del']").first.click(); page.wait_for_timeout(600)
            check("Zweiter Klick löscht die Mahlzeit in der Datenbank", "Kartoffeln mit Hähnchen" not in meals_now() and "Kartoffeln mit Hähnchen" not in page.inner_text("#view"), meals_now())
            # Der Hinweis „Noch keine Nährwerte geplant“ ist an einem künftigen Tag so groß wie an einem vergangenen Tag ohne Plan
            pad = "(()=>{const e=document.getElementById('np-empty');if(!e)return null;const s=getComputedStyle(e);return s.paddingTop+'/'+s.paddingBottom;})()"
            page.locator('[data-act="nut-next"]').click(); page.wait_for_timeout(250)
            pad_future = page.evaluate(pad)
            page.locator('[data-act="nut-today"]').click(); page.wait_for_timeout(150)
            page.locator('[data-act="nut-prev"]').click(); page.wait_for_timeout(250)
            pad_past = page.evaluate(pad)
            page.locator('[data-act="nut-today"]').click(); page.wait_for_timeout(150)
            check("Hinweis ohne Nährwerte ist in der Zukunft so groß wie an anderen Tagen", pad_future is not None and pad_future == pad_past, f"{pad_future} vs {pad_past}")

        # 3. Schreiben: Wasser (days/<heute>)
        page.click('#nav button[data-tab="overview"]'); page.wait_for_timeout(200)
        before = page.evaluate("(d)=>{const x=window.__MOCK_STORE__.get('days',d);return x&&x.waterMl||0}", today)
        btn = page.locator('[data-act="wt-add"][data-n="b"]').first
        if btn.count():
            btn.click(); page.wait_for_timeout(600)
            after = page.evaluate("(d)=>{const x=window.__MOCK_STORE__.get('days',d);return x&&x.waterMl||0}", today)
            check("Wasser wird in der Datenbank gespeichert", after > before, f"{before} -> {after}")
        else:
            check("Wasser-Knopf gefunden", False)

        # 3b. Anmerkungen im Daily Check-in: eigener Schlüssel checkin.context (nicht checkin.note der Trainingsnotiz), Zusammenfassung zeigt sie
        if not full:
            txt_ctx = "Gestern gefeiert,\nspät ins Bett."
            check("Daily Check-in hat ein Feld für Anmerkungen", page.locator("#ci-ctx").count() == 1)
            page.fill("#ci-ctx", txt_ctx); page.wait_for_timeout(1300)
            got = page.evaluate("(d)=>{const x=window.__MOCK_STORE__.get('days',d);return x&&x.checkin?[x.checkin.context||null,x.checkin.note||null]:null}", today)
            check("Anmerkungen landen in checkin.context, checkin.note bleibt leer", got == [txt_ctx, None], got)
            page.locator('#ci-form [data-act="ci-set"][data-k="wellbeing"][data-v="4"]').click(); page.wait_for_timeout(500)
            check("Anmerkungen bleiben nach dem Neuzeichnen im Feld", page.input_value("#ci-ctx") == txt_ctx)
            page.click('[data-act="ci-confirm"]'); page.wait_for_timeout(800)
            summ = page.inner_text("#ci-sum")
            check("Zusammenfassung zeigt die Anmerkungen", "Anmerkungen" in summ and "Gestern gefeiert," in summ and "spät ins Bett." in summ, summ[:200].replace("\n", " "))
            page.click('[data-act="ci-edit"]'); page.wait_for_timeout(800)

        # 3c. Körperumfänge im Daily Check-in: days/<Datum>.measures in cm
        if not full:
            check("Daily Check-in hat 7 Umfangsfelder", page.locator("#ci-form [data-bind='ci-m']").count() == 7)
            page.fill("#ci-m-waist", "84,5"); page.fill("#ci-m-armL", "36"); page.fill("#ci-m-thighR", "58,2"); page.fill("#ci-m-armR", "5")
            page.locator("#ci-ctx").click(); page.wait_for_timeout(900)
            got = page.evaluate("(d)=>{const x=window.__MOCK_STORE__.get('days',d);return x&&x.measures||null}", today)
            check("Umfänge landen in measures (Komma ok, unplausibler Wert verworfen)", got == {"waist": 84.5, "armL": 36, "thighR": 58.2}, got)
            page.click('[data-act="ci-confirm"]'); page.wait_for_timeout(800)
            summ = page.inner_text("#ci-sum")
            check("Zusammenfassung zeigt die Umfänge", "Bauch" in summ and "84,5 cm" in summ and "Arm links" in summ and "Arm rechts" not in summ, summ[:300].replace("\n", " "))
            page.click('[data-act="ci-edit"]'); page.wait_for_timeout(800)

        # 4. Wissen ist nur lesbar, Datenmodell und Startgewicht werden nicht gezeigt
        if not full:
            page.click('#nav button[data-tab="body"]'); page.wait_for_timeout(250)
            check("Vorlieben und Regeln sind ein Block je Dokument und zu Beginn zugeklappt",
                  page.locator("#view details.wz").count() == 3 and page.locator("#view details.wz[open]").count() == 0)
            check("Titel mit &-Zeichen wird richtig gezeigt (Vorlieben & Alltag)", "Vorlieben & Alltag" in page.locator('#view details.wz[data-wz="vorlieben"] > summary').inner_text(), page.locator('#view details.wz[data-wz="vorlieben"] > summary').inner_text())
            check("Zugeklappt steht der Inhalt nicht auf der Seite", "Alltagsfaktor" not in page.inner_text("#view") and "Bei 3 Einheiten" not in page.inner_text("#view"))
            page.locator('#view details.wz[data-wz="regeln"] > summary').click(); page.wait_for_timeout(200)
            check("Ein Klick klappt den Block auf", page.locator('#view details.wz[data-wz="regeln"][open]').count() == 1 and "Bei 3 Einheiten Ganzkörper." in page.inner_text("#view"))
            page.click('#nav button[data-tab="nutrition"]'); page.wait_for_timeout(200)
            page.click('#nav button[data-tab="body"]'); page.wait_for_timeout(250)
            check("Aufgeklappter Block bleibt beim Reiterwechsel offen", page.locator('#view details.wz[data-wz="regeln"][open]').count() == 1)
            page.locator('#view details.wz[data-wz="regeln"] > summary').click(); page.wait_for_timeout(200)
            check("Ein zweiter Klick klappt ihn wieder zu", page.locator('#view details.wz[open]').count() == 0)
            page.evaluate("document.querySelectorAll('#view details.wz').forEach(d=>{d.open=true;})"); page.wait_for_timeout(200)
            txt = page.inner_text("#view")
            check("Wissen zeigt den Vorlieben-Wert", "Alltagsfaktor" in txt and "1,375" in txt, txt[:200].replace("\n", " "))
            check("Wissen zeigt den Regeltext", "Bei 3 Einheiten Ganzkörper." in txt)
            check("Gruppen werden in Hauptüberschrift und Untergruppe gegliedert",
                  page.locator('#view details.wz[data-wz="regeln"] .wz-mh').count() == 1 and page.locator('#view details.wz[data-wz="regeln"] .wz-subgrp').count() == 2
                  and "wochenaufbau" in txt.lower() and "volumen und intensität" in txt.lower() and "training: wochenaufbau" not in txt.lower(),
                  page.locator('#view details.wz[data-wz="regeln"]').inner_text()[:200].replace("\n", " "))
            sp = page.locator('#view details.wz[data-wz="spaeter"]')
            check("Später prüfen zählt die Zeilen (2 Einträge), nicht die Felder", "2 Einträge" in sp.locator("summary").inner_text(), sp.locator("summary").inner_text())
            check("Liste ohne Gruppe und Beschriftung hat keine Überschrift, Datum bleibt mit Punkten", sp.locator(".wz-mh, .wz-k").count() == 0 and "24.10.2026" in sp.inner_text(), sp.inner_text()[:200].replace("\n", " "))
            check("Listen werden als Aufzählung gezeigt", page.locator("#view .wz-list li").count() == 2 and "Meist 1 bis 3 Wiederholungen Reserve." in txt)
            check("Aktuelles Gewicht kommt aus dem Daily Check-in (82,5 kg)", "Aktuelles Gewicht" in txt and "82,5" in txt and "80" not in page.locator("#view .wz-item", has_text="Aktuelles Gewicht").first.inner_text(), txt[:300].replace("\n", " "))
            check("Wissen hat keine Eingabefelder und keinen Speichern-Knopf", page.locator("#view input, #view textarea, #view select, #view [data-act^='wz-'], #view [data-act^='pf-']").count() == 0)
            check("Datenmodell wird nicht angezeigt", "Datenmodell" not in txt)
            check("Startgewicht gibt es nicht mehr", "Startgewicht" not in txt)
            check("Deine Daten werden nur angezeigt (Alter 30, Ziel Muskelaufbau)", "Alter" in txt and "30" in txt and "Muskelaufbau" in txt and "Trainingsvorlieben" not in txt, txt[:300].replace("\n", " "))

        # 4b. Die Claude-Anweisung (ki/systemprompt) wird in der Oberfläche nicht mehr angezeigt
        if not full:
            check("Kopfzeile hat keinen Claude-Knopf und kein Anweisungs-Fenster", page.locator("#btn-claude, #claude-dlg").count() == 0)
            check("Der Text der Anweisung steht nirgends auf der Seite", "Lies zuerst wissen/datenmodell" not in page.content())

        # 5. Änderung von einem anderen Gerät (Realtime) erscheint
        page.click('#nav button[data-tab="overview"]'); page.wait_for_timeout(200)
        marker = 1234
        page.evaluate("""([d,m])=>{const cur=window.__MOCK_STORE__.get('days',d)||{date:d};cur.waterMl=m;window.__MOCK_STORE__.remoteUpsert('days',d,cur);}""", [today, marker])
        page.wait_for_timeout(600)
        check("Änderung eines anderen Geräts erscheint live", "1.234" in page.inner_text("#view") or "1234" in page.inner_text("#view") or "1,2" in page.inner_text("#view"), page.inner_text("#view")[:200].replace("\n", " "))

        # Bis hierher darf die Konsole keine Fehler enthalten
        check("bisher keine Fehler in der Konsole (CSP, Skript)", not problems, "; ".join(problems[:4]))
        problems.clear()

        # 6. Fehler beim Speichern zeigt Hinweis, Seite bleibt benutzbar (die Störung ist gewollt)
        page.evaluate("window.__MOCK_STORE__.failNext={code:'42501',message:'permission denied'}")
        if btn.count():
            btn.click(); page.wait_for_timeout(500)
            check("Fehler beim Speichern zeigt Hinweis", page.is_visible("#toast") and "nicht" in page.inner_text("#toast").lower(), page.inner_text("#toast"))
            check("Seite bleibt nach Fehler benutzbar", len(page.inner_text("#view")) > 40)
        problems[:] = [x for x in problems if "permission denied" not in x]

        # 7. Es gibt keinen Backup-Knopf mehr (die Sicherung läuft nicht über die Seite)
        check("Kopfzeile hat keinen Backup-Knopf mehr", page.locator("#btn-export, [aria-label*='Backup'], [title*='Backup']").count() == 0)
        check("Kopfzeile hat noch Darstellung und Abmelden", all(page.locator(s).count() == 1 for s in ("#btn-theme", "#btn-logout")))
        check("Alle Knöpfe der Kopfzeile zeigen ein Symbol", page.evaluate("[...document.querySelectorAll('.tools button')].every(b=>b.querySelector('svg'))"))

        # 8. Sitzung bleibt nach Neuladen, Abmelden sperrt wieder
        page.reload(); page.wait_for_selector("#gate", state="hidden", timeout=8000)
        check("nach Neuladen bleibt die Sitzung", not page.is_visible("#gate"))
        page.click("#btn-logout"); page.wait_for_selector("#confirm-ok", state="visible"); page.click("#confirm-ok")
        page.wait_for_selector("#gate-form:not([hidden])", timeout=8000)
        check("nach Abmelden erscheint wieder die Anmeldung", page.is_visible("#gate"))
        check("nach Abmelden keine Daten sichtbar", "Haferflocken" not in page.inner_text("body"))

        # 9. Kein Hinweis auf verbotene Quellen
        check("danach keine unerwarteten Fehler (CSP, Skript)", not problems, "; ".join(problems[:4]))
        b.close()
    srv.shutdown()

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--echt")
    a = ap.parse_args()
    # Versionsstempel in index.html müssen zu den Dateien passen (sonst mischt der Browser nach einem Update alt und neu)
    print("\n=== Versionsstempel ===")
    st = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "stempel.py"), "--pruefen"], capture_output=True, text=True)
    check("Versionsstempel in index.html sind aktuell (sonst: python3 tools/stempel.py)", st.returncode == 0, st.stdout.strip())
    rows, today = synthetic()
    run(rows, today, "erfundene Testdaten", full=False)
    if a.echt:
        rows, today = echt(a.echt)
        run(rows, today, "echte Daten (lokal)", full=True)
    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)} von {len(results)} Prüfungen bestanden")
    sys.exit(1 if bad else 0)
