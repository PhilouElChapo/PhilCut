"""1.4.82 : « Écran dans l'image » (Philippe, 09/12 : « transformer une image du plan pour en enlever le décor et rajouter une
vidéo dans ce fond », « le B c'est encore mieux »).

Une zone du plan (un mur, une fenêtre, un écran de télévision, un panneau) devient un écran : on place ses quatre coins sur une
image du plan, une vidéo (ou une image) du projet y passe en épousant la perspective. « Suivre » suit la zone dans tout le plan
(points d'accroche suivis image par image, homographie) quand la caméra bouge. Les personnes qui passent devant l'écran restent
devant (masques de détourage, sur ce poste).

Les coins sont rangés à la normale (0..1) dans l'image du plan : TL, TR, BR, BL.
"""
import os

import numpy as np

from .langue import _

COINS_DEFAUT = [0.3, 0.25, 0.7, 0.25, 0.7, 0.7, 0.3, 0.7]


def coins_de(p):
    c = p.get("coins") or COINS_DEFAUT
    try:
        c = [float(x) for x in c]
    except (TypeError, ValueError):
        c = list(COINS_DEFAUT)
    return c if len(c) == 8 else list(COINS_DEFAUT)


def coins_a(p, t):
    """Les coins (8 nombres normalisés) à l'instant t (secondes depuis le début du plan) : suivi s'il existe, sinon fixes."""
    pts = sorted((x for x in (p.get("suivi") or []) if len(x) == 9), key=lambda x: x[0])
    if not pts:
        return coins_de(p)
    if t <= pts[0][0]:
        return list(pts[0][1:])
    for a, b in zip(pts, pts[1:]):
        if a[0] <= t <= b[0]:
            k = (t - a[0]) / max(1e-6, b[0] - a[0])
            return [a[i] + (b[i] - a[i]) * k for i in range(1, 9)]
    return list(pts[-1][1:])


def _quad(coins, L, H):
    return np.array([[coins[0] * L, coins[1] * H], [coins[2] * L, coins[3] * H], [coins[4] * L, coins[5] * H],
                     [coins[6] * L, coins[7] * H]], np.float32)


