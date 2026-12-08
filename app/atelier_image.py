"""Atelier image (1.4.67, Philippe, 08/12 : « effacer, ajouter un objet qui devient comme vectoriel, l'effet de la lumière
dessus pour ne pas trahir » ; socle commun avec PhilPic ; cloud et local en parallèle ; d'abord photo et image de vidéo).

Rien ici ne dépend du montage : une image (fichier), un masque, des calques. Le logiciel (PhilCut, PhilPic) décide où va le
résultat.

- Effacer : on peint ce qu'il faut effacer. Sur ce poste : remplissage par OpenCV (gratuit, immédiat, bon sur un petit objet
  sur un fond simple) ; un modèle plus fort (LaMa) viendra par le Labo. En cloud : Gemini ou Grok reçoivent l'image et la même
  image où la zone est peinte en rouge (environ 0,04 $).
- Ajouter : un calque (une image, détourée si elle a de la transparence) qu'on place, agrandit et tourne ; il garde son
  fichier source : rien n'est perdu tant qu'on n'a pas « gardé » (« comme vectoriel »).
- Harmoniser la lumière : sur ce poste, les couleurs et la lumière du calque prennent celles de la scène autour de lui
  (moyennes et contrastes en Lab) et une ombre douce se pose dessous ; en cloud, Gemini ou Grok refont le calque dans la
  lumière de la scène, 3 variantes au choix (comme Photoshop)."""
import os

import numpy as np

from .langue import _

PRIX_CLOUD = 0.04             # par image, Gemini ou Grok (indicatif)


