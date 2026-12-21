"""1.4.171 — le contrôle qualité par l'IA d'une image ou d'une vidéo faite par une IA (Philippe, 21/12 : « contrôle de la
qualité vidéo et image : oui, obligé »). L'IA REGARDE le résultat (et la photo ou l'image de départ) et dit en français ce qui
ne va pas : pièces déformées, personne en trop, texture illisible, décor qui ne suit pas la forme grise. Elle ne corrige rien
elle-même : elle liste, c'est l'utilisateur qui décide de refaire. Environ 0,01 $ par contrôle."""
import os
import shutil
import tempfile

from .langue import _

PRIX = 0.01

CONSIGNE = """You are a strict quality inspector for a video maker. You receive {n} pictures in this order: {roles}.
Context: {contexte}
LOOK at the pictures and judge the RESULT against the reference. Check only what matters here: {criteres}
Small imprecisions are fine. Answer with ONE JSON object: {"ok": true|false, "note": integer 0 to 10, "defauts": ["one short
sentence in French per real defect you see, saying where in the picture"]}. ok is true only if there is no real defect."""

CRITERES_IMAGE = ("every part is whole and clean (nothing melted, doubled, cut or deformed); the materials and textures are "
                  "readable and match the reference; the parts keep their place, order and gaps; no text or logo invented; "
                  "no extra object or person.")
CRITERES_DECOR = ("the set keeps the shapes, the camera angle and the sizes of the grey layout; it looks like a real place; "
                  "NO person, NO figure and NO egg is visible; no readable invented text or logo.")


def controler(params, images, roles, contexte, criteres=CRITERES_IMAGE):
    """(ok, défauts, note) d'après des images (chemins). roles : une courte légende anglaise par image."""
    from . import ia
    images = [i for i in images if i and os.path.isfile(i)]
    if len(images) < 1:
        raise RuntimeError(_("Rien à contrôler."))
    consigne = (CONSIGNE.replace("{n}", str(len(images))).replace("{roles}", "; ".join(f"picture {k + 1} = {r}"
                                                                                      for k, r in enumerate(roles[:len(images)])))
                .replace("{contexte}", contexte).replace("{criteres}", criteres))
    r = ia.demander(params, consigne, "Inspect now.", images=images, json_attendu=True, max_jetons=1500)
    if not isinstance(r, dict):
        raise RuntimeError(_("L'IA n'a pas su contrôler le résultat."))
    defauts = [str(x)[:240] for x in (r.get("defauts") or []) if x][:8]
    try:
        note = max(0, min(10, int(r.get("note"))))
    except (TypeError, ValueError):
        note = 0 if defauts else 10
    return bool(r.get("ok")) and not defauts, defauts, note


def images_video(video, dossier, n=4):
    """n images d'une vidéo, réparties dans le temps : liste de chemins."""
    from . import moteur
    duree = float((moteur.sonder(video) or {}).get("duree") or 0)
    sorties = []
    for k in range(n):
        t = max(0.0, min(duree - 0.08, duree * k / max(1, n - 1)))
        ch = os.path.join(dossier, f"controle_{k}.jpg")
        moteur.lancer(["-y", "-v", "error", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-vf", "scale=768:-2", "-q:v", "4", ch])
        if os.path.isfile(ch):
            sorties.append(ch)
    return sorties


def controler_image(params, resultat, reference, contexte, ref_role="the reference photo", criteres=CRITERES_IMAGE):
    """Contrôle une image (chemin) contre une référence (chemin)."""
    return controler(params, [reference, resultat], [ref_role, "the RESULT to inspect"], contexte, criteres)


def controler_video(params, video, reference, contexte, ref_role="the reference photo", criteres=CRITERES_IMAGE, n=4):
    """Contrôle une vidéo (4 images) contre une référence."""
    d = tempfile.mkdtemp(prefix="controle-rendu-")
    try:
        vues = images_video(video, d, n)
        return controler(params, [reference] + vues, [ref_role] + [f"frame {k + 1} of the RESULT video (in time order)"
                                                                   for k in range(len(vues))], contexte, criteres)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def phrase(ok, defauts, note):
    """Le verdict en une phrase pour l'état de la fenêtre."""
    if ok:
        return _("🔎 Contrôle de l'IA : rien à reprendre ({n}/10).", n=note)
    return _("🔎 Contrôle de l'IA ({n}/10) : {d}", n=note, d=" ; ".join(defauts) if defauts else _("à reprendre"))