def recadrer(img, coins, L, H, ajuster="remplir"):
    """L'image à poser, recadrée aux proportions de la zone (« remplir ») ou entière avec des bandes (« contenir »)."""
    import cv2
    q = _quad(coins, L, H)
    lw = (np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3])) / 2
    lh = (np.linalg.norm(q[3] - q[0]) + np.linalg.norm(q[2] - q[1])) / 2
    r = max(1e-3, lw) / max(1e-3, lh)
    h, w = img.shape[:2]
    if ajuster == "contenir":
        if w / h > r:
            nh = int(round(w / r))
            fond = np.zeros((nh, w, 3), np.uint8)
            fond[(nh - h) // 2:(nh - h) // 2 + h] = img
        else:
            nw = int(round(h * r))
            fond = np.zeros((h, nw, 3), np.uint8)
            fond[:, (nw - w) // 2:(nw - w) // 2 + w] = img
        return fond
    if w / h > r:
        nw = max(1, int(round(h * r)))
        return img[:, (w - nw) // 2:(w - nw) // 2 + nw]
    nh = max(1, int(round(w / r)))
    return img[(h - nh) // 2:(h - nh) // 2 + nh]


def poser(fond_ou_none, img, coins, L, H, ajuster="remplir", bords=1.0, devant=None):
    """L'image posée dans la zone : renvoie un calque BGRA (L × H). devant : masque 0..255 de ce qui passe devant l'écran."""
    import cv2
    src = recadrer(img[:, :, :3], coins, L, H, ajuster)
    h, w = src.shape[:2]
    M = cv2.getPerspectiveTransform(np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32), _quad(coins, L, H))
    rgb = cv2.warpPerspective(src, M, (L, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    a = cv2.warpPerspective(np.full((h, w), 255, np.uint8), M, (L, H), flags=cv2.INTER_LINEAR).astype(np.float32)
    if bords > 0:
        a = cv2.GaussianBlur(a, (0, 0), 0.6 + float(bords))
        a = np.minimum(a, cv2.warpPerspective(np.full((h, w), 255, np.uint8), M, (L, H)).astype(np.float32) + 40)
    if devant is not None:
        d = cv2.resize(devant, (L, H)).astype(np.float32) / 255.0
        a *= 1 - cv2.GaussianBlur(d, (0, 0), 1.5)
    out = np.zeros((H, L, 4), np.uint8)
    out[..., :3] = rgb
    out[..., 3] = np.clip(a, 0, 255).astype(np.uint8)
    if fond_ou_none is None:
        return out
    al = out[..., 3:4].astype(np.float32) / 255.0
    return (fond_ou_none.astype(np.float32) * (1 - al) + rgb.astype(np.float32) * al).astype(np.uint8)


class LecteurMedia:
    """Les images de la vidéo (ou l'image) à poser, à l'instant voulu, en boucle."""

    def __init__(self, chemin, genre="video"):
        import cv2
        self.image = None
        self.cap = None
        if genre == "image" or os.path.splitext(chemin)[1].lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
            self.image = cv2.imread(chemin)
        else:
            self.cap = cv2.VideoCapture(chemin)
            self.ips = self.cap.get(cv2.CAP_PROP_FPS) or 25.0
            self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            self.pos, self.derniere = -1, None

    def a(self, t):
        import cv2
        if self.image is not None:
            return self.image
        if self.cap is None or not self.n:
            return np.zeros((16, 16, 3), np.uint8)
        k = int(t * self.ips) % max(1, self.n)
        if k != self.pos + 1:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, k)
        ok, img = self.cap.read()
        if ok:
            self.derniere, self.pos = img, k
        return self.derniere if self.derniere is not None else np.zeros((16, 16, 3), np.uint8)


def generer(dossier, L, H, cadence, duree, p, media, avance=0.0, masques=None):
    """Suite d'images PNG (BGRA) du calque « écran » pour tout le plan. masques(i) : ce qui passe devant (ou None)."""
    import cv2
    n = max(1, int(duree * cadence))
    lec = LecteurMedia(media["chemin"], media.get("genre", "video"))
    for i in range(n):
        t = i / float(cadence)
        devant = masques(i) if (masques and p.get("devant", True)) else None
        img = poser(None, lec.a(avance + t), coins_a(p, t), L, H, p.get("ajuster") or "remplir", float(p.get("bords", 1.0)),
                    devant)
        cv2.imwrite(os.path.join(dossier, f"{i:05d}.png"), img)
    return os.path.join(dossier, "%05d.png"), n


# ------------------------------------------------------------------ suivi de la zone
def suivre(chemin, debut, fin, coins, progression=None, arret=lambda: False, pas=0.1):
    """La zone suivie dans la vidéo source entre debut et fin (secondes de la source) : points d'accroche dans la zone et
    autour (le décor bouge avec elle), flux optique, homographie d'une image à l'autre. Renvoie [[t, 8 coins…]] (t depuis
    debut, toutes les « pas » secondes)."""
    import cv2
    cap = cv2.VideoCapture(chemin)
    ips = cap.get(cv2.CAP_PROP_FPS) or 25.0
    cap.set(cv2.CAP_PROP_POS_MSEC, debut * 1000)
    ok, img = cap.read()
    if not ok:
        raise RuntimeError(_("Vidéo illisible."))
    h, w = img.shape[:2]
    k = 960.0 / max(w, h) if max(w, h) > 960 else 1.0
    def gris(x):
        g = cv2.cvtColor(x, cv2.COLOR_BGR2GRAY)
        return cv2.resize(g, (int(w * k), int(h * k))) if k < 1 else g
    prec = gris(img)
    hh, ww = prec.shape
    q = _quad(coins, ww, hh)
    def points(g, q):
        zone = np.zeros_like(g)
        cv2.fillConvexPoly(zone, q.astype(np.int32), 255)
        zone = cv2.dilate(zone, np.ones((int(0.25 * min(ww, hh)) | 1,) * 2, np.uint8))     # la zone et son voisinage
        return cv2.goodFeaturesToTrack(g, 400, 0.01, 6, mask=zone)
    pts = points(prec, q)
    out = [[0.0] + [round(float(v), 5) for v in (q / [ww, hh]).ravel()]]
    total = max(1, int((fin - debut) * ips))
    dernier_t = 0.0
    for i in range(1, total + 1):
        if arret():
            raise InterruptedError()
        ok, img = cap.read()
        if not ok:
            break
        g = gris(img)
        if pts is not None and len(pts) >= 8:
            nv, st, _e = cv2.calcOpticalFlowPyrLK(prec, g, pts, None, winSize=(21, 21), maxLevel=3)
            bons = st.ravel() == 1
            if bons.sum() >= 8:
                Hm, _m = cv2.findHomography(pts[bons], nv[bons], cv2.RANSAC, 3.0)
                if Hm is not None:
                    q = cv2.perspectiveTransform(q.reshape(1, -1, 2), Hm).reshape(-1, 2)
                pts = nv[bons].reshape(-1, 1, 2)
        if pts is None or len(pts) < 60 or i % 15 == 0:                 # on reprend des points neufs
            pts = points(g, q)
        prec = g
        t = i / ips
        if t - dernier_t >= pas - 1e-6:
            out.append([round(t, 3)] + [round(float(v), 5) for v in (q / [ww, hh]).ravel()])
            dernier_t = t
        progression and progression(i / total)
    cap.release()
    return out