# ------------------------------------------------------------------ lecture / écriture
def lire(chemin):
    """Image BGRA (numpy) ; les images sans transparence reçoivent un canal alpha plein."""
    import cv2
    img = cv2.imdecode(np.fromfile(chemin, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError(_("Image illisible : {f}", f=os.path.basename(chemin)))
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGRA)
    elif img.shape[2] == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    return img


def ecrire(img, chemin):
    import cv2
    ok, buf = cv2.imencode(os.path.splitext(chemin)[1] or ".png", img)
    if not ok:
        raise ValueError(chemin)
    buf.tofile(chemin)
    return chemin


def png(img):
    import cv2
    return cv2.imencode(".png", img)[1].tobytes()


def decoder(octets):
    import cv2
    img = cv2.imdecode(np.frombuffer(octets, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError(_("Image renvoyée illisible"))
    return cv2.cvtColor(img, cv2.COLOR_BGR2BGRA) if img.shape[2] == 3 else img


# ------------------------------------------------------------------ effacer
def effacer_local(img, masque, rayon=7):
    """Remplit la zone du masque (uint8, 255 = à effacer) par ce qui l'entoure (OpenCV Telea)."""
    import cv2
    m = (masque > 127).astype(np.uint8) * 255
    m = cv2.dilate(m, np.ones((5, 5), np.uint8), iterations=1)
    bgr = cv2.inpaint(img[:, :, :3], m, rayon, cv2.INPAINT_TELEA)
    return np.dstack([bgr, img[:, :, 3]])


def zone_rouge(img, masque):
    """La même image, la zone à traiter peinte en rouge vif (ce que l'IA cloud doit refaire)."""
    z = img.copy()
    sel = masque > 127
    z[sel, 0], z[sel, 1], z[sel, 2] = 0, 0, 255
    return z


CONSIGNE_EFFACER = ("The second image shows the same picture with an area painted in red. Remove whatever is under the red area in "
                    "the first image and fill it so that it matches its surroundings naturally (same light, texture, perspective). "
                    "Keep everything else exactly identical. Same framing, same size.")


def effacer_cloud(params, img, masque, moteur="gemini", dossier=None):
    """L'objet effacé par Gemini ou Grok (clef de l'utilisateur, coût montré avant par la fenêtre)."""
    from . import ia
    if moteur == "grok":
        import tempfile
        d = dossier or tempfile.mkdtemp(prefix="atelier-image-")
        a, b = ecrire(img, os.path.join(d, "image.png")), ecrire(zone_rouge(img, masque), os.path.join(d, "zone.png"))
        r = ia.generer_image_refs_grok(params, "<IMAGE_0> is the picture to edit. " + CONSIGNE_EFFACER, [a, b],
                                       legendes=["the picture to edit", "the same picture, the area to remove painted in red"])
    else:
        r = ia.retoucher_image(params, png(img), CONSIGNE_EFFACER, png(zone_rouge(img, masque)))
    return _a_la_taille(decoder(r), img)


def _a_la_taille(nouvelle, ref):
    import cv2
    if nouvelle.shape[:2] != ref.shape[:2]:
        nouvelle = cv2.resize(nouvelle, (ref.shape[1], ref.shape[0]), interpolation=cv2.INTER_AREA)
    return nouvelle


# ------------------------------------------------------------------ calques
def poser_calque(fond, calque, cx, cy, echelle=1.0, angle=0.0):
    """Le calque (BGRA) posé sur le fond, centré en (cx, cy) pixels, à l'échelle et à l'angle (degrés, sens horaire) :
    renvoie (image composée, masque du calque sur l'image)."""
    import cv2
    h, w = calque.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), -angle, echelle)
    M[0, 2] += cx - w / 2
    M[1, 2] += cy - h / 2
    H, L = fond.shape[:2]
    c = cv2.warpAffine(calque, M, (L, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    a = c[:, :, 3:4].astype(np.float32) / 255.0
    out = fond.copy()
    out[:, :, :3] = (c[:, :, :3] * a + fond[:, :, :3] * (1 - a)).astype(np.uint8)
    return out, (a[:, :, 0] * 255).astype(np.uint8)


def harmoniser_local(fond, calque, cx, cy, echelle=1.0, angle=0.0, force=0.8, ombre=True):
    """Le calque prend la lumière de la scène autour de lui (transfert de couleur en Lab, dosé), avec une ombre douce."""
    import cv2
    compo, masque = poser_calque(fond, calque, cx, cy, echelle, angle)
    sel = masque > 30
    if not sel.any():
        return compo
    k = max(15, int(0.25 * max(fond.shape[:2])) // 2 * 2 + 1)
    autour = cv2.dilate(sel.astype(np.uint8), np.ones((k, k), np.uint8)) > 0
    autour &= ~sel
    if autour.sum() < 50:
        autour = ~sel
    lab_f = cv2.cvtColor(fond[:, :, :3], cv2.COLOR_BGR2LAB).astype(np.float32)
    lab_c = cv2.cvtColor(compo[:, :, :3], cv2.COLOR_BGR2LAB).astype(np.float32)
    res = lab_c.copy()
    for ch in range(3):
        mc, sc = lab_c[:, :, ch][sel].mean(), lab_c[:, :, ch][sel].std() + 1e-3
        mf, sf = lab_f[:, :, ch][autour].mean(), lab_f[:, :, ch][autour].std() + 1e-3
        nouv = (lab_c[:, :, ch] - mc) * (1 + force * (sf / sc - 1) * (0.6 if ch == 0 else 1.0)) + mc + force * (mf - mc) * (0.7 if ch == 0 else 1.0)
        res[:, :, ch] = np.where(sel, nouv, lab_c[:, :, ch])
    bgr = cv2.cvtColor(np.clip(res, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
    out = compo.copy()
    if ombre:
        H = fond.shape[0]
        decal = max(2, int(H * 0.012))
        om = np.roll(np.roll(masque, decal, axis=0), decal, axis=1).astype(np.float32) / 255.0
        om = cv2.GaussianBlur(om, (0, 0), max(2, H * 0.01)) * 0.45
        om[sel] = 0
        out[:, :, :3] = (out[:, :, :3].astype(np.float32) * (1 - om[:, :, None])).astype(np.uint8)
    a = masque.astype(np.float32)[:, :, None] / 255.0
    out[:, :, :3] = (bgr * a + out[:, :, :3] * (1 - a)).astype(np.uint8)
    return out


CONSIGNE_HARMONISER = ("The second image marks in red the object that was pasted into the first image. Re-light that object so it "
                       "belongs to the scene: match the direction, color and softness of the light, the color tones, the contrast "
                       "and the grain of the photo, and add a natural contact shadow and reflections on the ground. Keep the object's "
                       "shape, identity and position; keep everything else identical. Same framing, same size.")


def harmoniser_cloud(params, compo, masque, moteur="gemini", n=3, dossier=None):
    """n variantes de la scène où le calque a pris la lumière (Gemini ou Grok) : [images]."""
    out = []
    for _i in range(max(1, n)):
        if moteur == "grok":
            from . import ia
            import tempfile
            d = dossier or tempfile.mkdtemp(prefix="atelier-image-")
            a, b = ecrire(compo, os.path.join(d, "compo.png")), ecrire(zone_rouge(compo, masque), os.path.join(d, "objet.png"))
            r = ia.generer_image_refs_grok(params, "<IMAGE_0> is the picture to edit. " + CONSIGNE_HARMONISER, [a, b],
                                           legendes=["the picture to edit", "the same picture, the pasted object painted in red"])
        else:
            from . import ia
            r = ia.retoucher_image(params, png(compo), CONSIGNE_HARMONISER, png(zone_rouge(compo, masque)))
        out.append(_a_la_taille(decoder(r), compo))
    return out


# ------------------------------------------------------------------ le Labo (modèles sur ce poste, essayés avant d'intégrer)
LABO = (("sam2", _("SAM 2 : choisir un objet d'un clic"), _("Masque précis d'un objet ou d'une personne en un clic (Meta, licence Apache 2.0)."),
         "masque"),
        ("lama", _("LaMa : effacer et remplir"), _("Remplissage bien plus naturel qu'OpenCV sur une grande zone (licence Apache 2.0)."),
         "effacer"),
        ("iclight", _("IC-Light v1 : refaire la lumière"), _("La lumière d'un objet refaite d'après la scène (poids OpenRAIL-M ; la v2, "
                                                            "non commerciale, est écartée)."), "lumiere"),
        ("minimax_remover", _("MiniMax-Remover : effacer dans une vidéo"), _("Objet effacé sur tout un plan ; licence à vérifier, "
                                                                            "lourd pour 8 Go de mémoire vidéo."), "video"))


def etat_labo():
    """{clef: installé ?} d'après le catalogue des modèles de l'IA locale (rien n'est téléchargé sans clic)."""
    try:
        from . import packs_ia as PK
        connus = PK.modeles(avec_essai=True)
        return {k: (k in connus, PK.installe(k) if k in connus else False) for k, *_r in LABO}
    except Exception:      # noqa: BLE001
        return {k: (False, False) for k, *_r in LABO}
