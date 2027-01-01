"""Changer un objet dans un plan vidéo, le reste intact (1.4.97).

Décision de Philippe (11/12, 12 h 34) : « retouche vidéo par fal, et Modal pour ce que personne ne vend : suivre et détourer
précisément l'objet sur tout le plan pour fabriquer la vidéo masque ; le PC le fait aussi, mais plus lentement ».

Chaîne :
1. le passage (partie en jaune, ou le plan sous la ligne rouge) est extrait à 24 images/s, 1280 px au plus ;
2. la vidéo masque (blanc = l'objet à changer) : sur ce PC (suivi du cadre, puis découpe image par image : SAM 2 s'il est
   installé, sinon GrabCut) ou chez Modal (SAM 2.1, précis sur tout le plan, carte graphique louée à la seconde) ;
   le masque est élargi pour couvrir l'ombre et les reflets (conseil de Lightricks) ;
3. fal « LTX-2.3 inpaint » refait seulement la zone blanche d'après la phrase (votre clef fal, prix au mégapixel) ;
4. sur chaque image, PhilCut recolle l'image d'origine hors de la zone (garantie : rien d'autre ne change), son d'origine.
"""
import os
import subprocess
import tempfile

import numpy as np

from .langue import _

IPS = 24
LARGEUR_MAX = 1280
from . import registre_ia as REG
POINT_FAL = REG.modele("video_zone")
PRIX_MEGAPIXEL = 0.0024075              # relevé le 11/12/2026 sur la page du modèle chez fal
PRIX_MODAL_ESTIME = 0.05                # SAM 2.1 sur une carte L4, quelques secondes de plan (estimation, affichée « environ »)
MAX_IMAGES = 481


class ErreurZoneVideo(Exception):
    pass


def images_ltx(duree):
    """Nombre d'images accepté par LTX (8k + 1, de 9 à 481) au plus près de la durée."""
    n = int(round(duree * IPS))
    n = 8 * round((n - 1) / 8) + 1
    return max(9, min(MAX_IMAGES, n))


def taille(L, H):
    """Taille de travail : 1280 px au plus sur le grand côté, dimensions multiples de 32 (LTX)."""
    k = min(1.0, LARGEUR_MAX / float(max(L, H)))
    w, h = int(L * k) // 32 * 32, int(H * k) // 32 * 32
    return max(64, w), max(64, h)


def prix(L, H, duree, modal=False):
    w, h = taille(L, H)
    n = images_ltx(duree)
    return round(PRIX_MEGAPIXEL * w * h / 1e6 * n + (PRIX_MODAL_ESTIME if modal else 0.0), 2)


# 1.4.245 (Philippe, 01/01/2027 : « j'ai déjà la vidéo avec ma voiture et juste changer la voiture par une autre ») : HappyWan, d'après des photos. Page de
# fal relevée le 01/01/2027 : vidéo de 2 à 45 s, 50 images, « Video 1 » et « Image 1 » dans la consigne. Pas encore essayé avec une vraie clef.
MAX_PHOTO, MIN_PHOTO = 45.0, 2.0


def prix_photo(duree, definition="720p"):
    from . import catalogue_ia as CI
    return round(2 * CI.prix("remplacer_video", definition, {"480p": 0.05}.get(definition, 0.10)) * max(MIN_PHOTO, float(duree)), 2)


def consigne_photo(quoi, nouveau, n):
    """La forme des guides de HappyWan : ce qui change, puis ce qui reste, par l'affirmative."""
    images = "Image 1" if n == 1 else ", ".join(f"Image {k + 1}" for k in range(n - 1)) + f" and Image {n}"
    return (f"Edit Video 1. Replace {quoi.strip().rstrip('.')} with the one shown in {images}" + (f" ({nouveau.strip().rstrip('.')})" if nouveau.strip() else "") +
            ": same model, shape, colours, wheels, lights and details as in the images, seen from the angle of each moment. It follows exactly the same path, "
            "speed, size and position as the original. Keep the camera, the place, the people, the light and the timing of Video 1 as they are; shadows and "
            "reflections fit the new object.")


