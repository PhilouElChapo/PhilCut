"""1.4.124 (Philippe, 13/12 21h34) : 3e étape des zones de couleur, l'animation sur le film. Sur la partie jaune de la timeline,
le film continue de jouer et les éléments de la vignette arrivent par-dessus (titre avec rebond, liste en rideau, flèche qui
se trace, logo en fondu), puis repartent en fondu à la fin. Choix de Philippe : ce qui désigne suit ce qu'il désigne — la
flèche suit la zone jaune, le médaillon et le cerne lumineux suivent la zone rouge, image par image (suivi des zones de
PhilCut, gratuit) ; le titre, la liste et le logo restent fixes.

Le résultat est une vidéo transparente (ProRes 4444) posée au-dessus du film, sur la partie jaune : le film n'est ni coupé
ni décalé. Les parties sont retrouvées comme pour la vignette animée (vignette_animee.parties) : aucun dessin n'est refait."""
import os
import subprocess

import numpy as np

from .langue import _
from . import vignette as V, vignette_animee as VA

try:
    import cv2
except ImportError:      # pragma: no cover
    cv2 = None

SUIT = {"fleches": "jaune", "medaillon": "rouge"}      # partie → couleur de la zone qu'elle suit
SORTIE_FIN = 0.4                                         # fondu de sortie (s)


def parties(recette, img, L, H):
    """Les parties de la vignette avec leur vraie transparence : chaque étape est composée sur l'image du film (pour le
    médaillon, qui en découpe le sujet) et, pour le reste, sur du noir et sur du blanc avec les couleurs de la vraie image ;
    l'écart noir / blanc donne la transparence exacte (ombres et bords doux compris), sans rien garder de l'image de départ.
    [(nom, couleurs BGR, alpha 0-1, cadre)] ; la première est le fond (ignorée par-dessus le film)."""
    from unittest import mock
    kit = recette.get("kit") or "punchy"
    base = V.cadrer(img, L, H, recette.get("cadrage", 0.5))
    pal = V.palette(base, kit, int(recette.get("graine") or 0))
    noir, blanc = np.zeros_like(base), np.full_like(base, 255)
    out, vues = [], []
    avant = None
    with mock.patch.object(V, "palette", lambda *a, **k: dict(pal)):
        for e in V.ETAPES:
            vues.append(e)
            q_img, _i = V.composer(recette, img, None, L, H, etapes=set(vues))
            q_n, _i = V.composer(recette, noir, None, L, H, etapes=set(vues))
            q_b, _i = V.composer(recette, blanc, None, L, H, etapes=set(vues))
            a_img = V._depuis_qimage(q_img)[:, :, :3].astype(np.float32)
            a_n = V._depuis_qimage(q_n)[:, :, :3].astype(np.float32)
            a_b = V._depuis_qimage(q_b)[:, :, :3].astype(np.float32)
            cour = (a_img, a_n, a_b)
            if avant is None:
                out.append((e, a_img.astype(np.uint8), None, None))
                avant = cour
                continue
            d = np.maximum(np.abs(a_img - avant[0]).max(axis=2), np.abs(a_n - avant[1]).max(axis=2))
            m = (d > 6).astype(np.uint8)
            avant = cour
            if m.sum() < 40:
                continue
            m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
            ys, xs = np.nonzero(m)
            cadre = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
            if e == "medaillon":                     # le sujet découpé dans l'image du film : couleurs de l'image
                alpha = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.0)
                out.append((e, a_img.astype(np.uint8), alpha, cadre))
                continue
            al = np.clip(1.0 - (a_b - a_n).mean(axis=2) / 255.0, 0, 1)
            couleur = np.clip(a_n / np.maximum(al[..., None], 1e-3), 0, 255)
            al = al * cv2.GaussianBlur(m.astype(np.float32), (0, 0), 0.7)
            out.append((e, couleur.astype(np.uint8), al.astype(np.float32), cadre))
    return out


def _taille(projet):
    L, H = projet.taille
    k = min(1.0, 1280 / max(L, H))                       # 1280 px au plus : rapide, et assez net par-dessus le film
    return int(L * k) // 2 * 2, int(H * k) // 2 * 2


