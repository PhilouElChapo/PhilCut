"""Transformer un plan (1.4.62, Philippe, 07-08/12 : « rotation, recadrage, miroir sur tout plan… le fond vert : ce qui
reste peut être recadré, déplacé ou mis en rotation » ; modes de fusion ; plan « Réglage » ; fondu automatique).

Les réglages vivent dans c["incrust"] (le même dictionnaire que l'incrustation des pistes du dessus, qui l'avait déjà pour
la taille, la position et l'opacité), sur toutes les pistes vidéo :
  echelle (1 = plein cadre), x et y (0 à 1 : place dans le cadre, 0,5 = centré), opacite, rotation (degrés, sens des
  aiguilles d'une montre), recadre {"g", "d", "h", "b"} (part retirée de chaque bord, 0 à 0,45), miroir_h, miroir_v,
  fusion (pistes du dessus : normal, produit, écran…), transparence {"mode": "couleur" | "personne", "couleur", "tolerance"}.
"""
from .langue import _

FUSIONS = (("normal", _("Normal")), ("produit", _("Produit : assombrit")), ("ecran", _("Ecran : éclaircit (feu, fumée, reflets)")),
           ("incrustation", _("Incrustation : plus de contraste")), ("eclaircir", _("Eclaircir")), ("assombrir", _("Assombrir")),
           ("difference", _("Différence")))
MODE_FFMPEG = {"produit": "multiply", "ecran": "screen", "incrustation": "overlay", "difference": "difference",
               "eclaircir": "lighten", "assombrir": "darken"}
NEUTRE = {"produit": "ffffff", "ecran": "000000", "incrustation": "808080", "difference": "000000", "eclaircir": "000000",
          "assombrir": "ffffff"}
DEFAUTS = {"echelle": 1.0, "x": 0.5, "y": 0.5, "opacite": 1.0, "rotation": 0.0, "miroir_h": False, "miroir_v": False,
           "fusion": "normal"}


def valeurs(c):
    v = dict(DEFAUTS)
    v.update(c.get("incrust") or {})
    r = v.get("recadre") or {}
    v["recadre"] = {k: max(0.0, min(0.45, float(r.get(k, 0.0)))) for k in ("g", "d", "h", "b")}
    return v


def forme_active(v):
    """Recadrage, miroir, rotation ou transparence : ce qui change la forme du plan."""
    return (any(x > 0.001 for x in v["recadre"].values()) or v.get("miroir_h") or v.get("miroir_v")
            or abs(float(v.get("rotation") or 0)) > 0.05 or bool((v.get("transparence") or {}).get("mode")))


def actif(c):
    """Le plan est-il transformé (n'importe quelle piste) ?"""
    v = valeurs(c)
    return (forme_active(v) or abs(float(v["echelle"]) - 1) > 0.001 or abs(float(v["x"]) - 0.5) > 0.002
            or abs(float(v["y"]) - 0.5) > 0.002 or float(v["opacite"]) < 0.999 or (v.get("fusion") or "normal") != "normal")


def filtres_forme(v):
    """Filtres FFmpeg (sur une image RGBA plein cadre) : couleur rendue transparente, recadrage, miroirs."""
    f = []
    tr = v.get("transparence") or {}
    if tr.get("mode") == "couleur":
        coul = str(tr.get("couleur") or "#00ff00").lstrip("#")
        f.append(f"format=yuva420p,chromakey=0x{coul}:{max(0.01, min(0.9, float(tr.get('tolerance', 0.18)))):.3f}:0.08")
    f.append("format=rgba")
    r = v["recadre"]
    if any(x > 0.001 for x in r.values()):
        f.append(f"crop=trunc(iw*{1 - r['g'] - r['d']:.4f}/2)*2:trunc(ih*{1 - r['h'] - r['b']:.4f}/2)*2:"
                 f"trunc(iw*{r['g']:.4f}):trunc(ih*{r['h']:.4f})")
    if v.get("miroir_h"):
        f.append("hflip")
    if v.get("miroir_v"):
        f.append("vflip")
    return f


def filtre_rotation(v):
    a = float(v.get("rotation") or 0)
    if abs(a) <= 0.05:
        return None
    r = f"{a:.3f}*PI/180"
    return f"rotate={r}:ow='rotw({r})':oh='roth({r})':c=none"


