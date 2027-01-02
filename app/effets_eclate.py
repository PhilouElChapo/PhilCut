"""1.4.251 : ce qui se pose sur les images d'un éclaté après Blender (gratuit, sur ce poste) : poussière et étincelles, noms des pièces.

Les places viennent de « positions » (blender_scene.positions) : {pièce: [cx, cy, x0, y0, x1, y1]} en fractions de l'image, à chaque image. Le même calcul sert
donc à la vidéo de Blender, à celle habillée par l'IA (mêmes places) et aux images."""
import math
import os

from .langue import _


def _hasard(n):
    return math.modf(math.sin(n * 127.1 + 311.7) * 43758.5453)[0] % 1.0


def _tache(np, calque, x, y, r, force):
    """Une bouffée ronde et floue ajoutée au calque (une valeur par pixel)."""
    H, L = calque.shape
    x0, x1, y0, y1 = int(max(0, x - r)), int(min(L, x + r + 1)), int(max(0, y - r)), int(min(H, y + r + 1))
    if x1 <= x0 or y1 <= y0 or r < 1:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    d = np.clip(1 - ((xx - x) ** 2 + (yy - y) ** 2) / (r * r), 0, 1)
    calque[y0:y1, x0:x1] += force * d * d


def moments(scene):
    """[(instant, "poussiere" | "etincelles")] d'un éclaté : l'objet s'ouvre, puis se referme."""
    e = ((next((o for o in scene.get("objets") or [] if o.get("eclate")), None) or {}).get("eclate") or {}).get("eclatement") or []
    out = []
    for a, b in zip(e, e[1:]):
        if b["ecart"] > a["ecart"] + 0.05:
            out += [(a["t"], "etincelles"), (a["t"], "poussiere")]
        elif b["ecart"] < a["ecart"] - 0.05:
            out.append((b["t"] - 0.1, "poussiere"))
    return out


def poussieres(images, positions, scene, arret=lambda: False):
    """Poussière au pied de l'objet et étincelles au cœur, dessinées sur chaque image (fichiers modifiés sur place)."""
    import cv2
    import numpy as np
    evs, cad = moments(scene), float(positions.get("cadence") or 24)
    racine = next((o["id"] for o in scene.get("objets") or [] if o.get("eclate")), scene.get("principal"))
    pos = positions.get("images") or []
    if not evs or not pos:
        return
    for k, ch in enumerate(images):
        if arret():
            raise InterruptedError()
        t = k / cad
        actifs = [(t - t0, genre, t0) for t0, genre in evs if 0 <= t - t0 < (1.1 if genre == "etincelles" else 1.7)]
        if not actifs or k >= len(pos):
            continue
        img = cv2.imread(ch, cv2.IMREAD_UNCHANGED)
        if img is None:
            continue
        H, L = img.shape[:2]
        brume, feu = np.zeros((H, L), np.float32), np.zeros((H, L), np.float32)
        for dt, genre, t0 in actifs:
            b = (pos[min(len(pos) - 1, round(t0 * cad))] or {}).get(racine)
            if not b:
                continue
            cx, cy, x0, _y0, x1, y1 = b
            w = max(0.05, x1 - x0) * L
            if genre == "poussiere":
                u = dt / 1.7
                for n in range(34):
                    a, s, v = _hasard(n + 1) * 2 - 1, _hasard(n + 51), _hasard(n + 101)
                    _tache(np, brume, (x0 + x1) / 2 * L + a * w * (0.42 + 0.45 * (1 - (1 - u) ** 3)), y1 * H - w * (0.02 + 0.16 * v * u), w * (0.035 + 0.11 * s) * (0.5 + u),
                           0.34 * (1 - u) ** 1.6 * min(1, dt / 0.08))
            else:
                u = dt / 1.1
                for n in range(46):
                    a, v, s = _hasard(n + 201) * 2 * math.pi, 0.35 + 0.65 * _hasard(n + 251), _hasard(n + 301)
                    if u > 0.45 + 0.55 * s:
                        continue
                    d = w * 0.75 * v * (1 - (1 - u) ** 2)
                    x, y = cx * L + d * math.cos(a), cy * H + d * math.sin(a) + 0.32 * w * u * u
                    d2 = w * 0.75 * v * (1 - (1 - max(0, u - 0.05)) ** 2)
                    x2, y2 = cx * L + d2 * math.cos(a), cy * H + d2 * math.sin(a) + 0.32 * w * max(0, u - 0.05) ** 2
                    cv2.line(feu, (int(x2), int(y2)), (int(x), int(y)), float(1 - u), max(1, round(w * 0.004)), cv2.LINE_AA)
        bgr = img[:, :, :3].astype(np.float32)
        if brume.any():
            a = np.clip(brume, 0, 0.75)[:, :, None]
            bgr = bgr * (1 - a) + np.array([178, 196, 208], np.float32) * a
        if feu.any():
            halo = cv2.GaussianBlur(feu, (0, 0), max(1.0, 0.004 * L))
            bgr += feu[:, :, None] * np.array([150, 215, 255], np.float32) + halo[:, :, None] * np.array([20, 110, 255], np.float32) * 1.4
        img[:, :, :3] = np.clip(bgr, 0, 255).astype(np.uint8)
        if img.shape[2] == 4:
            img[:, :, 3] = np.clip(img[:, :, 3].astype(np.float32) + 255 * np.clip(brume + feu, 0, 1), 0, 255).astype(np.uint8)
        cv2.imwrite(ch, img, [cv2.IMWRITE_PNG_COMPRESSION, 1])


