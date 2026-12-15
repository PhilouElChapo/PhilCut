"""1.4.143 — outils son de la liste du 14/12 (brique commune PhilCut / PhilMusic, sans interface).

- Son de test : ton pur, carré, dent de scie, balayage de fréquences, bruit blanc / rose / brun, bip de censure.
- Contraste voix / fond (comme « Contraste » d'Audacity) : écart de niveau entre la voix et le fond ; 20 dB ou plus,
  la voix se comprend bien (règle d'accessibilité WCAG).
- Repères nommés posés sur le son (étiquettes), gardés à côté du fichier, exportés / importés au format d'Audacity.
- Suites d'actions : les retouches « sur tout le son » gardées sous un nom, rejouées sur un autre son ou sur un lot.
"""
import json
import os

import numpy as np

from .langue import _

TAUX = 48000

GENRES = (("sinus", _("Ton pur (sinus)")), ("carre", _("Carré")), ("scie", _("Dent de scie")),
          ("balayage", _("Balayage de fréquences (20 Hz → 20 kHz)")), ("blanc", _("Bruit blanc")), ("rose", _("Bruit rose")),
          ("brun", _("Bruit brun")), ("bip", _("Bip de censure (1 kHz)")), ("silence", _("Silence")))


# ------------------------------------------------------------------ son de test
def generer(genre, duree=3.0, freq=440.0, niveau_db=-12.0, taux=TAUX, graine=None):
    """Le son de test (mono, float32, crête au niveau voulu), avec 5 ms de fondu pour éviter les clics."""
    n = max(1, int(round(float(duree) * taux)))
    t = np.arange(n, dtype=np.float64) / taux
    rng = np.random.default_rng(graine)
    f = float(freq)
    if genre == "sinus":
        y = np.sin(2 * np.pi * f * t)
    elif genre == "bip":
        y = np.sin(2 * np.pi * 1000.0 * t)
    elif genre == "carre":
        y = np.sign(np.sin(2 * np.pi * f * t))
    elif genre == "scie":
        y = 2 * ((f * t) % 1.0) - 1
    elif genre == "balayage":                  # balayage logarithmique : chaque octave dure autant
        f0, f1 = 20.0, min(20000.0, taux / 2.2)
        k = np.log(f1 / f0)
        y = np.sin(2 * np.pi * f0 * duree / k * (np.exp(t / duree * k) - 1))
    elif genre in ("blanc", "rose", "brun"):
        b = rng.standard_normal(n)
        if genre != "blanc":
            F = np.fft.rfft(b)
            fr = np.fft.rfftfreq(n, 1.0 / taux)
            fr[0] = fr[1] if n > 1 else 1.0
            F /= np.sqrt(fr) if genre == "rose" else fr
            b = np.fft.irfft(F, n)
        y = b
    elif genre == "silence":
        return np.zeros(n, np.float32)
    else:
        raise ValueError(genre)
    y = y / (np.max(np.abs(y)) + 1e-12) * 10 ** (float(niveau_db) / 20)
    r = min(n // 2, int(0.005 * taux))
    if r:
        rampe = np.linspace(0, 1, r)
        y[:r] *= rampe
        y[-r:] *= rampe[::-1]
    return y.astype(np.float32)


def ecrire_test(sortie, genre, duree=3.0, freq=440.0, niveau_db=-12.0):
    from .atelier_son import ecrire_wav
    y = generer(genre, duree, freq, niveau_db)
    ecrire_wav(np.stack([y, y], axis=1), sortie, TAUX)
    return sortie


def nom_test(genre, freq, duree):
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "sons_de_test")
    os.makedirs(d, exist_ok=True)
    f = "" if genre in ("blanc", "rose", "brun", "balayage", "bip", "silence") else f"_{int(round(freq))}Hz"
    return os.path.join(d, f"test_{genre}{f}_{str(round(duree, 1)).replace('.', ',')}s.wav")


# ------------------------------------------------------------------ contraste voix / fond
SEUIL_CONTRASTE = 20.0


def _rms_db(y):
    return float(20 * np.log10(np.sqrt(np.mean(np.square(y, dtype=np.float64))) + 1e-9))


