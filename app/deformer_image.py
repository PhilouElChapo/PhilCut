"""1.4.133 — déformer une image (brique commune PhilCut / PhilPic, sans interface).

Philippe, 14/12 15h25 : « fluidité, marionnette, point de fuite : de suite à faire ».
- Fluidité : un champ de déplacement (pour chaque pixel du résultat, d'où vient sa couleur) modifié au pinceau : pousser,
  gonfler, pincer, tourner. On travaille sur une copie réduite pour aller vite ; le champ est ensuite appliqué en pleine taille.
- Marionnette : des épingles posées puis déplacées ; tout le reste suit en restant le plus rigide possible (moindres carrés
  mobiles, Schaefer 2006). Les épingles qui ne bougent pas tiennent leur zone.
- Perspective : quatre points d'un plan (une façade, un écran, un sol) ; l'image est redressée pour que ce plan soit droit, ou
  un objet est posé dans ce plan (point de fuite).
Images BGRA uint8 ; coordonnées en pixels de l'image.
"""
import math

import numpy as np

MODES = ("pousser", "gonfler", "pincer", "tourner")
TRAVAIL = 1400                 # côté maximal de la copie de travail (aperçu fluide)


def _poids(dx, dy, r):
    d2 = (dx * dx + dy * dy) / float(r * r)
    return np.where(d2 < 1.0, (1.0 - d2) ** 2, 0.0).astype(np.float32)