# ------------------------------------------------------------------ les noms des pièces
def noms(recette):
    """[(nom, [ids])], de haut en bas ; les pièces d'un même nom (huit vis) n'en font qu'un."""
    out = {}
    for p in sorted(recette["pieces"], key=lambda p: -p["etage"]):
        out.setdefault(p["nom"] or p["id"].replace("_", " "), []).append(p["id"])
    return list(out.items())


def etiquettes(image, positions, recette, force=1.0):
    """Les noms posés sur une QImage : un trait fin va de chaque pièce à son nom, à gauche et à droite en alternance, jamais l'un sur l'autre."""
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
    L, H = image.width(), image.height()
    px = max(13, round(min(L, H) * 0.027))
    f = QFont()
    f.setPixelSize(px)
    f.setWeight(QFont.DemiBold)
    fm = QFontMetricsF(f)
    cibles = []
    for nom, ids in noms(recette):
        b = next((positions[i] for i in ids if positions.get(i)), None)
        if b and 0 < b[0] < 1 and 0 < b[1] < 1:
            cibles.append((nom, b))
    place = max(2, int(0.9 * H / (px * 1.75)))                    # par côté
    if len(cibles) > 2 * place:                                   # trop de noms : les plus grandes pièces d'abord
        garde = sorted(cibles, key=lambda c: -(c[1][4] - c[1][2]) * (c[1][5] - c[1][3]))[:2 * place]
        cibles = [c for c in cibles if c in garde]
    cibles.sort(key=lambda c: c[1][1])
    cotes = {0: [], 1: []}
    for n, c in enumerate(cibles):
        cotes[n % 2].append(c)
    fond = image.pixelColor(3, 3)
    clair = fond.lightnessF() < 0.55
    encre = QColor("#f4f4f4") if clair else QColor("#1d1f23")
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setOpacity(max(0.0, min(1.0, force)))
    p.setFont(f)
    m, pas = px * 1.1, px * 1.75
    for cote, liste in cotes.items():
        ys = [c[1][1] * H for c in liste]
        for k in range(1, len(ys)):
            ys[k] = max(ys[k], ys[k - 1] + pas)
        trop = max(0.0, (ys[-1] if ys else 0) - (H - m))
        ys = [y - trop for y in ys]
        for k in range(len(ys) - 2, -1, -1):
            ys[k] = min(ys[k], ys[k + 1] - pas)
        for (nom, b), y in zip(liste, ys):
            t = fm.elidedText(nom, Qt.ElideRight, L * 0.34)
            w = fm.horizontalAdvance(t)
            x = m if cote == 0 else L - m - w
            bout = QPointF(x + w + px * 0.4, y) if cote == 0 else QPointF(x - px * 0.4, y)
            bord = (b[2] + 0.18 * (b[4] - b[2])) if cote == 0 else (b[4] - 0.18 * (b[4] - b[2]))
            vise = QPointF(bord * L, b[1] * H)
            p.setPen(QPen(QColor(encre.red(), encre.green(), encre.blue(), 170), max(1.0, px / 13)))
            coude = QPointF(bout.x() + (px if cote == 0 else -px), bout.y())
            p.drawLine(bout, coude)
            p.drawLine(coude, vise)
            p.setBrush(encre)
            p.drawEllipse(vise, px / 7, px / 7)
            r = QRectF(x - px * 0.3, y - px * 0.78, w + px * 0.6, px * 1.56)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 120) if clair else QColor(255, 255, 255, 170))
            p.drawRoundedRect(r, px * 0.3, px * 0.3)
            p.setPen(encre)
            p.drawText(r, Qt.AlignCenter, t)
    p.end()
    return len(cibles)


