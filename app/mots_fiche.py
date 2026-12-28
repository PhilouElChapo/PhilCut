"""1.4.227 (Philippe, 28/12 22h48 : « Gemini marque en dessous les vues de trois quarts etc., c'est dommage ») : les mots écrits sous les vues
d'une fiche s'effacent ici, gratuitement. Rien d'autre n'est touché ; sans mot trouvé, l'image reste telle quelle."""
import os

import cv2
import numpy as np


def masque(img):
    """Les lettres du bas de l'image (0 ou 255), ou None : une ligne de petits signes, seule sur un fond uni."""
    h, l = img.shape[:2]
    if h < 200 or l < 200:
        return None
    haut = int(h * 0.88)
    bande = cv2.cvtColor(img[haut:], cv2.COLOR_BGR2GRAY)
    k = max(9, int(h * 0.03)) | 1
    noyau, large = np.ones((k, k), np.uint8), np.ones((3, max(3, int(h * 0.014))), np.uint8)
    out = np.zeros(bande.shape, np.uint8)
    for sens in (cv2.MORPH_BLACKHAT, cv2.MORPH_TOPHAT):                # lettres sombres, puis claires
        m = (cv2.morphologyEx(bande, sens, noyau) > 14).astype(np.uint8)
        n, _etiq, st, _c = cv2.connectedComponentsWithStats(cv2.dilate(m, large))
        for x, y, w, hh, _a in st[1:n]:
            if y == 0 or not (h * 0.008 <= hh <= h * 0.045 and 2.5 * hh <= w < l * 0.45):
                continue                                               # les pieds descendent du haut de la bande
            tour = max(3, hh // 3)
            y0, y1, x0, x1 = max(0, y - tour), min(bande.shape[0], y + hh + tour), max(0, x - 2 * tour), min(l, x + w + 2 * tour)
            autour = np.ones((y1 - y0, x1 - x0), bool)
            autour[y - y0:y - y0 + hh, x - x0:x - x0 + w] = False
            if autour.sum() < 20 or float(bande[y0:y1, x0:x1][autour].std()) > 7:      # posé sur autre chose qu'un fond uni
                continue
            lettres = bande[y:y + hh, x:x + w].astype(np.int16)
            coupes = (np.abs(np.diff((np.abs(lettres - np.median(bande[y0:y1, x0:x1][autour])) > 25).astype(np.int8), axis=1)) > 0).sum(axis=1).max()
            if coupes < max(8, w / hh * 1.2):                          # une ombre, un trait : peu de passages clair / foncé
                continue
            g = max(2, int(h * 0.005))
            out[max(0, y - g):y + hh + g, max(0, x - g):x + w + g] = 255
    if not out.any():
        return None
    entier = np.zeros((h, l), np.uint8)
    entier[haut:] = out
    return entier


def effacer(chemin):
    """Efface les mots du bas de cette fiche ; True si l'image a changé."""
    img = cv2.imdecode(np.fromfile(chemin, np.uint8), cv2.IMREAD_COLOR)
    m = masque(img) if img is not None else None
    if m is None:
        return False
    propre = cv2.inpaint(img, m, max(3, img.shape[0] // 200), cv2.INPAINT_TELEA)
    ok, octets = cv2.imencode(os.path.splitext(chemin)[1] or ".png", propre)
    if ok:
        with open(chemin, "wb") as f:
            f.write(octets.tobytes())
    return bool(ok)


def a_des_mots(chemin):
    try:
        img = cv2.imdecode(np.fromfile(chemin, np.uint8), cv2.IMREAD_COLOR)
    except OSError:
        return False
    return img is not None and masque(img) is not None
