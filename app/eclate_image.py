"""1.4.129 — l'éclaté d'une image en couches (« pile d'images »), brique commune PhilCut / PhilPic, sans interface.

Philippe, 14/12 10h26 : « à partir d'une image il en fait l'éclaté, effet pile d'image » (l'exemple du hamburger), en image et
en vidéo. Réponse : « Couches de la photo » — chaque élément est découpé dans la photo et écarté ; gratuit, sur ce poste, moins
réel qu'un vrai objet 3D (qui reste possible par le brouillon 3D et ses pièces créées par l'IA).

Le sujet est coupé en tranches là où sa couleur change le plus (le pain, la salade, la viande…) ; les tranches deviennent des
objets que l'on peut encore déplacer à la main. Images BGRA uint8.
"""
import numpy as np

SENS = ("vertical", "horizontal")
MAXI = 12


def couleur_fond(img, masque):
    """La couleur du décor (médiane hors du sujet) ; None si l'image est déjà détourée (fond transparent)."""
    if img.shape[2] == 4 and (img[:, :, 3] < 16).mean() > 0.05:
        return None
    hors = img[:, :, :3][masque < 128]
    if hors.size < 30:
        return (255, 255, 255)
    return tuple(int(v) for v in np.median(hors.reshape(-1, 3), axis=0))


