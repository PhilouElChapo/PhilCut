"""1.4.129 — réglages de base d'une image fixe (brique commune PhilCut / PhilPic, sans interface).

Philippe, 14/12 10h26 : « on a oublié des choses simples » dans le traitement d'image (recadrer, taille, rotation, luminosité,
contraste, niveaux, saturation, vibrance, balance des blancs, netteté, texte, export JPEG / PNG / WebP / PDF). Réponses :
commencer par là, rangé dans l'Atelier image (onglet « Réglages »).

Les images sont des tableaux BGRA uint8 (comme atelier_image). Rien n'est envoyé nulle part : tout est calculé sur ce poste.
"""
import os

import numpy as np

CLEFS = ("luminosite", "contraste", "ombres", "lumieres", "saturation", "vibrance", "temperature", "teinte", "nettete")
FORMATS = (("16:9", 16 / 9), ("9:16", 9 / 16), ("1:1", 1.0), ("4:3", 4 / 3), ("3:2", 3 / 2), ("4:5", 4 / 5),
           ("A4 portrait", 210 / 297), ("A4 paysage", 297 / 210))
EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".pdf")


def neutre():
    return {k: 0 for k in CLEFS}


def est_neutre(r):
    return not any(int(r.get(k, 0) or 0) for k in CLEFS)


def _lut_tons(r):
    """Luminosité, contraste, ombres et hautes lumières en une table (0..255)."""
    x = np.arange(256, dtype=np.float32) / 255.0
    o, hl = r.get("ombres", 0) / 100.0, r.get("lumieres", 0) / 100.0
    x = x + 0.35 * o * (1 - x) ** 3 * (x > 0) + 0.35 * hl * x ** 3 * (1 - x) * 4       # le noir et le blanc purs ne bougent pas
    c = r.get("contraste", 0) / 100.0
    c = 1 + c if c >= 0 else 1 + 0.7 * c
    x = (x - 0.5) * c + 0.5 + 0.4 * r.get("luminosite", 0) / 100.0
    return np.clip(x * 255.0 + 0.5, 0, 255).astype(np.uint8)


def appliquer(img, r, masque=None):
    """L'image réglée ; la transparence est gardée. Avec un masque (0..255), seule la zone change (bord adouci)."""
    import cv2
    if est_neutre(r):
        return img
    bgr = np.ascontiguousarray(img[:, :, :3])
    t, g = r.get("temperature", 0) / 100.0, r.get("teinte", 0) / 100.0
    base = _lut_tons(r).astype(np.float32)
    gains = (1 - 0.25 * t, 1 - 0.18 * g, 1 + 0.25 * t)                      # B, V, R : chaud = plus de rouge, moins de bleu
    lut = np.stack([np.clip(base * k, 0, 255) for k in gains], axis=1).astype(np.uint8).reshape(256, 1, 3)
    out = cv2.LUT(bgr, lut)
    s, v = r.get("saturation", 0) / 100.0, r.get("vibrance", 0) / 100.0
    if s or v:
        hsv = cv2.cvtColor(out, cv2.COLOR_BGR2HSV)
        x = np.arange(256, dtype=np.float32) / 255.0
        y = x * (1 + s) + v * x * (1 - x) * 1.6                             # vibrance : pousse surtout les couleurs ternes
        hsv[:, :, 1] = cv2.LUT(hsv[:, :, 1], np.clip(y * 255.0 + 0.5, 0, 255).astype(np.uint8))
        out = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    n = r.get("nettete", 0) / 100.0
    if n:
        H, L = out.shape[:2]
        sig = max(0.8, max(H, L) / 900.0)
        flou = cv2.GaussianBlur(out, (0, 0), sig * (1.0 if n > 0 else 2.5))
        out = cv2.addWeighted(out, 1 + 1.5 * n, flou, -1.5 * n, 0) if n > 0 else cv2.addWeighted(out, 1 + n, flou, -n, 0)
    if masque is not None and (masque > 127).any():
        H, L = out.shape[:2]
        k = max(3, int(max(H, L) / 300) | 1)
        m = cv2.GaussianBlur(masque, (k, k), 0).astype(np.float32)[:, :, None] / 255.0
        out = (out.astype(np.float32) * m + bgr.astype(np.float32) * (1 - m) + 0.5).astype(np.uint8)
    res = img.copy()
    res[:, :, :3] = out
    return res


