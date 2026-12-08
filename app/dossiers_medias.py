"""Dossiers des médias (1.4.63, Philippe, 07-08/12 : « comme sous Vegas, le dossier vidéo, voix, son, image, effets… pour
que chaque ajout soit bien organisé » ; dossiers automatiques seulement).

Chaque média va de lui-même dans son dossier, d'après ce qu'il est et d'où il vient ; un média peut porter
m["dossier"] pour forcer le sien (posé par le code qui le crée)."""
import os

from .langue import _

# par ordre alphabétique du nom affiché
DOSSIERS = (("ia", _("Créations IA")), ("effets", _("Effets et réglages")), ("images", _("Images")),
            ("sons", _("Sons et musiques")), ("tampons", _("Tampons")), ("videos", _("Vidéos")), ("voix", _("Voix")))
NOMS = dict(DOSSIERS)


def dossier(m):
    """La clef du dossier d'un média."""
    if m.get("reglage"):
        return "effets"
    if m.get("dossier") in NOMS:
        return m["dossier"]
    ch = (m.get("chemin") or "").replace("\\", "/")
    bas = ch.lower()
    nom = os.path.basename(bas)
    if "/tampons/" in bas:
        return "tampons"
    if "/voix/" in bas or nom.startswith(("voix_", "narration", "voice")) or "/narration " in bas:
        return "voix"
    if "/bruitages/" in bas:
        return "sons"
    from . import creations
    if "/ia_creations/" in bas or "/fabrique/" in bas or creations.lire(m.get("chemin") or ""):
        return "ia"
    return {"video": "videos", "image": "images", "audio": "sons"}.get(m.get("genre"), "videos")


def ranger(medias):
    """[(clef, nom, [médias])] des dossiers non vides, dans l'ordre alphabétique ; l'ordre des médias est gardé."""
    par = {}
    for m in medias:
        par.setdefault(dossier(m), []).append(m)
    return [(k, n, par[k]) for k, n in DOSSIERS if par.get(k)]