class Fluidite:
    """Une séance de fluidité sur une image : le champ se modifie trait après trait ; apercu() est rapide, finale() est en
    pleine taille."""

    def __init__(self, img, travail=TRAVAIL, protege=None):
        import cv2
        H, L = img.shape[:2]
        self.img = img
        self.k = min(1.0, travail / max(H, L))
        self.petite = img if self.k >= 1.0 else cv2.resize(img, (max(1, int(L * self.k)), max(1, int(H * self.k))),
                                                          interpolation=cv2.INTER_AREA)
        h, w = self.petite.shape[:2]
        self.gx, self.gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        self.fx = np.zeros((h, w), np.float32)
        self.fy = np.zeros((h, w), np.float32)
        self.change = False
        # 1.4.143 : zone protégée (masque peint) : rien n'y bouge, le pinceau s'arrête doucement à son bord
        self.libre = None
        if protege is not None and (protege > 0).any():
            p = protege if self.k >= 1.0 else cv2.resize(protege, (w, h), interpolation=cv2.INTER_AREA)
            self.libre = 1.0 - cv2.GaussianBlur(p.astype(np.float32) / 255.0, (0, 0), 2.0)

    def _roi(self, cx, cy, r):
        h, w = self.fx.shape
        x0, x1 = max(0, int(cx - r - 2)), min(w, int(cx + r + 3))
        y0, y1 = max(0, int(cy - r - 2)), min(h, int(cy + r + 3))
        return x0, x1, y0, y1

    def _resample(self, sx, sy, x0, y0):
        """Le champ actuel lu aux positions (sx, sy) (coordonnées de la copie), pour composer deux déplacements."""
        import cv2
        fx = cv2.remap(self.fx, sx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        fy = cv2.remap(self.fy, sx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return fx, fy

    def trait(self, mode, a, b, rayon, force=0.5):
        """Un pas de pinceau de a à b (pixels de l'image d'origine). rayon en pixels de l'image d'origine, force de 0 à 1."""
        k = self.k
        ax, ay, bx, by = a[0] * k, a[1] * k, b[0] * k, b[1] * k
        r = max(2.0, rayon * k)
        f = max(0.0, min(1.0, float(force)))
        x0, x1, y0, y1 = self._roi(bx, by, r)
        if x1 <= x0 or y1 <= y0:
            return
        qx, qy = self.gx[y0:y1, x0:x1], self.gy[y0:y1, x0:x1]
        w = _poids(qx - bx, qy - by, r)
        if self.libre is not None:
            w = w * self.libre[y0:y1, x0:x1]
        if not w.any():
            return
        if mode == "pousser":
            vx, vy = (bx - ax) * (0.35 + 0.65 * f), (by - ay) * (0.35 + 0.65 * f)
            sx, sy = qx - vx * w, qy - vy * w
        elif mode in ("gonfler", "pincer"):
            s = 0.12 * f * (1 if mode == "gonfler" else -1)
            sx, sy = bx + (qx - bx) * (1 - s * w), by + (qy - by) * (1 - s * w)
        elif mode == "tourner":
            ang = 0.12 * f * w
            c, si = np.cos(ang), np.sin(ang)
            dx, dy = qx - bx, qy - by
            sx, sy = bx + dx * c - dy * si, by + dx * si + dy * c
        else:
            raise ValueError(mode)
        fx, fy = self._resample(sx.astype(np.float32), sy.astype(np.float32), x0, y0)
        self.fx[y0:y1, x0:x1] = sx - qx + fx
        self.fy[y0:y1, x0:x1] = sy - qy + fy
        self.change = True

    def apercu(self):
        import cv2
        return cv2.remap(self.petite, self.gx + self.fx, self.gy + self.fy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    def finale(self):
        """L'image en pleine taille avec le champ agrandi."""
        import cv2
        if self.k >= 1.0:
            return self.apercu()
        H, L = self.img.shape[:2]
        fx = cv2.resize(self.fx, (L, H), interpolation=cv2.INTER_LINEAR) / self.k
        fy = cv2.resize(self.fy, (L, H), interpolation=cv2.INTER_LINEAR) / self.k
        gx, gy = np.meshgrid(np.arange(L, dtype=np.float32), np.arange(H, dtype=np.float32))
        return cv2.remap(self.img, gx + fx, gy + fy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


# ------------------------------------------------------------------ marionnette
def mls_rigide(points, depart, arrivee, alpha=1.0):
    """Pour chaque point (N, 2), où il était avant la déformation : les épingles sont passées de `depart` à `arrivee` ;
    on calcule l'inverse (de l'arrivée vers le départ) par moindres carrés mobiles rigides. Renvoie (N, 2)."""
    p = np.asarray(arrivee, np.float64)              # là où sont les épingles maintenant
    q = np.asarray(depart, np.float64)               # là d'où elles viennent
    v = np.asarray(points, np.float64)
    if len(p) == 0:
        return v.copy()
    if len(p) == 1:
        return v + (q[0] - p[0])
    d2 = ((v[:, None, :] - p[None, :, :]) ** 2).sum(-1)
    w = 1.0 / np.maximum(d2, 1e-6) ** alpha                                    # (N, n)
    sw = w.sum(1, keepdims=True)
    ps = (w[:, :, None] * p[None]).sum(1) / sw                                 # (N, 2)
    qs = (w[:, :, None] * q[None]).sum(1) / sw
    ph = p[None] - ps[:, None]                                                 # (N, n, 2)
    qh = q[None] - qs[:, None]
    vp = v - ps                                                                # (N, 2)
    # f_r(v) = Σ w_i (q̂_i A_i) avec A_i = [p̂_i ; -p̂_i⊥] [vp ; -vp⊥]^T  (rotation pure)
    a = (ph[..., 0] * vp[:, None, 0] + ph[..., 1] * vp[:, None, 1])           # p̂·vp
    b = (ph[..., 0] * vp[:, None, 1] - ph[..., 1] * vp[:, None, 0])           # p̂ × vp
    fx = (w * (qh[..., 0] * a - qh[..., 1] * b)).sum(1)
    fy = (w * (qh[..., 0] * b + qh[..., 1] * a)).sum(1)
    n = np.hypot(fx, fy)
    lv = np.hypot(vp[:, 0], vp[:, 1])
    k = np.where(n > 1e-9, lv / np.maximum(n, 1e-9), 0.0)
    out = np.stack([fx * k, fy * k], 1) + qs
    proche = d2.min(1) < 1e-6                                                  # sur une épingle : exactement son départ
    if proche.any():
        out[proche] = q[d2[proche].argmin(1)]
    return out


def marionnette(img, depart, arrivee, pas=12):
    """L'image déformée : les épingles passent de `depart` à `arrivee`. Calculé sur une grille (un point tous les `pas` pixels),
    lissé puis appliqué en pleine taille."""
    import cv2
    H, L = img.shape[:2]
    if not len(depart) or all(math.dist(a, b) < 0.5 for a, b in zip(depart, arrivee)):
        return img.copy()
    xs = np.linspace(0, L - 1, max(2, L // pas + 1), dtype=np.float32)
    ys = np.linspace(0, H - 1, max(2, H // pas + 1), dtype=np.float32)
    gx, gy = np.meshgrid(xs, ys)
    src = mls_rigide(np.stack([gx.ravel(), gy.ravel()], 1), depart, arrivee).astype(np.float32)
    mx = cv2.resize(src[:, 0].reshape(gx.shape), (L, H), interpolation=cv2.INTER_CUBIC)
    my = cv2.resize(src[:, 1].reshape(gx.shape), (L, H), interpolation=cv2.INTER_CUBIC)
    return cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


# ------------------------------------------------------------------ perspective
def ordonner(quad):
    """Les 4 points rangés : haut-gauche, haut-droit, bas-droit, bas-gauche."""
    q = np.asarray(quad, np.float32).reshape(4, 2)
    c = q.mean(0)
    ang = np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0])
    q = q[np.argsort(ang)]                                   # à partir du haut-gauche (angle le plus petit, vers -π)
    i = int(np.argmin(q.sum(1)))
    return np.roll(q, -i, axis=0)


def redresser_perspective(img, quad):
    """L'image transformée pour que le plan des 4 points devienne un rectangle droit (façade, tableau, écran) ; la toile garde
    la taille de l'image, le rectangle prend la place du cadre de ces points."""
    import cv2
    q = ordonner(quad)
    x0, y0 = q[:, 0].min(), q[:, 1].min()
    larg = max(np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[2] - q[3]))
    haut = max(np.linalg.norm(q[3] - q[0]), np.linalg.norm(q[2] - q[1]))
    cible = np.float32([[x0, y0], [x0 + larg, y0], [x0 + larg, y0 + haut], [x0, y0 + haut]])
    M = cv2.getPerspectiveTransform(q, cible)
    H, L = img.shape[:2]
    return cv2.warpPerspective(img, M, (L, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def poser_dans_plan(fond, objet, quad):
    """L'objet (BGRA) posé dans le plan des 4 points, en perspective : comme un logo sur un mur ou une affiche sur un écran."""
    from .atelier_image import poser_quad
    q = ordonner(quad)
    return poser_quad(fond, objet, [tuple(map(float, p)) for p in q])[0]
