"""1.4.245 (Philippe, 01/01/2027 : « le bruit du moteur flat 6, l'IA vidéo sait générer ou c'est nous ? ») : le son d'un plan fabriqué d'après son image
(Sonilo, chez fal) : le passage part, une piste calée sur les mouvements revient, posée à part : on la baisse, on la remplace.

Page de fal relevée le 01/01/2027 : 0,009 $ la seconde, 3 minutes au plus, « video_url » et « prompt » facultatif. Le nom du champ de sortie n'y était pas :
on prend la première adresse de fichier de la réponse. Pas encore essayé avec une vraie clef."""
import math
import os
import shutil
import tempfile

from . import catalogue_ia as CI
from .langue import _

MAX_S = 180.0


def prix(duree):
    return math.ceil(CI.prix("sons_video", "s", 0.009) * max(1.0, float(duree)) * 100 - 1e-6) / 100


def extraire(chemin, debut, duree, vitesse, sortie, avec_son=False, cote=1280, ips=24):
    """Le passage tel qu'on le voit dans le film (vitesse comprise), léger à envoyer. duree : dans le rush."""
    from . import moteur
    vf = f"setpts=PTS/{vitesse:.5f},fps={ips},scale='trunc(min({cote},iw)/2)*2':-2,setsar=1"
    args = ["-y", "-v", "error", "-ss", f"{debut:.3f}", "-t", f"{duree:.3f}", "-i", chemin, "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p"]
    moteur.lancer(args + (["-c:a", "aac", "-b:a", "192k"] if avec_son and abs(vitesse - 1) < 1e-3 else ["-an"]) + ["-movflags", "+faststart", sortie])
    return sortie


def _adresse(r):
    """La première adresse de fichier son (ou vidéo) de la réponse."""
    if isinstance(r, dict):
        if isinstance(r.get("url"), str) and r["url"].startswith("http"):
            return r["url"]
        for k in ("audio", "audio_file", "sound_effects", "audios", "output"):
            if _adresse(r.get(k)):
                return _adresse(r[k])
        return next((a for a in map(_adresse, r.values()) if a), "")
    if isinstance(r, list):
        return next((a for a in map(_adresse, r) if a), "")
    return ""


def fabriquer(params, chemin, debut, duree, vitesse, phrase, sortie, progression=None, arret=lambda: False):
    """Le son du passage, en WAV, à la durée du passage dans le film."""
    from . import generateurs_video as GV, moteur, sequence_ia as Q
    cle = GV.clef(params, "fal")
    if not cle:
        raise GV.ErreurGenerateur(_("Il faut une clef fal.ai : Edition › Préférences › IA."))
    av = GV.progression_souple(progression) or (lambda f, t="": None)
    d = tempfile.mkdtemp(prefix="philcut-son-video-")
    try:
        av(0.05, _("Envoi du passage…"))
        v = extraire(chemin, debut, min(duree, MAX_S * vitesse), vitesse, os.path.join(d, "passage.mp4"))
        corps = {"video_url": GV.televerser(cle, v)}
        if (phrase or "").strip():
            corps["prompt"] = Q._anglais(phrase.strip(), True)[:900]
        r = GV.demande_fal(cle, CI.service("sons_video")["point"], corps, progression, arret, attente=120.0)
        url = _adresse(r)
        if not url:
            raise GV.ErreurGenerateur(_("fal.ai n'a renvoyé aucun son : {r}", r=str(r)[:200]))
        brut = GV.telecharger(url, os.path.join(d, "recu")) or os.path.join(d, "recu")
        reel = duree / vitesse
        moteur.lancer(["-y", "-v", "error", "-i", brut, "-vn", "-af", "apad", "-t", f"{min(reel, MAX_S):.3f}", "-ar", "48000", "-ac", "2", sortie])
    finally:
        shutil.rmtree(d, ignore_errors=True)
    from .credit_ia import noter_depense
    noter_depense("fal", prix(duree / vitesse))
    return sortie


def poser(projet, son, debut, nom=""):
    """Sur une piste de sons libre, au début du passage."""
    from . import bruitages as B, moteur
    f = moteur.sonder(son)
    m = projet.ajouter_media(son, f)
    m["nom"], m["dossier"] = nom or _("Son d'après l'image"), "sons"
    piste = B.piste_libre(projet, debut, float(f.get("duree") or 1))
    c = projet.ajouter_clip(m["id"], piste, float(debut))
    c["nom"] = m["nom"]
    c["fondu_entree"] = c["fondu_sortie"] = 0.0
    projet.ranger(piste)
    return c
