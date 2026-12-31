"""1.4.208 : aperçus animés des effets tout faits (Philippe, 26/12 08h37 : « à voir facilement sur une vidéo aussi, les effets IA de
CapCut sont très forts, donc liste et intégrons »).

Un effet de Grok est payant : on ne peut pas le lancer pour le montrer. PhilCut dessine donc l'IDEE du mouvement sur l'image du
film, en petit, sur ce poste, gratuitement (le sujet est séparé du fond par OpenCV) ; l'IA fait ensuite le vrai travail, plus
fin et différent. La fenêtre le dit. Un clip vraiment créé avec un effet remplace son aperçu."""
import zlib

L, H = 320, 180
N = 14                      # images de la boucle, à 8 par seconde


def _sujet(img, visage=None):
    """Masque doux (0 à 1) de ce qui est au milieu de l'image, et le fond rebouché. visage : (x, y, l, h) s'il y en a un."""
    import cv2
    import numpy as np
    h, l = img.shape[:2]
    p = cv2.resize(img, (l // 2, h // 2), interpolation=cv2.INTER_AREA)
    m = np.zeros(p.shape[:2], np.uint8)
    a, b = p.shape[1], p.shape[0]
    try:
        cv2.setRNGSeed(1)
        if visage:                                       # une personne : la tête, puis le buste sous elle
            x, y, w, g = (v / 2 for v in visage)
            m[:] = cv2.GC_BGD
            cv2.rectangle(m, (int(x - 1.9 * w), int(y - 0.7 * g)), (int(x + 2.9 * w), b), cv2.GC_PR_BGD, -1)
            cv2.rectangle(m, (int(x - 0.9 * w), int(y + 1.25 * g)), (int(x + 1.9 * w), b), cv2.GC_PR_FGD, -1)
            cv2.ellipse(m, (int(x + w / 2), int(y + g / 2)), (int(w * 0.7), int(g * 0.85)), 0, 0, 360, cv2.GC_PR_FGD, -1)
            cv2.ellipse(m, (int(x + w / 2), int(y + g / 2)), (int(w * 0.42), int(g * 0.5)), 0, 0, 360, cv2.GC_FGD, -1)
            cv2.rectangle(m, (int(x + w * 0.1), int(y + 1.6 * g)), (int(x + w * 0.9), b), cv2.GC_FGD, -1)
            cv2.grabCut(p, m, None, np.zeros((1, 65)), np.zeros((1, 65)), 3, cv2.GC_INIT_WITH_MASK)
        else:
            cv2.grabCut(p, m, (int(a * 0.05), int(b * 0.03), int(a * 0.9), int(b * 0.94)), np.zeros((1, 65)), np.zeros((1, 65)), 3,
                        cv2.GC_INIT_WITH_RECT)
        s = np.where((m == 1) | (m == 3), 255, 0).astype(np.uint8)
        nb, lab, st, cen = cv2.connectedComponentsWithStats(s)
        if nb > 1:                                       # le plus gros morceau, près du milieu
            k = 1 + int(np.argmax([st[i, 4] / (1 + abs(cen[i][0] - a / 2) / a * 3) for i in range(1, nb)]))
            pris = [i for i in range(1, nb) if i == k or (st[i, 4] > st[k, 4] * 0.06 and abs(cen[i][0] - cen[k][0]) < a * 0.3)]
            s = np.where(np.isin(lab, pris), 255, 0).astype(np.uint8)
    except cv2.error:
        s = np.zeros(p.shape[:2], np.uint8)
    s = cv2.morphologyEx(s, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    if not 0.04 < (s > 0).mean() < (0.75 if visage else 0.55):   # rien de net au milieu (paysage) : un ovale
        s[:] = 0
        cv2.ellipse(s, (a // 2, int(b * 0.55)), (int(a * 0.2), int(b * 0.36)), 0, 0, 360, 255, -1)
    s = cv2.resize(s, (l, h), interpolation=cv2.INTER_LINEAR)
    fond = cv2.inpaint(cv2.resize(img, (l // 2, h // 2)), cv2.dilate(cv2.resize(s, (l // 2, h // 2)), np.ones((7, 7), np.uint8)), 4,
                       cv2.INPAINT_TELEA)
    fond = cv2.resize(fond, (l, h), interpolation=cv2.INTER_CUBIC)
    m = cv2.GaussianBlur(s, (0, 0), 1.0).astype(np.float32) / 255
    y, x = np.where(s > 127)
    return m, cv2.GaussianBlur(fond, (0, 0), 1.2), (int(x.min()), int(y.min()), int(x.max()), int(y.max()))


def _coller(fond, img, m):
    import numpy as np
    m = m[..., None] if m.ndim == 2 else m
    return np.clip(fond.astype(np.float32) * (1 - m) + img.astype(np.float32) * m, 0, 255).astype(np.uint8)


def _bouger(img, m, X, Y):
    import cv2
    import numpy as np
    X, Y = X.astype(np.float32), Y.astype(np.float32)
    return (cv2.remap(img, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE),
            cv2.remap(m, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT))


def _doux(t):
    return t * t * (3 - 2 * t)


class Scene:
    """L'image d'exemple préparée une fois ; `rendre(genre)` donne la boucle d'images d'un effet."""

    def __init__(self, img, visage=None):
        """visage : (x, y, l, h) dans `img`, si une personne y est."""
        import cv2
        import numpy as np
        h, l = img.shape[:2]
        z = max(L / l, H / h)
        g = cv2.resize(img, (max(L, int(round(l * z))), max(H, int(round(h * z)))), interpolation=cv2.INTER_AREA)
        y0, x0 = (g.shape[0] - H) // 2, (g.shape[1] - L) // 2
        self.img = g[y0:y0 + H, x0:x0 + L].copy()
        if visage:
            visage = (visage[0] * z - x0, visage[1] * z - y0, visage[2] * z, visage[3] * z)
        self.m, self.fond, self.boite = _sujet(self.img, visage)
        self.y, self.x = np.mgrid[0:H, 0:L].astype(np.float32)
        x0, y0, x1, y1 = self.boite
        self.cx, self.cy, self.rx, self.ry, self.bas = (x0 + x1) / 2, (y0 + y1) / 2, max(8, (x1 - x0) / 2), max(8, (y1 - y0) / 2), y1

    def rendre(self, genre):
        import numpy as np
        f = getattr(self, "_" + (genre or ""), None)
        if f is None:
            return [self.img]
        self.r = np.random.default_rng(zlib.crc32(genre.encode()))
        prep = f(None)
        return [f(min(1.0, i / (N - 3)), prep) for i in range(N)]        # les deux dernières tiennent la fin

    # ---- le sujet se transforme
    def _tire(self, sx, sy, dy=0.0):
        """Le sujet agrandi de sx, sy autour de son pied."""
        X = self.cx + (self.x - self.cx) / sx
        Y = self.bas + (self.y - dy - self.bas) / sy
        return _bouger(self.img, self.m, X, Y)

    def _gonfle(self, t, _p=None):
        import numpy as np
        if t is None:
            return
        import cv2
        k = 0.55 * _doux(t)
        dx, dy = (self.x - self.cx) / (self.rx * 1.5), (self.y - self.cy) / (self.ry * 1.5)
        r = np.sqrt(dx * dx + dy * dy)
        f = np.where(r < 1, 1 - k * np.clip(1 - r, 0, 1) ** 0.8, 1)
        im, m = _bouger(self.img, self.m, self.cx + (self.x - self.cx) * f, self.cy + (self.y + 14 * k - self.cy) * f)
        ecl = np.exp(-(((self.x - self.cx + self.rx * 0.45) / (self.rx * 0.4)) ** 2 + ((self.y - self.cy + self.ry * 0.5) / (self.ry * 0.3)) ** 2))
        im = np.clip(im + 170 * k * ecl[..., None], 0, 255)
        return _coller(self.fond, im, cv2.GaussianBlur(m, (0, 0), 0.8))

    def _degonfle(self, t, _p=None):
        import numpy as np
        if t is None:
            return
        u = _doux(t)
        s = 1 - 0.72 * u
        X = self.cx + (self.x - self.cx) / (1 + 0.35 * u) + 7 * u * np.sin(self.y / 6 + 9 * t)
        Y = self.bas + (self.y - self.bas) / s
        return _coller(self.fond, *_bouger(self.img, self.m, X, Y))

    def _presse(self, t, _p=None):
        import cv2
        if t is None:
            return
        u = max(0.0, (t - 0.25) / 0.75) ** 0.8
        im, m = self._tire(1 + 0.6 * u, max(0.1, 1 - 0.88 * u))
        out = _coller(self.fond, im, m)
        haut = self.boite[1] + (self.bas - self.boite[1]) * 0.88 * u
        yp = int(haut if t > 0.25 else self.boite[1] * t / 0.25)
        a, b = int(self.cx - self.rx * 1.7), int(self.cx + self.rx * 1.7)
        cv2.rectangle(out, (int(self.cx - 13), 0), (int(self.cx + 13), max(0, yp - 13)), (120, 124, 130), -1)
        cv2.rectangle(out, (a, max(-20, yp - 15)), (b, yp), (150, 155, 162), -1)
        cv2.rectangle(out, (a, max(-20, yp - 15)), (b, max(-16, yp - 11)), (205, 210, 216), -1)
        return out

    def _pate(self, t, _p=None):
        import math
        if t is None:
            return
        u = math.sin(math.pi * 2 * t) ** 2
        return _coller(self.fond, *self._tire(1 + 0.32 * u, 1 - 0.38 * u))

    def _explose(self, t, p=None):
        import cv2
        import numpy as np
        if t is None:
            n = 60
            g = np.stack([self.r.uniform(self.boite[0], self.boite[2], n), self.r.uniform(self.boite[1], self.boite[3], n)], 1).astype(np.float32)
            d = ((self.x[..., None] - g[:, 0]) ** 2 + (self.y[..., None] - g[:, 1]) ** 2).argmin(2)
            return g, d, self.r.uniform(0.6, 1.5, n), self.r.uniform(-2.5, 2.5, n)
        g, d, v, w = p
        if t < 0.2:
            return _coller(self.fond, *self._tire(1 + 0.05 * np.sin(60 * t), 1 + 0.04 * np.sin(50 * t)))
        u = (t - 0.2) / 0.8
        out, k = self.fond.copy(), u ** 0.6
        for i in range(len(g)):
            m = np.where(d == i, self.m, 0).astype(np.float32)
            if m.max() < 0.3:
                continue
            dx, dy = (g[i] - (self.cx, self.cy)) * v[i] * 2.6 * k
            M = cv2.getRotationMatrix2D((float(g[i][0]), float(g[i][1])), float(np.degrees(w[i] * u)), float(1 + 0.5 * u))
            M[:, 2] += (dx, dy + 60 * u * u)
            out = _coller(out, cv2.warpAffine(self.img, M, (L, H)), cv2.warpAffine(m, M, (L, H)))
        lueur = np.exp(-(((self.x - self.cx) / 70) ** 2 + ((self.y - self.cy) / 60) ** 2)) * max(0, 1 - u * 3)
        return np.clip(out + lueur[..., None] * np.array([120, 200, 255]), 0, 255).astype(np.uint8)

    def _poussiere(self, t, p=None):
        import cv2
        import numpy as np
        if t is None:
            return self.r.random((H, L)).astype(np.float32), cv2.GaussianBlur(self.r.random((H, L)).astype(np.float32), (0, 0), 5)
        grain, lent = p
        seuil = (self.x - self.boite[0]) / max(1, self.boite[2] - self.boite[0]) + (lent - 0.5) * 3
        age = np.clip(t * 1.7 - seuil * 0.75 - 0.15, 0, 1)            # 0 : intact, 1 : envolé
        X, Y = self.x + 70 * age ** 1.3, self.y + 34 * age * (0.4 + grain)
        im, m = _bouger(self.img, self.m * (age <= 0.02), X * 0 + self.x, self.y)
        part = cv2.remap(self.m, X.astype(np.float32), Y.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        pim = cv2.remap(self.img, X.astype(np.float32), Y.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        vis = (grain > 0.35 + 0.6 * age) * (age > 0) * (age < 0.98)
        return _coller(_coller(self.fond, pim, part * vis), im, m)

    def _fumee(self, t, p=None):
        import cv2
        import numpy as np
        if t is None:
            return cv2.GaussianBlur(self.r.random((H, L)).astype(np.float32), (0, 0), 7)
        b = (p - p.min()) / (p.max() - p.min())
        u = _doux(t)
        X = self.x + (b - 0.5) * 90 * u
        im, m = _bouger(self.img, self.m, X, self.y + 60 * u * (0.3 + b))
        m = cv2.GaussianBlur(m, (0, 0), 0.6 + 9 * u) * (1 - 0.75 * u)
        gris = cv2.cvtColor(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        return _coller(self.fond, im * (1 - u) + (gris * 0.4 + 140) * u, m)

    def _gateau(self, t, _p=None):
        import cv2
        import numpy as np
        if t is None:
            return
        out = self.fond.copy()
        u = _doux(max(0.0, (t - 0.45) / 0.55))
        for c, sens in ((self.x < self.cx, -1), (self.x >= self.cx, 1)):
            M = np.float32([[1, 0, sens * 26 * u], [0, 1, 0]])
            out = _coller(out, cv2.warpAffine(self.img, M, (L, H)), cv2.warpAffine((self.m * c).astype(np.float32), M, (L, H)))
        if u > 0:                                          # la tranche : couches de génoise et de crème
            col = np.abs(self.x - self.cx) < 26 * u
            dans = cv2.warpAffine(self.m, np.float32([[1, 0, 13 * u], [0, 1, 0]]), (L, H)) * cv2.warpAffine(self.m, np.float32([[1, 0, -13 * u], [0, 1, 0]]), (L, H))
            couche = ((self.y - self.boite[1]) / max(6.0, self.ry * 2 / 5)) % 1
            pate = np.where((couche < 0.72)[..., None], np.array([92, 164, 222]), np.array([232, 240, 250])).astype(np.float32)
            pate *= (0.82 + 0.18 * (np.abs(self.x - self.cx) / 26))[..., None]
            out = _coller(out, pate, (dans * col * (np.abs(self.x - self.cx) > 2)).astype(np.float32))
        yl = int(self.boite[1] - 40 + (self.bas - self.boite[1] + 40) * min(1, t / 0.45)) if t < 0.5 else None
        if yl:
            pts = np.array([[self.cx - 3, yl - 80], [self.cx + 7, yl - 80], [self.cx + 7, yl - 8], [self.cx - 1, yl]], np.int32)
            cv2.fillPoly(out, [pts], (225, 228, 232), cv2.LINE_AA)
        return out

    def _teinte(self, couleur, t, eclat=0.0, force=0.85):
        """Le sujet pris dans une matière : relief gardé, couleur changée, de bas en haut."""
        import cv2
        import numpy as np
        g = cv2.cvtColor(self.img, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
        g = np.clip((g - g[self.m > 0.5].min()) / max(0.2, np.ptp(g[self.m > 0.5])), 0, 1)
        mat = np.stack([np.interp(g, np.linspace(0, 1, len(couleur)), [c[i] for c in couleur]) for i in range(3)], 2)
        if eclat:
            bande = np.exp(-(((self.x + self.y * 0.6 - (L * 1.6 * t - 30)) / 12) ** 2))
            mat = mat + 170 * eclat * bande[..., None]
        front = np.clip((self.y - (self.bas - (self.bas - self.boite[1] + 20) * min(1, t * 1.6))) / 8, 0, 1)
        return _coller(self.img, np.clip(mat, 0, 255), self.m * front * force)

    def _or(self, t, _p=None):
        if t is not None:
            return self._teinte([(10, 50, 90), (30, 140, 212), (120, 215, 255), (220, 250, 255)], t, 1.0, 0.95)

    def _cristal(self, t, _p=None):
        if t is not None:
            return self._teinte([(120, 70, 40), (225, 190, 140), (255, 245, 220), (255, 255, 255)], t, 1.2, 0.85)

    def _gel(self, t, p=None):
        import cv2
        import numpy as np
        if t is None:
            return cv2.GaussianBlur(self.r.random((H, L)).astype(np.float32), (0, 0), 1.2)
        b = (p - p.min()) / (p.max() - p.min())
        r = np.minimum(np.minimum(self.x, L - self.x) / L, np.minimum(self.y, H - self.y) / H) * 2
        givre = np.clip((t * 0.75 - r + (b - 0.5) * 0.9) * 2.2, 0, 1)
        froid = self.img.astype(np.float32) * np.array([1.12, 0.98, 0.82]) * 0.75 + 45
        out = _coller(self.img, froid, np.full((H, L), min(1, t * 1.3), np.float32))
        return _coller(out, np.dstack([200 + 55 * b, 205 + 45 * b, 195 + 45 * b]), givre * 0.8)

    def _briques(self, t, p=None):
        import cv2
        import numpy as np
        c = 10
        if t is None:
            return cv2.resize(cv2.resize(self.img, (L // c, H // c), interpolation=cv2.INTER_AREA), (L, H), interpolation=cv2.INTER_NEAREST)
        out = self.fond.copy()
        rang = (self.bas - self.y) / max(1, self.bas - self.boite[1])
        haut = np.clip(t * 1.25 - rang * 0.95, 0, 1)
        for yb in range(self.boite[1] // c, self.bas // c + 1):
            for xb in range(self.boite[0] // c, self.boite[2] // c + 1):
                x, y = xb * c, yb * c
                if y + c > H or x + c > L or self.m[y:y + c, x:x + c].mean() < 0.4:
                    continue
                u = float(haut[min(H - 1, y + c // 2), x])
                if u <= 0:
                    continue
                yy = int(y - (1 - min(1, u * 5)) * 60)
                coul = [int(v) for v in p[y + 1, x + 1]]
                cv2.rectangle(out, (x, yy), (x + c - 1, yy + c - 1), coul, -1)
                cv2.rectangle(out, (x, yy), (x + c - 1, yy + c - 1), [int(v * 0.65) for v in coul], 1)
                cv2.circle(out, (x + c // 2, yy + c // 2), 2, [min(255, int(v * 1.25 + 20)) for v in coul], -1, cv2.LINE_AA)
        return out

    def _levite(self, t, _p=None):
        import math
        import numpy as np
        if t is None:
            return
        h = 34 * _doux(min(1, t * 1.4)) + 3 * math.sin(6 * t)
        im, m = self._tire(1, 1, -h)
        o = np.exp(-(((self.x - self.cx) / (self.rx * 0.9)) ** 2 + ((self.y - self.bas + 2) / 5) ** 2)) * 0.5
        return _coller(np.clip(self.fond * (1 - o[..., None]), 0, 255), im, m)

    def _hologramme(self, t, _p=None):
        import cv2
        import numpy as np
        if t is None:
            return
        g = cv2.cvtColor(self.img, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
        lignes = 0.65 + 0.35 * np.sin(self.y * 1.6 + t * 20)
        im = np.dstack([140 + 150 * g, 90 + 190 * g, 20 + 60 * g]) * lignes[..., None]
        dec = 5 * np.sin(40 * t) * (np.sin(self.y / 9 + 30 * t) > 0.93)
        im, m = _bouger(im.astype(np.float32), self.m, self.x + dec, self.y)
        sombre = self.fond * (1 - 0.45 * min(1, t * 2))
        return _coller(_coller(sombre, im, m * 0.85 * min(1, t * 2)), self.img, self.m * max(0, 1 - t * 2))

    def _boite_jouet(self, t, _p=None):
        import cv2
        import numpy as np
        if t is None:
            return
        u = _doux(t)
        s = 1 - 0.42 * u
        im, m = self._tire(s, s, -16 * u)
        x0, x1 = int(self.cx - self.rx * s - 16), int(self.cx + self.rx * s + 16)
        y0, y1 = int(self.bas - 16 * u - self.ry * 2 * s - 26), int(self.bas - 16 * u + 14)
        fond = cv2.GaussianBlur(self.fond, (0, 0), 0.5 + 4 * u)
        cad = fond.copy()
        cv2.rectangle(cad, (x0, y0), (x1, y1), (70, 90, 235), -1)
        cv2.rectangle(cad, (x0 + 7, y0 + 18), (x1 - 7, y1 - 7), (235, 238, 240), -1)
        cv2.rectangle(cad, (x0 + 10, y0 + 5), (x0 + 46, y0 + 12), (255, 255, 255), -1)
        out = _coller(_coller(fond, cad, np.full((H, L), u, np.float32)), im, m)
        b = np.exp(-(((self.x + self.y * 0.5 - (x0 + 30 + 60 * t)) / 9) ** 2)) * ((self.x > x0) & (self.x < x1) & (self.y > y0) & (self.y < y1))
        return np.clip(out + 90 * u * b[..., None], 0, 255).astype(np.uint8)

    # ---- la caméra
    def _dezoom_terre(self, t, p=None):
        import cv2
        import numpy as np
        if t is None:
            ciel = np.zeros((H, L, 3), np.uint8)
            for _i in range(90):
                cv2.circle(ciel, (int(self.r.integers(L)), int(self.r.integers(H))), 0, (220, 220, 220), 1)
            bruit = cv2.GaussianBlur(self.r.random((H, L)).astype(np.float32), (0, 0), 9)
            return ciel, (bruit - bruit.min()) / (bruit.max() - bruit.min())
        ciel, b = p
        if t < 0.35:
            z = 1 - 0.9 * (t / 0.35) ** 0.8
            sol = np.dstack([90 + 40 * b, 120 + 60 * b, 90 + 40 * b])
            X, Y = L / 2 + (self.x - L / 2) / z, H / 2 + (self.y - H / 2) / z
            im = cv2.remap(self.img, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            m = ((X > 0) & (X < L) & (Y > 0) & (Y < H)).astype(np.float32)
            return _coller(sol, im, cv2.GaussianBlur(m, (0, 0), 2))
        R = 260 * (1 - _doux((t - 0.35) / 0.65)) + 58
        r = np.sqrt((self.x - L / 2) ** 2 + (self.y - H / 2) ** 2) / R
        relief = cv2.remap(b, np.clip((self.x - L / 2) / R * 90 + L / 2, 0, L - 1).astype(np.float32),
                           np.clip((self.y - H / 2) / R * 90 + H / 2, 0, H - 1).astype(np.float32), cv2.INTER_LINEAR)
        terre = np.where((relief > 0.52)[..., None], np.array([70, 140, 90]), np.array([170, 95, 25])).astype(np.float32)
        terre += (relief[..., None] > 0.68) * 90.0
        terre *= np.clip(1.15 - 0.75 * r ** 3 - 0.25 * (self.x - L / 2) / R, 0.1, 1.2)[..., None]
        out = _coller(ciel, terre, np.clip((1 - r) * R / 2, 0, 1))
        halo = np.exp(-np.clip(r - 1, 0, None) * 14) * (r >= 1) * 0.7
        return np.clip(out + halo[..., None] * np.array([255, 170, 90]), 0, 255).astype(np.uint8)

    def _tour(self, t, _p=None):
        if t is None:
            return
        a = 2 * t - 1
        prof = (self.y / H - 0.5) * 0.5
        f, _m = _bouger(self.fond, self.m, self.x / 1.18 + 14 + a * 22 * (1 - prof), self.y / 1.1 + 8)
        im, m = _bouger(self.img, self.m, self.cx + (self.x + a * 7 - self.cx) / (1.12 - 0.12 * abs(a)), self.bas + (self.y - self.bas) / 1.1)
        return _coller(f, im, m)

    def _drone(self, t, _p=None):
        """La caméra s'élève et recule : le cadre s'ouvre, le proche descend plus vite que le lointain."""
        if t is None:
            return
        u = _doux(t)
        z = 0.58 + 0.42 * u
        X = L / 2 + (self.x - L / 2) * z * (1 + 0.10 * (1 - u) * (self.y / H - 0.5))
        Y = H * 0.62 + (self.y - H * 0.62) * z + 10 * (1 - u) * (self.y / H)
        return _bouger(self.img, self.m, X, Y)[0]

    # ---- l'ambiance autour
    def _tombe(self, n, vit, t):
        """Position de n objets qui tombent, en boucle : [(x, y, taille, angle)]."""
        x, y0, k, ph = self.p
        return [((x[i] * L + 12 * _sin(6.3 * (t + ph[i]))) % L, ((y0[i] + t * vit * (0.6 + k[i])) % 1.2 - 0.1) * H, 0.6 + 0.8 * k[i],
                 360 * (ph[i] + t * (1 + k[i]))) for i in range(n)]

    def _graines(self, n):
        self.p = [self.r.random(n) for _i in range(4)]
        return self.p

    def _chute(self, t, p, n, vit, dessin):
        self.p = p
        out = self.img.copy()
        for x, y, k, a in self._tombe(n, vit, t):
            dessin(out, x, y, k, a)
        return out

    def _billets(self, t, p=None):
        import cv2
        import numpy as np
        if t is None:
            return self._graines(34)

        def un(o, x, y, k, a):
            w, h = 11 * k, 5.5 * k * abs(_cos(a / 57.3)) + 1
            b = cv2.boxPoints(((x, y), (2 * w, 2 * h), a % 90 - 45)).astype(np.int32)
            cv2.fillPoly(o, [b], (112, 168, 118), cv2.LINE_AA)
            cv2.polylines(o, [b], True, (70, 110, 74), 1, cv2.LINE_AA)
            cv2.circle(o, (int(x), int(y)), max(1, int(h * 0.55)), (185, 225, 190), -1, cv2.LINE_AA)
        return self._chute(t, p, 34, 1.2, un)

    def _petales(self, t, p=None):
        import cv2
        if t is None:
            return self._graines(46)

        def un(o, x, y, k, a):
            cv2.ellipse(o, (int(x), int(y)), (max(1, int(5 * k)), max(1, int(3 * k * abs(_cos(a / 80)) + 1))), a, 0, 360,
                        (205, 170 + int(30 * k), 250), -1, cv2.LINE_AA)
        return self._chute(t, p, 46, 0.6, un)

    def _confettis(self, t, p=None):
        import cv2
        import numpy as np
        if t is None:
            return self._graines(80)
        coul = [(80, 80, 240), (60, 200, 250), (120, 210, 90), (235, 150, 60), (220, 90, 200)]

        def un(o, x, y, k, a):
            b = cv2.boxPoints(((x, y), (6 * k, 3.5 * k * abs(_cos(a / 40)) + 1), a % 90)).astype(np.int32)
            cv2.fillPoly(o, [b], coul[int(a + k * 50) % 5], cv2.LINE_AA)
        return self._chute(t, p, 80, 1.0, un)

    def _automne(self, t, p=None):
        import cv2
        import numpy as np
        if t is None:
            return self._graines(40)
        h = cv2.cvtColor(self.img, cv2.COLOR_BGR2HSV).astype(np.float32)
        vert = np.clip(1 - np.abs(h[..., 0] - 55) / 32, 0, 1) * min(1, t * 1.6)
        h[..., 0] = h[..., 0] * (1 - vert) + 13 * vert
        h[..., 1] = np.clip(h[..., 1] * (1 + 0.5 * vert), 0, 255)
        base = cv2.cvtColor(h.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
        base = np.clip(base * (1 + np.array([-0.18, 0.0, 0.12]) * min(1, t * 1.6)), 0, 255).astype(np.uint8)
        self.p, garde = p, self.img
        self.img = base

        def un(o, x, y, k, a):
            cv2.ellipse(o, (int(x), int(y)), (max(1, int(6 * k)), max(1, int(3 * k * abs(_cos(a / 70)) + 1))), a, 0, 360,
                        [(30, 90, 215), (40, 150, 235), (35, 60, 170)][int(a) % 3], -1, cv2.LINE_AA)
        try:
            return self._chute(t, p, 40, 0.7, un)
        finally:
            self.img = garde

    def _orage(self, t, p=None):
        import cv2
        import numpy as np
        if t is None:
            x, pts = L * 0.68, []
            for k in range(9):
                pts.append((int(x), int(k * H * 0.075)))
                x += self.r.uniform(-14, 14)
            return self._graines(110), pts
        base = self.img.astype(np.float32) * np.array([0.62, 0.5, 0.44])
        flash = max(0.0, 1 - abs(t - 0.35) * 9) + 0.8 * max(0.0, 1 - abs(t - 0.75) * 11)
        out = np.clip(base * (1 + 1.5 * flash) + 25 * flash, 0, 255).astype(np.uint8)
        if flash > 0.15:
            cv2.polylines(out, [np.array(p[1])], False, (255, 235, 225), 3, cv2.LINE_AA)
        self.p = p[0]
        for x, y, k, _a in self._tombe(110, 3.0, t):
            cv2.line(out, (int(x), int(y)), (int(x - 3 * k), int(y + 13 * k)), (190, 180, 170), 1, cv2.LINE_AA)
        return out

    def _eau(self, t, p=None):
        import cv2
        import numpy as np
        if t is None:
            return self._graines(26)
        X = self.x + 3.5 * np.sin(self.y / 13 + 6.3 * t)
        Y = self.y + 2.5 * np.sin(self.x / 17 + 6.3 * t)
        im = cv2.remap(self.img, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).astype(np.float32)
        ca = (np.sin(self.x / 11 + 3 * np.sin(self.y / 15 + 6.3 * t)) + np.sin(self.y / 9 + 3 * np.sin(self.x / 19 - 6.3 * t))) / 2
        u = min(1.0, t * 3 + 0.35)
        im = im * (1 - u + u * np.array([1.0, 0.78, 0.42])) + u * np.array([42, 26, 0]) + (u * 38 * np.clip(ca, 0, 1) ** 2 * (1 - self.y / H))[..., None]
        out = np.clip(im, 0, 255).astype(np.uint8)
        self.p = p
        for x, y, k, _a in self._tombe(26, 0.9, t):
            cv2.circle(out, (int(x), int(H - y)), max(1, int(4 * k)), (250, 235, 205), 1, cv2.LINE_AA)
        return out

    def _flammes(self, t, p=None):
        import cv2
        import numpy as np
        if t is None:
            b = self.r.random((H * 2, L)).astype(np.float32)
            b = cv2.GaussianBlur(np.vstack([b, b, b]), (0, 0), sigmaX=5, sigmaY=11)[H * 2:H * 4]      # raccord invisible en hauteur
            return (b - b.min()) / (b.max() - b.min())
        d = int(t * H * 1.2)
        n = np.roll(p, -d, 0)[:H] * 0.65 + np.roll(p, (-2 * d, 57), (0, 1))[:H] * 0.35
        f = np.clip((n * 1.35 - (H - self.y) / H * 1.5 - 0.02) * 1.7, 0, 0.86) * min(1, t * 3 + 0.3)
        col = np.dstack([np.clip(f * 3 - 2.1, 0, 1), np.clip(f * 2 - 0.6, 0, 1), np.clip(f * 2.4, 0, 1)]) * 255
        arriere = np.clip(self.img * np.array([0.6, 0.75, 0.9]) * (1 - 0.5 * f[..., None]) + col, 0, 255)
        return _coller(arriere, np.clip(self.img * np.array([0.75, 0.95, 1.12]), 0, 255), self.m)

    def _aurore(self, t, p=None):
        import numpy as np
        if t is None:
            return [(int(self.r.integers(L)), int(self.r.integers(int(H * 0.6)))) for _i in range(70)]
        haut = np.clip(1.1 - self.y / (H * 0.62), 0, 1)
        nuit = self.img.astype(np.float32) * np.array([0.5, 0.36, 0.3])
        ciel = np.dstack([70 - 30 * haut, 34 - 16 * haut, 18 - 8 * haut])
        out = nuit * (1 - haut[..., None] * 0.85) + ciel * haut[..., None] * 0.85
        for x, y in p:
            out[y, x] += 170 * haut[y, x]
        for k, c in enumerate(((120, 240, 90), (190, 200, 60), (200, 90, 170))):
            ligne = H * (0.28 + 0.07 * k) + 13 * np.sin(self.x / 42 + 6.3 * t + 2 * k) + 6 * np.sin(self.x / 15 - 6.3 * t + k)
            v = np.where(self.y < ligne, np.exp((self.y - ligne) / 34), np.exp((ligne - self.y) / 4)) * (0.6 + 0.4 * np.sin(self.x / 5 + 5 * k))
            out += v[..., None] * np.array(c) * 0.55
        return np.clip(out, 0, 255).astype(np.uint8)

    def _fleurs(self, t, p=None):
        import cv2
        if t is None:
            n = 60
            y = H * (1 - 0.52 * self.r.random(n) ** 1.6)
            o = y.argsort()
            return self.r.random(n)[o] * L, y[o], self.r.random(n)[o], self.r.random(n)[o]
        x, y, k, d = p
        out = self.img.copy()
        for i in range(len(x)):
            if self.m[min(H - 1, int(y[i])), min(L - 1, int(x[i]))] > 0.5 and y[i] < self.bas - 6:
                continue
            u = min(1.0, max(0.0, t * 1.7 - 0.7 * d[i]))
            if u <= 0:
                continue
            r = (2 + 4.2 * y[i] / H * (0.6 + 0.8 * k[i])) * u
            c = [(170, 120, 250), (90, 190, 255), (245, 160, 190), (250, 250, 255)][int(k[i] * 3.99)]
            cv2.line(out, (int(x[i]), int(y[i])), (int(x[i]), int(y[i] + r * 3)), (70, 130, 60), max(1, int(r / 3)), cv2.LINE_AA)
            for a in range(5):
                cv2.circle(out, (int(x[i] + r * _cos(1.257 * a + k[i])), int(y[i] + r * _sin(1.257 * a + k[i]))), max(1, int(r * 0.75)), c, -1, cv2.LINE_AA)
            cv2.circle(out, (int(x[i]), int(y[i])), max(1, int(r * 0.5)), (70, 200, 250), -1, cv2.LINE_AA)
        return out

    def _flashs(self, t, p=None):
        import numpy as np
        if t is None:
            return self._graines(10)
        out = self.img.astype(np.float32) * 0.72
        x, y, _k, ph = p
        for i in range(10):
            f = max(0.0, 1 - abs((t * 2.2 + ph[i]) % 1 - 0.5) * 7)
            if f:
                cx, cy = x[i] * L, H * (0.25 + 0.45 * y[i])
                d2 = (self.x - cx) ** 2 + (self.y - cy) ** 2
                et = np.exp(-np.abs(self.x - cx) / 16 - np.abs(self.y - cy) / 1.2) + np.exp(-np.abs(self.y - cy) / 16 - np.abs(self.x - cx) / 1.2)
                devant = 1 - 0.85 * self.m
                out += (f * (260 * np.exp(-d2 / 90) + 90 * np.exp(-d2 / 2600) + 200 * et) * devant)[..., None]
        return np.clip(out * (1 + 0.12 * _sin(40 * t)), 0, 255).astype(np.uint8)

    def _energie(self, t, p=None):
        import cv2
        import numpy as np
        if t is None:
            return self._graines(40)
        g = cv2.GaussianBlur(self.m, (0, 0), 10 + 4 * _sin(12 * t)) * min(1, t * 2.2)
        c = cv2.GaussianBlur(self.m, (0, 0), 3) * min(1, t * 2.2)
        out = self.img * (1 - 0.45 * min(1, t * 2)) + g[..., None] * np.array([255, 150, 40]) * 1.0 + ((c * (1 - self.m)) ** 1)[..., None] * 160
        out = _coller(np.clip(out, 0, 255), self.img * np.array([1.12, 1.0, 0.9]) if t < 2 else self.img, self.m)
        x, y, k, ph = p
        for i in range(40):
            yy = self.bas - ((ph[i] + t * (0.8 + k[i])) % 1) * (self.ry * 2 + 30)
            xx = self.cx + (x[i] - 0.5) * self.rx * 3.2
            cv2.circle(out, (int(xx), int(yy)), max(1, int(2 * k[i])), (255, 225, 170), -1, cv2.LINE_AA)
        return out

    def _coeurs(self, t, p=None):
        """1.4.212 : bisou, câlin : des cœurs montent autour du sujet."""
        import cv2
        import numpy as np
        if t is None:
            return self._graines(12)
        x, y, k, ph = p
        o = self.img.copy()
        calque = np.zeros_like(o)
        for i in range(12):
            u = (t * 0.9 + ph[i]) % 1
            cx = int(self.cx + (x[i] - 0.5) * self.rx * 3.2)
            cy = int(self.boite[1] + self.ry * (0.9 - 1.4 * u) + 20 * y[i])
            r = int(5 + 7 * k[i])
            c = (150, 90, 245) if i % 2 else (190, 140, 255)
            for dx in (-r // 2, r // 2):
                cv2.circle(calque, (cx + dx, cy), r // 2 + 1, c, -1, cv2.LINE_AA)
            cv2.fillConvexPoly(calque, np.array([(cx - r, cy + 1), (cx + r, cy + 1), (cx, cy + r + 2)], np.int32), c, cv2.LINE_AA)
        a = min(1.0, t * 3) * 0.85
        masque = (calque.max(axis=2, keepdims=True) > 0) * a
        return np.clip(o * (1 - masque) + calque * masque, 0, 255).astype(np.uint8)

    def _ailes(self, t, _p=None):
        import cv2
        import numpy as np
        if t is None:
            return
        u = _doux(min(1, t * 1.3))
        o = self.fond.copy()
        ep = self.boite[1] + self.ry * 0.62
        for s in (-1, 1):
            for k in range(11, -1, -1):
                a = -1.25 + 0.19 * k * u + 0.05 * _sin(9 * t)
                lg = self.ry * (1.75 - 0.075 * k) * (0.35 + 0.65 * u)
                x2, y2 = self.cx + s * (self.rx * 0.2 + lg * _cos(a) * 1.05), ep + lg * _sin(a)
                m = ((self.cx + s * self.rx * 0.2 + x2) / 2, (ep + y2) / 2)
                cv2.ellipse(o, (int(m[0]), int(m[1])), (int(lg / 2), max(2, int(lg * 0.085))), float(np.degrees(np.arctan2(y2 - ep, x2 - self.cx - s * self.rx * 0.2))),
                            0, 360, (250, 248, 244) if k % 2 else (226, 226, 230), -1, cv2.LINE_AA)
        return _coller(o, self.img, self.m)

    # ---- déjà dans PhilCut
    def _fonte(self, t, p=None):
        from . import fonte as F
        import numpy as np
        if t is None:
            c = F._coulures(L, H, 3)
            return c, F.fin_utile(L, H, c)
        u = _doux(t)
        X = self.cx + (self.x - self.cx) / (1 + 0.45 * u * np.clip((self.y - self.cy) / self.ry, 0, 1))
        coule = 1 + 0.5 * u * np.sin(self.x / 6 + 1.3) * np.sin(self.x / 17)
        rest = np.maximum(0.16, 1 - 0.84 * u * np.clip(coule, 0.5, 1.2))
        out = self.fond.copy()
        moy = np.clip(self.img[self.m > 0.5].mean(0) * 1.15 + 12, 0, 255)
        flaque = np.clip(1.4 - ((self.x - self.cx) / (self.rx * (0.5 + 1.0 * u))) ** 2 - ((self.y - self.bas + 4) / (3 + 11 * u)) ** 2, 0, 1) * u
        lum = np.exp(-(((self.x - self.cx + self.rx * 0.5) / 26) ** 2 + ((self.y - self.bas + 5) / 3) ** 2)) * 90 * u
        out = _coller(out, np.clip(moy + lum[..., None], 0, 255), np.clip(flaque * 2, 0, 1))
        return _coller(out, *_bouger(self.img, self.m, X, self.bas + (self.y - self.bas) / rest))

    def _fonte_plan(self, t, p=None):
        from . import fonte as F
        if t is None:
            c = F._coulures(L, H, 3)
            return c, F.fin_utile(L, H, c)
        import cv2
        import numpy as np
        autre = np.clip(cv2.flip(self.img, 1) * np.array([1.15, 0.85, 0.7]), 0, 255).astype(np.uint8)
        return F.image(self.img, autre, p[1] * t if t < 1 else 1.0, p[0])

    def _dessin(self, t, _p=None):
        import cv2
        import numpy as np
        if t is None:
            q = cv2.cvtColor(cv2.pyrMeanShiftFiltering(self.img, 8, 26), cv2.COLOR_BGR2HSV)
            q[..., 2] = np.clip((q[..., 2] // 32) * 34 + 20, 0, 255)
            q[..., 1] = np.clip(q[..., 1] * 1.45, 0, 255)
            q = cv2.cvtColor(q, cv2.COLOR_HSV2BGR)
            b = cv2.adaptiveThreshold(cv2.medianBlur(cv2.cvtColor(self.img, cv2.COLOR_BGR2GRAY), 3), 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 7, 5)
            return cv2.bitwise_and(q, q, mask=b)
        return self._volet(t, _p)

    def _volet(self, t, autre):
        """L'original à droite, l'effet à gauche, un trait qui avance."""
        import cv2
        x = int(L * _doux(t))
        out = self.img.copy()
        out[:, :x] = autre[:, :x]
        if 0 < x < L:
            cv2.line(out, (x, 0), (x, H), (255, 255, 255), 1)
        return out

    def _crayon(self, t, p=None):
        import cv2
        if t is None:
            g = cv2.cvtColor(self.img, cv2.COLOR_BGR2GRAY)
            return cv2.cvtColor(cv2.divide(g, 255 - cv2.GaussianBlur(255 - g, (0, 0), 5), scale=245), cv2.COLOR_GRAY2BGR)
        return self._volet(t, p)

    def _aquarelle(self, t, p=None):
        import cv2
        if t is None:
            import numpy as np
            g = cv2.edgePreservingFilter(self.img, flags=1, sigma_s=22, sigma_r=0.45)
            g = cv2.bilateralFilter(g, 9, 70, 9).astype(np.float32)
            grain = cv2.GaussianBlur(self.r.random((H, L)).astype(np.float32), (0, 0), 1.1)[..., None]
            tache = cv2.GaussianBlur(self.r.random((H, L)).astype(np.float32), (0, 0), 12)[..., None]
            return np.clip(255 - (255 - g) * (0.7 + (grain - 0.5) * 0.35 + (tache - 0.5) * 5), 0, 255).astype(np.uint8)
        return self._volet(t, p)

    def _argile(self, t, p=None):
        import cv2
        if t is None:
            g = cv2.pyrMeanShiftFiltering(self.img, 9, 32)
            e = cv2.filter2D(cv2.cvtColor(g, cv2.COLOR_BGR2GRAY), cv2.CV_16S, __import__("numpy").array([[-2, -1, 0], [-1, 0, 1], [0, 1, 2]]))
            return cv2.convertScaleAbs(cv2.GaussianBlur(g, (0, 0), 1).astype("float32") + e[..., None] * 0.6 + 8)
        return self._volet(t, p)

    def _neon(self, t, p=None):
        import cv2
        import numpy as np
        if t is None:
            g = cv2.cvtColor(self.img, cv2.COLOR_BGR2GRAY)
            c = cv2.GaussianBlur(cv2.Canny(g, 60, 140), (0, 0), 1.6).astype(np.float32)[..., None] / 90
            q = np.clip(self.x / L * 1.6 - 0.3, 0, 1)[..., None]
            teinte = np.array([255, 60, 230]) * (1 - q) + np.array([255, 230, 40]) * q
            return np.clip(self.img * np.array([0.6, 0.3, 0.45]) + c * teinte, 0, 255).astype(np.uint8)
        return self._volet(t, p)

    def _neige(self, t, p=None):
        import cv2
        if t is None:
            return self._graines(130)
        import numpy as np
        garde = self.img
        self.img = np.clip(garde * np.array([0.98, 0.9, 0.84]) * 0.82 + 40, 0, 255).astype(np.uint8)
        try:
            return self._chute(t, p, 130, 0.8, lambda o, x, y, k, a: cv2.circle(o, (int(x), int(y)), max(1, int(2 * k)), (255, 255, 255), -1, cv2.LINE_AA))
        finally:
            self.img = garde

    def _flou_fond(self, t, _p=None):
        import cv2
        if t is not None:
            return _coller(cv2.GaussianBlur(self.img, (0, 0), 0.4 + 6 * _doux(t)), self.img, self.m)

    def _relief(self, t, _p=None):
        return self._tour(t)


def _sin(v):
    import math
    return math.sin(v)


def _cos(v):
    import math
    return math.cos(v)


# ------------------------------------------------------------------ dans la fenêtre : en tâche de fond, un effet après l'autre
def tenues_en_images():
    """« Changer la tenue » : quelques tenues livrées, l'une après l'autre."""
    import cv2
    import numpy as np
    from . import tenue_video as TV
    out = []
    for t in TV.tenues({}, "wearact")[:7]:
        im = cv2.imdecode(np.fromfile(t["image"], np.uint8), cv2.IMREAD_COLOR)
        if im is None:
            continue
        z = H / im.shape[0]
        p = cv2.resize(im, (int(im.shape[1] * z), H), interpolation=cv2.INTER_AREA)[:, :L]
        f = np.full((H, L, 3), p[4, 4], np.uint8)
        x = (L - p.shape[1]) // 2
        f[:, x:x + p.shape[1]] = p
        out += [f, f]
    return out


def images_clip(chemin, maxi=40):
    """La boucle d'un clip déjà créé."""
    import cv2
    import numpy as np
    from .catalogue_effets import images_film
    im = [cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_COLOR) for b in images_film(chemin, L)[:maxi]]
    out = []
    for i in im:
        f = np.zeros((H, L, 3), np.uint8)
        z = min(L / i.shape[1], H / i.shape[0])
        p = cv2.resize(i, (max(1, int(i.shape[1] * z)), max(1, int(i.shape[0] * z))))
        y, x = (H - p.shape[0]) // 2, (L - p.shape[1]) // 2
        f[y:y + p.shape[0], x:x + p.shape[1]] = p
        out.append(f)
    return out


COLONNES, LIGNES = 4, 4          # une planche de 16 images par vrai exemple


def vrai_exemple(ident):
    """1.4.209 (Philippe, 26/12 10h21 : « fait par Grok, c'est plus pro ») : la boucle d'un vrai résultat livré avec PhilCut
    (catalogue/apercus/<effet>.jpg, une planche de 16 images), sinon []."""
    import os
    import cv2
    import numpy as np
    from .catalogue_ligne import _livre
    ch = _livre(f"apercus/{ident}.jpg")
    if not os.path.exists(ch):
        return []
    p = cv2.imdecode(np.fromfile(ch, np.uint8), cv2.IMREAD_COLOR)
    if p is None or p.shape[:2] != (H * LIGNES, L * COLONNES):
        return []
    return [p[y * H:(y + 1) * H, x * L:(x + 1) * L].copy() for y in range(LIGNES) for x in range(COLONNES)]


def planche(images):
    """16 images prises tout au long d'un clip, en une seule planche."""
    import numpy as np
    n = COLONNES * LIGNES
    choix = [images[round(i * (len(images) - 1) / (n - 1))] for i in range(n)]
    return np.vstack([np.hstack(choix[k * COLONNES:(k + 1) * COLONNES]) for k in range(LIGNES)])


def deja_crees():
    """{effet: le dernier clip créé avec lui sur ce poste}."""
    import os
    from . import creations
    from .recettes_ia import _recettes_dans
    out = {}
    for ch, rec in _recettes_dans(creations.dossier()):
        if rec.get("famille") == "video" and rec.get("effet") and rec.get("vignette", True) and os.path.exists(ch):
            if rec["effet"] not in out or os.path.getmtime(ch) > os.path.getmtime(out[rec["effet"]]):
                out[rec["effet"]] = ch
    return out


def retirer_de_la_vignette(effet):
    """1.4.237 (Philippe, 31/12 : « une vidéo du début de nos essais que je ne peux pas retirer ») : les clips déjà créés avec cet effet ne lui servent
    plus de vignette ; les fichiers restent, un prochain clip la remplacera de nouveau. Renvoie leur nombre."""
    from . import creations
    from .recettes_ia import _recettes_dans
    n = 0
    for ch, rec in list(_recettes_dans(creations.dossier())):
        if rec.get("effet") == effet and rec.get("vignette", True):
            creations.ecrire(ch, dict(rec, vignette=False))
            n += 1
    return n


def visage_de(img):
    """(x, y, l, h) du plus grand visage s'il se voit bien, sinon None."""
    from . import visages
    try:
        v = visages.trouver(img)
    except Exception:       # noqa: BLE001 : sans détecteur, on fait sans
        return None
    return tuple(float(a) for a in v[0][:4]) if v and v[0][3] > img.shape[0] * 0.06 else None


def _exemple_objet():
    import cv2
    import numpy as np
    from .catalogue_ligne import _livre
    return cv2.imdecode(np.fromfile(_livre("exemples/moto.jpg"), np.uint8), cv2.IMREAD_COLOR)


def tout_dessiner(source, effets, donner, arret=lambda: False, vrais=True):
    """Pour chaque effet (dans l'ordre) : donner(identifiant, [images BGR], « clip » | « vrai » | « idee » | « exemple »).
    vrais : montrer d'abord les vrais résultats livrés, quand il y en a."""
    import cv2
    import numpy as np
    img = cv2.imdecode(np.fromfile(source, np.uint8), cv2.IMREAD_COLOR) if source else None
    exemple = img is None
    img = _exemple_objet() if exemple else img
    visage = None if exemple else visage_de(img)
    scene, objet, faits = Scene(img, visage), None, deja_crees()
    for e in effets:
        if arret():
            return
        genre, quoi = e.get("apercu") or "", "exemple" if exemple else "idee"
        try:
            if e["id"] in faits:
                ims = images_clip(faits[e["id"]])
                if ims:
                    donner(e["id"], ims, "clip")
                    continue
            ims = vrai_exemple(e["id"]) if vrais else []
            if ims:
                donner(e["id"], ims, "vrai")
                continue
            if genre == "tenue":
                ims, quoi = tenues_en_images(), "tenue"
            elif visage and (e.get("objet") or genre == "levite"):   # pour les objets : jamais sur une personne ; léviter : un buste coupé
                objet = objet or Scene(_exemple_objet())
                ims, quoi = objet.rendre(genre), "exemple"
            else:
                ims = scene.rendre(genre)
        except Exception:       # noqa: BLE001 : un aperçu manqué laisse l'image fixe
            ims = [scene.img]
        donner(e["id"], ims, quoi)
