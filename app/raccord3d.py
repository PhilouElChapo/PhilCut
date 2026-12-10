"""Raccord entre les dessins et un plan 3D guidé (1.4.89).

Demande de Philippe (10/12, 15 h 39, choix « fondu auto + proposer 2 et 3 ») :
1. PhilCut compare, sur ce poste et gratuitement, l'image juste avant et juste après chaque entrée ou sortie d'un plan 3D
   guidé dans l'animation finie. Si la coupure se voit, il pose tout seul un fondu de 0,3 s (gratuit) ;
2. puis il propose, prix affiché, de refaire le plan avec l'image de départ imposée (l'image de la composition à cet instant
   part en référence avec le brouillon) ;
3. ou de passer tout le passage en 3D : le plan commence plus tôt et l'IA retire les dessins de ce moment.
Rien n'est payé sans clic.
"""
import os
import shutil
import subprocess

import numpy as np

from .langue import _

try:
    import cv2
except ImportError:      # pragma: no cover
    cv2 = None

FONDU = 0.3
SEUIL = 14.0             # écart moyen (0-255) au-delà duquel une coupure se voit
RAPPORT = 3.0            # et nettement plus que le mouvement ordinaire juste avant


def _petite(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    return cv2.resize(g, (96, 54), interpolation=cv2.INTER_AREA).astype(np.float32)


def _image(cap, t, fps):
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, int(round(t * fps))))
    ok, img = cap.read()
    return img if ok else None


def instants(anim):
    """Les instants (s) où un plan 3D guidé entre ou sort : [(t, id, "entree"|"sortie")]."""
    lib = anim.get("libre") or {}
    out = []
    for v in lib.get("videos_poses") or []:
        if v.get("role") != "plan":
            continue
        d, f = float(v["debut"]), float(v["debut"]) + float(v["duree"])
        if d > 0.05:
            out.append((round(d, 3), v["id"], "entree"))
        out.append((round(f, 3), v["id"], "sortie"))
    return out


def ecart(video, t):
    """(saut à l'instant t, mouvement ordinaire juste avant), en niveaux de gris moyens."""
    cap = cv2.VideoCapture(video)
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        n = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        if n and t * fps >= n - 1:
            return 0.0, 0.0
        a, b = _image(cap, t - 1.0 / fps, fps), _image(cap, t + 1.0 / fps, fps)
        c, d = _image(cap, t - 4.0 / fps, fps), _image(cap, t - 2.0 / fps, fps)
        if a is None or b is None:
            return 0.0, 0.0
        saut = float(np.abs(_petite(a) - _petite(b)).mean())
        base = float(np.abs(_petite(c) - _petite(d)).mean()) if c is not None and d is not None else 0.0
        return saut, base
    finally:
        cap.release()


def coupures(video, anim):
    """Les raccords qui se voient : [{t, id, sens, saut}]."""
    if cv2 is None or not video or not os.path.exists(video):
        return []
    out = []
    for t, ident, sens in instants(anim):
        saut, base = ecart(video, t)
        if saut >= SEUIL and saut >= RAPPORT * max(base, 1.0):
            out.append({"t": t, "id": ident, "sens": sens, "saut": round(saut, 1)})
    return out


def fondre(video, temps, sortie=None, duree=FONDU):
    """Un fondu enchaîné à chaque instant de `temps` : la dernière image d'avant la coupure se fond dans la suite (même durée
    totale, son intact). Remplace la vidéo (l'originale est gardée en « _sans_fondu ») ; renvoie le chemin."""
    from . import moteur
    sortie = sortie or video
    temps = sorted(t for t in temps if t > duree)
    if not temps:
        return video
    base, ext = os.path.splitext(video)
    garde = base + "_sans_fondu" + ext
    shutil.copy2(video, garde)                  # toujours la version tout juste rendue
    source = garde
    filtres = []
    for k, t in enumerate(temps):           # A = jusqu'à la coupure, figée 0,3 s ; B = après ; puis fondu de A dans B
        filtres.append(f"{'[0:v]' if k == 0 else f'[r{k - 1}]'}split=2[pa{k}][pb{k}]")      # sur le résultat du fondu d'avant
        filtres.append(f"[pa{k}]trim=end={t:.4f},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={duree:.3f}[a{k}]")
        filtres.append(f"[pb{k}]trim=start={t:.4f},setpts=PTS-STARTPTS[b{k}]")
        filtres.append(f"[a{k}][b{k}]xfade=transition=fade:duration={duree:.3f}:offset={t:.4f},format=yuv420p[r{k}]")
    # la durée totale ne change pas : A dure t + 0,3 s, le fondu en reprend 0,3 s
    graphe = ";".join(filtres)
    tmp = base + "_fondu_tmp" + ext
    moteur.lancer(["-y", "-v", "error", "-i", source, "-filter_complex", graphe, "-map", f"[r{len(temps) - 1}]", "-map", "0:a?",
                   "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-c:a", "copy", "-movflags", "+faststart", tmp])
    os.replace(tmp, sortie)
    return sortie


def image_a(video, t, sortie):
    """L'image de la vidéo juste avant l'instant t (PNG) : l'image de départ imposée au plan refait."""
    cap = cv2.VideoCapture(video)
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        img = _image(cap, max(0.0, t - 1.0 / fps), fps)
    finally:
        cap.release()
    if img is None:
        raise ValueError(_("Image introuvable à {t} s.", t=f"{t:.2f}"))
    cv2.imwrite(sortie, img)
    return sortie