def _zone_suivie(projet, z, t0, t1, L, H, progression=None, arret=lambda: False, t_ref=None):
    """La zone tracée sur la vignette (points normalisés) devient une zone de PhilCut suivie de t0 à t1 ; renvoie la fonction
    t → (centre x, centre y) en pixels, ou None si le suivi est impossible (la partie reste alors fixe)."""
    from . import zones as ZN
    x0, y0, x1, y1 = V._bbox(z, L, H)
    zz = ZN.nouvelle(t0, t1, (x0 + x1) / 2 / L, (y0 + y1) / 2 / H, (x1 - x0) / L, (y1 - y0) / H)
    zz["t_trace"] = t0 if t_ref is None else min(max(t_ref, t0), t1 - 0.05)      # l'instant où les zones ont été tracées
    try:
        ZN.suivre_zone(projet, zz, progression=progression, arret=arret)
    except InterruptedError:
        raise
    except Exception:      # noqa: BLE001 : pas de plan sous la zone, vidéo illisible : la partie reste où elle a été tracée
        return None
    return lambda t: (ZN.rect_a(zz, t)[0] * L, ZN.rect_a(zz, t)[1] * H, ZN.rect_a(zz, t)[2] * L, ZN.rect_a(zz, t)[3] * H)


def _couche(genre, u, cible, alpha, cadre):
    """(image, alpha) de la partie arrivée à la fraction u, sur fond transparent."""
    from .cles import allure
    if u <= 0:
        return None
    if u >= 1:
        return cible, alpha
    H, L = alpha.shape
    x0, y0, x1, y1 = cadre
    if genre == "rebond":
        s = 0.55 + 0.45 * allure("rebond", u)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        M = np.float32([[s, 0, cx * (1 - s)], [0, s, cy * (1 - s)]])
        return (cv2.warpAffine(cible, M, (L, H), flags=cv2.INTER_LINEAR),
                cv2.warpAffine(alpha, M, (L, H), flags=cv2.INTER_LINEAR) * min(1.0, u * 3))
    if genre in ("rideau", "trace"):
        vertical = genre == "rideau" or (y1 - y0) > (x1 - x0)
        v = allure("douce", u)
        if vertical:
            lim = y0 + (y1 - y0) * v
            rampe = np.clip((lim - np.arange(H, dtype=np.float32)) / 12.0, 0, 1)[:, None]
        else:
            lim = x0 + (x1 - x0) * v
            rampe = np.clip((lim - np.arange(L, dtype=np.float32)) / 12.0, 0, 1)[None, :]
        return cible, alpha * rampe
    return cible, alpha * allure("douce", u)


def _decaler(img, al, dx, dy):
    if abs(dx) < 0.5 and abs(dy) < 0.5:
        return img, al
    H, L = al.shape
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(img, M, (L, H)), cv2.warpAffine(al, M, (L, H))


