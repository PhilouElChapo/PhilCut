"""Vignette animée (1.4.87) : la vignette composée devient une courte intro. L'image du film arrive d'abord (léger zoom
arrière), puis chaque partie de la vignette à son tour : le titre avec un rebond, la liste ligne après ligne, le médaillon qui
s'ouvre, les flèches qui se tracent, le logo en fondu. Demande de Philippe (10/12) : « regrouper ces astuces pour les
vignettes, et animer avec ça ».

Chaque partie est retrouvée en comparant la vignette avec et sans elle : aucun dessin n'est refait ici, tout style de
vignette (kits, police, charte) s'anime donc de la même façon.
"""
import os
import subprocess

import numpy as np

from .langue import _
from . import vignette as V

try:
    import cv2
except ImportError:      # pragma: no cover
    cv2 = None

ENTREES = {"titre": "rebond", "liste": "rideau", "medaillon": "rebond", "fleches": "trace", "logo": "fondu"}
DUREE_ENTREE = 0.5


def parties(recette, img, img2=None, L=1280, H=720, progression=None):
    """[(nom, image BGR de la vignette jusqu'à cette partie, alpha de la partie (0-1), cadre (x0, y0, x1, y1))] ; la
    première est le fond (alpha et cadre à None). Une partie absente de la vignette n'est pas listée."""
    out, vues, avant = [], [], None
    for i, e in enumerate(V.ETAPES):
        vues.append(e)
        if progression:
            progression(0.3 * i / len(V.ETAPES), _("Préparation de la vignette animée…"))
        q, _infos = V.composer(recette, img, img2, L, H, etapes=set(vues))
        a = V._depuis_qimage(q)[:, :, :3].copy()
        if avant is None:
            out.append((e, a, None, None))
        else:
            d = np.abs(a.astype(np.int16) - avant.astype(np.int16)).max(axis=2)
            m = (d > 6).astype(np.uint8)
            if m.sum() < 40:
                continue
            m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
            ys, xs = np.nonzero(m)
            alpha = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 2.0)
            out.append((e, a, alpha, (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)))
        avant = a
    return out


def horaire(noms, duree):
    """Instant d'arrivée de chaque partie (hors fond) : la première après 0,3 s, la dernière finie 0,8 s avant la fin."""
    n = len(noms)
    if not n:
        return []
    fin = max(0.3 + DUREE_ENTREE, duree - 0.8)
    pas = (fin - DUREE_ENTREE - 0.3) / max(1, n - 1) if n > 1 else 0.0
    return [round(0.3 + i * pas, 3) for i in range(n)]


def _entree(genre, u, base, cible, alpha, cadre):
    """L'image `base` où la partie (présente dans `cible`, là où alpha > 0) est arrivée à la fraction u (0 à 1)."""
    from .cles import allure
    if u <= 0:
        return base
    if u >= 1:
        a = alpha[..., None]
        return (cible * a + base * (1 - a)).astype(np.uint8)
    H, L = alpha.shape
    x0, y0, x1, y1 = cadre
    al = alpha
    if genre == "rebond":                                   # grossit depuis son centre, dépasse un peu, revient
        s = 0.55 + 0.45 * allure("rebond", u)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        M = np.float32([[s, 0, cx * (1 - s)], [0, s, cy * (1 - s)]])
        couche = cv2.warpAffine(cible, M, (L, H), flags=cv2.INTER_LINEAR)
        al = cv2.warpAffine(alpha, M, (L, H), flags=cv2.INTER_LINEAR) * min(1.0, u * 3)
        a = al[..., None]
        return (couche * a + base * (1 - a)).astype(np.uint8)
    if genre in ("rideau", "trace"):                        # se découvre : de haut en bas (liste) ou dans sa longueur (flèche)
        vertical = genre == "rideau" or (y1 - y0) > (x1 - x0)
        v = allure("douce", u)
        rampe = np.zeros_like(alpha)
        if vertical:
            lim = y0 + (y1 - y0) * v
            rampe[:, :] = np.clip((lim - np.arange(H, dtype=np.float32)) / 12.0, 0, 1)[:, None]
        else:
            lim = x0 + (x1 - x0) * v
            rampe[:, :] = np.clip((lim - np.arange(L, dtype=np.float32)) / 12.0, 0, 1)[None, :]
        al = alpha * rampe
    else:                                                    # fondu
        al = alpha * allure("douce", u)
    a = al[..., None]
    return (cible * a + base * (1 - a)).astype(np.uint8)


def image(pp, temps, t, duree):
    """L'image de l'intro à l'instant t."""
    fond = pp[0][1]
    img = fond
    for (nom, cible, alpha, cadre), t0 in zip(pp[1:], temps):
        img = _entree(ENTREES.get(nom, "fondu"), (t - t0) / DUREE_ENTREE, img, cible, alpha, cadre)
    z = 1.06 - 0.06 * min(1.0, t / max(0.1, duree * 0.6)) ** 0.6       # léger zoom arrière, qui se pose
    if z > 1.0005:
        H, L = img.shape[:2]
        M = np.float32([[z, 0, L / 2 * (1 - z)], [0, z, H / 2 * (1 - z)]])
        img = cv2.warpAffine(img, M, (L, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if t < 0.25:                                             # ouverture en fondu depuis le noir
        img = (img * (t / 0.25)).astype(np.uint8)
    return img


def fabriquer(recette, img, img2, sortie, duree=3.0, L=1280, H=720, cadence=30, progression=None, arret=lambda: False):
    """L'intro (MP4, piste son muette) ; renvoie son chemin."""
    from . import moteur
    L, H = L // 2 * 2, H // 2 * 2
    pp = parties(recette, img, img2, L, H, progression)
    if len(pp) < 2:
        raise ValueError(_("La vignette n'a encore ni titre, ni liste, ni flèche à animer : tracez au moins une zone."))
    temps = horaire([x[0] for x in pp[1:]], duree)
    nb = int(round(duree * cadence))
    cmd = [moteur.ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{L}x{H}",
           "-r", str(cadence), "-i", "pipe:0", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest", "-c:v", "libx264",
           "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", sortie]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, **moteur._sans_console())
    try:
        for k in range(nb):
            if arret():
                raise InterruptedError()
            proc.stdin.write(np.ascontiguousarray(image(pp, temps, k / cadence, duree)).tobytes())
            if progression and k % 5 == 0:
                progression(0.3 + 0.7 * k / nb, _("Image {k} sur {n}", k=k, n=nb))
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "replace")
        if proc.wait() != 0 or not os.path.exists(sortie):
            raise RuntimeError(_("Encodage impossible : {e}", e=err[-300:]))
    except BaseException:
        try:
            proc.kill()
        except OSError:
            pass
        raise
    return sortie
