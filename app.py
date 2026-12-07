import os
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
# Sett disse som miljøvariabler når siden legges ut på nett!
app.secret_key = os.environ.get("FITLIFE_SECRET", "bytt-til-noe-langt-og-tilfeldig")

# Admin-bruker som lages automatisk. BYTT PASSORDET!
ADMIN_EPOST = "admin@fitlife.no"
ADMIN_PASSORD = os.environ.get("FITLIFE_ADMIN_PASSORD", "admin12345")

DB_FIL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "treningsside.db")

NIVA_NAVN = {0: "Gratis", 1: "Basis", 2: "Premium"}
MUSKELGRUPPER = ["Bein", "Bryst", "Rygg", "Skuldre", "Armer", "Kjerne"]


# ---------- DATABASE ----------
def koble_til():
    db = sqlite3.connect(DB_FIL)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


PLANER = [
    # navn, pris per mnd, niva, beskrivelse, fordeler (en per linje)
    (
        "Basis", 199, 1,
        "For deg som vil komme i gang med et ordentlig opplegg.",
        "Alle gratisøvelser\nFlere øvelser med full veiledning\nTreningstips fra oss\nBrukerstøtte med svar fra admin",
    ),
    (
        "Premium", 349, 2,
        "Alt vi har, for deg som tar treningen på alvor.",
        "Alt i Basis\nAvanserte øvelser og variasjoner\nDetaljerte tips og vanlige feil\nPrioritert brukerstøtte",
    ),
]