def _cerne(L, H, rect, couleur, force):
    """Le cerne lumineux autour de la zone rouge suivie, et le reste à peine assombri (couche, alpha)."""
    cx, cy, w, h = rect
    al = np.full((H, L), 0.22 * force, np.float32)                     # le reste légèrement assombri
    trou = np.zeros((H, L), np.uint8)
    cv2.ellipse(trou, (int(cx), int(cy)), (int(w * 0.62), int(h * 0.62)), 0, 0, 360, 255, -1)
    trou = cv2.GaussianBlur(trou, (0, 0), 6).astype(np.float32) / 255
    al = al * (1 - trou)
    img = np.zeros((H, L, 3), np.uint8)
    c = V._hex(couleur)
    anneau = np.zeros((H, L), np.uint8)
    cv2.ellipse(anneau, (int(cx), int(cy)), (int(w * 0.62), int(h * 0.62)), 0, 0, 360, 255, max(3, L // 260), cv2.LINE_AA)
    lueur = cv2.GaussianBlur(anneau, (0, 0), 5)
    a2 = np.maximum(anneau, lueur).astype(np.float32) / 255 * force
    img[a2 > 0.01] = (c[2], c[1], c[0])
    return img, np.maximum(al, a2)


def fabriquer(projet, recette, t0, t1, sortie, suivre=True, cadence=30, progression=None, arret=lambda: False):
    """La vidéo transparente (MOV ProRes 4444) des éléments de la vignette, de t0 à t1 du montage. Renvoie son chemin.
    Les zones ont été tracées sur l'image du film à recette["source_t"] : les éléments y sont à leur place, et le suivi part
    de cet instant (en avant et en arrière) quand il est dans la partie jaune."""
    from . import moteur
    av = (lambda f, t="": progression(f, t)) if progression else (lambda f, t="": None)
    duree = max(1.0, float(t1) - float(t0))
    L, H = _taille(projet)
    t_ref = float(recette.get("source_t") if recette.get("source_t") is not None else t0)
    if not (t0 <= t_ref <= t1):
        t_ref = t0
    img0 = V.image_du_film(projet, t_ref + 0.02)
    if img0 is None:
        raise ValueError(_("Pas d'image du film au début de la partie jaune."))
    av(0.02, _("Les éléments de la vignette sont préparés…"))
    pp = parties(recette, img0, L, H)
    parts = [p for p in pp[1:]]
    if not parts:
        raise ValueError(_("La vignette n'a encore ni titre, ni liste, ni flèche à animer : tracez au moins une zone."))
    # ce qui désigne suit ce qu'il désigne
    suivis = {}
    if suivre:
        for k, coul in enumerate(("jaune", "rouge")):
            zs = V.zones(recette, coul)
            if zs:
                av(0.05 + 0.25 * k, _("Suivi de la zone jaune sur le film (gratuit)…") if coul == "jaune" else
                   _("Suivi de la zone rouge sur le film (gratuit)…"))
                suivis[coul] = _zone_suivie(projet, zs[0], t0, t1, L, H, None, arret, t_ref)
    rouge = V.zones(recette, "rouge")
    pal = V.palette(V.cadrer(img0, L, H, recette.get("cadrage", 0.5)), recette.get("kit") or "punchy", int(recette.get("graine") or 0))
    entree = min(1.5, duree * 0.35)
    temps = VA.horaire([p[0] for p in parts], entree + 0.8 + VA.DUREE_ENTREE)
    nb = int(round(duree * cadence))
    sortie = os.path.splitext(sortie)[0] + ".mov"
    cmd = [moteur.ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{L}x{H}",
           "-r", str(cadence), "-i", "pipe:0", "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le",
           "-vendor", "apl0", sortie]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, **moteur._sans_console())
    try:
        for k in range(nb):
            if arret():
                raise InterruptedError()
            t = k / cadence
            fin = min(1.0, max(0.0, (duree - t) / SORTIE_FIN))           # tout repart en fondu à la fin
            acc = np.zeros((H, L, 3), np.float32)
            aac = np.zeros((H, L), np.float32)

            def poser(img, al):
                nonlocal acc, aac
                a = np.clip(al * fin, 0, 1)
                acc = img.astype(np.float32) * a[..., None] + acc * (1 - a[..., None])
                aac = a + aac * (1 - a)
            if rouge and "rouge" in suivis:                             # cerne lumineux sur ce que l'on montre
                f_r = suivis["rouge"]
                if f_r is not None:
                    force = min(1.0, t / 0.5)
                    img, al = _cerne(L, H, f_r(t0 + t), pal["accent"], force)
                    poser(img, al)
            for (nom, cible, alpha, cadre), ta in zip(parts, temps):
                c = _couche(VA.ENTREES.get(nom, "fondu"), (t - ta) / VA.DUREE_ENTREE, cible, alpha, cadre)
                if c is None:
                    continue
                img, al = c
                coul = SUIT.get(nom)
                f = suivis.get(coul) if coul else None
                if f is not None:
                    cx0, cy0 = f(t_ref)[:2]
                    cx, cy = f(t0 + t)[:2]
                    img, al = _decaler(img, al, cx - cx0, cy - cy0)
                poser(img, al)
            sortie_img = np.dstack([acc, aac * 255]).clip(0, 255).astype(np.uint8)
            proc.stdin.write(np.ascontiguousarray(sortie_img).tobytes())
            if k % 6 == 0:
                av(0.35 + 0.65 * k / nb, _("Image {k} sur {n}", k=k, n=nb))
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
