"""1.4.151 — rendu image par image des plans du « Reel d'après ma voix » (voir reel_voix.py).

Chaque plan devient un petit fichier vidéo (sans son) posé sur la ligne de temps : les textes restent des titres PhilCut
(modifiables), seuls les fonds et les cadres sont dessinés ici. Le look est décrit avec nos mots d'après le skill
« voiceover-glass-reel » envoyé par Philippe le 15/12 (lu pour s'en inspirer ; sans licence, rien de son code n'est repris) :
- plan dans un cadre de verre flottant aux coins arrondis, bord fin lumineux, poussée lente, même plan flou derrière ;
- grille en perspective qui défile derrière les plans pendant une énumération ;
- pages : machine à écrire (fond noir), grand mot (grille fine qui glisse), cartes photo qui tombent l'une après l'autre ;
- présentateur dans une vieille télévision (noir et blanc, lignes, halo de l'écran) ;
- éclair à l'entrée d'un plan, coups (négatif, stroboscope, brûlé), grain sur tout.
Tout est en uint8 avec OpenCV ; les calques fixes sont dessinés une fois par plan.
"""
import math
import os
import subprocess

import cv2
import numpy as np

FPS = 30
VERRE_BORD = (255, 243, 207)          # #CFF3FF en BGR : bord lumineux du verre
GRILLE = (255, 223, 127)              # #7FDFFF en BGR : grille de l'énumération


def tailles(format_, echelle=1.0):
    L, H = (1080, 1920) if format_ == "9:16" else (1920, 1080)
    return int(round(L * echelle / 2)) * 2, int(round(H * echelle / 2)) * 2


def cadre_verre(L, H):
    """(x, y, l, h, rayon) du cadre de verre : 78 % de large en 16:9 (format du plan 16:9), 86 % en 9:16 (format 4:5)."""
    if H > L:
        fw = int(L * 0.86)
        fh = int(fw * 1.25)
        cy = int(H * 0.42)
    else:
        fw = int(L * 0.78)
        fh = int(fw * 9 / 16)
        cy = int(H * 0.5)
    r = max(8, int(min(L, H) * 0.032))
    return (L - fw) // 2, cy - fh // 2, fw, fh, r


# ------------------------------------------------------------------ lecture et écriture
def _sans_console():
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        return {"startupinfo": si, "creationflags": 0x08000000}
    return {}


def _ffmpeg():
    from . import moteur
    return moteur.ffmpeg()