def changer_photo(params, chemin, debut, duree, vitesse, photos, quoi, nouveau, sortie, definition="720p", progression=None, arret=lambda: False):
    """Le passage refait avec l'objet des photos ; le son d'origine est remis. Renvoie le chemin."""
    import shutil
    from . import catalogue_ia as CI, generateurs_video as GV, moteur, sequence_ia as Q
    from .son_video import extraire as passage
    cle = GV.clef(params, "fal")
    photos = [p for p in photos if p and os.path.exists(p)][:10]
    if not cle:
        raise ErreurZoneVideo(_("Il faut une clef fal.ai : Edition › Préférences › IA."))
    if not photos:
        raise ErreurZoneVideo(_("Ajoutez au moins une photo de ce qui doit prendre la place."))
    av = GV.progression_souple(progression) or (lambda f, t="": None)
    d = tempfile.mkdtemp(prefix="zone-video-")
    try:
        av(0.03, _("Extraction du passage…"))
        v = passage(chemin, debut, min(duree, MAX_PHOTO * vitesse), vitesse, os.path.join(d, "passage.mp4"), True, 854 if definition == "480p" else 1280, 30)
        av(0.08, _("Envoi du passage et des photos…"))
        corps = {"prompt": consigne_photo(Q._anglais(quoi, True), Q._anglais(nouveau, True) if nouveau.strip() else "", len(photos)),
                 "video_url": GV.televerser(cle, v), "reference_image_urls": [GV.televerser(cle, GV.reduire_muse(GV.assez_grande(p))) for p in photos],
                 "resolution": definition, "audio": False}
        GV.noter_consigne("HappyWan, retouche", corps["prompt"])
        recu = os.path.join(d, "recu.mp4")
        GV.attendre_fal(cle, CI.service("remplacer_video")["point"], corps, recu, progression, arret, attente=900.0)
        if (moteur.sonder(v) or {}).get("audio"):
            moteur.lancer(["-y", "-v", "error", "-i", recu, "-i", v, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", sortie])
        else:
            shutil.copy2(recu, sortie)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    from .credit_ia import noter_depense
    noter_depense("fal", prix_photo(duree / vitesse, definition))
    return sortie


def extraire(chemin, debut, duree, dossier, L, H):
    """Le passage, à la taille de travail, 24 i/s, n images exactement (sans son) ; et son son à part (s'il y en a)."""
    from . import moteur
    w, h = taille(L, H)
    n = images_ltx(duree)
    video = os.path.join(dossier, "passage.mp4")
    moteur.lancer(["-y", "-v", "error", "-ss", f"{debut:.3f}", "-i", chemin, "-an",
                   "-vf", f"fps={IPS},scale={w}:{h}:flags=lanczos,setsar=1", "-frames:v", str(n),
                   "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", video])
    son = os.path.join(dossier, "son.m4a")
    try:
        moteur.lancer(["-y", "-v", "error", "-ss", f"{debut:.3f}", "-i", chemin, "-vn", "-t", f"{n / IPS:.3f}",
                       "-c:a", "aac", "-b:a", "192k", son])
    except Exception:       # noqa: BLE001 : un plan sans son
        son = None
    if not os.path.exists(video):
        raise ErreurZoneVideo(_("Le passage n'a pas pu être extrait."))
    return video, (son if son and os.path.exists(son) and os.path.getsize(son) > 1000 else None), n, (w, h)


def lire_images(video):
    import cv2
    cap = cv2.VideoCapture(video)
    out = []
    while True:
        ok, img = cap.read()
        if not ok:
            break
        out.append(img)
    cap.release()
    return out


def ecrire_video(images, sortie, son=None, gris=False):
    """Images BGR (ou masques gris) → MP4 à 24 i/s ; le son ajouté s'il y en a un."""
    from . import moteur
    h, w = images[0].shape[:2]
    args = [moteur.ffmpeg(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray" if gris else "bgr24",
            "-s", f"{w}x{h}", "-r", str(IPS), "-i", "-"]
    if son:
        args += ["-i", son, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "12" if gris else "16", "-pix_fmt", "yuv420p", sortie]
    p = subprocess.Popen(args, stdin=subprocess.PIPE, **moteur._sans_console())
    for im in images:
        p.stdin.write(np.ascontiguousarray(im).tobytes())
    p.stdin.close()
    p.wait()
    if p.returncode or not os.path.exists(sortie):
        raise ErreurZoneVideo(_("La vidéo n'a pas pu être écrite."))
    return sortie


def elargir(m, frac=0.02):
    """Le masque élargi (ombre, reflets, bords) : blanc = à refaire."""
    import cv2
    r = max(3, int(frac * max(m.shape[:2])))
    return cv2.dilate((m > 127).astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))


def boite_du_masque(m):
    ys, xs = np.nonzero(m > 127)
    if not len(xs):
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def masques_local(params, images, boite0, progression=None, arret=lambda: False):
    """Sur ce PC : le cadre suivi image par image (OpenCV), puis l'objet découpé dans le cadre (SAM 2 s'il est installé,
    sinon GrabCut). `boite0` = (x0, y0, x1, y1) en pixels sur la première image."""
    import cv2
    from . import atelier_image as AI
    H, L = images[0].shape[:2]
    x0, y0, x1, y1 = boite0
    trq = None
    # CSRT (précis) n'existe que dans opencv-contrib ; PhilCut est livré avec OpenCV de base, qui a MIL (1.4.97)
    for nom in ("TrackerCSRT_create", "legacy.TrackerCSRT_create", "TrackerMIL_create"):
        try:
            f = cv2
            for morceau in nom.split("."):
                f = getattr(f, morceau)
            trq = f()
            break
        except Exception:       # noqa: BLE001
            continue
    if trq is not None:
        trq.init(images[0], (x0, y0, max(8, x1 - x0), max(8, y1 - y0)))
    out, b = [], (x0, y0, x1 - x0, y1 - y0)
    for i, img in enumerate(images):
        if arret():
            raise ErreurZoneVideo(_("Arrêté."))
        if i and trq is not None:
            ok, nb = trq.update(img)
            if ok:
                b = tuple(int(v) for v in nb)
        bx = (max(0, b[0] - 6), max(0, b[1] - 6), min(L, b[0] + b[2] + 6), min(H, b[1] + b[3] + 6))
        bgra = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
        out.append(AI.masque_boite(bgra, bx, params))
        progression and progression((i + 1) / len(images), _("Objet découpé sur ce PC : image {k}/{n}", k=i + 1, n=len(images)))
    return out


def retoucher_fal(params, video, masque, phrase, n, progression=None, arret=lambda: False):
    """fal LTX-2.3 refait la zone blanche du masque (vidéo) d'après la phrase ; renvoie le chemin de la vidéo reçue."""
    from . import generateurs_video as GV
    cle = GV.clef(params, "fal")
    if not cle:
        raise ErreurZoneVideo(_("Il faut une clef fal.ai (Préférences › IA) pour changer un objet dans une vidéo."))
    corps = {"prompt": phrase, "video_url": GV.televerser(cle, video), "mask_video_url": GV.televerser(cle, masque),
             "num_frames": int(n), "frames_per_second": IPS, "generate_audio": False, "enable_prompt_expansion": False,
             "video_quality": "high"}
    r = GV.demande_fal(cle, POINT_FAL, corps, progression, arret, attente=1200.0)
    url = ((r or {}).get("video") or {}).get("url")
    if not url:
        raise ErreurZoneVideo(_("fal.ai n'a renvoyé aucune vidéo : {r}", r=str(r)[:200]))
    return GV.telecharger(url, os.path.join(os.path.dirname(video), "retouche_fal.mp4"))


def recoller(origine, retouche, masques):
    """Image par image : hors de la zone, l'image d'origine pixel pour pixel ; dedans, la retouche (bords adoucis)."""
    import cv2
    from . import atelier_image as AI
    out = []
    for i, o in enumerate(origine):
        r = retouche[min(i, len(retouche) - 1)] if retouche else o
        if r.shape[:2] != o.shape[:2]:
            r = cv2.resize(r, (o.shape[1], o.shape[0]), interpolation=cv2.INTER_CUBIC)
        m = masques[min(i, len(masques) - 1)]
        out.append(AI.recoller(o, r, m))
    return out


def changer(params, chemin, debut, duree, L, H, masque0, phrase, sortie, methode="local", progression=None,
            arret=lambda: False):
    """Tout le chemin : extrait, masque (ce PC ou Modal), fal, recollage, son. `masque0` : zone choisie sur la première image
    du passage (à la taille de la source L×H). Renvoie le chemin du plan refait (même durée que le passage)."""
    import cv2
    prog = progression or (lambda f, t="": None)
    d = tempfile.mkdtemp(prefix="zone-video-")
    prog(0.02, _("Extraction du passage…"))
    video, son, n, (w, h) = extraire(chemin, debut, duree, d, L, H)
    images = lire_images(video)
    if not images:
        raise ErreurZoneVideo(_("Le passage est vide."))
    m0 = cv2.resize(masque0, (w, h), interpolation=cv2.INTER_NEAREST)
    b = boite_du_masque(m0)
    if b is None:
        raise ErreurZoneVideo(_("Choisissez d'abord l'objet (un clic dessus ou un rectangle autour)."))
    if methode == "modal":
        from . import calcul_modal as CM
        prog(0.08, _("Modal : l'objet est suivi et détouré sur tout le plan (SAM 2.1)…"))
        masques = CM.sam2_video(params, video, b, lambda f, t="": prog(0.08 + 0.3 * f, t))
    else:
        masques = masques_local(params, images, b, lambda f, t="": prog(0.08 + 0.3 * f, t), arret)
    masques = [elargir(m) for m in masques[:len(images)]]
    while len(masques) < len(images):
        masques.append(masques[-1])
    fichier_masque = ecrire_video(masques, os.path.join(d, "masque.mp4"), gris=True)
    prog(0.4, _("fal refait seulement la zone (LTX-2.3)…"))
    recu = retoucher_fal(params, video, fichier_masque, phrase, n, lambda f, t="": prog(0.4 + 0.5 * f, t), arret)
    prog(0.92, _("L'image d'origine est recollée hors de la zone…"))
    final = recoller(images, lire_images(recu), masques)
    ecrire_video(final, sortie, son)
    prog(1.0, _("Plan refait."))
    return sortie