def auto(img):
    """Réglages proposés : les tons étalés du plus sombre au plus clair, une dominante de couleur adoucie."""
    import cv2
    bgr = img[:, :, :3]
    if img.shape[2] == 4 and (img[:, :, 3] > 8).any():
        bgr = bgr[img[:, :, 3] > 8].reshape(-1, 1, 3)
    gris = cv2.cvtColor(np.ascontiguousarray(bgr), cv2.COLOR_BGR2GRAY)
    lo, hi = np.percentile(gris, (0.5, 99.5))
    r = neutre()
    if hi - lo > 8:
        c = min(2.0, 255.0 / (hi - lo))
        r["contraste"] = int(round((c - 1) * 100))
        r["luminosite"] = int(round(max(-100, min(100, -(((lo + hi) / 2 - 127.5) / 255.0) * c / 0.4 * 100))))
    b, v, rouge = (float(x) for x in np.asarray(bgr).reshape(-1, 3).mean(0))
    moy = (b + v + rouge) / 3 or 1.0
    r["temperature"] = int(round(max(-40, min(40, (b - rouge) / moy * 100))))         # trop bleu : on réchauffe
    r["teinte"] = int(round(max(-40, min(40, (v - (b + rouge) / 2) / moy * 140))))
    return r


# ------------------------------------------------------------------ forme
def boite_du_masque(m):
    ys, xs = np.where(m > 127)
    if not len(xs):
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def boite_format(taille, ratio, centre=None):
    """(x0, y0, x1, y1) : le plus grand cadre au format voulu, centré sur « centre » (pixels) et gardé dans l'image."""
    L, H = taille
    l, h = (L, int(round(L / ratio))) if L / H <= ratio else (int(round(H * ratio)), H)
    l, h = max(1, min(L, l)), max(1, min(H, h))
    cx, cy = centre or (L / 2, H / 2)
    x0 = int(round(max(0, min(L - l, cx - l / 2))))
    y0 = int(round(max(0, min(H - h, cy - h / 2))))
    return x0, y0, x0 + l, y0 + h


def recadrer(img, boite):
    x0, y0, x1, y1 = boite
    H, L = img.shape[:2]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(L, x1), min(H, y1)
    if x1 - x0 < 2 or y1 - y0 < 2:
        raise ValueError("cadre vide")
    return img[y0:y1, x0:x1].copy()


def redimensionner(img, largeur=None, hauteur=None):
    """Nouvelle taille en pixels ; une seule mesure donnée : l'autre suit les proportions."""
    import cv2
    H, L = img.shape[:2]
    if not largeur and not hauteur:
        return img
    if not hauteur:
        hauteur = max(1, int(round(H * largeur / L)))
    if not largeur:
        largeur = max(1, int(round(L * hauteur / H)))
    largeur, hauteur = int(max(1, min(16000, largeur))), int(max(1, min(16000, hauteur)))
    return cv2.resize(img, (largeur, hauteur), interpolation=cv2.INTER_AREA if largeur < L else cv2.INTER_LANCZOS4)


def tourner(img, quarts):
    """Quarts de tour vers la droite (négatif : vers la gauche)."""
    return np.ascontiguousarray(np.rot90(img, -int(quarts) % 4))


def retourner_haut_bas(img):
    return np.ascontiguousarray(img[::-1])