def taille_sortie(v, L, H):
    """(largeur, hauteur) du plan transformé avant rotation, en pixels."""
    r = v["recadre"]
    e = max(0.02, float(v["echelle"]))
    return max(2, int(L * (1 - r["g"] - r["d"]) * e) // 2 * 2), max(2, int(H * (1 - r["h"] - r["b"]) * e) // 2 * 2)


def rect_ecran(v, L, H):
    """(x, y, l, h) en pixels du plan transformé dans l'image (avant rotation) : pour les poignées de l'aperçu."""
    import math
    w, h = taille_sortie(v, L, H)
    a = math.radians(float(v.get("rotation") or 0))
    rw = abs(w * math.cos(a)) + abs(h * math.sin(a))
    rh = abs(w * math.sin(a)) + abs(h * math.cos(a))
    x = (L - rw) * float(v["x"])
    y = (H - rh) * float(v["y"])
    return x + (rw - w) / 2, y + (rh - h) / 2, w, h


# ------------------------------------------------------------------ fondu automatique
def fondu_chevauchement(projet, clip, debut):
    """Vegas : un plan posé sur la fin du précédent (même piste vidéo) : le chevauchement devient un fondu enchaîné.
    Le plan d'avant finit plus tôt (ses images suivantes servent au fondu) ; renvoie la durée du fondu, ou 0."""
    from .projet import duree_clip, fin_clip
    if not clip["piste"].startswith("video"):
        return 0.0
    avant = [x for x in projet.clips_piste(clip["piste"]) if x is not clip and x["debut"] < debut < fin_clip(x) - 0.05]
    if not avant:
        return 0.0
    a = avant[-1]
    ov = fin_clip(a) - debut
    if ov < 0.1 or ov > min(3.0, duree_clip(a) * 0.8, duree_clip(clip) * 0.8):
        return 0.0
    vi = float(a.get("vitesse", 1.0))
    a["src_fin"] = round(a["src_fin"] - ov * vi, 4)
    clip["debut"] = round(fin_clip(a), 4)
    clip["transition"] = {"id": "t_fondu_enchaine", "params": {"duree": round(ov, 3)}, "position": "apres", "auto": True}
    return ov


# ------------------------------------------------------------------ plan « Réglage »
def est_reglage(m):
    return bool(m and m.get("reglage"))


def image_reglage(dossier):
    """La petite image transparente qui sert de média au plan « Réglage » (créée une fois)."""
    import os
    f = os.path.join(dossier, "reglage.png")
    if not os.path.exists(f):
        from PySide6.QtGui import QColor, QImage
        img = QImage(64, 36, QImage.Format_ARGB32)
        img.fill(QColor(0, 0, 0, 0))
        img.save(f)
    return f


# ------------------------------------------------------------------ aplatir un plan (1.4.63)
def aplatir(projet, clip, sortie, progression=None, arret=lambda: False):
    """Le plan seul (effets, transformation, cadrage compris ; sans transition, titre ni autre piste) refait en un fichier,
    image pour image comme à l'export. Secours quand la lecture ne montre pas les mêmes images que l'export
    (Philippe, 08/12 : projet « directrice », après « Garder » une génération)."""
    import copy
    from .export import Exportateur
    from .projet import Projet, duree_clip
    p = Projet()
    p.d.update({k: copy.deepcopy(projet.d.get(k)) for k in ("format", "cadence") if projet.d.get(k) is not None})
    p.d["son_tel_quel"] = True
    m = copy.deepcopy(projet.media(clip["media"]))
    p.d["medias"] = [m]
    c = copy.deepcopy(clip)
    dessus = clip["piste"] != "video"
    if dessus:                       # piste du dessus : la transformation reste sur le plan (sinon un fond noir cacherait le dessous)
        c.pop("incrust", None)
    c.update(debut=0.0, piste="video", transition=None)
    p.d["clips"] = [c]
    e = Exportateur(p, sortie, "original", qualite="haute", encodeur="libx264", params={})
    e.lancer(progression=progression, arret=arret)
    return sortie, duree_clip(clip)


def sons_sous(projet, clip, marge=0.6):
    """Les sons des pistes de son qui tiennent sous ce plan (à 0,6 s près) : ceux que l'on peut réunir avec lui."""
    from .projet import fin_clip
    a, b = clip["debut"], fin_clip(clip)
    return [c for c in projet.clips if c["piste"] in projet.pistes_audio() and c["debut"] >= a - marge and fin_clip(c) <= b + marge
            and fin_clip(c) > a and c["debut"] < b]


def reunir_sons(projet, clip, sons, sortie, progression=None, arret=lambda: False):
    """1.4.196 (Philippe, 25/12 : « pouvoir par la suite réunir les pistes dans la piste vidéo ») : le plan et ces sons, avec leurs volumes
    et leurs fondus, en un seul fichier ; même calcul que l'export."""
    import copy
    from .export import Exportateur, extrait
    from .projet import Projet, fin_clip
    p = Projet()
    p.d.update({k: copy.deepcopy(projet.d.get(k)) for k in ("format", "cadence", "nb_audio", "ducking") if projet.d.get(k) is not None})
    p.d["son_tel_quel"] = True
    ids = {clip["media"]} | {c["media"] for c in sons}
    p.d["medias"] = [copy.deepcopy(m) for m in projet.medias if m["id"] in ids]
    c = copy.deepcopy(clip)
    c.update(piste="video", transition=None)
    p.d["clips"] = [c] + [copy.deepcopy(x) for x in sons]
    p = extrait(p, clip["debut"], fin_clip(clip))
    p.d["son_tel_quel"] = True
    Exportateur(p, sortie, "original", qualite="haute", encodeur="libx264", params={}).lancer(progression=progression, arret=arret)
    return sortie


def remplacer_par_reuni(projet, clip, sons, media):
    """Le plan prend le fichier réuni ; les sons réunis quittent leurs pistes."""
    remplacer_par_aplati(projet, clip, media)
    clip.update(volume=1.0, muet=False, fondu_entree=0.0, fondu_sortie=0.0)
    ids = {c["id"] for c in sons}
    projet.d["clips"] = [c for c in projet.clips if c["id"] not in ids]
    projet.modifie = True


def remplacer_par_aplati(projet, clip, media):
    """Le plan prend le fichier aplati : effets et transformation y sont déjà ; la transition reste."""
    from .projet import duree_clip
    d = duree_clip(clip)
    clip.update(media=media["id"], src_debut=0.0, src_fin=round(min(d, float((media.get("fiche") or {}).get("duree") or d)), 4),
                vitesse=1.0, effets=[], ajustement="remplir")
    for k in ("suivi_cadre", "cadre_x"):
        clip.pop(k, None)
    if clip["piste"] == "video":
        clip.pop("incrust", None)