OVELSER = [
    # navn, gruppe, vanskelighet, utstyr, beskrivelse, instruksjoner, tips, vanlige feil, min_niva
    (
        "Knebøy", "Bein", "Middels", "Stang og knebøyrack",
        "Kongen av beinøvelser. Trener lår, rumpe og kjernemuskulatur.",
        "Still stangen i brysthøyde og legg den på øvre rygg, ikke på nakken.\n"
        "Stå med føttene omtrent skulderbredde og tærne litt utover.\n"
        "Pust inn, stram magen og bøy i hofter og knær samtidig.\n"
        "Gå ned til lårene er parallelle med gulvet eller dypere.\n"
        "Press opp gjennom hele foten og pust ut på vei opp.",
        "Se rett frem eller litt ned, og hold brystet oppe.",
        "Knær som faller innover\nHælene løfter seg fra gulvet\nRunding i nedre rygg",
        0,
    ),
    (
        "Benkpress", "Bryst", "Middels", "Stang og benk",
        "Klassikeren for bryst, skuldre og triceps.",
        "Legg deg på benken med øynene under stangen.\n"
        "Grip stangen litt bredere enn skuldrene og trekk skulderbladene sammen.\n"
        "Løft stangen ut og hold den over brystet med strake armer.\n"
        "Senk kontrollert til stangen nesten tar brystet.\n"
        "Press stangen opp igjen og pust ut.",
        "Hold føttene i gulvet og rumpa i benken hele veien.",
        "Spretter stangen opp fra brystet\nAlbuene flyr rett ut til siden\nRumpa løfter seg fra benken",
        0,
    ),
    (
        "Markløft", "Rygg", "Vanskelig", "Stang og skiver",
        "Trener rygg, bein og store deler av kroppen.",
        "Still deg med stangen over midtfoten og føttene i hoftebredde.\n"
        "Bøy deg ned og grip stangen rett utenfor knærne.\n"
        "Senk hoftene, løft brystet og stram hele ryggen.\n"
        "Press gulvet fra deg og la stangen følge leggene opp.\n"
        "Stå helt opp med hoftene frem, og senk den kontrollert ned igjen.",
        "Tenk at du skyver gulvet bort i stedet for å dra stangen opp.",
        "Rund rygg\nStangen er for langt fra kroppen\nTrekker med armene i stedet for beina",
        0,
    ),
    (
        "Planke", "Kjerne", "Lett", "Ingen utstyr",
        "En enkel og effektiv øvelse for hele kjernemuskulaturen.",
        "Legg deg på magen og sett underarmene i gulvet med albuene under skuldrene.\n"
        "Løft kroppen opp på underarmer og tær.\n"
        "Hold kroppen i en rett linje fra hode til hæler.\n"
        "Stram magen og rumpa, og pust rolig.\n"
        "Hold i 20–60 sekunder og gjenta 3 ganger.",
        "Begynn med korte tider og bygg opp over tid.",
        "Rumpa peker opp i været\nNedre rygg henger ned\nHolder pusten",
        0,
    ),
    (
        "Armhevinger", "Bryst", "Lett", "Ingen utstyr",
        "Grunnøvelse for bryst, skuldre og triceps som kan gjøres hvor som helst.",
        "Sett hendene i gulvet litt bredere enn skuldrene.\n"
        "Strekk beina bakover så kroppen er en rett linje.\n"
        "Senk deg til brystet nesten er i gulvet.\n"
        "Press deg opp igjen til strake armer.\n"
        "Gjør 3 sett med så mange rene repetisjoner du klarer.",
        "For lett eller for tung? Gjør dem på kne eller med føttene på en benk.",
        "Hoftene synker\nAlbuene peker rett ut\nHalv bevegelse",
        0,
    ),
    (
        "Skulderpress", "Skuldre", "Middels", "Manualer",
        "Bygger sterke og brede skuldre.",
        "Sitt eller stå med en manual i hver hånd i skulderhøyde.\n"
        "Stram magen og hold håndleddene rette.\n"
        "Press manualene rett opp til armene er nesten strake.\n"
        "Senk kontrollert tilbake til skulderhøyde.\n"
        "Gjør 3 sett på 8–12 repetisjoner.",
        "Ikke len deg bakover, la magen jobbe.",
        "Overdreven svai i korsryggen\nFor tung vekt og rykk i bevegelsen\nAlbuene for langt bak kroppen",
        1,
    ),
    (
        "Stangroing", "Rygg", "Middels", "Stang og skiver",
        "Bygger tykk og sterk øvre og midtre rygg.",
        "Stå med føttene i hoftebredde og grip stangen litt bredere enn skuldrene.\n"
        "Bøy i hoftene til overkroppen er cirka 45 grader, med rett rygg.\n"
        "Trekk stangen mot nedre del av magen.\n"
        "Klem skulderbladene sammen øverst.\n"
        "Senk kontrollert og gjenta.",
        "Tenk at du drar albuene bakover, ikke stangen opp.",
        "Rykker med overkroppen\nRund rygg\nHalve repetisjoner",
        1,
    ),
    (
        "Utfall", "Bein", "Lett", "Manualer eller kroppsvekt",
        "Trener lår og rumpe, og gir god balanse og stabilitet.",
        "Stå oppreist med føttene i hoftebredde.\n"
        "Ta et langt steg frem og senk kroppen rett ned.\n"
        "Bakre kne går mot gulvet uten å lande.\n"
        "Press deg opp gjennom forreste hæl og gå tilbake.\n"
        "Gjør 10 repetisjoner per bein, 3 sett.",
        "Hold overkroppen rett og blikket frem.",
        "For kort steg\nForreste kne faller innover\nBalanserer med overkroppen",
        1,
    ),
    (
        "Bicepscurl", "Armer", "Lett", "Manualer",
        "Isolasjonsøvelse for biceps.",
        "Stå med en manual i hver hånd og håndflatene frem.\n"
        "Hold albuene inntil siden av kroppen.\n"
        "Bøy armene og løft manualene mot skuldrene.\n"
        "Klem biceps øverst, og senk sakte ned.\n"
        "Gjør 3 sett på 10–15 repetisjoner.",
        "Senk sakte, den negative fasen bygger muskler også.",
        "Svinger kroppen for å få opp vekten\nAlbuene flytter seg frem\nFor tung vekt",
        1,
    ),
    (
        "Frontknebøy", "Bein", "Vanskelig", "Stang og knebøyrack",
        "Knebøyvariant med fokus på fremside lår og en rak overkropp.",
        "Legg stangen foran på skuldrene og hold albuene høyt.\n"
        "Stå skulderbredde med tærne litt utover.\n"
        "Gå rett ned med brystet oppe og albuene frem.\n"
        "Gå så dypt du kan uten at ryggen runder seg.\n"
        "Press opp og hold albuene høyt hele veien.",
        "Dårlig albuehøyde? Jobb med mobilitet i skuldre og håndledd.",
        "Albuene faller ned\nRunder øvre rygg\nHælene løfter seg",
        2,
    ),
    (
        "Rumensk markløft", "Bein", "Middels", "Stang eller manualer",
        "Sterkt fokus på baksiden av lårene og rumpa.",
        "Stå med stangen i hendene foran lårene og knærne lett bøyd.\n"
        "Skyv hoftene bakover mens stangen glir nedover lårene.\n"
        "Stopp når du kjenner strekk bak i lårene, cirka under knærne.\n"
        "Hold ryggen rett hele tiden.\n"
        "Skyv hoftene frem og stå opp igjen.",
        "Tenk at du lukker en bildør med rumpa.",
        "Bøyer for mye i knærne\nRund rygg\nStangen vandrer langt fra beina",
        2,
    ),
    (
        "Hip thrust", "Bein", "Middels", "Stang og benk",
        "Den beste øvelsen for å bygge rumpemuskulatur.",
        "Sett øvre rygg mot en benk med stangen over hoftene.\n"
        "Plasser føttene i hoftebredde med knærne bøyd.\n"
        "Press hoftene opp til kroppen er rett fra skuldre til knær.\n"
        "Klem rumpa i toppen og hold et øyeblikk.\n"
        "Senk kontrollert og gjenta.",
        "Hold haken mot brystet så du ikke overstrekker nakken.",
        "Overstrekker korsryggen\nFøttene står for langt unna eller for nær\nIkke full hofteekstensjon",
        2,
    ),
    (
        "Hengende kneløft", "Kjerne", "Middels", "Chinsstang",
        "Avansert magøvelse som trener nedre del av magen og gripestyrke.",
        "Heng i en chinsstang med strake armer.\n"
        "Stram kjernen og unngå å svinge.\n"
        "Løft knærne opp mot brystet.\n"
        "Senk kontrollert ned igjen.\n"
        "Gjør 3 sett på 8–15 repetisjoner.",
        "Klarer du dette enkelt? Prøv strake bein.",
        "Svinger med kroppen\nBruker fart i stedet for mage\nSlipper stangen for tidlig",
        2,
    ),
]


