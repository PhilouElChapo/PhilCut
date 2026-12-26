"""1.4.207 : transition « Fonte » (Philippe, 26/12 : « melt, si ce n'est pas compliqué, ce sera rigolo »). La dernière image du
plan qui part ramollit, s'affaisse et coule ; la première du plan qui arrive apparaît derrière les coulures.

MELT, l'outil de recherche repéré le 25/12, ne publie que son simulateur (il lui faut un objet déjà reconstruit en 3D) : rien
n'en est repris. Ici, une simple déformation de l'image, sur ce poste, gratuite. Faire fondre l'objet lui-même (glace, chocolat,
cire) est un autre effet tout fait, par Grok (effets_ia.py)."""
import os
import shutil
import tempfile


def _coulures(L, H, graine):
    """Les coulures : (centre, demi-largeur, retard, vitesse), assez serrées pour couvrir toute la largeur."""
    import numpy as np
    r = np.random.default_rng(graine)
    n = max(7, int(round(16 * L / max(1, H) / 1.78)))
    pas = L / n
    return [((i + 0.5 + r.uniform(-0.35, 0.35)) * pas, pas * r.uniform(0.62, 1.15), r.uniform(0.0, 0.34), r.uniform(0.85, 1.3))
            for i in range(-1, n + 1)]


def bord(L, H, t, coulures):
    """Hauteur (en pixels depuis le haut) où s'arrête le nouveau plan, pour chaque colonne, à l'instant t (0 à 1)."""
    import numpy as np
    x = np.arange(L, dtype=np.float32)
    d = np.full(L, -0.4 * H, np.float32)
    for centre, demi, retard, vitesse in coulures:
        u = max(0.0, (t * 1.12 - retard) / 0.72) * vitesse
        long_ = H * (1.55 * u ** 1.9 - 0.12)
        q = np.clip(np.abs(x - centre) / demi, 0, 1.6)
        d = np.maximum(d, long_ - H * 0.20 * (0.35 + u) * q ** 2.6)
    if t >= 1.0:
        d[:] = 1.3 * H
    return d


def fin_utile(L, H, coulures):
    """L'instant où il ne reste plus rien de l'ancien plan : la fonte est étalée jusque-là, sans temps mort à la fin."""
    for i in range(40, 100):
        if bord(L, H, i / 100, coulures).min() > H * 1.02:
            return i / 100
    return 1.0


def image(a, b, t, coulures):
    """Une image de la fonte (BGR 8 bits), `a` et `b` de même taille."""
    import cv2
    import numpy as np
    H, L = a.shape[:2]
    if t <= 0:
        return a.copy()
    if t >= 1:
        return b.copy()
    d = bord(L, H, t, coulures)
    doux = cv2.GaussianBlur(d[None, :], (0, 0), L / 90)[0]
    y, x = np.mgrid[0:H, 0:L].astype(np.float32)
    dist = y - d[None, :]                                          # sous le bord : la matière qui fond
    # l'image s'affaisse : tirée vers le bas près du bord, presque en place tout en bas ; et elle ondule un peu
    poids = np.exp(-np.clip(dist, 0, None) / (0.42 * H))
    affaisse = np.clip(doux[None, :], 0, None) * (0.25 + 0.75 * poids) + 0.10 * H * t * t
    onde = 0.010 * L * min(1.0, 2 * t) * np.sin(y / (0.085 * H) + x / (0.21 * L) + 5 * t) * poids
    coule = cv2.remap(a, x + onde, np.clip(y - affaisse, 0, H - 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    # le bourrelet brillant au bord de chaque coulure : épaisseur arrondie, éclairée d'en haut à gauche
    ep = 0.055 * H * min(1.0, 3 * t)
    k = np.clip(dist / max(1.0, ep), 0, 1)
    haut = np.sqrt(np.clip(1 - (1 - k) ** 2, 0, 1)) * ep
    haut = cv2.GaussianBlur(haut, (0, 0), max(0.8, H / 400))
    gx = cv2.Sobel(haut, cv2.CV_32F, 1, 0, ksize=3) / 8
    gy = cv2.Sobel(haut, cv2.CV_32F, 0, 1, ksize=3) / 8
    nz = 1.0 / np.sqrt(gx * gx + gy * gy + 1)
    lum = (-gx * -0.45 - gy * -0.65 + 0.62) * nz
    eclat = np.clip(lum, 0, 1) ** 22 * (k < 0.98)
    ombre = np.clip(0.62 - lum, 0, 1) * 0.55
    matiere = coule.astype(np.float32) * (1 - ombre[..., None]) + 215 * np.clip(eclat, 0, 1)[..., None] * 0.55
    # le nouveau plan, avec l'ombre portée du bourrelet
    pres = np.exp(-np.clip(-dist, 0, None) / (0.018 * H)) * 0.45
    fond = b.astype(np.float32) * (1 - pres[..., None])
    m = np.clip(dist + 0.5, 0, 1)[..., None]
    return np.clip(fond * (1 - m) + matiere * m, 0, 255).astype(np.uint8)


def transition(img_a, img_b, sortie, duree=1.6, ips=30, progression=None, arret=lambda: False, graine=3):
    """Le clip de la fonte, de `img_a` à `img_b`."""
    import cv2
    from . import moteur
    H, L = (v - v % 2 for v in img_a.shape[:2])
    a = img_a[:H, :L]
    b = cv2.resize(img_b, (L, H), interpolation=cv2.INTER_AREA)
    d = tempfile.mkdtemp(prefix="philcut-fonte-")
    try:
        n = max(2, int(round(duree * ips)))
        c = _coulures(L, H, graine)
        utile = fin_utile(L, H, c)
        for i in range(n):
            if arret():
                raise InterruptedError()
            cv2.imwrite(os.path.join(d, f"{i:05d}.jpg"), image(a, b, 1.0 if i == n - 1 else utile * i / (n - 1), c), [cv2.IMWRITE_JPEG_QUALITY, 96])
            progression and progression(0.9 * (i + 1) / n)
        moteur.lancer(["-y", "-v", "error", "-framerate", f"{ips:g}", "-i", os.path.join(d, "%05d.jpg"), "-c:v", "libx264",
                       "-crf", "17", "-pix_fmt", "yuv420p", sortie])
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return sortie
