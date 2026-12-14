"""1.4.133 — sélections fines (brique commune PhilCut / PhilPic, sans interface).

Philippe, 14/12 15h25 : « sélections fines (plume, cheveux) : de suite à faire ».
- Plume : des points cliqués reliés en courbes douces (Catmull-Rom) ou en droites, fermés en zone.
- Affiner le contour : le bord d'une zone suit l'image (filtre guidé, He et al. 2013) ; les cheveux et le flou du bord
  deviennent un bord progressif, utilisé ensuite pour détacher ou effacer.
- Plage de couleurs : tout ce qui ressemble à une couleur cliquée (écart dans l'espace Lab).
- Ombres, hautes lumières : les zones sombres ou claires de l'image, à bord progressif (masques de luminosité).
Masques : tableaux uint8 de 0 à 255, de la taille de l'image.
"""
import numpy as np


def courbe(points, douce=True, fermee=True, pas=12):
    """Les points du tracé de la plume : droit entre les points, ou courbe douce qui passe par chacun d'eux."""
    p = np.asarray(points, np.float64)
    if len(p) < 3 or not douce:
        return p
    n = len(p)
    out = []
    rng = range(n) if fermee else range(n - 1)
    for i in rng:
        p0, p1, p2, p3 = p[(i - 1) % n], p[i], p[(i + 1) % n], p[(i + 2) % n]
        if not fermee:
            p0 = p[max(0, i - 1)]
            p3 = p[min(n - 1, i + 2)]
        for t in np.linspace(0, 1, pas, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    if not fermee:
        out.append(p[-1])
    return np.asarray(out)


def masque_plume(taille, points, douce=True):
    """La zone fermée par le tracé, (H, L) uint8, bord lissé."""
    import cv2
    L, H = taille
    m = np.zeros((H, L), np.uint8)
    if len(points) < 3:
        return m
    c = np.round(courbe(points, douce, True) * 8).astype(np.int32)       # précision d'un huitième de pixel
    cv2.fillPoly(m, [c.reshape(-1, 1, 2)], 255, lineType=cv2.LINE_AA, shift=3)
    return m


def _guide(I, p, r, eps):
    import cv2
    k = (2 * r + 1, 2 * r + 1)
    mI, mp = cv2.boxFilter(I, -1, k), cv2.boxFilter(p, -1, k)
    cov = cv2.boxFilter(I * p, -1, k) - mI * mp
    var = cv2.boxFilter(I * I, -1, k) - mI * mI
    a = cov / (var + eps)
    b = mp - a * mI
    return cv2.boxFilter(a, -1, k) * I + cv2.boxFilter(b, -1, k)


def affiner(img, masque, rayon=None, douceur=1e-3):
    """Le bord de la zone recalé sur l'image (cheveux, fourrure, feuillage) : dans une bande autour du contour, chaque pixel
    reçoit une part de sujet d'après sa couleur, entre la couleur du sujet tout près (intérieur sûr) et celle du fond tout près
    (extérieur sûr) ; puis un filtre guidé lisse en suivant l'image. L'intérieur et l'extérieur ne bougent pas. Masque 0..255."""
    import cv2
    H, L = masque.shape
    binaire = (masque > 127).astype(np.uint8)
    if not binaire.any() or binaire.all():
        return masque.copy()
    r = int(rayon or max(4, min(40, max(H, L) // 150)))
    noyau = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    dedans = cv2.erode(binaire, noyau).astype(np.float32)
    dehors = (1 - cv2.dilate(binaire, noyau)).astype(np.float32)
    bande = (dedans + dehors) == 0
    I = img[:, :, :3].astype(np.float32) / 255.0
    k = (4 * r + 1, 4 * r + 1)

    def moyenne(poids):
        n = cv2.boxFilter(poids, -1, k, normalize=False)
        return np.dstack([cv2.boxFilter(I[:, :, c] * poids, -1, k, normalize=False) for c in range(3)]) / np.maximum(n, 1e-6)[:, :, None], n

    F, nf = moyenne(dedans)
    B, nb = moyenne(dehors)
    FB = F - B
    norme = (FB * FB).sum(2)
    alpha = ((I - B) * FB).sum(2) / np.maximum(norme, 1e-6)
    gris = cv2.cvtColor(np.ascontiguousarray(img[:, :, :3]), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    guide = _guide(gris, binaire.astype(np.float32), max(2, r // 2), douceur)
    sur = (norme > 0.01) & (nf > 0.5) & (nb > 0.5)                       # sujet et fond bien distincts tout près
    alpha = np.where(sur, alpha, guide)
    alpha = np.clip(_guide(gris, np.clip(alpha, 0, 1).astype(np.float32), 2, douceur), 0, 1)
    out = np.where(bande, alpha, binaire.astype(np.float32))
    return (out * 255 + 0.5).astype(np.uint8)


def par_couleur(img, x, y, tolerance=25, contigu=False):
    """Les pixels dont la couleur est proche de celle cliquée (écart Lab ≤ tolérance, bord progressif) ; contigu : seulement la
    tache reliée au point cliqué."""
    import cv2
    lab = cv2.cvtColor(np.ascontiguousarray(img[:, :, :3]), cv2.COLOR_BGR2LAB).astype(np.float32)
    H, L = lab.shape[:2]
    xi, yi = int(max(0, min(L - 1, x))), int(max(0, min(H - 1, y)))
    ref = lab[max(0, yi - 1):yi + 2, max(0, xi - 1):xi + 2].reshape(-1, 3).mean(0)
    d = np.sqrt(((lab - ref) ** 2).sum(2))
    t = max(1.0, float(tolerance))
    m = np.clip((1.4 * t - d) / (0.4 * t), 0, 1)
    out = (m * 255).astype(np.uint8)
    if contigu:
        n, etiq = cv2.connectedComponents((out > 127).astype(np.uint8))
        e = etiq[yi, xi]
        out = np.where(etiq == e, out, 0).astype(np.uint8) if e else np.zeros_like(out)
    return out


def luminosite(img, quoi="lumieres", seuil=None):
    """Masque de luminosité : « lumieres » (le clair), « ombres » (le sombre) ou « moyens », bord progressif."""
    import cv2
    g = cv2.cvtColor(np.ascontiguousarray(img[:, :, :3]), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    if quoi == "lumieres":
        s = 0.62 if seuil is None else seuil
        m = np.clip((g - s) / 0.18 + 0.5, 0, 1)
    elif quoi == "ombres":
        s = 0.35 if seuil is None else seuil
        m = np.clip((s - g) / 0.18 + 0.5, 0, 1)
    else:
        m = np.clip(1 - np.abs(g - 0.5) / 0.22, 0, 1)
    return (m * 255).astype(np.uint8)
