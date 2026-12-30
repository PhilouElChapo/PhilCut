"""1.4.233 (Philippe, 30/12) : ce que chaque famille de moteurs vidéo fait bien et mal, d'après SES essais. Un seul endroit : la vidéo libre, le
mode semi pro et, depuis la 1.4.236 (« une seule règle partout, celle de nos notes »), la liste des moteurs de l'assistant."""
import re

from .langue import _

# note de 1 à 5 par critère, None : pas encore essayé. Elles traduisent ses remarques ; ses propres notes les remplaceront
AVIS = {
    "grok": {"fort": _("mouvements souples et rapides"), "faible": _("visages et places dans le décor"),
             "notes": {"visages": 2, "objets": 2, "trajet": 2, "rythme": 3, "placement": 2}},
    "kling": {"fort": _("rythme de la musique, visages gardés"), "faible": _("mouvements très détaillés"),
              "notes": {"visages": 4, "objets": None, "trajet": 3, "rythme": 5, "placement": None}},
    "muse": {"fort": _("visages et jeu, suit bien ce qui est écrit"), "faible": _("objets qui changent d'un plan à l'autre"),
             "notes": {"visages": 5, "objets": 2, "trajet": 4, "rythme": 3, "placement": 4}},
    "seedance": {"fort": _("ressemblance et qualité de l'image"), "faible": _("trajets précis, objets"),
                 "notes": {"visages": 5, "objets": 2, "trajet": 2, "rythme": 4, "placement": 3}},
}


def famille(ident):
    return next((f for f in AVIS if f in (ident or "")), "")


def avis(ident):
    a = AVIS.get(famille(ident))
    return _("Fort : {f}. Faible : {m}. (nos essais)", f=a["fort"], m=a["faible"]) if a else ""


def meilleur(idents, critere):
    """Le premier de la liste qui a la meilleure note pour ce critère, ou ""."""
    note = lambda i: (AVIS.get(famille(i)) or {"notes": {}})["notes"].get(critere) or 0      # noqa: E731
    return max(idents, key=note) if idents else ""


# ------------------------------------------------------------------ 1.4.236 : la règle commune
OBJET = re.compile(r"\b(?:ouvr|ferm|pren|pose|tien|attrap|versen?t?|boi[ts]|tap|telephon|decroch|ordinateur|verre|tasse|livre|clef|cle|sac)\w*")
CE_QUI_COMPTE = {"visages": _("le visage et le jeu"), "trajet": _("le trajet"), "placement": _("les objets et leur place"),
                 "simple": _("un mouvement simple")}


def intention(pl, trace=None):
    """Ce qui compte dans ce plan : "visages", "trajet", "placement" ou "simple"."""
    from . import trace_plan as TP
    from .surbrillance import plat
    action, noms = pl.get("action") or "", pl.get("personnages") or []
    texte = plat(action)
    if pl.get("dit") or re.search(r"\b(?:sourit|regarde la camera|gros plan|visage|pleure|rit)\b", texte):
        return "visages"
    if any(len(s["points"]) > 2 for s in (trace or {}).get("sujets") or []) or len(noms) >= 3 or TP.complexe(
            action, [s["nom"] for s in trace["sujets"]] if trace else noms):
        return "trajet"
    return "placement" if OBJET.search(texte) else "simple"


def conseil(idents, criteres):
    """(identifiant, raison) : la meilleure somme de notes pour ce qui compte dans ces plans ; que des mouvements simples : Grok, souple et rapide.
    A égalité, le premier de la liste."""
    if not idents:
        return "", ""
    criteres = list(criteres) or ["simple"]
    vrais = [c for c in criteres if c != "simple"]
    raison = lambda cs: _("ce qui compte ici : {q}", q=", ".join(CE_QUI_COMPTE[c] for c in dict.fromkeys(cs)))      # noqa: E731
    grok = next((i for i in idents if famille(i) == "grok"), "")
    if not vrais and grok:
        return grok, raison(["simple"])
    vus = vrais or ["visages"]
    note = lambda i: sum((AVIS.get(famille(i)) or {"notes": {}})["notes"].get(c) or 0 for c in vus)      # noqa: E731
    return max(idents, key=note), raison(criteres if not vrais else vrais)