def lag_tabeller():
    db = koble_til()
    db.execute("""
        CREATE TABLE IF NOT EXISTS brukere (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            navn TEXT NOT NULL,
            epost TEXT NOT NULL UNIQUE,
            passord TEXT NOT NULL,
            rolle TEXT NOT NULL DEFAULT 'bruker',
            opprettet TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS henvendelser (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bruker_id INTEGER NOT NULL,
            melding TEXT NOT NULL,
            svar TEXT,
            opprettet TEXT DEFAULT CURRENT_TIMESTAMP,
            besvart TEXT,
            FOREIGN KEY (bruker_id) REFERENCES brukere(id) ON DELETE CASCADE
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS planer (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            navn TEXT NOT NULL UNIQUE,
            pris INTEGER NOT NULL,
            niva INTEGER NOT NULL,
            beskrivelse TEXT NOT NULL,
            fordeler TEXT NOT NULL
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS medlemskap (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bruker_id INTEGER NOT NULL,
            plan_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'aktiv',
            startet TEXT DEFAULT CURRENT_TIMESTAMP,
            avsluttet TEXT,
            FOREIGN KEY (bruker_id) REFERENCES brukere(id) ON DELETE CASCADE,
            FOREIGN KEY (plan_id) REFERENCES planer(id)
        )
    """)
    # Maks ett aktivt medlemskap per bruker
    db.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS en_aktiv_per_bruker
        ON medlemskap(bruker_id) WHERE status = 'aktiv'
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS ovelser (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            navn TEXT NOT NULL,
            muskelgruppe TEXT NOT NULL,
            vanskelighet TEXT NOT NULL,
            utstyr TEXT NOT NULL,
            beskrivelse TEXT NOT NULL,
            instruksjoner TEXT NOT NULL,
            tips TEXT,
            feil TEXT,
            min_niva INTEGER NOT NULL DEFAULT 0
        )
    """)

    # Lag admin-bruker hvis den ikke finnes
    finnes = db.execute("SELECT id FROM brukere WHERE epost = ?", (ADMIN_EPOST,)).fetchone()
    if not finnes:
        db.execute(
            "INSERT INTO brukere (navn, epost, passord, rolle) VALUES (?, ?, ?, 'admin')",
            ("Admin", ADMIN_EPOST, generate_password_hash(ADMIN_PASSORD)),
        )

    # Fyll inn medlemskapsplaner og øvelser første gang
    if db.execute("SELECT COUNT(*) FROM planer").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO planer (navn, pris, niva, beskrivelse, fordeler) VALUES (?, ?, ?, ?, ?)",
            PLANER,
        )
    if db.execute("SELECT COUNT(*) FROM ovelser").fetchone()[0] == 0:
        db.executemany(
            """INSERT INTO ovelser
               (navn, muskelgruppe, vanskelighet, utstyr, beskrivelse,
                instruksjoner, tips, feil, min_niva)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            OVELSER,
        )
    db.commit()
    db.close()


