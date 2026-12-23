"""1.4.187 (Philippe, 23/12 : « faire voir la réalisation à une IA vidéo pour que cela soit embelli, en mettant ne pas changer les
éléments mais magnifier la vidéo ») : un plan fini (motion design, éclaté, dessin animé) repassé par une IA vidéo qui garde les
éléments, leurs places et le rythme, et n'ajoute que la matière, la lumière et la fluidité. L'original n'est jamais touché."""
import os

from .langue import _

DUREE_MIN, DUREE_MAX = 2.0, 30.0

STYLES = (
    ("peint", _("Dessin animé peint, haut de gamme"),
     "The film looks like a high-end hand-painted animated feature: rich painted textures, soft volumetric light, delicate shading, "
     "natural contact shadows on the ground, gentle depth of field, fluid motion."),
    ("doux3d", _("Dessin animé en volume, lumière de cinéma"),
     "The film looks like a high-end 3D animated feature: real volume, soft global light, fine material textures, natural contact "
     "shadows, gentle depth of field, fluid motion."),
    ("fidele", _("Même style, plus propre (lumière, ombres, fluidité)"),
     "The film keeps its own drawing style, with cleaner lines, richer light, natural contact shadows on the ground, subtle texture and "
     "fluid motion."),
)

# ce qui est gardé, dit par l'affirmative et par la liste (règle de Philippe du 19/12 ; Grok ajoute la sienne)
GARDER = (" Every object, character and logo keeps exactly its shape, parts, proportions, colours, markings, size and place; every letter "
          "stays as it is written; the camera, the timing and the order of events are those of the original.")

MOTEURS = (("grok", "xai"), ("muse", "fal"))


def moteurs(params):
    from . import generateurs_video as GV
    return [m for m, f in MOTEURS if GV.clef(params, f)]


def prix(moteur, duree):
    from . import generateurs_video as GV
    return GV.prix_muse_retouche(duree) if moteur == "muse" else GV.prix_retouche(duree)


def consigne(style, plus=""):
    base = next((c for i, _l, c in STYLES if i == style), STYLES[0][2])
    plus = (plus or "").strip()
    return base + (" " + plus.rstrip(". ") + "." if plus else "") + GARDER


def extraire(chemin, debut, duree, sortie):
    """Le morceau du plan, en 720p au plus, sans son (le son d'origine reste sur la timeline)."""
    from . import moteur
    moteur.lancer(["-y", "-v", "error", "-ss", f"{debut:.3f}", "-i", chemin, "-t", f"{duree:.3f}", "-vf",
                   "scale='if(gte(iw,ih),-2,min(720,iw))':'if(gte(iw,ih),min(720,ih),-2)',setsar=1", "-an", "-c:v", "libx264",
                   "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", sortie])
    return sortie


def fabriquer(params, moteur_, chemin, debut, duree, style, plus, sortie, progression=None, arret=lambda: False, images=None):
    from . import generateurs_video as GV
    part = extraire(chemin, debut, duree, os.path.splitext(sortie)[0] + "_original.mp4")
    if moteur_ == "muse":
        refs = [(os.path.splitext(os.path.basename(i))[0], i, "") for i in images or []] or None
        return GV.retoucher_muse(params, part, consigne(style, plus), sortie, progression, arret, refs)
    return GV.retoucher_xai(params, part, consigne(style, plus), sortie, progression, arret)


def poser(projet, clip, chemin, nom):
    """Le résultat juste au-dessus de l'original, muet, plein cadre : supprimer ce clip ramène l'original."""
    from . import moteur
    from .projet import fin_clip
    fiche = moteur.sonder(chemin)
    projet.marquer()
    m = projet.ajouter_media(chemin, fiche)
    m["nom"] = nom
    pistes = projet.pistes_video()
    rang = pistes.index(clip["piste"]) if clip["piste"] in pistes else 0
    t, f = clip["debut"], fin_clip(clip)
    libre = next((p for p in pistes[rang + 1:] if not any(x["debut"] < f - 0.01 and fin_clip(x) > t + 0.01 for x in projet.clips_piste(p))),
                 None) or projet.ajouter_piste("video")
    d = min(float((fiche or {}).get("duree") or (f - t)), f - t)
    c = projet.ajouter_clip(m["id"], libre, t, 0.0, d)
    c["incrust"] = {"echelle": 1.0, "x": 0.5, "y": 0.5, "opacite": 1.0}
    c["muet"], c["nom"] = True, nom
    projet.ranger(libre)
    return c