def contraste(fichier, voix=None, fond=None, taux=16000):
    """{"voix": dB, "fond": dB, "ecart": dB, "ok": bool, "auto": bool}. `voix` et `fond` : (début, fin) en secondes.
    Sans passages donnés : les trames les plus fortes (où l'on parle) contre les plus faibles (le fond entre les phrases)."""
    from .atelier_son import lire_tableau
    y = lire_tableau(fichier, taux)
    y = y.mean(axis=1) if y.ndim == 2 else y

    def part(ab):
        a, b = ab
        return y[int(max(0, a) * taux):int(max(a, b) * taux)]
    if voix and fond:
        dv, df, auto = _rms_db(part(voix)), _rms_db(part(fond)), False
    else:
        trame = int(0.05 * taux)
        nb = len(y) // trame
        if nb < 10:
            raise ValueError(_("Le son est trop court pour mesurer le contraste (au moins une demi-seconde)."))
        e = np.sqrt(np.mean(np.square(y[:nb * trame].reshape(nb, trame), dtype=np.float64), axis=1)) + 1e-9
        db = 20 * np.log10(e)
        if voix:                               # la voix donnée, le fond = le quart le plus calme du reste
            dv = _rms_db(part(voix))
            a, b = int(voix[0] / 0.05), int(voix[1] / 0.05)
            reste = np.concatenate([db[:a], db[b:]]) if (a > 0 or b < nb) else db
            df = float(np.mean(np.sort(reste)[:max(1, len(reste) // 4)]))
        else:
            dv = float(np.mean(np.sort(db)[-max(1, nb // 4):]))
            df = float(np.mean(np.sort(db)[:max(1, nb // 10)]))
        auto = True
    ecart = dv - df
    return {"voix": round(dv, 1), "fond": round(df, 1), "ecart": round(ecart, 1), "ok": ecart >= SEUIL_CONTRASTE, "auto": auto}


def conseil_contraste(r):
    if r["ok"]:
        return _("La voix ressort bien du fond ({e} dB d'écart, 20 dB conseillés).", e=r["ecart"])
    if r["ecart"] >= 12:
        return _("Voix un peu juste : {e} dB d'écart (20 conseillés). Baissez la musique sous la voix (« Baisser automatiquement "
                 "la musique sous la voix ») ou « Voix plus claire et présente (studio) » (Nettoyer).", e=r["ecart"])
    return _("La voix se perd dans le fond : {e} dB d'écart seulement (20 conseillés). Réduisez le bruit, séparez la voix "
             "(« Séparer voix, musique et bruits ») ou baissez nettement le fond.", e=r["ecart"])


# ------------------------------------------------------------------ repères nommés
def fichier_reperes(source):
    return source + ".reperes.json"


def lire_reperes(source):
    try:
        with open(fichier_reperes(source), encoding="utf-8") as f:
            d = json.load(f)
        return sorted(({"t": float(x["t"]), "fin": float(x.get("fin", x["t"])), "nom": str(x.get("nom", ""))} for x in d),
                      key=lambda x: x["t"])
    except (OSError, ValueError, KeyError, TypeError):
        return []


def ecrire_reperes(source, reperes):
    ch = fichier_reperes(source)
    try:
        with open(ch, "w", encoding="utf-8") as f:
            json.dump(sorted(reperes, key=lambda x: x["t"]), f, ensure_ascii=False, indent=1)
    except OSError:              # source sur un disque en lecture seule : repères gardés dans les données de PhilCut
        from .config import dossier_donnees
        import hashlib
        ch = os.path.join(dossier_donnees(), "reperes", hashlib.sha1(source.encode()).hexdigest()[:16] + ".json")
        os.makedirs(os.path.dirname(ch), exist_ok=True)
        with open(ch, "w", encoding="utf-8") as f:
            json.dump(sorted(reperes, key=lambda x: x["t"]), f, ensure_ascii=False, indent=1)
    return ch


def exporter_audacity(reperes, chemin):
    """Fichier d'étiquettes d'Audacity : « début<TAB>fin<TAB>nom » par ligne."""
    with open(chemin, "w", encoding="utf-8") as f:
        for r in sorted(reperes, key=lambda x: x["t"]):
            f.write(f"{r['t']:.6f}\t{r.get('fin', r['t']):.6f}\t{r.get('nom', '')}\n")
    return chemin


def importer_audacity(chemin):
    out = []
    with open(chemin, encoding="utf-8", errors="replace") as f:
        for ligne in f:
            p = ligne.rstrip("\n").split("\t")
            if len(p) >= 2 and not ligne.startswith("\\"):        # « \ » : lignes de fréquences d'Audacity, ignorées
                try:
                    out.append({"t": float(p[0].replace(",", ".")), "fin": float(p[1].replace(",", ".")),
                                "nom": p[2] if len(p) > 2 else ""})
                except ValueError:
                    continue
    return sorted(out, key=lambda x: x["t"])


# ------------------------------------------------------------------ suites d'actions
def globales(retouches):
    """Les retouches qui ne dépendent pas d'un passage (rejouables sur un autre son)."""
    return [dict(x) for x in retouches if "a" not in x and "t" not in x and x.get("op") not in ("couper", "coller", "silence", "courbe")]


def fichier_actions():
    from .config import dossier_donnees
    return os.path.join(dossier_donnees(), "actions_son.json")


def actions(chemin=None):
    try:
        with open(chemin or fichier_actions(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def garder_action(nom, retouches, chemin=None):
    d = actions(chemin)
    d[nom] = globales(retouches)
    ch = chemin or fichier_actions()
    os.makedirs(os.path.dirname(ch) or ".", exist_ok=True)
    with open(ch, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    return d[nom]


def oublier_action(nom, chemin=None):
    d = actions(chemin)
    d.pop(nom, None)
    with open(chemin or fichier_actions(), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def appliquer_action(retouches, suite):
    """La suite ajoutée aux retouches (les réglages uniques, comme l'égaliseur, remplacent ceux déjà là)."""
    from . import atelier_son as S
    r = list(retouches)
    for x in suite:
        x = dict(x)
        op = x.pop("op")
        r = S.ajouter(r, op, **x)
    return r


def jouer_lots(fichiers, dossier, suite, ext=".wav", progression=None, arret=lambda: False):
    """La suite rendue sur chaque son ; copies dans `dossier`, originaux jamais touchés. Renvoie (faits, [(fichier, erreur)])."""
    from . import atelier_son as S
    os.makedirs(dossier, exist_ok=True)
    faits, rates = [], []
    for i, f in enumerate(fichiers):
        if arret():
            break
        try:
            base = os.path.splitext(os.path.basename(f))[0]
            sortie, k = os.path.join(dossier, base + ext), 1
            while os.path.exists(sortie):
                k += 1
                sortie = os.path.join(dossier, f"{base} ({k}){ext}")
            faits.append(S.rendre(f, appliquer_action([], suite), sortie, garder_liste=False))
        except Exception as e:        # noqa: BLE001 — un son illisible n'arrête pas la série
            rates.append((f, str(e)))
        if progression:
            progression((i + 1) / max(1, len(fichiers)))
    return faits, rates
