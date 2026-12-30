"""1.4.233 (Philippe, 30/12) : ce que chaque famille de moteurs vidéo fait bien et mal, d'après SES essais. Un seul endroit : la vidéo libre
s'en sert, le mode semi pro s'en servira."""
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
