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


def masque_boite(img, boite, params=None):
    """1.4.77 : masque de l'objet dans une boîte (x0, y0, x1, y1 en pixels) : SAM 2 avec la boîte, sinon GrabCut dans la
    boîte ; pour un objet très fin (fil, câble) la boîte elle-même, un peu resserrée, sert de zone."""
    import cv2
    H, L = img.shape[:2]
    x0, y0, x1, y1 = (int(round(v)) for v in boite)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(L, x1), min(H, y1)
    if x1 - x0 < 3 or y1 - y0 < 3:
        return np.zeros((H, L), np.uint8)
    cle = modele_labo("masque", params)
    if cle:
        try:
            m = _sam2(img, (x0 + x1) / 2, (y0 + y1) / 2, cle, params, boite=(x0, y0, x1, y1))
            m[:y0], m[y1:], m[:, :x0], m[:, x1:] = 0, 0, 0, 0
            if (m > 127).sum() > 0.03 * (x1 - x0) * (y1 - y0):
                return m
        except Exception:      # noqa: BLE001
            pass
    try:
        m = np.zeros((H, L), np.uint8)
        bg, fg = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
        cv2.grabCut(img[:, :, :3].copy(), m, (x0, y0, x1 - x0, y1 - y0), bg, fg, 3, cv2.GC_INIT_WITH_RECT)
        out = np.where((m == cv2.GC_FGD) | (m == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
        if (out > 0).sum() > 0.03 * (x1 - x0) * (y1 - y0):
            return out
    except cv2.error:
        pass
    out = np.zeros((H, L), np.uint8)
    out[y0:y1, x0:x1] = 255
    return out


def _sam2(img, x, y, cle, params=None, boite=None):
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
    if boite is not None:                       # deux coins : étiquettes 2 et 3 (convention SAM)
        bx0, by0, bx1, by1 = boite
        pts = np.array([[[bx0 * 1024.0 / L, by0 * 1024.0 / H], [bx1 * 1024.0 / L, by1 * 1024.0 / H]]], np.float32)
        labels = np.array([[2, 3]], np.float32)
    else:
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


CONSIGNE_EFFETS = (" Also remove everything the object causes in the scene: its cast shadow, its reflection (in water, glass or "
                   "shiny surfaces), footprints, tracks, smoke or ripples, even outside the red area.")
# 1.4.82 (Philippe, 09/12 : « si on enlève un spot, sa lumière aussi ») : la lumière que l'objet émet part avec lui
CONSIGNE_LUMIERE = (" If the object is a light source (lamp, spotlight, screen, candle, headlight, neon), also remove the light it "
                    "emits: its glow and halo, the pool of light it casts on the floor, walls and people, its light rays and lens "
                    "flare. Relight those areas as they would be without that light, consistently with the rest of the scene.")

# 1.4.82 (Philippe, 09/12 : « le retrait des reflets dans un verre, sur une vitre, sur des lunettes ») : consignes envoyées
REFLETS = {
    "vitre": ("Remove the reflections on the window glass (the mirrored scene, sky, lights and people reflected on it) so that "
              "what is behind the glass is seen clearly, as if the glass were perfectly clean and anti-reflective."),
    "lunettes": ("Remove the glare and reflections on the eyeglass lenses (bright spots, reflected windows or screens) so that the "
                 "eyes behind the lenses are clearly visible; keep the frames and the eyes exactly as they are."),
    "brillant": ("Remove the reflections and bright glare on the glass, bottle, metal or other shiny objects so that their real "
                 "surface and color are visible; keep their shape and natural shading."),
    "flare": ("Remove the lens flare, light streaks, ghosting circles and haze caused by a bright light hitting the lens; keep "
              "the light source itself."),
}


def enlever_reflets(params, img, genre, masque=None, moteur="gemini", dossier=None):
    """1.4.82 : reflets enlevés par l'IA cloud (vitre, lunettes, objet brillant, reflet d'objectif) ; avec une zone peinte,
    seulement dans cette zone."""
    return _retouche_cloud(params, img, REFLETS[genre], masque, moteur, dossier)


CONSIGNE_DEFLOU = ("Remove the blur from this photo (camera shake, motion blur or missed focus): make it sharp and clear, as if "
                   "taken with a steady camera and perfect focus. Restore real detail and readable text; keep exactly the same "
                   "objects, faces, expressions, colours and lighting; a natural photographic look.")


def deflouter_cloud(params, img, masque=None, moteur="gemini", dossier=None):
    """1.4.84 : flou défait par l'IA cloud de PhilCut (Gemini ou Grok) ; avec une zone peinte, seulement dans cette zone."""
    return _retouche_cloud(params, img, CONSIGNE_DEFLOU, masque, moteur, dossier)


CADRES = (("16:9", 16 / 9), ("9:16", 9 / 16), ("1:1", 1.0), ("4:3", 4 / 3), ("4:5", 4 / 5))
CONSIGNE_CADRE = ("This picture has a real photo in the middle and plain grey bands around it. Fill the grey bands by continuing "
                  "the photo naturally in every direction: same scene, same light, same perspective, same style, as if the camera "
                  "had a wider view. The photo in the middle stays exactly as it is; the picture fills the frame edge to edge.{plus} Same size.")


def toile_agrandie(img, ratio=None, marge=0.0, ancre=(0.5, 0.5)):
    """La toile plus grande, grise, où l'image est posée : au format `ratio` (largeur / hauteur) si donné, et / ou avec
    `marge` (0,25 = 25 % de plus de chaque côté). ancre : où l'image se place dans les bandes (0,5 = au milieu).
    Renvoie (toile BGRA, x, y) : le coin de l'image dans la toile."""
    h, w = img.shape[:2]
    W, H = int(round(w * (1 + 2 * marge))), int(round(h * (1 + 2 * marge)))
    if ratio:
        if W / H < ratio:
            W = int(round(H * ratio))
        else:
            H = int(round(W / ratio))
    x, y = int(round((W - w) * ancre[0])), int(round((H - h) * ancre[1]))
    toile = np.full((H, W, 4), 128, np.uint8)
    toile[:, :, 3] = 255
    toile[y:y + h, x:x + w, :3] = img[:, :, :3]
    return toile, x, y


def agrandir_cadre(params, img, ratio=None, marge=0.0, ancre=(0.5, 0.5), demande="", moteur="gemini", dossier=None):
    """1.4.85 : le cadre agrandi, les bords inventés par l'IA cloud (Gemini ou Grok) ; la photo d'origine est reposée telle
    quelle au milieu, fondue sur quelques pixels avec ce que l'IA a peint autour."""
    import cv2
    toile, x, y = toile_agrandie(img, ratio, marge, ancre)
    if toile.shape[:2] == img.shape[:2]:
        raise ValueError(_("L'image est déjà à ce format : choisissez un autre format ou une marge."))
    plus = (" In the new areas: " + demande.strip().rstrip(".") + ".") if demande.strip() else ""
    r = _retouche_cloud(params, toile, CONSIGNE_CADRE.format(plus=plus), None, moteur, dossier, suffixe="")
    h, w = img.shape[:2]
    f = max(2, min(h, w) // 60)                              # fondu sur le bord de la photo d'origine
    a = np.zeros(toile.shape[:2], np.float32)
    a[y + f:y + h - f, x + f:x + w - f] = 1.0
    a = cv2.GaussianBlur(a, (0, 0), f / 2)[..., None]
    out = r.copy()
    base = toile[:, :, :3].astype(np.float32)
    out[:, :, :3] = (base * a + r[:, :, :3].astype(np.float32) * (1 - a)).round().astype(np.uint8)
    if out.shape[2] == 4:
        out[:, :, 3] = 255
    return out


# ------------------------------------------------------------------ 1.4.95 : une zone retouchée, le reste intact
from . import registre_ia as REG
NANO3 = REG.modele("image_objet")          # Google, 8 décembre 2026 : retouche d'un seul objet, fond transparent natif
NANO3_FAL = REG.modele("image_objet_fal")
MOTEURS_RETOUCHE = (("nano3", "Nano Banana 3"), ("gemini", "Gemini"), ("grok", "Grok"))


def recoller(orig, nouvelle, masque, marge=None):
    """Hors de la zone (un peu élargie, bords adoucis), l'image d'origine pixel pour pixel ; dedans, la retouche.
    Demande de Philippe (11/12 : « on ne sélectionne que la canette de Coca… le reste n'est pas recréé ») : garantie quel
    que soit le modèle."""
    import cv2
    if masque is None or not (masque > 127).any():
        return nouvelle
    H, L = orig.shape[:2]
    nouvelle = _a_la_taille(nouvelle, orig)
    r = int(marge or max(3, round(0.008 * max(H, L))))
    m = (masque > 127).astype(np.uint8)
    m1 = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
    a = cv2.GaussianBlur(m1.astype(np.float32), (0, 0), max(1.0, r / 2.0))
    a[m > 0] = 1.0
    a[cv2.dilate(m1, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))) == 0] = 0.0
    a = a[:, :, None]
    out = orig.astype(np.float32) * (1.0 - a) + nouvelle[:, :, :orig.shape[2]].astype(np.float32) * a
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def _masque_blanc(masque):
    """Masque binaire pour les modèles : blanc = à changer, noir = à garder."""
    return np.where(masque > 127, 255, 0).astype(np.uint8)


def _nano3(params, img, consigne, masque=None, dossier=None, fond=None):
    """Nano Banana 3 : chez fal avec le vrai masque si la clef fal est là, sinon par la clef Gemini (zone peinte en rouge).
    fond="transparent" : fond transparent natif (fal)."""
    import tempfile
    from . import generateurs_video as GV, ia
    cle = GV.clef(params, "fal")
    if cle:
        d = dossier or tempfile.mkdtemp(prefix="atelier-image-")
        corps = {"prompt": consigne, "image_urls": [GV.televerser(cle, ecrire(img, os.path.join(d, "image.png")))],
                 "output_format": "png", "num_images": 1}
        if masque is not None and (masque > 127).any():
            import cv2
            ch = os.path.join(d, "masque.png")
            cv2.imwrite(ch, _masque_blanc(masque))
            corps["mask_url"] = GV.televerser(cle, ch)
        if fond:
            corps["background"] = fond
        r = GV.demande_fal(cle, NANO3_FAL, corps)
        url = ((r.get("images") or [{}])[0]).get("url")
        if not url:
            raise ValueError(_("Nano Banana 3 n'a pas renvoyé d'image."))
        sortie = GV.telecharger(url, os.path.join(d, "nano3.png"))
        with open(sortie, "rb") as f:
            return f.read()
    zone = zone_rouge(img, masque) if masque is not None and (masque > 127).any() else None
    return ia.retoucher_image(params, png(img), consigne, png(zone) if zone is not None else None, modeles=[NANO3])


# ------------------------------------------------------------------ 1.4.95 : la zone redessinée dans un style
STYLES = (("cartoon", _("Cartoon"), "a clean cartoon illustration, bold smooth outlines, flat bright colours"),
          ("dessin3d", _("Dessin animé 3D"), "a polished 3D animated-film character render, soft studio light"),
          ("manga", _("Manga"), "a Japanese manga and anime drawing, clean ink lines, cel shading"),
          ("aquarelle", _("Aquarelle"), "a delicate watercolour painting on paper"),
          # 1.4.127 (Philippe, 14/12 : « cartoon type Warner des années 60 ») : une manière de dessiner, jamais un studio
          ("cartoon60", _("Cartoon américain années 60"), "a classic 1960s American theatrical cartoon drawing: thick confident "
                                                           "black ink outlines, flat saturated colours, exaggerated friendly features, "
                                                           "simple shapes, limited-animation look"),
          ("ligne_claire", _("Ligne claire (BD franco-belge)"), "a Franco-Belgian clear-line comic drawing: even thin black "
                                                               "outlines, flat colours, no hatching, precise and readable"),
          ("realiste", _("Réaliste"), "a realistic, natural photograph"),
          ("charte", _("Ma charte"), "a clean modern flat illustration in the given brand colours"),
          ("libre", _("Autre (écrit à côté)"), ""))


def consigne_style(style, libre="", couleurs="", force=1.0):
    """1.4.133 : force du style (Philippe, 14/12 : « curseur de force du restyle ») : faible = une touche du style, le dessin et
    les couleurs d'origine presque gardés ; forte = le style entier."""
    desc = next((d for k, _l, d in STYLES if k == style), "")
    if style == "charte" and couleurs:
        desc += f" ({couleurs})"
    libre = (libre or "").strip()
    if not desc and not libre:
        desc = STYLES[0][2]
    texte = ", ".join(x for x in (desc, libre) if x)
    f = float(force)
    if f < 0.4:
        return f"a subtle touch of this style ({texte}), keeping the original drawing, details and colours almost unchanged"
    if f < 0.75:
        return f"a moderate version of this style ({texte}), keeping the original shapes and most details"
    return texte


def styliser_zone(params, img, masque=None, style="cartoon", libre="", transparent=True, moteur="nano3", dossier=None,
                  couleurs="", force=1.0):
    """1.4.95 (Philippe, 11/12 : « j'ai des photos, je me sers d'une partie de la photo et on crée ensuite un cartoon de cette
    sélection, ou les visages en cartoon vus de côté ») : la zone choisie (ou toute l'image) redessinée dans un style, SEULE ;
    fond transparent si demandé. Renvoie une image BGRA."""
    import tempfile
    import cv2
    from . import ia
    d = dossier or tempfile.mkdtemp(prefix="atelier-style-")
    if masque is not None and (masque > 127).any():
        _f, obj, _xy = detacher(img, masque, params, remplir=False)
    else:
        obj = img.copy()
    a = obj[:, :, 3:4].astype(np.float32) / 255.0                 # le sujet seul, sur un gris neutre, comme modèle
    ref = (obj[:, :, :3].astype(np.float32) * a + 128.0 * (1 - a)).astype(np.uint8)
    h, w = ref.shape[:2]
    if max(h, w) < 512:                                            # une petite zone : agrandie pour que l'IA la lise bien
        k = 512.0 / max(h, w)
        ref = cv2.resize(ref, (int(w * k), int(h * k)), interpolation=cv2.INTER_CUBIC)
    ref = cv2.cvtColor(ref, cv2.COLOR_BGR2BGRA)
    fond = ("on a fully transparent background" if transparent and moteur == "nano3" and _cle_fal(params)
            else "on a perfectly uniform pure green (#00FF00) background, evenly lit" if transparent
            else "on a simple plain background")
    consigne = (f"Redraw the subject of this image as {consigne_style(style, libre, couleurs, force)}. Keep it recognisable: same "
                f"subject, same shape, colours, markings, face and pose unless asked otherwise. The subject alone, whole and "
                f"centred, {fond}, clean picture.")
    if moteur == "nano3":
        octets = _nano3(params, ref, consigne, None, d, fond="transparent" if transparent and _cle_fal(params) else None)
    elif moteur == "grok":
        octets = ia.generer_image_refs_grok(params, "<IMAGE_0> is the subject. " + consigne, [ecrire(ref, os.path.join(d, "ref.png"))],
                                            legendes=["the subject to redraw"])
    else:
        octets = ia.retoucher_image(params, png(ref), consigne)
    res = decoder(octets)
    if transparent and res[:, :, 3].min() > 250:                   # pas de transparence native : le vert est retiré
        from .motion_pro import retirer_vert
        brut = ecrire(res, os.path.join(d, "style_brut.png"))
        retirer_vert(brut, os.path.join(d, "style.png"))
        res = lire(os.path.join(d, "style.png"))
    return res


def detourer_cloud(params, img, dossier=None):
    """1.4.180 : retrait du fond par Nano Banana 3 (cas difficiles : cheveux, verre, sujet de la couleur du fond). Le sujet est
    demandé seul, sans changement, sur fond transparent (fal) ou vert uni (retiré ensuite) ; l'appelant ne garde que la forme
    (fond.appliquer_decoupe) : les pixels restent ceux de l'original. Renvoie l'image BGRA de l'IA."""
    import tempfile
    d = dossier or tempfile.mkdtemp(prefix="atelier-fond-")
    natif = bool(_cle_fal(params))
    fond = ("on a fully transparent background" if natif
            else "on a perfectly uniform pure green (#00FF00) background, evenly lit, with no green spill on the subject")
    consigne = ("Remove the background of this picture. Keep the main subject EXACTLY as it is: same position, same size, same "
                f"framing, same pixels, nothing redrawn, nothing added, nothing moved. Output the subject alone {fond}.")
    src = img if img.shape[2] == 4 else np.dstack([img, np.full(img.shape[:2], 255, np.uint8)])
    res = decoder(_nano3(params, src, consigne, None, d, fond="transparent" if natif else None))
    if res[:, :, 3].min() > 250:                                   # pas de transparence native : le vert est retiré
        from .motion_pro import retirer_vert
        retirer_vert(ecrire(res, os.path.join(d, "fond_brut.png")), os.path.join(d, "fond.png"))
        res = lire(os.path.join(d, "fond.png"))
    return res


SENS_TETE = {"droite": "seen in strict profile, facing to the RIGHT of the picture",
             "gauche": "seen in strict profile, facing to the LEFT of the picture",
             "face": "seen from the front, facing the camera"}


def tete_logo(params, img, masque=None, sens="droite", style="cartoon60", libre="", moteur="nano3", dossier=None):
    """1.4.127 (Philippe, 14/12 : « de cette photo, seulement les visages, en cartoon, de profil regardant vers la droite ») :
    la tête de la zone choisie, en UN passage (style, angle, fond transparent) : moins cher et le visage ne dérive pas entre
    deux retouches. Image BGRA."""
    quoi = ("only the head (with a hint of neck), " + SENS_TETE.get(sens, SENS_TETE["droite"]) +
            ", as a character logo / mascot head with clean edges; keep the person recognisable (hair, glasses, beard, "
            "headset, cap…)")
    return styliser_zone(params, img, masque, style, (libre + "; " if libre else "") + quoi, True, moteur, dossier)


def miroir(img):
    """1.4.127 : l'image retournée gauche-droite (miroir) ; garde la transparence."""
    import cv2
    return cv2.flip(img, 1)


def _cle_fal(params):
    from . import generateurs_video as GV
    return bool(GV.clef(params, "fal"))


def _retouche_cloud(params, img, consigne, masque=None, moteur="gemini", dossier=None,
                    suffixe=" Keep everything else exactly identical. Same framing, same size.", garder_reste=True):
    """Une retouche par consigne (Nano Banana 3, Gemini ou Grok), limitée à la zone peinte s'il y en a une ; l'image rendue à
    sa taille ; 1.4.95 : hors de la zone, l'image d'origine est recollée (garder_reste)."""
    from . import ia
    if moteur == "nano3":
        zone = masque is not None and (masque > 127).any()
        c = consigne + (" Only change the masked area; keep everything else exactly identical." if zone else suffixe)
        r = _a_la_taille(decoder(_nano3(params, img, c, masque, dossier)), img)
        return recoller(img, r, masque) if garder_reste and zone else r
    if masque is not None and masque.max() > 0:
        consigne = ("The second image shows the same picture with an area painted in red. " + consigne +
                    " Only change the red area; keep everything else exactly identical. Same framing, same size.")
        zone = zone_rouge(img, masque)
    else:
        consigne += suffixe
        zone = None
    if moteur == "grok":
        import tempfile
        d = dossier or tempfile.mkdtemp(prefix="atelier-image-")
        refs = [ecrire(img, os.path.join(d, "image.png"))] + ([ecrire(zone, os.path.join(d, "zone.png"))] if zone is not None else [])
        r = ia.generer_image_refs_grok(params, "<IMAGE_0> is the picture to edit. " + consigne, refs,
                                       legendes=["the picture to edit", "the same picture, the area to change painted in red"][:len(refs)])
    else:
        r = ia.retoucher_image(params, png(img), consigne, png(zone) if zone is not None else None)
    r = _a_la_taille(decoder(r), img)
    return recoller(img, r, masque) if garder_reste and zone is not None else r


def trouver_halo(img, masque):
    """1.4.82 : la lumière qu'un objet lumineux répand autour de lui (halo, tache de lumière) : la zone autour de l'objet
    nettement plus claire que le reste de son voisinage, reliée à l'objet. Renvoie un masque (0/255) ou None."""
    import cv2
    m = (masque > 127).astype(np.uint8)
    if m.sum() < 20:
        return None
    ys, xs = np.nonzero(m)
    taille = max(ys.max() - ys.min(), xs.max() - xs.min()) + 1
    L = cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2LAB)[:, :, 0].astype(np.float32)
    proche = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(taille * 8) | 1,) * 2)) > 0   # rayon 4 tailles
    loin = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(taille * 14) | 1,) * 2)) > 0
    anneau = loin & ~proche
    if anneau.sum() < 50:
        anneau = ~proche                       # objet grand dans l'image : le reste de l'image sert de référence
    if anneau.sum() < 50:
        return None
    fond = float(np.median(L[anneau]))
    ecart = float(np.std(L[anneau])) + 4
    clair = ((L > fond + max(14.0, 1.2 * ecart)) & proche & (m == 0)).astype(np.uint8)
    clair = cv2.morphologyEx(clair, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, etiq = cv2.connectedComponents(np.maximum(clair, m))
    lies = set(np.unique(etiq[m > 0])) - {0}
    halo = (np.isin(etiq, list(lies)) & (clair > 0)).astype(np.uint8)
    if halo.sum() < max(30, 0.05 * m.sum()):
        return None
    halo = cv2.dilate(halo, np.ones((5, 5), np.uint8))
    return halo * 255


def effacer_cloud(params, img, masque, moteur="gemini", dossier=None, avec_effets=False, avec_lumiere=False):
    """L'objet effacé par Gemini ou Grok (clef de l'utilisateur, coût montré avant par la fenêtre) ; avec_effets (1.4.75) :
    son ombre, son reflet et ses traces aussi ; avec_lumiere (1.4.82) : la lumière qu'il émet aussi."""
    from . import ia
    consigne = CONSIGNE_EFFACER + (CONSIGNE_EFFETS if avec_effets else "") + (CONSIGNE_LUMIERE if avec_lumiere else "")
    if moteur == "grok":
        import tempfile
        d = dossier or tempfile.mkdtemp(prefix="atelier-image-")
        a, b = ecrire(img, os.path.join(d, "image.png")), ecrire(zone_rouge(img, masque), os.path.join(d, "zone.png"))
        r = ia.generer_image_refs_grok(params, "<IMAGE_0> is the picture to edit. " + consigne, [a, b],
                                       legendes=["the picture to edit", "the same picture, the area to remove painted in red"])
    else:
        r = ia.retoucher_image(params, png(img), consigne, png(zone_rouge(img, masque)))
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


def poser_quad(fond, calque, quad):
    """1.4.69 : le calque (BGRA) posé sur le fond dans le quadrilatère quad = 4 points (haut-gauche, haut-droit, bas-droit,
    bas-gauche) en pixels du fond : taille, rotation et perspective (inclinaison 3D) en une seule déformation, calculée depuis
    l'original (pas de perte en agrandissant). Renvoie (image composée, masque du calque sur l'image)."""
    import cv2
    h, w = calque.shape[:2]
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    M = cv2.getPerspectiveTransform(src, np.float32(quad))
    H, L = fond.shape[:2]
    larg = max(np.linalg.norm(np.float32(quad[1]) - np.float32(quad[0])), 1.0)
    c = cv2.warpPerspective(calque, M, (L, H), flags=cv2.INTER_CUBIC if larg > w else cv2.INTER_AREA if larg < w * 0.5 else cv2.INTER_LINEAR,
                            borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    a = c[:, :, 3:4].astype(np.float32) / 255.0
    out = fond.copy()
    out[:, :, :3] = (c[:, :, :3] * a + fond[:, :, :3] * (1 - a)).astype(np.uint8)
    return out, (a[:, :, 0] * 255).astype(np.uint8)


def detacher(img, masque, params=None, remplir=True):
    """1.4.69 (Philippe, 08/12 : « je prends sur cette image un morceau, un personnage, le pilote, je le déplace ») : ce qui est
    choisi devient un objet (BGRA détouré, recadré) ; derrière, le trou est rempli (LaMa ou OpenCV). Renvoie
    (image sans l'objet, objet, (x0, y0) de son coin dans l'image)."""
    import cv2
    m = (masque > 127).astype(np.uint8)
    ys, xs = np.nonzero(m)
    if not len(xs):
        raise ValueError(_("Choisissez d'abord la zone (pinceau, lasso ou un clic sur l'objet)."))
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    if ((masque > 12) & (masque < 243)).mean() > 0.0005:      # 1.4.133 : bord progressif (contour affiné) gardé tel quel
        alpha = masque.astype(np.float32) / 255.0
    else:
        alpha = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 0.8)
    obj = img[y0:y1, x0:x1].copy()
    obj[:, :, 3] = (np.clip(alpha[y0:y1, x0:x1], 0, 1) * img[y0:y1, x0:x1, 3]).astype(np.uint8)
    fond = effacer_local(img, m * 255, params=params) if remplir else img.copy()
    return fond, obj, (int(x0), int(y0))


def harmoniser_local(fond, calque, cx, cy, echelle=1.0, angle=0.0, force=0.8, ombre=True):
    """Le calque prend la lumière de la scène autour de lui (transfert de couleur en Lab, dosé), avec une ombre douce."""
    compo, masque = poser_calque(fond, calque, cx, cy, echelle, angle)
    return harmoniser_compo(fond, compo, masque, force, ombre)


def _scunet(rgb01, s, tuile=512, marge=32):
    """SCUNet (ONNX, entrée [1, 3, H, W] en 0..1) par tuiles qui se chevauchent ; chaque tuile est complétée (miroir) à un
    multiple de 64 : les fenêtres du Swin ne passent pas autrement (essai réel du 09/12 : « Reshape » refusé à 8)."""
    return _par_tuiles(rgb01, s, tuile, marge, 64)


def _par_tuiles(rgb01, s, tuile=512, marge=32, multiple=64, mini=0):
    """Un modèle image → image (ONNX, [1, 3, H, W] en 0..1) passé par tuiles qui se chevauchent, fondues entre elles. Si le
    modèle attend une taille fixe, chaque tuile est complétée (miroir) à cette taille."""
    fixe = getattr(s.get_inputs()[0], "shape", None) or []
    if len(fixe) == 4 and isinstance(fixe[2], int) and isinstance(fixe[3], int) and fixe[2] > 0:
        tuile, multiple = min(fixe[2], fixe[3]), None
        marge = min(marge, tuile // 8)
    H, W = rgb01.shape[:2]
    nom_e, nom_s = s.get_inputs()[0].name, s.get_outputs()[0].name
    out = np.zeros_like(rgb01)
    poids = np.zeros((H, W, 1), np.float32)
    pas = tuile - 2 * marge
    for y in range(0, H, pas):
        for x in range(0, W, pas):
            ya, xa = max(0, y - marge), max(0, x - marge)
            yb, xb = min(H, y + pas + marge), min(W, x + pas + marge)
            t = rgb01[ya:yb, xa:xb]
            if multiple:
                ph, pw = (-t.shape[0]) % multiple, (-t.shape[1]) % multiple
            else:
                ph, pw = tuile - t.shape[0], tuile - t.shape[1]
            ph, pw = max(ph, mini - t.shape[0]), max(pw, mini - t.shape[1])   # taille minimale demandée par le modèle
            tp = np.pad(t, ((0, ph), (0, pw), (0, 0)), mode="reflect") if (ph or pw) else t
            r = s.run([nom_s], {nom_e: tp.transpose(2, 0, 1)[None].astype(np.float32)})[0][0].transpose(1, 2, 0)
            r = r[:t.shape[0], :t.shape[1]]
            def rampe(n, bord_a, bord_b):
                v = np.ones(n, np.float32)
                k = min(marge, n // 2)
                if k > 0 and not bord_a:
                    v[:k] = np.linspace(0.05, 1, k)
                if k > 0 and not bord_b:
                    v[n - k:] = np.minimum(v[n - k:], np.linspace(1, 0.05, k))
                return v
            w_ = (rampe(t.shape[0], ya == 0, yb == H)[:, None] * rampe(t.shape[1], xa == 0, xb == W)[None, :])[..., None]
            out[ya:yb, xa:xb] += r * w_
            poids[ya:yb, xa:xb] += w_
    return out / np.maximum(poids, 1e-6)


# ------------------------------------------------------------------ 1.4.77 : distractions (repérées par le cloud)
PRIX_REPERAGE = 0.01             # une image envoyée, une courte réponse en texte (indicatif)
TYPES_DISTRACTIONS = ("personne", "vehicule", "fil", "panneau", "poubelle", "poteau", "cone", "tache", "animal", "objet")
CONSIGNE_DISTRACTIONS = (
    "You are a photo retoucher. List the distracting elements a photographer would remove from this photo to clean it up: "
    "people in the background (never the main subject), parked or passing vehicles, power lines, cables and wires, poles, "
    "signs, trash bins, traffic cones, litter, sensor dust spots, stray birds or animals, and any other clutter. "
    "Never list the main subject. Answer with JSON: {\"elements\": [{\"nom\": short name in French, \"type\": one of "
    "[personne, vehicule, fil, panneau, poubelle, poteau, cone, tache, animal, objet], \"box_2d\": [ymin, xmin, ymax, xmax] "
    "normalized 0-1000}]}. At most 20 elements; an empty list if the photo is clean.")


def reperer_distractions(params, img):
    """La photo est envoyée à l'IA (Gemini de préférence : ses boîtes sont précises), qui renvoie les distractions et leur
    boîte. Renvoie [{"nom", "type", "boite": (x0, y0, x1, y1) en pixels}]."""
    from . import ia
    H, L = img.shape[:2]
    ms = [m for m in ia.moteurs(params) if m[0] == "gemini"] or None
    r = ia.demander(params, CONSIGNE_DISTRACTIONS, "Photo to clean up.", [png(img)], json_attendu=True, max_jetons=3000,
                    moteurs_choisis=ms)
    out = []
    for e in (r or {}).get("elements", [])[:20]:
        try:
            y0, x0, y1, x1 = (float(v) for v in e.get("box_2d", [])[:4])
        except (TypeError, ValueError):
            continue
        b = (min(x0, x1) * L / 1000.0, min(y0, y1) * H / 1000.0, max(x0, x1) * L / 1000.0, max(y0, y1) * H / 1000.0)
        if b[2] - b[0] < 2 or b[3] - b[1] < 2:
            continue
        t = str(e.get("type") or "objet").lower()
        out.append({"nom": str(e.get("nom") or t)[:40], "type": t if t in TYPES_DISTRACTIONS else "objet", "boite": b})
    return out


def masque_distractions(img, elements, params=None, marge=6):
    """Masque de l'ensemble des distractions cochées (hors fils), prêt pour effacer sur ce poste."""
    import cv2
    H, L = img.shape[:2]
    tout = np.zeros((H, L), np.uint8)
    for e in elements:
        if e.get("type") == "fil":
            continue
        tout = np.maximum(tout, masque_boite(img, e["boite"], params))
    if marge and tout.any():
        tout = cv2.dilate(tout, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * marge + 1, 2 * marge + 1)))
    return tout


def masque_fils(img, elements, marge=4):
    """Zone des fils et câbles cochés (leurs boîtes), pour l'effacement en cloud."""
    H, L = img.shape[:2]
    m = np.zeros((H, L), np.uint8)
    for e in elements:
        if e.get("type") == "fil":
            x0, y0, x1, y1 = (int(round(v)) for v in e["boite"])
            m[max(0, y0 - marge):min(H, y1 + marge), max(0, x0 - marge):min(L, x1 + marge)] = 255
    return m


CONSIGNE_FILS = ("Remove the power lines, cables and wires inside the red area, and fill naturally (sky, walls, trees behind). "
                 "Keep everything else identical.")


# ------------------------------------------------------------------ 1.4.77 : ombre et reflet d'un objet (sans modèle)
def trouver_reflet(img, masque, seuil=0.5):
    """Le reflet (eau calme, vitre, sol brillant) est l'objet retourné, juste sous sa base : on cherche l'objet retourné
    dans la bande sous lui (corrélation normalisée, qui ignore l'assombrissement du reflet). Renvoie un masque, ou None."""
    import cv2
    ys, xs = np.nonzero(masque > 127)
    if len(xs) < 30:
        return None
    H, W = masque.shape[:2]
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    w, h = x1 - x0, y1 - y0
    if h < 8 or w < 8:
        return None
    gris = cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2GRAY).astype(np.float32)
    modele = cv2.flip(gris[y0:y1, x0:x1], 0)
    m_modele = cv2.flip((masque[y0:y1, x0:x1] > 127).astype(np.uint8), 0)
    if float(modele[m_modele > 0].std()) < 4:        # objet uni : un reflet ne se distingue pas d'une tache
        return None
    za, zb = max(0, x0 - w // 3), min(W, x1 + w // 3)
    ya, yb = y1 - max(2, h // 10), min(H, y1 + int(h * 1.35))
    if yb - ya < h or zb - za < w:
        return None
    zone = gris[ya:yb, za:zb]
    try:
        r = cv2.matchTemplate(zone, modele, cv2.TM_CCORR_NORMED, mask=m_modele.astype(np.float32))
        r2 = cv2.matchTemplate(zone - zone.mean(), modele - modele.mean(), cv2.TM_CCOEFF_NORMED)
    except cv2.error:
        return None
    r = np.nan_to_num(r2, nan=-1.0)
    _mn, sc, _l, (dx, dy) = cv2.minMaxLoc(r)
    gy, gx = ya + dy, za + dx
    if sc < seuil or gy - y1 > h * 0.3 or abs(gx - x0) > w * 0.25:
        return None
    out = np.zeros((H, W), np.uint8)
    hh, ww = min(h, H - gy), min(w, W - gx)
    out[gy:gy + hh, gx:gx + ww] = m_modele[:hh, :ww] * 255
    out = cv2.dilate(out, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    out[masque > 127] = 0
    return out if (out > 0).sum() > 0.1 * (masque > 127).sum() else None


def trouver_ombre(img, masque):
    """L'ombre portée : une zone plus sombre que le sol autour, de même couleur, collée à l'objet (surtout à son pied).
    Marche sur une ombre nette (soleil) ; une ombre très douce passe souvent inaperçue. Renvoie un masque, ou None."""
    import cv2
    sel = masque > 127
    ys, xs = np.nonzero(sel)
    if len(xs) < 30:
        return None
    H, W = masque.shape[:2]
    taille = max(xs.max() - xs.min(), ys.max() - ys.min()) + 1
    k = int(taille * 1.2) | 1
    autour = cv2.dilate(sel.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))) > 0
    autour &= ~sel
    pied = ys.max()
    autour[: max(0, int(pied - 0.15 * (pied - ys.min()))), :] = False       # le sol, au niveau du pied (pas le mur derrière)
    if autour.sum() < 50:
        return None
    lab = cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2LAB).astype(np.float32)
    L, A, B = lab[..., 0], lab[..., 1], lab[..., 2]
    ref_l = np.percentile(L[autour], 60)
    clair = autour & (L >= ref_l * 0.9)
    if clair.sum() < 30:
        return None
    ra, rb = np.median(A[clair]), np.median(B[clair])
    cand = autour & (L < ref_l * 0.78) & (L > ref_l * 0.12) & (np.abs(A - ra) < 16) & (np.abs(B - rb) < 20)
    cand = cv2.morphologyEx(cand.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    cand = cv2.morphologyEx(cand, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    bord = cv2.dilate(sel.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    bas = np.zeros_like(bord)
    bas[int(ys.min() + 0.5 * (ys.max() - ys.min())):, :] = True           # collée à la moitié basse de l'objet
    n, lab_cc, stats, _c = cv2.connectedComponentsWithStats(cand, connectivity=8)
    out = np.zeros((H, W), np.uint8)
    for i in range(1, n):
        comp = lab_cc == i
        if stats[i, cv2.CC_STAT_AREA] < 0.05 * sel.sum():
            continue
        if (comp & bord & bas).any():
            out[comp] = 255
    if not out.any():
        return None
    return cv2.dilate(out, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))


def trouver_effets(img, masque):
    """{« ombre », « reflet », « lumiere » (1.4.82) : masque | None} pour l'objet du masque."""
    try:
        reflet = trouver_reflet(img, masque)
    except Exception:      # noqa: BLE001
        reflet = None
    try:
        ombre = trouver_ombre(img, masque if reflet is None else np.maximum(masque, reflet))
    except Exception:      # noqa: BLE001
        ombre = None
    try:
        halo = trouver_halo(img, masque)
    except Exception:      # noqa: BLE001
        halo = None
    return {"ombre": ombre, "reflet": reflet, "lumiere": halo}


def poussieres(img, force=0.6, masque=None):
    """1.4.133 (Philippe, 14/12 : « poussières et rayures automatiques en local ») : les petites taches claires ou sombres et
    les rayures fines (photo scannée, vieux tirage, capteur sale) repérées par comparaison avec leur voisinage, puis bouchées
    à partir des pixels autour. Les détails plus gros (yeux, lettres, textures) ne sont pas touchés. Renvoie (image, nombre)."""
    import cv2
    H, L = img.shape[:2]
    gris = cv2.cvtColor(np.ascontiguousarray(img[:, :, :3]), cv2.COLOR_BGR2GRAY)
    k = max(5, int(max(H, L) / 300) | 1)
    noyau = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    seuil = 18 + 40 * (1 - max(0.0, min(1.0, float(force))))
    clair = cv2.morphologyEx(gris, cv2.MORPH_TOPHAT, noyau) > seuil
    sombre = cv2.morphologyEx(gris, cv2.MORPH_BLACKHAT, noyau) > seuil
    brut = (clair | sombre).astype(np.uint8)
    n, etiq, stats, _c = cv2.connectedComponentsWithStats(brut, connectivity=8)
    aire_max = max(6, int(k * k * 0.6))
    garde = np.zeros(n, bool)
    for i in range(1, n):
        w, h, a = stats[i, 2], stats[i, 3], stats[i, 4]
        fin = max(w, h) >= 4 * max(1, min(w, h)) and a <= max(w, h) * max(2, k // 3)     # une rayure : longue et fine
        garde[i] = a <= aire_max or fin
    defauts = garde[etiq].astype(np.uint8) * 255
    if masque is not None and (masque > 127).any():
        defauts = np.where(masque > 127, defauts, 0).astype(np.uint8)
    nb = int(garde.sum())
    if not nb:
        return img.copy(), 0
    defauts = cv2.dilate(defauts, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    out = img.copy()
    out[:, :, :3] = cv2.inpaint(np.ascontiguousarray(img[:, :, :3]), defauts, 3, cv2.INPAINT_TELEA)
    return out, nb


def debruiter(img, force=1.0, params=None):
    """1.4.75 : bruit et grain (photo de nuit, JPEG compressé) réduits ; SCUNet (Apache 2.0) s'il est sur ce poste, sinon OpenCV.
    force (0 à 1) : mélange avec l'image d'origine. Renvoie (image, « scunet » | « opencv »)."""
    import cv2
    bgr = img[:, :, :3]
    cle = modele_labo("debruiter", params)
    if cle:
        try:
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
            d = _scunet(rgb, _session(cle, "modele", params))
            d = cv2.cvtColor((np.clip(d, 0, 1) * 255).round().astype(np.uint8), cv2.COLOR_RGB2BGR)
            meth = "scunet"
        except Exception as e:      # noqa: BLE001
            from .journal import ecrire
            ecrire("atelier image", f"SCUNet : {e}")
            cle = None
    if not cle:
        d = cv2.fastNlMeansDenoisingColored(bgr, None, 7, 7, 7, 21)
        meth = "opencv"
    f = max(0.0, min(1.0, float(force)))
    out = img.copy()
    out[:, :, :3] = (d.astype(np.float32) * f + bgr.astype(np.float32) * (1 - f)).round().astype(np.uint8)
    return out, meth


_MINI_NAFNET = []


def _nafnet(rgb01, s):
    """NAFNet par tuiles. L'export ONNX garde la taille de moyenne de ses « attentions » fixée à l'export : une tuile trop
    petite casse (« Pad … dimension 0 », essai réel du 09/12) ; on agrandit alors les tuiles (complétées en miroir), et la
    taille qui passe est retenue pour la suite."""
    essais = _MINI_NAFNET[:1] or [0, 768, 1024, 1536, 2048]
    derniere = None
    for mini in essais:
        try:
            d = _par_tuiles(rgb01, s, max(512, mini), 32, 32, mini)
            if not _MINI_NAFNET:
                _MINI_NAFNET.append(mini)
            return d
        except Exception as e:      # noqa: BLE001
            if "Pad" not in str(e) and "dimension" not in str(e):
                raise
            derniere = e
    raise derniere


def deflouter(img, force=1.0, params=None):
    """1.4.82 : flou de bougé ou de mise au point réduit ; NAFNet (MIT, export ONNX d'OpenCV) s'il est sur ce poste, sinon
    OpenCV (accentuation des détails, plus modeste). force (0 à 1) : mélange avec l'image d'origine.
    Renvoie (image, « nafnet » | « opencv »)."""
    import cv2
    bgr = img[:, :, :3]
    cle = modele_labo("deflouter", params)
    if cle:
        try:
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
            d = _nafnet(rgb, _session(cle, "modele", params))
            d = cv2.cvtColor((np.clip(d, 0, 1) * 255).round().astype(np.uint8), cv2.COLOR_RGB2BGR)
            meth = "nafnet"
        except Exception as e:      # noqa: BLE001
            from .journal import ecrire
            ecrire("atelier image", f"NAFNet : {e}")
            cle = None
    if not cle:
        f32 = bgr.astype(np.float32)
        d = f32.copy()
        for sigma, k in ((1.0, 1.2), (2.5, 0.6)):          # deux passes : détails fins puis contours
            d = d + k * (d - cv2.GaussianBlur(d, (0, 0), sigma))
        d = np.clip(d, 0, 255).astype(np.uint8)
        meth = "opencv"
    f = max(0.0, min(1.0, float(force)))
    out = img.copy()
    out[:, :, :3] = (d.astype(np.float32) * f + bgr.astype(np.float32) * (1 - f)).round().astype(np.uint8)
    return out, meth


def harmoniser_compo(fond, compo, masque, force=0.8, ombre=True):
    """Même harmonisation, sur une composition déjà faite (calque en perspective)."""
    import cv2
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


# 1.4.129 (Philippe, 14/12 10h26 : ciel, vieilles photos, colorisation, portrait, esquisse) : des retouches toutes prêtes,
# envoyées par le même chemin que la phrase libre ; le libellé est montré dans la langue du logiciel, la consigne part en anglais.
RECETTES = (
    ("ciel_bleu", _("Remplacer le ciel : bleu avec quelques nuages"),
     "replace the sky with a bright blue sky with a few white clouds, and match the light and colours of the landscape to it"),
    ("ciel_couchant", _("Remplacer le ciel : coucher de soleil"),
     "replace the sky with a warm sunset sky, and match the light and colours of the landscape to it"),
    ("coloriser", _("Coloriser une photo en noir et blanc"),
     "colorize this black and white photograph with natural, realistic colours; keep every detail and the grain"),
    ("restaurer", _("Restaurer une vieille photo (rayures, déchirures, taches)"),
     "restore this old damaged photograph: remove scratches, tears, stains and dust, recover faded contrast, keep the faces "
     "exactly as they are, keep the original colours of the photo"),
    # 1.4.180 : les retouches rapides, version cloud (quand celle de ce poste ne suffit pas) ; avec une zone peinte, rien ne change ailleurs
    ("yeux_rouges", _("Yeux rouges : les corriger"),
     "fix the red-eye effect caused by the camera flash: make the pupils naturally dark, keep the iris colour and the catchlights; "
     "change nothing else"),
    ("imperfections", _("Peau : enlever boutons et petites taches"),
     "remove pimples, blemishes and small spots from the skin, keeping the natural skin texture, moles that define the face, and "
     "every facial feature unchanged"),
    ("dents", _("Dents : les blanchir naturellement"),
     "whiten the teeth to a natural, believable white; change nothing else"),
    ("fils", _("Fils et câbles électriques : les enlever"),
     "remove all the overhead power lines, wires and cables, and fill what was behind them naturally (sky, buildings, trees); "
     "change nothing else"),
    ("peau", _("Portrait : peau adoucie, grain naturel gardé"),
     "gently smooth the skin of the face while keeping natural skin texture, pores and all facial features unchanged"),
    ("regard", _("Portrait : le regard vers l'objectif"),
     "make the person look straight at the camera; change only the direction of the eyes"),
    ("sourire", _("Portrait : un léger sourire"),
     "give the person a slight natural smile; keep the identity and everything else unchanged"),
    ("eclate", _("Vue éclatée de l'objet : ses éléments entiers, séparés et empilés"),
     "create an exploded view of the main object: separate each of its layers or components and stack them vertically with "
     "clear gaps between them, floating in the air, each component complete and visible, same style, same lighting and same "
     "background"),
    # 1.4.185 : l'image d'arrivée d'un éclaté filmé (plan de liaison), et le décor vide d'où l'objet arrive
    ("eclate_engin", _("Vue éclatée d'un avion ou d'un véhicule : pièces écartées autour, même décor"),
     "create an exploded view of the main vehicle, keeping exactly the same camera angle, framing, background, light and drawing "
     "style: separate it into its real parts (for an airplane: wing, struts, fuselage, tail fin, tailplane, engine cowling, "
     "propeller, each wheel), each part whole, moved straight outward from its own place with a clear gap, floating, keeping "
     "exactly its shape, size, colours and markings; no part is added, duplicated or missing; everything stays inside the frame; "
     "no text, no labels, no lines"),
    ("decor_seul", _("Décor seul : enlever l'objet principal et son ombre"),
     "remove the main subject and its shadow completely and rebuild the empty background behind it naturally, keeping exactly the "
     "same framing, light, colours and drawing style; the place is empty"),
    ("fond_flou", _("Flou d'arrière-plan (le sujet reste net, comme un grand objectif)"),
     "blur the background with a natural shallow depth of field (bokeh), keeping the main subject perfectly sharp and unchanged"),
    ("visage", _("Visage flou ou abîmé : le rendre net"),
     "restore the blurry or low-quality face so it is sharp and natural, keeping exactly the same person, expression and pose"),
    ("fond_studio", _("Nouveau fond : studio uni et propre"),
     "replace the whole background with a clean, plain studio backdrop with soft light, keeping the main subject unchanged and "
     "matching its lighting"),
    ("esquisse", _("Esquisse ou croquis : en faire une image réaliste"),
     "turn this sketch into a realistic, detailed photograph, keeping exactly the same composition, shapes and proportions"),
    ("esquisse_dessin", _("Esquisse ou croquis : en faire une illustration propre"),
     "turn this rough sketch into a clean, finished colour illustration, keeping exactly the same composition and shapes"),
)


def consigne_recette(texte):
    """La consigne en anglais si « texte » est le libellé d'une retouche toute prête, sinon le texte tel quel."""
    t = (texte or "").strip()
    for _k, lib, c in RECETTES:
        if t == lib:
            return c
    return t


def retoucher_phrase(params, img, masque, demande, moteur="gemini", dossier=None, garder_reste=True):
    """Une retouche dite en clair (« enlève les fils électriques », « ajoute un oiseau dans la zone rouge ») ; la zone peinte,
    s'il y en a une, dit où agir ; 1.4.95 : hors de la zone, l'image d'origine est recollée (rien d'autre ne change)."""
    from . import ia
    zone = masque is not None and (masque > 127).any()
    if moteur == "nano3":
        c = CONSIGNE_PHRASE.format(demande=demande.strip().rstrip("."), zone="Only change the masked area. " if zone else "")
        r = _a_la_taille(decoder(_nano3(params, img, c, masque, dossier)), img)
        return recoller(img, r, masque) if garder_reste and zone else r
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
    r = _a_la_taille(decoder(r), img)
    return recoller(img, r, masque) if garder_reste and zone else r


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


def _normales(img, params=None):
    """(nx, ny, nz) des surfaces d'après la profondeur (modèle de ce poste) ou la luminosité."""
    import cv2
    H, L = img.shape[:2]
    prof = None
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
    return -gx * nz, -gy * nz, nz


def eclairer_projecteurs(img, projecteurs, masque=None, params=None, relief=True):
    """1.4.69 (Philippe, 08/12 : « une icône type projecteur, et où est projetée la lumière, les deux déplaçables ») : chaque
    projecteur = {"source": (x, y), "cible": (x, y), "couleur": "#rrggbb", "force": 0..1, "largeur": 0..1 (taille du
    faisceau)} en pixels de l'image. La lumière vient de la source, éclaire surtout autour de la cible (faisceau doux), et les
    surfaces tournées vers la source s'éclairent davantage. Le masque limite l'effet (objet, zone)."""
    import cv2
    H, L = img.shape[:2]
    bgr = img[:, :, :3].astype(np.float32) / 255.0
    nx, ny, nz = _normales(img, params) if relief else (np.zeros((H, L), np.float32),) * 2 + (np.ones((H, L), np.float32),)
    yy, xx = np.mgrid[0:H, 0:L].astype(np.float32)
    ajout = np.zeros_like(bgr)
    ombre_tot = np.zeros((H, L), np.float32)
    for pj in projecteurs:
        (sx, sy), (cx, cy) = pj["source"], pj["cible"]
        force = max(0.0, min(1.0, float(pj.get("force", 0.6))))
        dx, dy = cx - sx, cy - sy
        dist = max(1.0, math.hypot(dx, dy))
        ux, uy = -dx / dist, -dy / dist                         # vers la source
        elev = 0.5
        lv = np.array([ux * (1 - elev * elev) ** 0.5, uy * (1 - elev * elev) ** 0.5, elev], np.float32)
        lv /= np.linalg.norm(lv)
        lamb = np.clip(nx * lv[0] + ny * lv[1] + nz * lv[2], 0, 1)
        r = max(8.0, float(pj.get("largeur", 0.35)) * max(H, L))
        faisceau = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r)))
        c = str(pj.get("couleur") or "#ffffff")
        coul = np.array([int(c[5:7], 16), int(c[3:5], 16), int(c[1:3], 16)], np.float32) / 255.0
        lum = faisceau * (0.55 + 0.9 * (lamb - 0.5)) * force
        ajout += np.clip(lum, 0, None)[:, :, None] * coul[None, None, :]
        ombre_tot += faisceau * force * np.clip(0.5 - lamb, 0, 1)
    out = bgr * (1 + 0.9 * ajout) + 0.12 * ajout - bgr * (0.35 * ombre_tot)[:, :, None]
    out = np.clip(out, 0, 1)
    if masque is not None:
        a = cv2.GaussianBlur((masque > 127).astype(np.float32), (0, 0), 2.0)[:, :, None]
        out = out * a + bgr * (1 - a)
    res = img.copy()
    res[:, :, :3] = (out * 255).astype(np.uint8)
    return res


def image_repere(lacet, tangage, roulis=0.0, taille=512):
    """1.4.108 : la tête de repère rendue sous cet angle, sur fond gris clair (PNG), et l'angle dit en mots."""
    from . import objet3d as O3
    im = O3.rendre(O3.tete_repere(), lacet, tangage, roulis, taille=taille, lumiere=0.45)
    a = im[:, :, 3:4].astype(np.float32) / 255.0
    bgr = (im[:, :, :3] * a + 210 * (1 - a)).astype(np.uint8)
    return png(np.dstack([bgr, np.full(bgr.shape[:2], 255, np.uint8)])), O3.orientation_en_mots(lacet, tangage, roulis)


def nouvel_angle(params, obj, angle, moteur="gemini", repere=None, sens=""):
    """1.4.69 : l'objet ou la personne redessiné(e) vu(e) sous un autre angle par l'IA cloud (fond transparent conservé par
    détourage ensuite). angle : « gauche », « droite », « dos », « trois_quarts_gauche », « trois_quarts_droite », « dessus »."""
    from . import ia
    vues = {"gauche": "seen from its left side (profile)", "droite": "seen from its right side (profile)", "dos": "seen from behind",
            "trois_quarts_gauche": "turned three-quarters to the left", "trois_quarts_droite": "turned three-quarters to the right",
            "dessus": "seen slightly from above"}
    consigne = (f"Redraw exactly the same subject {vues.get(angle, angle)}: same identity, same face, same clothes and colors, same "
                "light, photorealistic. Plain flat light-grey background, the whole subject visible, the subject alone.")
    if repere:
        # 1.4.108 : l'angle montré par la tête 3D de repère (deuxième image) ; seule son orientation compte, pas son aspect
        consigne = ("The first image is the subject. The second image is ONLY an orientation guide: a simple cartoon 3D head. "
                    f"Redraw exactly the same subject (same identity, same face, same hair, same clothes and colours, same light, "
                    f"photorealistic) with the head and body turned exactly like the guide head: {sens}. Take only the angle from "
                    "the guide. Plain flat light-grey background, the whole subject visible, the subject alone.")
    fond = np.dstack([obj[:, :, :3], np.full(obj.shape[:2], 255, np.uint8)])
    fond[obj[:, :, 3] < 128, :3] = 200
    if moteur == "grok":
        import tempfile
        d = tempfile.mkdtemp(prefix="atelier-angle-")
        refs = [ecrire(fond, os.path.join(d, "o.png"))]
        legendes = ["the subject"]
        if repere:
            with open(os.path.join(d, "repere.png"), "wb") as f:
                f.write(repere)
            refs.append(os.path.join(d, "repere.png"))
            legendes.append("orientation guide only (a cartoon head): copy its angle, never its look")
        r = ia.generer_image_refs_grok(params, "<IMAGE_0> is the subject. " + consigne, refs, legendes=legendes)
    else:
        r = ia.retoucher_image(params, png(fond), consigne, repere)
    img = decoder(r)
    try:
        from . import fond as FD
        return FD.retirer_fond(img, "uni")[0]
    except Exception:      # noqa: BLE001
        return _detourer_gris(img)


LEGENDE_POSE = "a rough low-resolution 3D preview of the same subject: it gives the exact pose, viewing angle, outline and framing"


def finir_angle(params, original, rendu, refs=(), moteur="nano3", dossier=None, demande=""):
    """1.4.181 (Philippe, 22/12 : « le brouillon donne la forme, l'image donne l'aspect ») : l'objet tourné en 3D refait net.
    rendu : l'objet 3D sous l'angle choisi (la pose exacte, en basse définition) ; original : l'image d'avant la 3D (l'aspect
    vrai ; None pour un objet 3D ouvert depuis un fichier) ; refs : chemins d'autres photos du même sujet (4 au plus).
    Renvoie l'image BGRA du sujet seul, recadrée, à la même taille à l'écran que le rendu."""
    import tempfile
    import cv2
    from . import fond as FD, ia, objet3d as O3
    d = dossier or tempfile.mkdtemp(prefix="atelier-finir-")

    def sur_gris(img, cote=1280):
        """Le sujet seul, centré sur un carré gris : les images envoyées ont toutes la même présentation."""
        s = O3.recadrer_bgra(img if img.shape[2] == 4 else np.dstack([img, np.full(img.shape[:2], 255, np.uint8)]))
        k = 0.86 * cote / max(s.shape[:2])
        s = cv2.resize(s, (max(1, round(s.shape[1] * k)), max(1, round(s.shape[0] * k))),
                       interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
        a = s[:, :, 3:4].astype(np.float32) / 255.0
        out = np.full((cote, cote, 3), 200, np.uint8)
        y, x = (cote - s.shape[0]) // 2, (cote - s.shape[1]) // 2
        out[y:y + s.shape[0], x:x + s.shape[1]] = (s[:, :, :3] * a + 200 * (1 - a)).astype(np.uint8)
        return out

    images, legendes = [ecrire(sur_gris(rendu), os.path.join(d, "pose.png"))], [LEGENDE_POSE]
    if original is not None:
        images.append(ecrire(sur_gris(original), os.path.join(d, "original.png")))
        legendes.append("the REAL subject: its true identity, face, proportions, materials, colours, markings and text")
    for r in [r for r in refs or () if r and os.path.isfile(r)][:4]:
        images.append(r)
        legendes.append("another real photo of the same subject, seen from another side")
    vrais = "images 2" + (f" to {len(images)}" if len(images) > 2 else "") if len(images) > 1 else ""
    if vrais == "images 2":
        vrais = "image 2"
    consigne = ("Create one sharp, high-definition picture of the subject. "
                + "Image 1 is " + LEGENDE_POSE + ": match its pose, angle, outline, proportions in the frame and position precisely. "
                + (f"Take the whole look from {vrais}, the real subject: same identity, same face, same hair, same clothes, same "
                   "materials, same colours, same markings and lettering, same drawing or photo style. The surface details of image 1 "
                   "are blurry approximations: replace them with the real, crisp details. For sides that the real images leave "
                   "hidden, continue the same design logically. " if vrais else
                   "Keep the same subject and colours, and turn its blurry surface into real, crisp, detailed materials. ")
                + (demande.strip().rstrip(".") + ". " if demande.strip() else "")
                + "The subject alone, whole, on a perfectly uniform light grey (#C8C8C8) background, soft even light, sharp edges.")
    if moteur == "nano3" and _cle_fal(params):
        from . import generateurs_video as GV
        cle = _cle_fal(params)
        r = GV.demande_fal(cle, NANO3_FAL, {"prompt": consigne, "image_urls": [GV.televerser(cle, x) for x in images],
                                            "output_format": "png", "num_images": 1})
        url = ((r.get("images") or [{}])[0]).get("url")
        if not url:
            raise ValueError(_("Nano Banana 3 n'a pas renvoyé d'image."))
        res = lire(GV.telecharger(url, os.path.join(d, "fini.png")))
    else:
        res = decoder(ia.generer_image_refs(params, consigne, images, format_="1:1", legendes=legendes,
                                            moteur="grok" if moteur == "grok" else "gemini"))
    if res[:, :, 3].min() > 250:                           # le fond gris demandé devient transparent
        try:
            res = FD.retirer_fond(res, "uni")[0]
        except Exception:      # noqa: BLE001
            res = _detourer_gris(res)
    return O3.recadrer_bgra(res)


def _detourer_gris(img):
    """Le fond gris uni demandé à l'IA devient transparent (couleur des bords)."""
    import cv2
    bgr = img[:, :, :3]
    h, w = bgr.shape[:2]
    bords = np.concatenate([bgr[:4].reshape(-1, 3), bgr[-4:].reshape(-1, 3), bgr[:, :4].reshape(-1, 3), bgr[:, -4:].reshape(-1, 3)])
    med = np.median(bords, axis=0).astype(np.float32)
    d = np.abs(bgr.astype(np.float32) - med).sum(axis=2)
    m = (d > 28).astype(np.uint8)
    n, lab, st, _c = cv2.connectedComponentsWithStats(m)
    if n > 1:
        j = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
        m = (lab == j).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.0)
    return np.dstack([bgr, (a * 255).astype(np.uint8)])


# ------------------------------------------------------------------ le Labo (modèles sur ce poste, essayés avant d'intégrer)
LABO = (("masque", _("SAM 2 : choisir un objet d'un clic"), _("Masque précis d'un objet ou d'une personne en un clic (Meta, licence "
                                                                  "Apache 2.0). Sans lui, le clic donne un découpage approximatif.")),
        ("effacer", _("LaMa : effacer et remplir"), _("Remplissage bien plus naturel qu'OpenCV sur une grande zone (licence Apache 2.0).")),
        ("debruiter", _("SCUNet : débruiter une photo"), _("Onglet Effacer : bruit et grain réduits sans flou (Apache 2.0, environ "
                                                          "70 Mo). Sans lui, un débruitage OpenCV plus simple.")),
        ("deflouter", _("NAFNet : déflouter une photo"), _("Onglet Effacer : flou de bougé ou de mise au point défait (MIT, environ "
                                                          "90 Mo). Sans lui, les détails sont seulement accentués.")),
        ("objet3d", _("TripoSR : tourner un objet en 3D"), _("Onglet Objets : l'objet détaché devient un objet 3D qu'on tourne, "
                                                             "gratuitement (MIT, environ 440 Mo). Sans lui, par le cloud (payant).")),
        ("profondeur", _("Profondeur : relief pour la lumière"), _("La lumière suit le relief de la scène (Depth Anything V2, "
                                                                  "Apache 2.0). Sans lui, le relief vient de la luminosité.")),
        ("lumiere", _("IC-Light : refaire la lumière d'un objet"), _("Onglet Objets : l'objet ajouté reçoit une nouvelle lumière "
                                                                    "(direction et ambiance), son contour gardé (Apache 2.0, environ 4 Go, "
                                                                    "carte NVIDIA conseillée).")))
# 1.4.74 : MiniMax-Remover est arrivé (menu d'un plan vidéo : « Effacer un objet de ce plan… ») ; rien d'autre à venir ici
A_VENIR = ()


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