def nommer_image(chemin, positions, recette, sortie):
    from PySide6.QtGui import QImage
    img = QImage(chemin).convertToFormat(QImage.Format_RGB32)
    if img.isNull():
        raise ValueError(_("Image illisible : {f}", f=os.path.basename(chemin)))
    etiquettes(img, positions, recette)
    img.save(sortie)
    return sortie


def presence(scene, t):
    """La force des noms à l'instant t : ils arrivent quand tout est ouvert et s'effacent avant que l'objet se referme."""
    e = ((next((o for o in scene.get("objets") or [] if o.get("eclate")), None) or {}).get("eclate") or {}).get("eclatement") or []
    for a, b in zip(e, e[1:]):
        if a["ecart"] > 0.05 and abs(a["ecart"] - b["ecart"]) < 0.01:
            return max(0.0, min(1.0, (t - a["t"] + 0.15) / 0.3, (b["t"] - t) / 0.3 if b["t"] < float(scene["duree"]) - 0.05 else 1.0))
    return 0.0


def nommer_video(video, scene, positions, recette, sortie, progression=None, arret=lambda: False):
    """Les noms sur une vidéo d'éclaté (celle de Blender, ou celle habillée par l'IA, qui garde les mêmes places)."""
    import shutil
    import tempfile
    from PySide6.QtGui import QImage
    from . import moteur
    d = tempfile.mkdtemp(prefix="eclate-noms-")
    try:
        moteur.lancer(["-y", "-v", "error", "-i", video, "-vf", "fps=24", os.path.join(d, "n_%05d.png")])
        fichiers = sorted(x for x in os.listdir(d) if x.startswith("n_"))
        cad, pos = float(positions.get("cadence") or 24), positions.get("images") or []
        k = float(scene["duree"]) / max(0.1, len(fichiers) / 24.0)          # l'IA rend parfois une durée un peu différente
        for n, x in enumerate(fichiers):
            if arret():
                raise InterruptedError()
            t = n / 24.0 * k
            force = presence(scene, t)
            if force > 0.02 and pos:
                ch = os.path.join(d, x)
                img = QImage(ch).convertToFormat(QImage.Format_RGB32)
                etiquettes(img, pos[max(0, min(len(pos) - 1, round(t * cad)))], recette, force)
                img.save(ch, None, 90)
            if progression and n % 12 == 0:
                progression(n / max(1, len(fichiers)), _("Noms des pièces : image {k} sur {n}", k=n + 1, n=len(fichiers)))
        moteur.lancer(["-y", "-v", "error", "-framerate", "24", "-i", os.path.join(d, "n_%05d.png"), "-i", video, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264",
                       "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", sortie])
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return sortie