def coupes(img, masque, n, sens="vertical"):
    """Les positions (lignes, ou colonnes si « horizontal ») où couper le sujet en `n` tranches : là où la couleur moyenne
    change le plus d'une ligne à la suivante, sans tranche trop mince. Renvoie [debut, c1, …, fin]."""
    import cv2
    n = max(2, min(MAXI, int(n)))
    m = masque > 127
    lab = cv2.cvtColor(np.ascontiguousarray(img[:, :, :3]), cv2.COLOR_BGR2LAB).astype(np.float32)
    if sens == "horizontal":
        m, lab = m.T, lab.transpose(1, 0, 2)
    lignes = np.where(m.any(axis=1))[0]
    if lignes.size < 2 * n:
        raise ValueError("sujet trop petit")
    y0, y1 = int(lignes[0]), int(lignes[-1]) + 1
    poids = m[y0:y1].sum(axis=1, keepdims=True).astype(np.float32)
    moy = (lab[y0:y1] * m[y0:y1, :, None]).sum(axis=1) / np.maximum(poids, 1)
    k = max(1, (y1 - y0) // 80)
    if k > 1:                                             # lissage : un reflet ou une graine ne fait pas une coupe
        noyau = np.ones(k, np.float32) / k
        moy = np.stack([np.convolve(moy[:, c], noyau, mode="same") for c in range(3)], axis=1)
    ecart = np.zeros(y1 - y0, np.float32)
    ecart[k:] = np.abs(moy[k:] - moy[:-k]).sum(axis=1)
    mini = max(2, (y1 - y0) // (n * 3))                   # aucune tranche de moins d'un tiers de la part égale
    ecart[:mini] = ecart[-mini:] = 0
    choisies = []
    for _i in range(n - 1):
        i = int(np.argmax(ecart))
        if ecart[i] <= 0:
            break
        choisies.append(i)
        ecart[max(0, i - mini):i + mini + 1] = 0
    if len(choisies) < n - 1:                             # couleur trop uniforme : le reste en parts égales
        bornes = sorted([0] + choisies + [y1 - y0])
        while len(bornes) < n + 1:
            j = int(np.argmax(np.diff(bornes)))
            bornes.insert(j + 1, (bornes[j] + bornes[j + 1]) // 2)
        choisies = bornes[1:-1]
    return [y0] + [y0 + c for c in sorted(choisies)] + [y1]


def tranches(img, masque, n, sens="vertical"):
    """Les couches du sujet : liste de (image BGRA recadrée, cx, cy) — le centre de la couche dans l'image d'origine —
    de haut en bas (ou de gauche à droite)."""
    b = coupes(img, masque, n, sens)
    res = []
    for a, z in zip(b[:-1], b[1:]):
        m = np.zeros_like(masque)
        if sens == "horizontal":
            m[:, a:z] = masque[:, a:z]
        else:
            m[a:z] = masque[a:z]
        ys, xs = np.where(m > 127)
        if not len(xs):
            continue
        x0, x1, yy0, yy1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
        c = np.zeros((yy1 - yy0, x1 - x0, 4), np.uint8)
        c[:, :, :3] = img[yy0:yy1, x0:x1, :3]
        alpha = m[yy0:yy1, x0:x1]
        if img.shape[2] == 4:
            alpha = np.minimum(alpha, img[yy0:yy1, x0:x1, 3])
        c[:, :, 3] = alpha
        res.append((c, (x0 + x1) / 2.0, (yy0 + yy1) / 2.0))
    return res


def toile(taille, fond, ecart_maxi=1.0, sens="vertical"):
    """La toile où les couches s'écartent : agrandie dans le sens de l'éclaté, de la couleur du décor (ou transparente).
    Renvoie (toile BGRA, dx, dy) : le décalage de l'ancienne image dans la toile."""
    L, H = taille
    plus = int(round((H if sens == "vertical" else L) * ecart_maxi))
    W, HH = (L, H + plus) if sens == "vertical" else (L + plus, H)
    t = np.zeros((HH, W, 4), np.uint8)
    if fond is not None:
        t[:, :, :3] = fond
        t[:, :, 3] = 255
    return (t, 0, plus // 2) if sens == "vertical" else (t, plus // 2, 0)


def positions(repos, ecart, etendue, sens="vertical"):
    """Les centres des couches écartées : `ecart` de 0 (assemblé) à 1 (la toile entière), `etendue` = la place gagnée (pixels).
    La couche du milieu ne bouge pas ; les autres s'éloignent d'elle, également espacées."""
    n = len(repos)
    if n < 2:
        return list(repos)
    pas = etendue * max(0.0, min(1.0, ecart)) / (n - 1)
    res = []
    for i, (x, y) in enumerate(repos):
        d = (i - (n - 1) / 2.0) * pas
        res.append((x, y + d) if sens == "vertical" else (x + d, y))
    return res


def _aise(t):
    return t * t * (3 - 2 * t)


def image(fond, couches, centres):
    """Les couches (BGRA) posées sur le fond, centrées sur `centres` ; la première dessous, la dernière dessus."""
    from .atelier_image import poser_calque
    out = fond.copy()
    transparent = (fond[:, :, 3] == 0).all()
    for c, (x, y) in zip(couches, centres):
        avant = out
        out, m = poser_calque(out, c, x, y)
        if transparent:
            out[:, :, 3] = np.maximum(avant[:, :, 3], m)
    return out


def video(fond, couches, depart, arrivee, sortie, duree=2.0, pause=1.0, ips=30, maxi=1080, progression=None,
          arret=lambda: False):
    """La vidéo de l'éclaté (MP4) : assemblé une demi-seconde, les couches s'écartent en douceur, puis l'éclaté tient.
    Un fond transparent devient blanc (le MP4 n'a pas de transparence)."""
    import subprocess
    import cv2
    from . import moteur
    H, L = fond.shape[:2]
    k = min(1.0, maxi / max(H, L))
    l, h = int(L * k) // 2 * 2, int(H * k) // 2 * 2
    f = fond.copy()
    if (f[:, :, 3] == 0).all():
        f[:, :, :3], f[:, :, 3] = 255, 255
    n0, n1, n2 = int(0.5 * ips), int(duree * ips), int(pause * ips)
    cmd = [moteur.ffmpeg(), "-hide_banner", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{l}x{h}",
           "-r", str(ips), "-i", "pipe:0", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "veryfast", sortie]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, **moteur._sans_console())
    try:
        derniere = None
        for i in range(n0 + n1 + n2):
            if arret():
                raise RuntimeError("arrêt")
            t = 0.0 if i < n0 else 1.0 if i >= n0 + n1 else _aise((i - n0) / max(1, n1))
            if derniere is None or 0.0 < t < 1.0 or i in (n0, n0 + n1):
                centres = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(depart, arrivee)]
                im = image(f, couches, centres)[:, :, :3]
                derniere = np.ascontiguousarray(cv2.resize(im, (l, h), interpolation=cv2.INTER_AREA) if k < 1.0
                                                else im[:h, :l])
            p.stdin.write(derniere.tobytes())
            if progression:
                progression((i + 1) / (n0 + n1 + n2))
        p.stdin.close()
        if p.wait(timeout=600) != 0:
            raise RuntimeError(p.stderr.read().decode("utf-8", "replace")[-400:])
    finally:
        if p.poll() is None:
            p.kill()
        p.stderr.close()
    return sortie
