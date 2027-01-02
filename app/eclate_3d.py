"""1.4.132 — l'éclaté d'une image par la 3D (brique commune PhilCut / PhilPic, sans interface).

Philippe, 14/12 15h25 : « c'est l'histoire du Blender » — comme l'éclaté du motion design : l'objet de la photo devient un objet
3D en vraies pièces (OmniPart, payant), Blender les écarte (gratuit, sur ce poste) et rend l'image finale (ou la vidéo), puis,
au choix, l'IA repeint ce rendu d'après la photo pour retrouver la vraie matière (« sur ce masque 3D on applique les images »).
Les autres façons restent à côté pour comparer : couches de la photo (eclate_image) et retouche « Vue éclatée » directe.
"""
import json
import math
import os
import shutil
import tempfile

import numpy as np

from .langue import _

VUES = ((0, _("De face")), (90, _("De droite")), (180, _("De dos")), (270, _("De gauche")))
HAUTEURS = ((0.12, _("A hauteur")), (0.38, _("Un peu d'en haut")), (0.8, _("D'en haut")))
MOUVEMENTS = (("pile", _("En pile, de bas en haut (comme un hamburger)")), ("explosion", _("Explosion dans tous les sens")))
DISTANCE = 3.2
CONSIGNE_REEL = (
    "The first image is a rough 3D render of an exploded view: the parts of an object separated and floating apart. The second "
    "image is the original photograph of the same object. Repaint the first image as a photorealistic photograph: keep EXACTLY "
    "the position, size, outline and order of every separated part of the first image, but give each part the real materials, "
    "textures, colours and lighting of the matching part in the second image. Use the background and the light of the second "
    "image. Keep exactly the same parts, each one separate, with the same gaps between them.")


