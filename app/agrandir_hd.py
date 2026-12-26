"""1.4.99 : agrandir un plan en haute définition chez Modal (SeedVR2), sur un clic, prix annoncé avant.

SeedVR2 (ByteDance, Apache 2.0) restaure et agrandit la vidéo en gardant les images cohérentes entre elles ; trop lourd pour un
PC, il tourne sur une carte H100 chez Modal (jeton de l'utilisateur). Le son d'origine est remis ; le plan agrandi se pose
au-dessus du film, l'original reste dessous. Pour en profiter, exporter en « YouTube 4K ».
"""
import os

from .langue import _

MAX_DUREE = 20.0
CIBLES = (("720", 720, _("HD (720p)")), ("1080", 1080, _("Full HD (1080p)")), ("1440", 1440, _("2K (1440p)")), ("4k", 2160, _("4K (2160p)")))


class ErreurAgrandir(Exception):
    pass


def cibles_utiles(L, H):
    """Les tailles visées plus grandes que le plan (petit côté)."""
    cote = min(int(L or 0), int(H or 0)) or 720
    return [c for c in CIBLES if c[1] > cote]


def extraire(chemin, debut, duree, dossier):
    """Le passage à sa taille d'origine (vidéo seule, H.264 de très bonne qualité) et son son à part."""
    from . import moteur
    video = os.path.join(dossier, "passage.mp4")
    moteur.lancer(["-y", "-v", "error", "-ss", f"{debut:.3f}", "-i", chemin, "-t", f"{duree:.3f}", "-an",
                   "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", video])
    son = os.path.join(dossier, "son.m4a")
    try:
        moteur.lancer(["-y", "-v", "error", "-ss", f"{debut:.3f}", "-i", chemin, "-t", f"{duree:.3f}", "-vn",
                       "-c:a", "aac", "-b:a", "192k", son])
    except Exception:       # noqa: BLE001 : un plan sans son
        son = None
    if not os.path.exists(video):
        raise ErreurAgrandir(_("Le passage n'a pas pu être extrait."))
    return video, (son if son and os.path.exists(son) and os.path.getsize(son) > 1000 else None)


def agrandir(params, chemin, debut, duree, hauteur, sortie, progression=None, arret=lambda: False, calcul=None):
    """Le passage agrandi (petit côté = hauteur), avec son son, écrit dans `sortie`. `calcul` remplace l'appel à Modal (essais)."""
    import tempfile
    from . import calcul_modal as CM, moteur
    prog = progression or (lambda f, t="": None)
    duree = min(float(duree), MAX_DUREE)
    if duree <= 0.1:
        raise ErreurAgrandir(_("Le passage est vide."))
    d = tempfile.mkdtemp(prefix="philcut_hd_")
    prog(0.02, _("Préparation du passage…"))
    video, son = extraire(chemin, debut, duree, d)
    if arret():
        raise ErreurAgrandir(_("Arrêté."))
    octets, secondes = (calcul or CM.seedvr2_video)(params, video, hauteur,
                                                   lambda f, t="": prog(0.05 + 0.85 * f, t))
    brut = os.path.join(d, "grand.mp4")
    with open(brut, "wb") as f:
        f.write(octets)
    prog(0.93, _("Remise du son…"))
    args = ["-y", "-v", "error", "-i", brut]
    if son:
        args += ["-i", son, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    moteur.lancer(args + ["-c:v", "copy", "-movflags", "+faststart", sortie])
    if not os.path.exists(sortie):
        raise ErreurAgrandir(_("La vidéo n'a pas pu être écrite."))
    prog(1.0, _("✓ Plan agrandi ({s} s de calcul chez Modal).", s=int(secondes)))
    return sortie