def lire(chemin, debut, duree, l, h, image_fixe=False):
    """Les images (BGR, l × h, remplissage) de `chemin` à partir de `debut` pendant `duree` s ; la vidéo trop courte
    repart du début ; une image donne la même image."""
    n = max(1, int(round(duree * FPS)))
    if image_fixe or chemin.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp")):
        im = cv2.imdecode(np.fromfile(chemin, np.uint8), cv2.IMREAD_COLOR)
        if im is None:
            im = np.zeros((h, l, 3), np.uint8)
        im = remplir(im, l, h)
        return [im] * n
    cmd = [_ffmpeg(), "-v", "error", "-nostdin", "-stream_loop", "-1", "-ss", f"{max(0.0, debut):.3f}", "-i", chemin,
           "-t", f"{duree + 0.2:.3f}", "-an", "-vf",
           f"fps={FPS},scale={l}:{h}:force_original_aspect_ratio=increase,crop={l}:{h},setsar=1",
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.run(cmd, capture_output=True, timeout=600, **_sans_console())
    taille = l * h * 3
    brut = p.stdout
    images = [np.frombuffer(brut[i * taille:(i + 1) * taille], np.uint8).reshape(h, l, 3)
              for i in range(min(n, len(brut) // taille))]
    if not images:
        images = [np.zeros((h, l, 3), np.uint8)]
    while len(images) < n:
        images.append(images[-1])
    return images


def remplir(im, l, h):
    """Redimensionne et recadre au centre pour remplir l × h."""
    ih, iw = im.shape[:2]
    s = max(l / iw, h / ih)
    nw, nh = max(l, int(round(iw * s))), max(h, int(round(ih * s)))
    im = cv2.resize(im, (nw, nh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    x, y = (nw - l) // 2, (nh - h) // 2
    return np.ascontiguousarray(im[y:y + h, x:x + l])


class Ecrivain:
    """Encode les images reçues en H.264 (sans son)."""

    def __init__(self, sortie, L, H):
        self.sortie = sortie
        cmd = [_ffmpeg(), "-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{L}x{H}", "-r",
               str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
               "-movflags", "+faststart", sortie + ".part.mp4"]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, **_sans_console())

    def ecrire(self, im):
        self.p.stdin.write(np.ascontiguousarray(im).tobytes())

    def fermer(self):
        self.p.stdin.close()
        err = self.p.stderr.read()
        if self.p.wait() != 0:
            raise RuntimeError(err.decode("utf-8", "replace")[-400:])
        os.replace(self.sortie + ".part.mp4", self.sortie)
        return self.sortie


# ------------------------------------------------------------------ calques communs
def vignette(L, H, force=0.42):
    y, x = np.ogrid[-1:1:complex(0, H), -1:1:complex(0, L)]
    d = np.sqrt(x * x + y * y) / math.sqrt(2)
    v = np.clip(1.0 - force * d ** 2.2, 0, 1)
    return cv2.merge([(v * 255).astype(np.uint8)] * 3)


class Grain:
    """Quelques images de bruit tirées une fois, rejouées en boucle (grain de film léger)."""

    def __init__(self, L, H, force=6, n=6):
        rnd = np.random.default_rng(7)
        petit = [rnd.integers(0, 2 * force + 1, (H // 2, L // 2), dtype=np.uint8) for _ in range(n)]
        self.bruits = [cv2.merge([cv2.resize(b, (L, H), interpolation=cv2.INTER_NEAREST)] * 3) for b in petit]
        self.force = force
        self.i = 0

    def appliquer(self, im):
        b = self.bruits[self.i % len(self.bruits)]
        self.i += 1
        im = cv2.add(im, b)
        return cv2.subtract(im, np.full_like(im, self.force))


def noir_blanc(im, contraste=1.12):
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    g = cv2.convertScaleAbs(g, alpha=contraste, beta=-12)
    return cv2.merge([g, g, g])


def _ease(t):
    return t * t * (3 - 2 * t)


def _quint_out(t):
    return 1 - (1 - t) ** 5


def eclair(im, k):
    """L'éclair blanchi sur les 4 premières images d'un plan."""
    gain = (5.0, 2.6, 1.45, 1.0)
    if k >= len(gain) or gain[k] == 1.0:
        return im
    return cv2.convertScaleAbs(im, alpha=gain[k], beta=18 * (3 - k))


def coup(im, genre, k):
    """Les coups de montage au début d'un plan : negatif, stroboscope, brule."""
    if genre == "negatif":
        if k == 0:
            return cv2.bitwise_not(im)
        if k == 2:
            return cv2.convertScaleAbs(im, alpha=0.15)
    elif genre == "stroboscope" and k < 5:
        return np.full_like(im, 255 if k % 2 == 0 else 0)
    elif genre == "brule" and k < 2:
        b = cv2.convertScaleAbs(im, alpha=2.6, beta=50)
        return cv2.bitwise_and(b, np.full_like(b, 0xC0))
    return im


def _melanger(fond, calque, alpha):
    """fond × (1 − a) + calque × a, a en uint8 1 canal."""
    a = cv2.merge([alpha] * 3)
    return cv2.add(cv2.multiply(calque, a, scale=1 / 255), cv2.multiply(fond, cv2.bitwise_not(a), scale=1 / 255))


def _deplacer(im, echelle, dx, dy, cx, cy, fond=0):
    M = np.float32([[echelle, 0, cx - echelle * cx + dx], [0, echelle, cy - echelle * cy + dy]])
    return cv2.warpAffine(im, M, (im.shape[1], im.shape[0]), flags=cv2.INTER_LINEAR, borderValue=fond)


# ------------------------------------------------------------------ grille en perspective
def grille(L, H, t, couleur=GRILLE, vitesse=2.0, pas=120):
    """Un sol de lignes en perspective qui avance vers le spectateur (2 cases par seconde), fondu vers l'horizon,
    légère lueur ; image BGR noire ailleurs."""
    im = np.zeros((H, L, 3), np.uint8)
    hor = int(H * (0.6 if H > L else 0.34))         # en 9:16 la grille se voit sous le cadre de verre
    cx = L / 2
    depl = (t * vitesse) % 1.0
    # lignes transversales : la profondeur d (en cases) diminue avec le temps, y = horizon + hauteur / d
    for i in range(1, 60):
        d = (i - depl) * 0.5 + 0.4
        y = hor + (H - hor) * 0.9 / d
        if y >= H or y <= hor + 2:
            continue
        a = min(1.0, (y - hor) / (H - hor) * 2.2)
        c = tuple(int(v * a * 0.6) for v in couleur)
        cv2.line(im, (0, int(y)), (L, int(y)), c, max(1, int(3 * a)), cv2.LINE_AA)
    # lignes vers le point de fuite
    for k in range(-14, 15):
        xb = cx + k * pas * (L / 1080.0) * 1.6
        cv2.line(im, (int(cx + (xb - cx) * 0.02), hor), (int(xb), H), tuple(int(v * 0.5) for v in couleur), 2, cv2.LINE_AA)
    # fondu près de l'horizon et brume au centre
    rampe = np.clip((np.arange(H) - hor) / (H * 0.25), 0, 1).astype(np.float32)
    rampe[:hor] = 0
    im = cv2.multiply(im, cv2.merge([np.repeat((rampe[:, None] * 255).astype(np.uint8), L, 1)] * 3), scale=1 / 255)
    lueur = cv2.GaussianBlur(cv2.resize(im, (L // 4, H // 4)), (0, 0), 6)
    return cv2.add(im, cv2.resize(lueur, (L, H)))


def grille_fine(L, H, t, pas=96, couleur=(34, 32, 30), fond=(16, 14, 13), derive=12):
    """Fond sombre de la page « grand mot » : grille fine qui glisse sur le côté."""
    im = np.full((H, L, 3), fond, np.uint8)
    dx = int(t * derive) % pas
    for x in range(-pas + dx, L + pas, pas):
        cv2.line(im, (x, 0), (x, H), couleur, 1)
    for y in range(0, H + pas, pas):
        cv2.line(im, (0, y), (L, y), couleur, 1)
    return im


# ------------------------------------------------------------------ cadre de verre
class Verre:
    """Les calques fixes du cadre de verre : masque arrondi, ombre portée, bord lumineux, reflet."""

    def __init__(self, L, H):
        self.L, self.H = L, H
        x, y, fw, fh, r = cadre_verre(L, H)
        self.x, self.y, self.fw, self.fh, self.r = x, y, fw, fh, r
        m = max(40, int(min(L, H) * 0.09))                 # marge pour l'ombre et la lueur
        self.m = m
        self.pl, self.ph = fw + 2 * m, fh + 2 * m          # taille du calque
        masque = np.zeros((fh, fw), np.uint8)
        self._arrondi(masque, 0, 0, fw, fh, r, 255, -1)
        self.masque = masque
        # ombre portée (sous le cadre, décalée vers le bas)
        ombre = np.zeros((self.ph, self.pl), np.uint8)
        dec = int(min(L, H) * 0.02)
        self._arrondi(ombre, m, m + dec, fw, fh, r, 165, -1)
        ombre = cv2.GaussianBlur(ombre, (0, 0), max(6, int(min(L, H) * 0.035)))
        # bord lumineux : trait fin + lueur
        bord = np.zeros((self.ph, self.pl), np.uint8)
        ep = max(2, int(min(L, H) / 540))
        self._arrondi(bord, m, m, fw, fh, r, 205, ep)
        lueur = cv2.GaussianBlur(bord, (0, 0), max(4, int(min(L, H) * 0.016)))
        lueur = cv2.convertScaleAbs(lueur, alpha=1.6)
        interne = np.zeros((self.ph, self.pl), np.uint8)
        self._arrondi(interne, m + ep + 2, m + ep + 2, fw - 2 * ep - 4, fh - 2 * ep - 4, max(2, r - ep - 2), 72, 1)
        self.ombre = ombre
        self.clair = cv2.max(cv2.max(bord, lueur), interne)
        self.couleur_clair = np.full((self.ph, self.pl, 3), VERRE_BORD, np.uint8)
        # reflet du verre (vitre blanche à 9 %, plus claire en haut à gauche)
        yy, xx = np.mgrid[0:fh, 0:fw].astype(np.float32)
        reflet = np.clip(1.0 - (xx / fw * 0.6 + yy / fh), 0, 1) * 0.09 * 255
        self.reflet = (reflet * (masque > 0)).astype(np.uint8)

    @staticmethod
    def _arrondi(im, x, y, w, h, r, val, ep):
        if ep < 0:
            cv2.rectangle(im, (x + r, y), (x + w - r, y + h), val, -1)
            cv2.rectangle(im, (x, y + r), (x + w, y + h - r), val, -1)
            for cx, cy in ((x + r, y + r), (x + w - r, y + r), (x + r, y + h - r), (x + w - r, y + h - r)):
                cv2.circle(im, (cx, cy), r, val, -1, cv2.LINE_AA)
        else:
            for (a, b), (c, d) in (((x + r, y), (x + w - r, y)), ((x + r, y + h), (x + w - r, y + h)),
                                   ((x, y + r), (x, y + h - r)), ((x + w, y + r), (x + w, y + h - r))):
                cv2.line(im, (a, b), (c, d), val, ep, cv2.LINE_AA)
            for cx, cy, ang in ((x + r, y + r, 180), (x + w - r, y + r, 270), (x + r, y + h - r, 90), (x + w - r, y + h - r, 0)):
                cv2.ellipse(im, (cx, cy), (r, r), ang, 0, 90, val, ep, cv2.LINE_AA)

    def poser(self, fond, contenu, echelle=1.0, dy=0.0):
        """Pose `contenu` (fw × fh) dans le cadre sur `fond` (L × H), à l'échelle et décalé de dy pixels."""
        m, fw, fh = self.m, self.fw, self.fh
        x0, y0 = self.x - m, self.y - m
        cont = cv2.add(contenu, cv2.merge([self.reflet] * 3))
        patch_c = np.zeros((self.ph, self.pl, 3), np.uint8)
        patch_c[m:m + fh, m:m + fw] = cont
        alpha_c = np.zeros((self.ph, self.pl), np.uint8)
        alpha_c[m:m + fh, m:m + fw] = self.masque
        alpha_o = self.ombre
        alpha_l = self.clair
        if abs(echelle - 1.0) > 1e-3 or abs(dy) > 0.05:
            cx, cy = self.pl / 2, self.ph / 2
            patch_c = _deplacer(patch_c, echelle, 0, dy, cx, cy)
            alpha_c = _deplacer(alpha_c, echelle, 0, dy, cx, cy)
            alpha_o = _deplacer(alpha_o, echelle, 0, dy, cx, cy)
            alpha_l = _deplacer(alpha_l, echelle, 0, dy, cx, cy)
        # découpe sur l'image (le calque peut dépasser des bords)
        ax, ay = max(0, x0), max(0, y0)
        bx, by = min(self.L, x0 + self.pl), min(self.H, y0 + self.ph)
        sx, sy = ax - x0, ay - y0
        zone = fond[ay:by, ax:bx]
        sl = (slice(sy, sy + (by - ay)), slice(sx, sx + (bx - ax)))
        zone = _melanger(zone, np.zeros_like(zone), alpha_o[sl])
        zone = _melanger(zone, patch_c[sl], alpha_c[sl])
        zone = _melanger(zone, self.couleur_clair[sl], alpha_l[sl])
        fond[ay:by, ax:bx] = zone
        return fond


def plan_verre(sortie, chemin, debut, duree, L, H, couleur=False, atterrit=True, eclair_on=True, coup_genre="",
               liste=False, t_liste=0.0, arret=lambda: False):
    """Un plan dans le cadre de verre ; fond : le même plan flou et sombre, ou la grille d'énumération."""
    v = Verre(L, H)
    n = max(1, int(round(duree * FPS)))
    lz, hz = int(v.fw * 1.07) // 2 * 2, int(v.fh * 1.07) // 2 * 2
    images = lire(chemin, debut, duree, lz, hz)
    vig, gr = vignette(L, H, 0.45), Grain(L, H)
    ec = Ecrivain(sortie, L, H)
    for k in range(n):
        if arret():
            raise InterruptedError()
        src = images[min(k, len(images) - 1)]
        if not couleur:
            src = noir_blanc(src)
        p = k / max(1, n - 1)
        z = 1.0 + 0.07 * _ease(p)                                  # poussée 100 → 107 %
        cw, ch = int(round(v.fw * 1.07 / z)), int(round(v.fh * 1.07 / z))
        cw, ch = min(lz, max(8, cw)), min(hz, max(8, ch))
        x0, y0 = (lz - cw) // 2, (hz - ch) // 2
        contenu = cv2.resize(src[y0:y0 + ch, x0:x0 + cw], (v.fw, v.fh), interpolation=cv2.INTER_LINEAR)
        if liste:
            fond = grille(L, H, t_liste + k / FPS)
        else:
            petit = remplir(cv2.resize(src, (src.shape[1] // 4, src.shape[0] // 4)), L // 6, H // 6)
            petit = cv2.GaussianBlur(petit, (0, 0), 7)
            fond = cv2.resize(cv2.convertScaleAbs(petit, alpha=0.30), (L, H), interpolation=cv2.INTER_LINEAR)
        ech = 1.0
        if atterrit and k < 6:
            ech = 0.95 + 0.05 * _quint_out((k + 1) / 6)
        dy = (H * 0.006) * (1 - 2 * p)                            # flotte doucement vers le haut
        im = v.poser(fond, contenu, ech, dy)
        im = cv2.multiply(im, vig, scale=1 / 255)
        im = gr.appliquer(im)
        if eclair_on:
            im = eclair(im, k)
        if coup_genre:
            im = coup(im, coup_genre, k)
        ec.ecrire(im)
    return ec.fermer()


# ------------------------------------------------------------------ pages
def page_machine(sortie, duree, L, H, arret=lambda: False):
    """Fond noir de la page « machine à écrire » (le texte est un titre) : grain, vignette, très légère poussée."""
    n = max(1, int(round(duree * FPS)))
    vig, gr = vignette(L, H, 0.6), Grain(L, H, force=7)
    base = np.full((H, L, 3), 8, np.uint8)
    ec = Ecrivain(sortie, L, H)
    for k in range(n):
        if arret():
            raise InterruptedError()
        im = gr.appliquer(cv2.multiply(base, vig, scale=1 / 255))
        ec.ecrire(im)
    return ec.fermer()


def page_grand(sortie, duree, L, H, eclair_on=True, coup_genre="", arret=lambda: False):
    """Fond de la page « grand mot » : grille fine qui glisse, poussée 2 %/s, vignette, grain."""
    n = max(1, int(round(duree * FPS)))
    vig, gr = vignette(L, H, 0.5), Grain(L, H)
    ec = Ecrivain(sortie, L, H)
    for k in range(n):
        if arret():
            raise InterruptedError()
        t = k / FPS
        im = grille_fine(L, H, t)
        im = _deplacer(im, 1.0 + 0.02 * t, 0, 0, L / 2, H / 2, fond=(16, 14, 13))
        im = gr.appliquer(cv2.multiply(im, vig, scale=1 / 255))
        if eclair_on:
            im = eclair(im, k)
        if coup_genre:
            im = coup(im, coup_genre, k)
        ec.ecrire(im)
    return ec.fermer()


def places_cartes(L, H):
    """Centres (fractions) et angles des 4 cartes, aux coins."""
    if H > L:
        return [(0.29, 0.2, -4.5), (0.71, 0.23, 4.0), (0.29, 0.77, 3.5), (0.71, 0.8, -5.0)]
    return [(0.17, 0.27, -4.5), (0.83, 0.27, 4.0), (0.17, 0.75, 3.5), (0.83, 0.75, -5.0)]


def carte(image, cw, chh, angle):
    """Une carte de papier (bord clair, photo dedans) tournée ; renvoie (BGR, alpha)."""
    pad = int(cw * 0.06)
    papier = np.full((chh, cw, 3), (226, 234, 238), np.uint8)
    pw, ph = cw - 2 * pad, chh - int(pad * 3.2)
    if image is not None:
        papier[pad:pad + ph, pad:pad + pw] = remplir(image, pw, ph)
    else:
        papier[pad:pad + ph, pad:pad + pw] = (58, 58, 60)
    a = np.full((chh, cw), 255, np.uint8)
    diag = int(math.hypot(cw, chh)) + 8
    toile, alpha = np.zeros((diag, diag, 3), np.uint8), np.zeros((diag, diag), np.uint8)
    ox, oy = (diag - cw) // 2, (diag - chh) // 2
    toile[oy:oy + chh, ox:ox + cw] = papier
    alpha[oy:oy + chh, ox:ox + cw] = a
    M = cv2.getRotationMatrix2D((diag / 2, diag / 2), angle, 1.0)
    return (cv2.warpAffine(toile, M, (diag, diag), flags=cv2.INTER_LINEAR),
            cv2.warpAffine(alpha, M, (diag, diag), flags=cv2.INTER_LINEAR))


def page_cartes(sortie, duree, L, H, cartes, arret=lambda: False):
    """Les cartes photo qui tombent l'une après l'autre : cartes = [(instant relatif, chemin ou None, début source)]."""
    n = max(1, int(round(duree * FPS)))
    vig, gr = vignette(L, H, 0.5), Grain(L, H)
    cw = int(L * (0.36 if H > L else 0.18))
    chh = int(cw * 1.2)
    places = places_cartes(L, H)
    pretes = []
    for i, (t, chemin, debut) in enumerate(cartes[:4]):
        im = None
        if chemin and os.path.exists(chemin):
            im = lire(chemin, debut or 0.0, 1.0 / FPS, cw, chh)[0]
            im = noir_blanc(im)
        px, py, ang = places[i]
        pretes.append((t, carte(im, cw, chh, ang), int(px * L), int(py * H)))
    ombre_k = max(6, cw // 18)
    ec = Ecrivain(sortie, L, H)
    for k in range(n):
        if arret():
            raise InterruptedError()
        t = k / FPS
        im = grille_fine(L, H, t * 0.5)
        for t0, (bgr, alpha), cx, cy in pretes:
            if t < t0:
                continue
            j = int((t - t0) * FPS)
            e = 1.08 - 0.08 * _quint_out(min(1.0, (j + 1) / 5))
            d = bgr.shape[0]
            if abs(e - 1.0) > 1e-3:
                b2 = _deplacer(bgr, e, 0, 0, d / 2, d / 2)
                a2 = _deplacer(alpha, e, 0, 0, d / 2, d / 2)
            else:
                b2, a2 = bgr, alpha
            x0, y0 = cx - d // 2, cy - d // 2
            ax, ay, bx, by = max(0, x0), max(0, y0), min(L, x0 + d), min(H, y0 + d)
            sl = (slice(ay - y0, by - y0), slice(ax - x0, bx - x0))
            ombre = cv2.GaussianBlur(a2, (0, 0), ombre_k)[sl]
            zone = im[ay:by, ax:bx]
            zone = _melanger(zone, np.zeros_like(zone), cv2.convertScaleAbs(ombre, alpha=0.7))
            im[ay:by, ax:bx] = _melanger(zone, b2[sl], a2[sl])
        im = gr.appliquer(cv2.multiply(im, vig, scale=1 / 255))
        im = eclair(im, k)
        ec.ecrire(im)
    return ec.fermer()


# ------------------------------------------------------------------ vieille télévision
def ecran_tele(L, H):
    """(x, y, l, h) de l'écran dans la télévision."""
    if H > L:
        tw = int(L * 0.9)
        th = int(tw * 0.92)
        tx, ty = (L - tw) // 2, int(H * 0.2)
        ew, eh = int(tw * 0.78), int(tw * 0.66)
        return tx + int(tw * 0.11), ty + int(th * 0.1), ew, eh, (tx, ty, tw, th)
    th = int(H * 0.8)
    tw = int(th * 1.38)
    tx, ty = (L - tw) // 2, int(H * 0.1)
    ew, eh = int(tw * 0.66), int(th * 0.74)
    return tx + int(tw * 0.07), ty + int(th * 0.13), ew, eh, (tx, ty, tw, th)


def tele_fond(L, H):
    """La pièce sombre et la télévision (bakélite brune, boutons, grille du haut-parleur) ; renvoie l'image et le masque
    arrondi de l'écran."""
    ex, ey, ew, eh, (tx, ty, tw, th) = ecran_tele(L, H)
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    piece = np.clip(26 - 14 * yy, 0, 255).astype(np.uint8)
    im = cv2.merge([np.repeat(piece, L, 1)] * 3)
    cv2.ellipse(im, (L // 2, ty + th), (int(tw * 0.62), int(th * 0.08)), 0, 0, 360, (8, 8, 9), -1, cv2.LINE_AA)
    r = int(min(tw, th) * 0.08)
    caisse = np.zeros((H, L), np.uint8)
    Verre._arrondi(caisse, tx, ty, tw, th, r, 255, -1)
    bois = np.zeros((H, L, 3), np.uint8)
    bois[:] = (30, 44, 62)                                      # brun sombre (BGR)
    stries = (np.sin(np.linspace(0, 70, L))[None, :] * 6 + np.sin(np.linspace(0, 9, H))[:, None] * 4).astype(np.int16)
    bois = np.clip(bois.astype(np.int16) + stries[..., None], 0, 255).astype(np.uint8)
    reflet = np.clip(1.4 - np.linspace(0, 1.6, H)[:, None] - np.linspace(0, 0.6, L)[None, :], 0.75, 1.25)
    bois = np.clip(bois.astype(np.float32) * reflet[..., None], 0, 255).astype(np.uint8)
    im = _melanger(im, bois, caisse)
    # cadre noir autour de l'écran
    m = int(min(ew, eh) * 0.05)
    cadre = np.zeros((H, L), np.uint8)
    Verre._arrondi(cadre, ex - m, ey - m, ew + 2 * m, eh + 2 * m, int(min(ew, eh) * 0.12), 255, -1)
    im = _melanger(im, np.full_like(im, 14), cadre)
    # boutons et haut-parleur (à droite en 16:9, en bas en 9:16)
    if H > L:
        zone = (tx + int(tw * 0.11), ey + eh + m * 2, tx + int(tw * 0.89), ty + th - int(th * 0.05))
        for i in range(3):
            cx = int(zone[0] + (zone[2] - zone[0]) * (0.72 + 0.12 * i))
            cv2.circle(im, (cx, (zone[1] + zone[3]) // 2), int((zone[3] - zone[1]) * 0.28), (60, 70, 82), -1, cv2.LINE_AA)
            cv2.circle(im, (cx, (zone[1] + zone[3]) // 2), int((zone[3] - zone[1]) * 0.28), (20, 22, 26), 2, cv2.LINE_AA)
        for k in range(6):
            y = int(zone[1] + (zone[3] - zone[1]) * (0.2 + 0.12 * k))
            cv2.line(im, (zone[0], y), (int(zone[0] + (zone[2] - zone[0]) * 0.6), y), (16, 22, 30), 3, cv2.LINE_AA)
    else:
        zx0, zx1 = ex + ew + m * 2, tx + tw - int(tw * 0.04)
        for i in range(2):
            cy = int(ey + eh * (0.2 + 0.25 * i))
            cv2.circle(im, ((zx0 + zx1) // 2, cy), int((zx1 - zx0) * 0.3), (60, 70, 82), -1, cv2.LINE_AA)
            cv2.circle(im, ((zx0 + zx1) // 2, cy), int((zx1 - zx0) * 0.3), (20, 22, 26), 2, cv2.LINE_AA)
        for k in range(8):
            y = int(ey + eh * (0.66 + 0.04 * k))
            cv2.line(im, (zx0, y), (zx1, y), (16, 22, 30), 3, cv2.LINE_AA)
    masque = np.zeros((eh, ew), np.uint8)
    Verre._arrondi(masque, 0, 0, ew, eh, int(min(ew, eh) * 0.1), 255, -1)
    return im, masque


def plan_tele(sortie, chemin, debut, duree, L, H, arret=lambda: False):
    """Le présentateur dans la vieille télévision : noir et blanc, lignes, halo de l'écran, poussée 2 %/s."""
    ex, ey, ew, eh, _t = ecran_tele(L, H)
    fond, masque = tele_fond(L, H)
    n = max(1, int(round(duree * FPS)))
    images = lire(chemin, debut, duree, ew, eh)
    lignes = np.full((eh, ew), 255, np.uint8)
    lignes[::3] = 200
    lignes = cv2.merge([lignes] * 3)
    yy, xx = np.mgrid[0:eh, 0:ew].astype(np.float32)
    d = np.sqrt(((xx - ew / 2) / (ew / 2)) ** 2 + ((yy - eh / 2) / (eh / 2)) ** 2)
    vig_e = cv2.merge([(np.clip(1.08 - 0.45 * d ** 2, 0, 1) * 255).astype(np.uint8)] * 3)
    gr = Grain(L, H, force=5)
    vig = vignette(L, H, 0.55)
    ec = Ecrivain(sortie, L, H)
    for k in range(n):
        if arret():
            raise InterruptedError()
        src = noir_blanc(images[min(k, len(images) - 1)], 1.18)
        src = cv2.multiply(src, lignes, scale=1 / 255)
        src = cv2.multiply(src, vig_e, scale=1 / 255)
        halo = cv2.GaussianBlur(cv2.resize(src, (ew // 6, eh // 6)), (0, 0), 4)
        src = cv2.add(src, cv2.convertScaleAbs(cv2.resize(halo, (ew, eh)), alpha=0.35))
        im = fond.copy()
        zone = im[ey:ey + eh, ex:ex + ew]
        im[ey:ey + eh, ex:ex + ew] = _melanger(zone, src, masque)
        # lumière de l'écran sur la pièce
        debord = np.zeros((H // 8, L // 8, 3), np.uint8)
        debord[ey // 8:(ey + eh) // 8, ex // 8:(ex + ew) // 8] = cv2.resize(src, ((ex + ew) // 8 - ex // 8, (ey + eh) // 8 - ey // 8))
        debord = cv2.GaussianBlur(debord, (0, 0), 14)
        im = cv2.add(im, cv2.convertScaleAbs(cv2.resize(debord, (L, H)), alpha=0.26))
        im = _deplacer(im, 1.0 + 0.02 * k / FPS, 0, 0, L / 2, H / 2)
        im = gr.appliquer(cv2.multiply(im, vig, scale=1 / 255))
        ec.ecrire(im)
    return ec.fermer()