lag_tabeller()


# ---------- HJELPEFUNKSJONER ----------
def aktivt_medlemskap(db, bruker_id):
    return db.execute(
        """SELECT m.id, m.startet, p.id AS plan_id, p.navn, p.pris, p.niva
           FROM medlemskap m JOIN planer p ON p.id = m.plan_id
           WHERE m.bruker_id = ? AND m.status = 'aktiv'""",
        (bruker_id,),
    ).fetchone()


def brukerens_niva(db):
    """0 = ikke medlem, 1 = Basis, 2 = Premium. Admin ser alt."""
    if session.get("rolle") == "admin":
        return 2
    if "bruker_id" not in session:
        return 0
    m = aktivt_medlemskap(db, session["bruker_id"])
    return m["niva"] if m else 0


@app.context_processor
def felles():
    return {"NIVA_NAVN": NIVA_NAVN}


# ---------- TILGANGSKONTROLL ----------
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "bruker_id" not in session:
            flash("Du må logge inn først.", "feil")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if session.get("rolle") != "admin":
            return "Ingen tilgang. Kun for administratorer.", 403
        return f(*args, **kwargs)
    return wrapper


# ---------- SIDER ----------
@app.route("/")
def index():
    db = koble_til()
    planer = db.execute("SELECT * FROM planer ORDER BY niva").fetchall()
    utvalgte = db.execute(
        "SELECT * FROM ovelser WHERE min_niva = 0 ORDER BY id LIMIT 3"
    ).fetchall()
    antall_ovelser = db.execute("SELECT COUNT(*) FROM ovelser").fetchone()[0]
    antall_medlemmer = db.execute(
        "SELECT COUNT(*) FROM medlemskap WHERE status = 'aktiv'"
    ).fetchone()[0]
    db.close()
    return render_template(
        "index.html",
        planer=planer,
        utvalgte=utvalgte,
        antall_ovelser=antall_ovelser,
        antall_medlemmer=antall_medlemmer,
    )