def prix_remedes(params, anim, coupure, avance=4.0):
    """(prix du plan refait avec l'image de départ, prix du passage tout en 3D) en dollars."""
    from . import generateurs_video as GV, motion_pro as MP
    v = next((x for x in (anim.get("libre") or {}).get("videos_poses") or [] if x["id"] == coupure["id"]), None)
    m = MP.modele_guide(params)
    if v is None or m is None:
        return None, None
    d = float(v["duree"])
    recul = min(avance, float(v["debut"]))
    return (round(GV.prix_guide(m, d) + 0.02, 2),
            round(GV.prix_guide(m, d + recul) + MP.PRIX_SCENE + 0.15, 2))


def brouillon_de(ressource):
    """Le brouillon gardé d'un plan 3D (vidéo, scène, positions), pour le refaire sans tout reconstruire."""
    import json
    v = ressource.get("brouillon")
    if not v or not os.path.exists(v):
        raise ValueError(_("Le brouillon de ce plan n'est plus là : reconstruisez l'animation."))
    with open(os.path.splitext(v)[0] + "_scene.json", encoding="utf-8") as f:
        scene = json.load(f)
    return {"video": v, "scene": scene, "positions": ressource.get("positions") or {}}


def refaire_avec_depart(params, anim, coupure, video_finie, dossier, format_="16:9", progression=None, arret=None):
    """Remède 2 : le plan refait, avec l'image de la composition juste avant son entrée comme première référence."""
    from . import motion_pro as MP
    res = anim["libre"]["ressources"]
    r = res["videos"][coupure["id"]]
    depart = image_a(video_finie, coupure["t"], os.path.join(dossier, f"depart_{coupure['id']}.png"))
    images = {"depart": {"chemin": depart, "en": "START FRAME: the shot begins exactly on this image (same framing, same "
                                                  "drawing style), then follows @Video1"}}
    images.update(res.get("images") or {})
    plan = {"id": coupure["id"], "en": r.get("en", ""), "duree": int(round(float(r.get("duree") or 5))),
            "refs": ["depart"] + [i for i in (res.get("images") or {}) if i in (r.get("refs") or list(res.get("images") or {}))]}
    nouveau = MP.filmer_plan3d(params, plan, brouillon_de(r), images, dossier, format_, progression, arret)
    res["videos"][coupure["id"]] = dict(r, **nouveau, en=r.get("en", ""))
    return res["videos"][coupure["id"]]


def scene_tout_3d(params, anim, coupure, recul, progression=None, arret=lambda: False):
    """Remède 3, premier temps : le brouillon du plan agrandi (il commence `recul` s plus tôt) ; gratuit sauf l'écriture."""
    from . import brouillon3d as B3, motion_pro as MP
    r = anim["libre"]["ressources"]["videos"][coupure["id"]]
    ancien = brouillon_de(r)
    duree = float(r.get("duree") or 5) + recul
    images = anim["libre"]["ressources"].get("images") or {}
    persos = [{"id": i, "nom": v.get("nom_biblio", i), "description": v.get("en", "")} for i, v in images.items()
              if v.get("fiche") and v.get("genre_biblio") != "objet"]
    desc = (f"{r.get('en', '')}\nThis shot now starts {recul:g} s EARLIER and also shows what happened just before, in the "
            f"animation described as: {anim.get('description', '')[:900]}\nKeep the same subject, look and camera style as the "
            f"current draft below, which becomes the end of the new shot.\nCURRENT DRAFT: "
            + __import__("json").dumps(B3.replier(ancien["scene"]), ensure_ascii=False)[:6000])
    scene = B3.ecrire(params, desc, tuple(ancien["scene"]["taille"]), duree, personnages=persos)
    dossier = os.path.dirname(ancien["video"])
    plan = {"id": coupure["id"] + "_long", "duree": duree}
    return MP.brouillon_plan3d(params, plan, scene, dossier, progression, arret)


def filmer_tout_3d(params, anim, coupure, recul, brouillon, description, format_="16:9", progression=None, arret=None):
    """Remède 3, second temps : le plan agrandi filmé (payant, accord déjà donné) ; renvoie la remarque pour l'IA de
    l'animation, qui retire les dessins de ce moment."""
    from . import motion_pro as MP
    res = anim["libre"]["ressources"]
    r = res["videos"][coupure["id"]]
    duree = int(round(float(r.get("duree") or 5) + recul))
    plan = {"id": coupure["id"], "en": description, "duree": max(3, min(15, duree)), "refs": list(r.get("refs") or [])}
    nouveau = MP.filmer_plan3d(params, plan, brouillon, res.get("images") or {}, os.path.dirname(brouillon["video"]), format_,
                               progression, arret)
    res["videos"][coupure["id"]] = dict(r, **nouveau, en=description)
    return remarque_tout_3d(coupure, recul)


def remarque_tout_3d(coupure, recul):
    """Ce que l'IA de l'animation doit changer quand le plan commence plus tôt (remède 3)."""
    return (f"The guided 3D shot \"{coupure['id']}\" now starts {recul:g} s earlier and covers that moment too: move its start "
            f"{recul:g} s earlier and make it {recul:g} s longer in the videos list, and remove the drawings that showed this "
            "moment during that time (keep titles, labels and everything after).")