def couleur_fond(img):
    """La couleur du décor d'une photo (médiane des bords), en #rrggbb."""
    h, w = img.shape[:2]
    k = max(2, min(h, w) // 20)
    bords = np.concatenate([img[:k, :, :3].reshape(-1, 3), img[-k:, :, :3].reshape(-1, 3), img[:, :k, :3].reshape(-1, 3),
                            img[:, -k:, :3].reshape(-1, 3)])
    b, g, r = (int(v) for v in np.median(bords, axis=0))
    return f"#{r:02x}{g:02x}{b:02x}"


def taille_rendu(taille, maxi=1280):
    L, H = taille
    k = min(maxi / max(L, H), max(1.0, 320 / min(L, H)))      # le format de la photo ; au moins 320 de côté
    return [int(L * k) // 2 * 2, int(H * k) // 2 * 2]


def _camera(azimut, hauteur, t=0.0):
    a = math.radians(azimut)
    return {"t": t, "pos": [round(DISTANCE * math.sin(a), 4), round(-DISTANCE * math.cos(a), 4), round(DISTANCE * hauteur, 4)],
            "vise": [0, 0, 0], "focale": 50}


def scene(glb, taille, fond, ecart=1.0, mouvement="pile", azimut=0, hauteur=0.38, video=False, duree=3.0):
    """La scène du brouillon 3D (format de brouillon3d.valider) : l'objet en pièces, texturé, sans sol, vu de la vue choisie."""
    e = max(0.0, min(3.0, float(ecart)))
    if video:
        cles = [{"t": 0, "ecart": 0}, {"t": 0.4, "ecart": 0}, {"t": duree - 0.6, "ecart": e}, {"t": duree, "ecart": e}]
        cam = [_camera(azimut, hauteur, 0.0), _camera(azimut, hauteur, duree)]
    else:
        duree = 1.0
        cles = [{"t": 0, "ecart": e}, {"t": duree, "ecart": e}]
        cam = [_camera(azimut, hauteur, 0.0), _camera(azimut, hauteur, duree)]
    ob = {"id": "objet", "forme": "glb", "fichier": glb, "dims": [1, 1, 1], "textures": True,
          "cles": [{"t": 0, "pos": [0, 0, 0]}], "eclatement": cles}
    if mouvement == "pile":
        ob["eclatement_axe"] = "z"
    return {"duree": duree, "cadence": 24 if video else 12, "taille": taille_rendu(taille), "fond": fond, "sol": False,
            "couleurs_exactes": True, "fond_transparent": True,
            "principal": "objet", "objets": [ob], "camera": {"cles": cam}}


def _rendre(sc, params=None, progression=None, arret=lambda: False):
    """Les images PNG rendues par Blender (liste de chemins, dans un dossier temporaire à effacer par l'appelant)."""
    from . import blender, brouillon3d as B3
    sc = B3.valider(sc, [os.path.dirname(o["fichier"]) for o in sc["objets"] if o.get("fichier")])
    d = tempfile.mkdtemp(prefix="eclate3d-")
    with open(os.path.join(d, "scene.json"), "w", encoding="utf-8") as f:
        json.dump(sc, f)
    blender.rendre(os.path.join(d, "scene.json"), d, params, progression, arret)
    images = sorted(os.path.join(d, x) for x in os.listdir(d) if x.startswith("img_") and x.endswith(".png"))
    if not images:
        shutil.rmtree(d, ignore_errors=True)
        raise RuntimeError(_("Blender n'a rendu aucune image."))
    return d, images


def _lire(ch, fond=None):
    """L'image rendue ; 1.4.134 : le fond transparent de Blender remplacé par la couleur exacte du décor de la photo."""
    from .atelier_image import lire
    img = lire(ch)
    if fond and img.shape[2] == 4 and img[:, :, 3].min() < 250:
        r, g, b = (int(fond[i:i + 2], 16) for i in (1, 3, 5))
        a = img[:, :, 3:4].astype(np.float32) / 255.0
        img = img.copy()
        img[:, :, :3] = (img[:, :, :3].astype(np.float32) * a + np.array([b, g, r], np.float32) * (1 - a) + 0.5).astype(np.uint8)
        img[:, :, 3] = 255
    return img


def vues(params, glb, taille, fond, hauteur=0.38, progression=None, arret=lambda: False):
    """Les quatre faces de l'objet monté (de face, de droite, de dos, de gauche), en un seul passage de Blender, pour choisir
    celle qui ressemble à la photo. Liste de 4 images BGRA."""
    sc = scene(glb, (480, 480), fond, 0.0, "explosion", 0, hauteur)
    sc["duree"], sc["cadence"] = 1.0, 12
    sc["camera"]["cles"] = [_camera(az, hauteur, k * 0.25) for k, (az, _n) in enumerate(VUES)]
    d, images = _rendre(sc, params, progression, arret)
    try:
        return [_lire(images[min(len(images) - 1, 3 * k)], fond) for k in range(4)]   # images 1, 4, 7, 10 : t = 0 ; 0,25 ; 0,5 ; 0,75
    finally:
        shutil.rmtree(d, ignore_errors=True)


def image(params, glb, taille, fond, ecart=1.0, mouvement="pile", azimut=0, hauteur=0.38, progression=None,
          arret=lambda: False):
    """L'image finale de l'éclaté (BGRA), rendue par Blender."""
    d, images = _rendre(scene(glb, taille, fond, ecart, mouvement, azimut, hauteur), params, progression, arret)
    try:
        return _lire(images[-1], fond)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def video(params, glb, taille, fond, sortie, ecart=1.0, mouvement="pile", azimut=0, hauteur=0.38, duree=3.0,
          progression=None, arret=lambda: False):
    """La vidéo de l'explosion (MP4) : l'objet monté, les pièces qui partent, l'éclaté qui tient ; fond de la couleur de la
    photo (posé image par image sur le rendu transparent de Blender)."""
    from . import atelier_image as AI, moteur
    sc = scene(glb, taille, fond, ecart, mouvement, azimut, hauteur, True, duree)
    d, images = _rendre(sc, params, progression, arret)
    try:
        for ch in images:
            AI.ecrire(_lire(ch, fond), ch)
        moteur.lancer(["-y", "-v", "error", "-framerate", str(sc["cadence"]), "-i", os.path.join(d, "img_%04d.png"),
                       "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-movflags", "+faststart",
                       sortie])
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return sortie


def realiser(params, rendu, photo, moteur="nano3", dossier=None, resolution="1K", consigne=CONSIGNE_REEL):
    """Le rendu 3D repeint d'après la photo (IA cloud, environ 0,04 $) : la place des pièces vient de Blender, la matière de
    la photo. Image BGRA à la taille du rendu. 1.4.250 : sans photo (éclaté inventé par la phrase), la consigne dit l'aspect des pièces."""
    from . import atelier_image as AI, ia
    d = dossier or tempfile.mkdtemp(prefix="eclate3d-ia-")
    if moteur == "nano3":
        from . import generateurs_video as GV
        cle = GV.clef(params, "fal")
        if cle:
            corps = {"prompt": consigne, "output_format": "png", "num_images": 1,
                     "resolution": resolution if resolution in ("1K", "2K") else "1K",       # 1.4.171 : rapide 1K, fine 2K
                     "image_urls": [GV.televerser(cle, AI.ecrire(rendu, os.path.join(d, "rendu.png"))),
                                    *([GV.televerser(cle, AI.ecrire(photo, os.path.join(d, "photo.png")))] if photo is not None else [])]}
            r = GV.demande_fal(cle, AI.NANO3_FAL, corps)
            url = ((r.get("images") or [{}])[0]).get("url")
            if not url:
                raise ValueError(_("Nano Banana 3 n'a pas renvoyé d'image."))
            return AI._a_la_taille(AI.lire(GV.telecharger(url, os.path.join(d, "reel.png"))), rendu)
        moteur = "gemini"
    if moteur == "grok":
        refs = [AI.ecrire(rendu, os.path.join(d, "rendu.png"))] + ([AI.ecrire(photo, os.path.join(d, "photo.png"))] if photo is not None else [])
        r = ia.generer_image_refs_grok(params, "<IMAGE_0> is the 3D render" + (", <IMAGE_1> the original photo" if photo is not None else "") + ". " + consigne,
                                       refs, legendes=["the exploded 3D render", "the original photograph"][:len(refs)])
    else:
        r = ia.retoucher_image(params, AI.png(rendu), consigne, AI.png(photo) if photo is not None else None,
                               modeles=[AI.NANO3] if moteur == "nano3" else None)
    return AI._a_la_taille(AI.decoder(r), rendu)


CONSIGNE_VIDEO_REELLE = (
    "The video shows an exploded view of the object of the reference photo: its parts separate and float apart. Each part "
    "takes the real materials, textures, colours and markings of the matching part of the object in the reference photo, "
    "with the background and the light of that photo; a photorealistic product shot. Exactly the same parts, each one "
    "separate, moving exactly like in @Video1.")


def video_reelle(params, video, photo, sortie, progression=None, arret=lambda: False):
    """1.4.162 (Philippe, 19/12) : la vidéo de l'explosion (Blender) refaite en vraie matière par Muse Video 2 : chaque pièce
    garde sa place et son mouvement, et prend l'aspect de la photo. Environ 0,16 $ la seconde (envoyée et fabriquée)."""
    from . import atelier_image as AI, generateurs_video as GV
    d = tempfile.mkdtemp(prefix="eclate3d-muse-")
    ph = AI.ecrire(photo, os.path.join(d, "photo.png"))
    return GV.restyler_muse(params, video, CONSIGNE_VIDEO_REELLE, sortie,
                            [("the reference photo of the real object", ph)], None, progression, arret)


def prix_video_reelle(video):
    from . import generateurs_video as GV, moteur
    return GV.prix_muse_retouche(float((moteur.sonder(video) or {}).get("duree") or 3.0))


def sujet_pour_pieces(img, masque, dossier):
    """L'objet détouré (PNG transparent) que l'on envoie à OmniPart : la zone peinte, sinon le sujet trouvé sur ce poste."""
    from . import atelier_image as AI, fond as FD
    if masque is None or not (masque > 127).any():
        if img.shape[2] == 4 and (img[:, :, 3] < 16).mean() > 0.05:
            masque = np.where(img[:, :, 3] > 16, 255, 0).astype(np.uint8)
        else:
            masque = np.where(FD.retirer_fond(img)[0][:, :, 3] > 127, 255, 0).astype(np.uint8)
    obj = img.copy()
    obj[:, :, 3] = np.minimum(obj[:, :, 3], masque)
    ys, xs = np.nonzero(masque > 127)
    if not len(xs):
        raise ValueError(_("Je ne trouve pas l'objet : peignez-le (pinceau, lasso ou un clic dessus), puis recommencez."))
    obj = obj[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return AI.ecrire(obj, os.path.join(dossier, "objet.png"))


def controler_realiste(params, realiste, photo):
    """1.4.171 : l'IA regarde l'éclaté repeint (image BGRA) contre la photo : (ok, défauts, note)."""
    from . import atelier_image as AI, controle_rendu as CR
    d = tempfile.mkdtemp(prefix="eclate3d-controle-")
    try:
        r = AI.ecrire(realiste, os.path.join(d, "resultat.png"))
        p = AI.ecrire(photo, os.path.join(d, "photo.png"))
        return CR.controler_image(params, r, p, "Exploded view of the object of the photo: its parts separated and floating apart, "
                                  "repainted with the real materials of the photo.")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def controler_video_reelle(params, video, photo):
    """1.4.171 : l'IA regarde 4 images de la vidéo d'éclaté réaliste contre la photo."""
    from . import atelier_image as AI, controle_rendu as CR
    d = tempfile.mkdtemp(prefix="eclate3d-controle-")
    try:
        p = AI.ecrire(photo, os.path.join(d, "photo.png"))
        return CR.controler_video(params, video, p, "Video of an exploded view of the object of the photo: its parts separate and "
                                  "float apart, with the real materials of the photo.")
    finally:
        shutil.rmtree(d, ignore_errors=True)