def redresser(img, angle):
    """Tourne de quelques degrés (positif : sens des aiguilles) et recadre pour ne garder aucun coin vide."""
    import math
    import cv2
    if abs(angle) < 0.01:
        return img
    H, L = img.shape[:2]
    M = cv2.getRotationMatrix2D((L / 2, H / 2), -angle, 1.0)
    t = cv2.warpAffine(img, M, (L, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
    a = abs(math.radians(angle))
    s, c = math.sin(a), math.cos(a)
    long_, court = max(L, H), min(L, H)
    if court <= 2 * s * c * long_:                                           # plus grand rectangle droit inscrit
        x = 0.5 * court
        l, h = (x / s, x / c) if L >= H else (x / c, x / s)
    else:
        d = c * c - s * s
        l, h = (L * c - H * s) / d, (H * c - L * s) / d
    l, h = int(max(2, min(L, l))), int(max(2, min(H, h)))
    x0, y0 = (L - l) // 2, (H - h) // 2
    return t[y0:y0 + h, x0:x0 + l].copy()


# ------------------------------------------------------------------ texte et enregistrement
def texte_image(texte, police="", taille=160, couleur="#ffffff", contour="#000000", gras=True):
    """Un texte dessiné sur fond transparent (BGRA), à poser comme un objet."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPainterPath, QPen
    f = QFont(police) if police else QFont()
    f.setPixelSize(int(taille))
    f.setBold(bool(gras))
    lignes = [x for x in (texte or "").splitlines() if x.strip()] or [" "]
    fm = QFontMetrics(f)
    ep = max(2, int(taille / 14)) if contour else 0
    larg = max(fm.horizontalAdvance(x) for x in lignes) + 2 * ep + 8
    haut = fm.lineSpacing() * len(lignes) + 2 * ep + 8
    im = QImage(larg, haut, QImage.Format_ARGB32)
    im.fill(Qt.transparent)
    p = QPainter(im)
    p.setRenderHint(QPainter.Antialiasing)
    ch = QPainterPath()
    for i, x in enumerate(lignes):
        ch.addText(ep + 4 + (larg - 2 * ep - 8 - fm.horizontalAdvance(x)) / 2, ep + 4 + fm.ascent() + i * fm.lineSpacing(), f, x)
    if contour:
        p.strokePath(ch, QPen(QColor(contour), ep * 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.fillPath(ch, QColor(couleur))
    p.end()
    return np.frombuffer(im.constBits(), np.uint8).reshape(haut, im.bytesPerLine() // 4, 4)[:, :larg].copy()


def _sur_fond(img, fond=(255, 255, 255)):
    if img.shape[2] < 4:
        return img
    a = img[:, :, 3:4].astype(np.float32) / 255.0
    return (img[:, :, :3].astype(np.float32) * a + np.array(fond, np.float32) * (1 - a) + 0.5).astype(np.uint8)


def enregistrer(img, chemin, qualite=92, dpi=300):
    """JPEG (léger, fond blanc sous la transparence), PNG (transparence gardée), WebP (léger, transparence gardée) ou PDF."""
    import cv2
    ext = os.path.splitext(chemin)[1].lower()
    if ext not in EXTENSIONS:
        raise ValueError(ext)
    if ext == ".pdf":
        from PIL import Image
        Image.fromarray(_sur_fond(img)[:, :, ::-1].copy()).save(chemin, "PDF", resolution=float(dpi))
        return chemin
    if ext in (".jpg", ".jpeg"):
        ok, buf = cv2.imencode(ext, _sur_fond(img), [cv2.IMWRITE_JPEG_QUALITY, int(qualite)])
    elif ext == ".webp":
        ok, buf = cv2.imencode(ext, img, [cv2.IMWRITE_WEBP_QUALITY, int(qualite)])
    else:
        ok, buf = cv2.imencode(ext, img)
    if not ok:
        raise ValueError(chemin)
    buf.tofile(chemin)
    return chemin


def par_lots(fichiers, dossier, reglages=None, largeur=None, ext=".jpg", progression=None, arret=lambda: False):
    """1.4.131 (Philippe, 14/12 13h34 : traitement par lots) : les mêmes réglages, la même largeur maximale et le même format
    appliqués à une série d'images, écrites dans `dossier` ; un original n'est jamais écrasé. Renvoie (faits, [(fichier, erreur)])."""
    from .atelier_image import lire
    os.makedirs(dossier, exist_ok=True)
    faits, rates = [], []
    for i, f in enumerate(fichiers):
        if arret():
            break
        try:
            img = lire(f)
            if reglages and not est_neutre(reglages):
                img = appliquer(img, reglages)
            if largeur and img.shape[1] > int(largeur):
                img = redimensionner(img, largeur=int(largeur))
            base = os.path.splitext(os.path.basename(f))[0]
            sortie, k = os.path.join(dossier, base + ext), 1
            while os.path.exists(sortie):
                k += 1
                sortie = os.path.join(dossier, f"{base} ({k}){ext}")
            faits.append(enregistrer(img, sortie))
        except Exception as e:        # noqa: BLE001 — une image illisible n'arrête pas la série
            rates.append((f, str(e)))
        if progression:
            progression((i + 1) / max(1, len(fichiers)))
    return faits, rates