@app.route("/registrer", methods=["GET", "POST"])
def registrer():
    if request.method == "POST":
        navn = request.form["navn"].strip()
        epost = request.form["epost"].strip().lower()
        passord = request.form["passord"]

        if len(passord) < 8:
            flash("Passordet må ha minst 8 tegn.", "feil")
        else:
            db = koble_til()
            try:
                db.execute(
                    "INSERT INTO brukere (navn, epost, passord) VALUES (?, ?, ?)",
                    (navn, epost, generate_password_hash(passord)),
                )
                db.commit()
                flash("Konto laget! Logg inn.", "ok")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("E-posten er allerede brukt.", "feil")
            finally:
                db.close()
    return render_template("registrer.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        epost = request.form["epost"].strip().lower()
        passord = request.form["passord"]

        db = koble_til()
        bruker = db.execute("SELECT * FROM brukere WHERE epost = ?", (epost,)).fetchone()
        db.close()

        if bruker and check_password_hash(bruker["passord"], passord):
            session.clear()
            session["bruker_id"] = bruker["id"]
            session["navn"] = bruker["navn"]
            session["rolle"] = bruker["rolle"]
            if bruker["rolle"] == "admin":
                return redirect(url_for("admin"))
            return redirect(url_for("min_side"))
        flash("Feil e-post eller passord.", "feil")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


# ---------- MEDLEMSKAP ----------
@app.route("/medlemskap")
def medlemskap():
    db = koble_til()
    planer = db.execute("SELECT * FROM planer ORDER BY niva").fetchall()
    aktivt = None
    if "bruker_id" in session:
        aktivt = aktivt_medlemskap(db, session["bruker_id"])
    db.close()
    return render_template("medlemskap.html", planer=planer, aktivt=aktivt)


@app.route("/medlemskap/velg/<int:plan_id>", methods=["POST"])
@login_required
def velg_medlemskap(plan_id):
    db = koble_til()
    plan = db.execute("SELECT * FROM planer WHERE id = ?", (plan_id,)).fetchone()
    if plan is None:
        db.close()
        abort(404)

    na = aktivt_medlemskap(db, session["bruker_id"])
    if na and na["plan_id"] == plan_id:
        flash(f"Du er allerede {plan['navn']}-medlem.", "feil")
    else:
        # Avslutt eventuelt gammelt medlemskap, start det nye
        db.execute(
            """UPDATE medlemskap SET status = 'avsluttet', avsluttet = CURRENT_TIMESTAMP
               WHERE bruker_id = ? AND status = 'aktiv'""",
            (session["bruker_id"],),
        )
        db.execute(
            "INSERT INTO medlemskap (bruker_id, plan_id) VALUES (?, ?)",
            (session["bruker_id"], plan_id),
        )
        db.commit()
        if na:
            flash(f"Medlemskapet ditt er byttet til {plan['navn']}!", "ok")
        else:
            flash(f"Velkommen som {plan['navn']}-medlem! 💪", "ok")
    db.close()
    return redirect(url_for("min_side"))


@app.route("/medlemskap/avslutt", methods=["POST"])
@login_required
def avslutt_medlemskap():
    db = koble_til()
    db.execute(
        """UPDATE medlemskap SET status = 'avsluttet', avsluttet = CURRENT_TIMESTAMP
           WHERE bruker_id = ? AND status = 'aktiv'""",
        (session["bruker_id"],),
    )
    db.commit()
    db.close()
    flash("Medlemskapet ditt er avsluttet.", "ok")
    return redirect(url_for("min_side"))


@app.route("/min-side")
@login_required
def min_side():
    db = koble_til()
    bruker = db.execute(
        "SELECT navn, epost, opprettet FROM brukere WHERE id = ?", (session["bruker_id"],)
    ).fetchone()
    aktivt = aktivt_medlemskap(db, session["bruker_id"])
    historikk = db.execute(
        """SELECT m.startet, m.avsluttet, m.status, p.navn
           FROM medlemskap m JOIN planer p ON p.id = m.plan_id
           WHERE m.bruker_id = ? ORDER BY m.startet DESC, m.id DESC""",
        (session["bruker_id"],),
    ).fetchall()
    niva = brukerens_niva(db)
    antall_tilgjengelig = db.execute(
        "SELECT COUNT(*) FROM ovelser WHERE min_niva <= ?", (niva,)
    ).fetchone()[0]
    antall_totalt = db.execute("SELECT COUNT(*) FROM ovelser").fetchone()[0]
    db.close()
    return render_template(
        "min_side.html",
        bruker=bruker,
        aktivt=aktivt,
        historikk=historikk,
        antall_tilgjengelig=antall_tilgjengelig,
        antall_totalt=antall_totalt,
    )


# ---------- ØVELSER ----------
@app.route("/ovelser")
def ovelser():
    gruppe = request.args.get("gruppe", "")
    db = koble_til()
    niva = brukerens_niva(db)
    if gruppe in MUSKELGRUPPER:
        liste = db.execute(
            "SELECT * FROM ovelser WHERE muskelgruppe = ? ORDER BY min_niva, navn", (gruppe,)
        ).fetchall()
    else:
        gruppe = ""
        liste = db.execute("SELECT * FROM ovelser ORDER BY min_niva, navn").fetchall()
    db.close()
    return render_template(
        "ovelser.html", ovelser=liste, gruppe=gruppe, grupper=MUSKELGRUPPER, niva=niva
    )


@app.route("/ovelser/<int:ovelse_id>")
def ovelse(ovelse_id):
    db = koble_til()
    o = db.execute("SELECT * FROM ovelser WHERE id = ?", (ovelse_id,)).fetchone()
    niva = brukerens_niva(db)
    db.close()
    if o is None:
        abort(404)
    laast = o["min_niva"] > niva
    return render_template("ovelse.html", o=o, laast=laast)


# ---------- BRUKERSTØTTE ----------
@app.route("/support", methods=["GET", "POST"])
@login_required
def support():
    db = koble_til()
    if request.method == "POST":
        melding = request.form["melding"].strip()
        if melding:
            db.execute(
                "INSERT INTO henvendelser (bruker_id, melding) VALUES (?, ?)",
                (session["bruker_id"], melding),
            )
            db.commit()
            db.close()
            flash("Meldingen din er sendt!", "ok")
            return redirect(url_for("support"))

    mine = db.execute(
        "SELECT * FROM henvendelser WHERE bruker_id = ? ORDER BY opprettet DESC",
        (session["bruker_id"],),
    ).fetchall()
    db.close()
    return render_template("support.html", henvendelser=mine)


# ---------- ADMIN ----------
@app.route("/admin", methods=["GET", "POST"])
@login_required
@admin_required
def admin():
    db = koble_til()

    if request.method == "POST":
        sak_id = int(request.form["id"])
        svar = request.form["svar"].strip()
        if svar:
            db.execute(
                "UPDATE henvendelser SET svar = ?, besvart = CURRENT_TIMESTAMP WHERE id = ?",
                (svar, sak_id),
            )
            db.commit()
            flash("Svar sendt!", "ok")
        db.close()
        return redirect(url_for("admin"))

    saker = db.execute("""
        SELECT h.id, h.melding, h.svar, h.opprettet, h.besvart, b.navn, b.epost
        FROM henvendelser h
        JOIN brukere b ON h.bruker_id = b.id
        ORDER BY (h.svar IS NOT NULL), h.opprettet DESC
    """).fetchall()

    ubesvarte = sum(1 for s in saker if s["svar"] is None)
    db.close()
    return render_template("admin.html", saker=saker, ubesvarte=ubesvarte)


@app.route("/admin/brukere")
@login_required
@admin_required
def admin_brukere():
    db = koble_til()
    brukere = db.execute("""
        SELECT b.id, b.navn, b.epost, b.rolle, b.opprettet,
               COUNT(h.id) AS antall_meldinger,
               (SELECT p.navn FROM medlemskap m JOIN planer p ON p.id = m.plan_id
                WHERE m.bruker_id = b.id AND m.status = 'aktiv') AS medlemskap
        FROM brukere b
        LEFT JOIN henvendelser h ON h.bruker_id = b.id
        GROUP BY b.id
        ORDER BY b.opprettet DESC
    """).fetchall()
    db.close()
    return render_template("admin_brukere.html", brukere=brukere)


@app.route("/admin/medlemmer")
@login_required
@admin_required
def admin_medlemmer():
    db = koble_til()
    medlemmer = db.execute("""
        SELECT b.navn, b.epost, p.navn AS plan, p.pris, m.startet
        FROM medlemskap m
        JOIN brukere b ON b.id = m.bruker_id
        JOIN planer p ON p.id = m.plan_id
        WHERE m.status = 'aktiv'
        ORDER BY m.startet DESC
    """).fetchall()
    sammendrag = db.execute("""
        SELECT p.navn, p.pris, COUNT(m.id) AS antall
        FROM planer p
        LEFT JOIN medlemskap m ON m.plan_id = p.id AND m.status = 'aktiv'
        GROUP BY p.id ORDER BY p.niva
    """).fetchall()
    db.close()
    maanedlig = sum(s["pris"] * s["antall"] for s in sammendrag)
    return render_template(
        "admin_medlemmer.html", medlemmer=medlemmer, sammendrag=sammendrag, maanedlig=maanedlig
    )


@app.route("/admin/ovelser", methods=["GET", "POST"])
@login_required
@admin_required
def admin_ovelser():
    db = koble_til()
    if request.method == "POST":
        felt = {k: request.form.get(k, "").strip() for k in
                ("navn", "muskelgruppe", "vanskelighet", "utstyr", "beskrivelse",
                 "instruksjoner", "tips", "feil")}
        try:
            min_niva = int(request.form.get("min_niva", "0"))
        except ValueError:
            min_niva = -1
        mangler = [k for k in ("navn", "beskrivelse", "instruksjoner", "utstyr") if not felt[k]]
        if (mangler or felt["muskelgruppe"] not in MUSKELGRUPPER
                or felt["vanskelighet"] not in ("Lett", "Middels", "Vanskelig")
                or min_niva not in (0, 1, 2)):
            flash("Fyll ut alle obligatoriske felt riktig.", "feil")
        else:
            db.execute(
                """INSERT INTO ovelser
                   (navn, muskelgruppe, vanskelighet, utstyr, beskrivelse,
                    instruksjoner, tips, feil, min_niva)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (felt["navn"], felt["muskelgruppe"], felt["vanskelighet"], felt["utstyr"],
                 felt["beskrivelse"], felt["instruksjoner"], felt["tips"], felt["feil"],
                 min_niva),
            )
            db.commit()
            flash("Øvelsen er lagt til!", "ok")
        db.close()
        return redirect(url_for("admin_ovelser"))

    liste = db.execute("SELECT * FROM ovelser ORDER BY muskelgruppe, navn").fetchall()
    db.close()
    return render_template("admin_ovelser.html", ovelser=liste, grupper=MUSKELGRUPPER)


@app.route("/admin/ovelser/<int:ovelse_id>/slett", methods=["POST"])
@login_required
@admin_required
def admin_slett_ovelse(ovelse_id):
    db = koble_til()
    db.execute("DELETE FROM ovelser WHERE id = ?", (ovelse_id,))
    db.commit()
    db.close()
    flash("Øvelsen er slettet.", "ok")
    return redirect(url_for("admin_ovelser"))


if __name__ == "__main__":
    app.run(debug=True)