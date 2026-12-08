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
import math
import os

import numpy as np

from .langue import _

PRIX_CLOUD = 0.04             # par image, Gemini ou Grok (indicatif)


# ------------------------------------------------------------------ lecture / écriture
def lire(chemin, largeur_svg=1024):
    """Image BGRA (numpy) ; les images sans transparence reçoivent un canal alpha plein. Un dessin vectoriel (SVG) est
    calculé à la largeur demandée : il reste net à toutes les tailles."""
    import cv2
    if chemin.lower().endswith(".svg"):
        return lire_svg(chemin, largeur_svg)
    img = cv2.imdecode(np.fromfile(chemin, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError(_("Image illisible : {f}", f=os.path.basename(chemin)))
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGRA)
    elif img.shape[2] == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    return img


def lire_svg(chemin, largeur):
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    r = QSvgRenderer(chemin)
    if not r.isValid():
        raise ValueError(_("Image illisible : {f}", f=os.path.basename(chemin)))
    t = r.defaultSize()
    w0, h0 = max(1, t.width()), max(1, t.height())
    L = max(8, int(largeur))
    H = max(8, int(round(L * h0 / w0)))
    q = QImage(L, H, QImage.Format_RGBA8888)
    q.fill(Qt.transparent)
    p = QPainter(q)
    p.setRenderHint(QPainter.Antialiasing)
    r.render(p, QRectF(0, 0, L, H))
    p.end()
    a = np.frombuffer(bytes(q.constBits())[: q.bytesPerLine() * H], np.uint8).reshape(H, q.bytesPerLine())[:, :4 * L].reshape(H, L, 4)
    return a[:, :, [2, 1, 0, 3]].copy()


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
def effacer_local(img, masque, rayon=7, params=None):
    """Remplit la zone du masque (uint8, 255 = à effacer) par ce qui l'entoure : LaMa si le modèle est sur ce poste
    (Préférences › IA locale), sinon OpenCV (Telea)."""
    return effacer_local_methode(img, masque, rayon, params)[0]


def effacer_local_methode(img, masque, rayon=7, params=None):
    """(image, « lama » ou « opencv »)."""
    import cv2
    m = (masque > 127).astype(np.uint8) * 255
    m = cv2.dilate(m, np.ones((5, 5), np.uint8), iterations=1)
    cle = modele_labo("effacer", params)
    if cle:
        try:
            return _lama(img, m, cle, params), "lama"
        except Exception:      # noqa: BLE001 : modèle abîmé ou mémoire : OpenCV prend le relais
            pass
    bgr = cv2.inpaint(img[:, :, :3], m, rayon, cv2.INPAINT_TELEA)
    return np.dstack([bgr, img[:, :, 3]]), "opencv"


def _boite(m, marge_rel=0.6, mini=96):
    """Carré autour de la zone (avec du contexte), dans l'image : (x0, y0, x1, y1)."""
    ys, xs = np.nonzero(m)
    H, L = m.shape[:2]
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    c = max(mini, int(max(x1 - x0, y1 - y0) * (1 + 2 * marge_rel)))
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    c = min(c, max(H, L))
    a, b = max(0, min(L - c, cx - c // 2)), max(0, min(H - c, cy - c // 2))
    return a, b, min(L, a + c), min(H, b + c)


def _lama(img, m, cle, params=None):
    """LaMa (Apache 2.0, export ONNX de Carve) : la zone et son contexte passent en 512 × 512, le reste de l'image n'est pas
    touché ; le bord de la zone est fondu."""
    import cv2
    s = _session(cle, "modele", params)
    x0, y0, x1, y1 = _boite(m)
    crop, mc = img[y0:y1, x0:x1, :3], m[y0:y1, x0:x1]
    h, w = crop.shape[:2]
    a = cv2.cvtColor(cv2.resize(crop, (512, 512), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    b = (cv2.resize(mc, (512, 512), interpolation=cv2.INTER_NEAREST) > 127).astype(np.float32)
    ent = {}
    for e in s.get_inputs():
        ent[e.name] = (b[None, None] if "mask" in e.name.lower() or (len(ent) == 1 and "image" in ent) else a.transpose(2, 0, 1)[None])
    y = s.run(None, ent)[0][0].transpose(1, 2, 0)
    if float(y.max()) <= 2.0:
        y = y * 255.0
    y = cv2.cvtColor(np.clip(y, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
    y = cv2.resize(y, (w, h), interpolation=cv2.INTER_CUBIC)
    f = cv2.GaussianBlur((mc > 127).astype(np.float32), (0, 0), 2.0)[:, :, None]
    out = img.copy()
    out[y0:y1, x0:x1, :3] = (y * f + crop * (1 - f)).astype(np.uint8)
    return out


# ------------------------------------------------------------------ choisir un objet d'un clic
def masque_clic(img, x, y, params=None):
    """Masque (uint8) de l'objet sous le clic : SAM 2 si le modèle est sur ce poste, sinon un découpage approximatif
    (OpenCV GrabCut autour du clic). Renvoie (masque, « sam2 » ou « opencv »)."""
    cle = modele_labo("masque", params)
    if cle:
        try:
            return _sam2(img, x, y, cle, params), "sam2"
        except Exception:      # noqa: BLE001
            pass
    return _grabcut(img, x, y), "opencv"


def _grabcut(img, x, y):
    import cv2
    H, L = img.shape[:2]
    k = 640 / max(H, L) if max(H, L) > 640 else 1.0
    petit = cv2.resize(img[:, :, :3], (max(2, int(L * k)), max(2, int(H * k))), interpolation=cv2.INTER_AREA)
    h, w = petit.shape[:2]
    px, py = int(x * k), int(y * k)
    r = int(0.22 * max(h, w))
    rect = (max(0, px - r), max(0, py - r), min(w - 1, px + r) - max(0, px - r), min(h - 1, py + r) - max(0, py - r))
    m = np.zeros((h, w), np.uint8)
    bg, fg = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    try:
        cv2.grabCut(petit, m, rect, bg, fg, 1, cv2.GC_INIT_WITH_RECT)
        cv2.circle(m, (px, py), max(2, r // 12), cv2.GC_FGD, -1)
        cv2.grabCut(petit, m, None, bg, fg, 3, cv2.GC_INIT_WITH_MASK)
    except cv2.error:
        cv2.circle(m, (px, py), r // 2, 1, -1)
    sel = ((m == cv2.GC_FGD) | (m == cv2.GC_PR_FGD)).astype(np.uint8)
    n, lab = cv2.connectedComponents(sel)
    if n > 1 and 0 <= py < h and 0 <= px < w and lab[py, px]:
        sel = (lab == lab[py, px]).astype(np.uint8)
    return cv2.resize(sel * 255, (L, H), interpolation=cv2.INTER_NEAREST)


_ENC = {}


def _sam2(img, x, y, cle, params=None):
    """SAM 2 (Meta, Apache 2.0, export ONNX de samexporter) : l'encodeur tourne une fois par image, le décodeur à chaque clic."""
    import cv2
    H, L = img.shape[:2]
    enc, dec = _session(cle, "encodeur", params), _session(cle, "decodeur", params)
    clef = (id(img), H, L, cle)
    if clef not in _ENC:
        a = cv2.cvtColor(cv2.resize(img[:, :, :3], (1024, 1024), interpolation=cv2.INTER_LINEAR), cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        a = (a - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
        sorties = enc.run(None, {enc.get_inputs()[0].name: a.transpose(2, 0, 1)[None].astype(np.float32)})
        _ENC.clear()
        _ENC[clef] = {o.name: v for o, v in zip(enc.get_outputs(), sorties)}
    feats = _ENC[clef]
    pts = np.array([[[x * 1024.0 / L, y * 1024.0 / H], [0.0, 0.0]]], np.float32)
    labels = np.array([[1, -1]], np.float32)
    ent = {}
    for e in dec.get_inputs():
        n = e.name
        if n in feats:
            v = feats[n]
        elif "coord" in n:
            v = pts
        elif "label" in n:
            v = labels
        elif n == "mask_input":
            v = np.zeros((1, 1, 256, 256), np.float32)
        elif n == "has_mask_input":
            v = np.zeros((1,), np.float32)
        elif "size" in n:
            v = np.array([H, L])
        else:
            continue
        ent[n] = v.astype(np.int64 if "int64" in e.type else np.int32 if "int32" in e.type else np.float32)
    sorties = dec.run(None, ent)
    noms = [o.name for o in dec.get_outputs()]
    masques = sorties[0]
    scores = next((v for n, v in zip(noms, sorties) if "iou" in n or "score" in n), None)
    m = np.asarray(masques)[0]
    k = int(np.argmax(np.asarray(scores).reshape(-1))) if scores is not None and m.ndim == 3 else 0
    m = m[k] if m.ndim == 3 else m
    return cv2.resize(((m > 0).astype(np.uint8) * 255), (L, H), interpolation=cv2.INTER_LINEAR)


_SESSIONS = {}


def _session(cle, role, params=None):
    from . import packs_ia as PK
    if (cle, role) in _SESSIONS:
        return _SESSIONS[(cle, role)]
    import onnxruntime as ort
    nom = ((PK.etat().get(cle) or {}).get("roles") or {}).get(role)
    if not nom:
        raise ValueError(role)
    o = ort.SessionOptions()
    o.intra_op_num_threads = PK.coeurs(params)
    fournisseurs = [x for x in ("DmlExecutionProvider", "CUDAExecutionProvider") if x in ort.get_available_providers()] + ["CPUExecutionProvider"]
    s = ort.InferenceSession(os.path.join(PK.dossier_modele(cle), nom), o, providers=fournisseurs)
    _SESSIONS[(cle, role)] = s
    return s


def modele_labo(genre, params=None):
    """Clef du modèle installé pour ce genre (« masque », « effacer »), ou None."""
    try:
        from . import packs_ia as PK
        if not PK.onnx_present():
            return None
        for k in PK.modeles(genre, avec_essai=True):
            if PK.installe(k):
                return k
    except Exception:      # noqa: BLE001
        pass
    return None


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
    c = cv2.warpAffine(calque, M, (L, H), flags=cv2.INTER_CUBIC if echelle > 1.0 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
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


# ------------------------------------------------------------------ par une phrase (cloud)
CONSIGNE_PHRASE = ("Edit the first image as asked: {demande}. {zone}Keep everything else exactly identical (people, faces, light, "
                   "colors, framing, size). The result must look like an untouched photograph.")


def retoucher_phrase(params, img, masque, demande, moteur="gemini", dossier=None):
    """Une retouche dite en clair (« enlève les fils électriques », « ajoute un oiseau dans la zone rouge ») ; la zone peinte,
    s'il y en a une, dit où agir."""
    from . import ia
    zone = masque is not None and (masque > 127).any()
    consigne = CONSIGNE_PHRASE.format(demande=demande.strip().rstrip("."),
                                      zone="Only change the area painted in red in the second image. " if zone else "")
    if moteur == "grok":
        import tempfile
        d = dossier or tempfile.mkdtemp(prefix="atelier-image-")
        refs = [ecrire(img, os.path.join(d, "image.png"))]
        leg = ["the picture to edit"]
        if zone:
            refs.append(ecrire(zone_rouge(img, masque), os.path.join(d, "zone.png")))
            leg.append("the same picture, the area to change painted in red")
        r = ia.generer_image_refs_grok(params, "<IMAGE_0> is the picture to edit. " + consigne, refs, legendes=leg)
    else:
        r = ia.retoucher_image(params, png(img), consigne, png(zone_rouge(img, masque)) if zone else None)
    return _a_la_taille(decoder(r), img)


# ------------------------------------------------------------------ lumière d'une direction, d'une couleur
DIRECTIONS = (("gauche", _("De la gauche"), (-1, 0)), ("haut_gauche", _("D'en haut à gauche"), (-1, -1)), ("haut", _("D'en haut"), (0, -1)),
              ("haut_droite", _("D'en haut à droite"), (1, -1)), ("droite", _("De la droite"), (1, 0)),
              ("bas_droite", _("D'en bas à droite"), (1, 1)), ("bas", _("D'en bas"), (0, 1)), ("bas_gauche", _("D'en bas à gauche"), (-1, 1)),
              ("face", _("De face"), (0, 0)))


def vecteur(direction):
    return next((v for k, _l, v in DIRECTIONS if k == direction), (-1, -1))


def eclairer(img, direction="haut_gauche", couleur="#ffd9a0", force=0.6, masque=None, params=None, relief=True):
    """Une lumière qui vient d'une direction, avec sa couleur : les surfaces tournées vers elle s'éclairent, les autres
    s'assombrissent. Le relief vient de la carte de profondeur (modèle « Profondeur » de ce poste s'il est installé, sinon
    de la luminosité). Le masque (objet ajouté ou zone peinte) limite la lumière ; sans masque, toute l'image."""
    import cv2
    H, L = img.shape[:2]
    bgr = img[:, :, :3].astype(np.float32) / 255.0
    sx, sy = vecteur(direction)
    n = math.hypot(sx, sy)
    sx, sy = (sx / n, sy / n) if n else (0.0, 0.0)
    elev = 0.55 if n else 1.0
    if relief:
        try:
            from . import creatif as CR
            prof = CR.profondeur(img[:, :, :3], params=params) if modele_labo("profondeur", params) else None
        except Exception:      # noqa: BLE001
            prof = None
        if prof is None:
            prof = cv2.GaussianBlur(cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0, (0, 0), max(2, L / 300))
        prof = cv2.GaussianBlur(prof.astype(np.float32), (0, 0), max(1.5, L / 500))
        k = 0.6 * max(H, L) / 100.0
        gx = cv2.Sobel(prof, cv2.CV_32F, 1, 0, ksize=3) * k
        gy = cv2.Sobel(prof, cv2.CV_32F, 0, 1, ksize=3) * k
        nz = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
        lz = elev
        lv = np.array([sx * (1 - elev * elev) ** 0.5, sy * (1 - elev * elev) ** 0.5, lz], np.float32)
        lv /= np.linalg.norm(lv)
        ombre = np.clip((-gx * nz) * lv[0] + (-gy * nz) * lv[1] + nz * lv[2], 0, 1)
        ombre = (ombre - ombre.mean()) * 1.5 + 0.5
    else:
        ombre = np.full((H, L), 0.5, np.float32)
    yy, xx = np.mgrid[0:H, 0:L].astype(np.float32)
    pente = 0.5 + ((xx / L - 0.5) * sx + (yy / H - 0.5) * sy) if n else np.full((H, L), 0.6, np.float32)
    lum = np.clip(0.5 * ombre + 0.5 * pente, 0, 1)
    c = np.array([int(couleur[5:7], 16), int(couleur[3:5], 16), int(couleur[1:3], 16)], np.float32) / 255.0
    teinte = c / max(1e-3, float(c.max()))
    gain = 1.0 + force * (lum - 0.5) * 1.1
    out = bgr * gain[:, :, None]
    out = out * (1 - force * 0.35 * lum[:, :, None]) + out * teinte[None, None, :] * force * 0.35 * lum[:, :, None] \
        + force * 0.12 * lum[:, :, None] ** 2 * teinte[None, None, :]
    out = np.clip(out, 0, 1)
    if masque is not None:
        a = cv2.GaussianBlur((masque > 127).astype(np.float32), (0, 0), 2.0)[:, :, None]
        out = out * a + bgr * (1 - a)
    res = img.copy()
    res[:, :, :3] = (out * 255).astype(np.uint8)
    return res


# ------------------------------------------------------------------ le Labo (modèles sur ce poste, essayés avant d'intégrer)
LABO = (("masque", _("SAM 2 : choisir un objet d'un clic"), _("Masque précis d'un objet ou d'une personne en un clic (Meta, licence "
                                                                  "Apache 2.0). Sans lui, le clic donne un découpage approximatif.")),
        ("effacer", _("LaMa : effacer et remplir"), _("Remplissage bien plus naturel qu'OpenCV sur une grande zone (licence Apache 2.0).")),
        ("profondeur", _("Profondeur : relief pour la lumière"), _("La lumière suit le relief de la scène (Depth Anything V2, "
                                                                  "Apache 2.0). Sans lui, le relief vient de la luminosité.")))
A_VENIR = ((_("IC-Light : refaire la lumière d'un objet"), _("Demande un moteur d'images complet sur la carte graphique ; en attendant, "
                                                            "« Harmoniser » sur ce poste et la lumière d'une direction.")),
           (_("MiniMax-Remover : effacer dans une vidéo"), _("Objet effacé sur tout un plan ; licence à vérifier, lourd pour 8 Go de "
                                                            "mémoire vidéo.")))


def etat_labo(params=None):
    """{genre: (au catalogue ?, installé ?)} d'après le catalogue des modèles de l'IA locale (rien n'est téléchargé sans clic :
    le téléchargement se fait dans Préférences › IA locale, dossier commun à tous les logiciels PhilFactory)."""
    out = {}
    try:
        from . import packs_ia as PK
        for g, *_r in LABO:
            ms = PK.modeles(g, avec_essai=True)
            out[g] = (bool(ms), any(PK.installe(k) for k in ms))
    except Exception:      # noqa: BLE001
        out = {g: (False, False) for g, *_r in LABO}
    return out
