"""Goodies animés au style des vignettes (1.4.89, A2) : les éléments des vignettes, posables n'importe où dans le film.

Demande de Philippe (10/12, 15 h 39) : « les goodies animés au style des vignettes : fais-les et intègre ». Cinq éléments,
dessinés par les mêmes fonctions que la vignette (vignette.py), donc dans le même style (Élégant, Minimal, Cinéma, Ma charte,
Chaîne YouTube, Punchy…) :
- vg_titre : titre à deux couleurs qui arrive avec un rebond (les mots entre astérisques, sinon le dernier, en couleur) ;
- vg_liste : liste dont les cases se cochent une à une (« Isolation OK, Fenêtre OK, Électricité NON ») ;
- vg_fleche : flèche courbe qui se trace ;
- vg_medaillon : médaillon rond (une image) qui s'ouvre ;
- vg_pinceau : coup de pinceau qui se peint, puis le texte dessus.
Chaque élément sort en fondu dans ses 0,35 dernières secondes. Rendu carré, transparent, comme tout Goodie.
"""
import math

from .langue import _

GENRES = {
    "vg_titre": _("Titre à deux couleurs (rebond)"),
    "vg_liste": _("Liste qui se coche"),
    "vg_fleche": _("Flèche courbe qui se trace"),
    "vg_medaillon": _("Médaillon qui s'ouvre"),
    "vg_pinceau": _("Coup de pinceau et texte"),
}
DEFAUTS = {                         # taille (part de la hauteur), x, y, texte
    "vg_titre": (0.5, 0.5, 0.3, _("3 erreurs *à éviter*")),
    "vg_liste": (0.5, 0.78, 0.5, _("Isolation OK, Fenêtre OK, Électricité NON")),
    "vg_fleche": (0.3, 0.5, 0.5, ""),
    "vg_medaillon": (0.32, 0.8, 0.3, ""),
    "vg_pinceau": (0.45, 0.5, 0.8, _("Le résultat")),
}
ENTREE = 0.55                       # durée d'arrivée (s)
SORTIE = 0.35                       # fondu de sortie (s)
ACCENTS = {"elegant": "#e3c07b", "cinema": "#d8b26a", "aviation": "#ff6a00", "chaine": "#ffd60a", "punchy": "#ffd60a",
           "tech": "#38e1ff", "documentaire": "#f2c14e", "editorial": "#ff5a4e", "minimal": "#5ac8fa"}


def kits():
    """[(clef, nom)] des styles de vignette proposés."""
    from . import vignette as V
    return [(k, v["nom"]) for k, v in V.KITS.items()]


def palette(opts):
    from . import vignette as V
    kit = opts.get("kit") or "elegant"
    k = V.KITS.get(kit, V.KITS["punchy"])
    return {"accent": opts.get("couleur") or k.get("accent") or ACCENTS.get(kit, "#5ac8fa"), "texte": "#ffffff", "contour": "#111111"}


def titre_et_accents(texte):
    """« 3 erreurs *à éviter* » → (« 3 erreurs à éviter », « à éviter ») ; sans astérisque, le dernier mot est en couleur."""
    texte = (texte or "").strip()
    if "*" in texte:
        morceaux = texte.split("*")
        accents = " ".join(m for i, m in enumerate(morceaux) if i % 2 == 1)
        return " ".join("".join(morceaux).split()), accents
    mots = texte.split()
    return texte, (mots[-1].strip(".,!?:;") if mots else "")


def _vierge(T):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    img = QImage(T, T, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    return img


def _peindre(T, dessin):
    from PySide6.QtGui import QPainter
    img = _vierge(T)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    dessin(p)
    p.end()
    return img


def _fleche_points(opts, T):
    dep, arr = (0.14 * T, 0.8 * T), (0.84 * T, 0.22 * T)
    if opts.get("miroir"):
        dep, arr = (0.86 * T, 0.8 * T), (0.16 * T, 0.22 * T)
    return dep, arr


def _couches(g, T, cache):
    """Les images finales de l'élément (une ou plusieurs couches), calculées une fois par réglage."""
    from . import vignette as V
    opts = g.get("options") or {}
    genre = g["genre"]
    kit = opts.get("kit") or "elegant"
    pal = palette(opts)
    texte = str(opts.get("texte") if opts.get("texte") is not None else DEFAUTS[genre][3])
    cle = (genre, kit, texte, pal["accent"], opts.get("chemin"), bool(opts.get("miroir")), T)
    if cache.get("vg_cle") == cle:
        return cache["vg"]
    c = {}
    if genre == "vg_titre":
        t, acc = titre_et_accents(texte)
        c["titre"] = _peindre(T, lambda p: V._titre(p, {"titre": t, "accent_mots": acc}, kit, pal,
                                                    (0.03 * T, 0.18 * T, 0.97 * T, 0.82 * T), T, T))
    elif genre == "vg_liste":
        el = V._elements(texte) or [(_("Elément"), "ok")]
        style = V.KITS.get(kit, {}).get("liste") or "fine"
        boite = (0.05 * T, 0.08 * T, 0.95 * T, 0.92 * T)
        c["vide"] = _peindre(T, lambda p: V._liste(p, [(lib, "vide") for lib, _e in el], kit, pal, boite, style))
        c["plein"] = _peindre(T, lambda p: V._liste(p, el, kit, pal, boite, style))
        bw, bh = boite[2] - boite[0], boite[3] - boite[1]
        hl = min(bh / len(el), bw * 0.28)
        haut = hl * len(el) + hl * 0.3
        cy = (boite[1] + boite[3]) / 2
        c["lignes"] = [(cy - haut / 2 + hl * 0.15 + hl * i, hl) for i in range(len(el))]
    elif genre == "vg_fleche":
        dep, arr = _fleche_points(opts, T)
        c["fleche"] = _peindre(T, lambda p: V._fleche(p, dep, arr, kit, pal, T * 0.07, courbe=-0.22 if opts.get("miroir") else 0.22))
        c["points"] = (dep, arr)
    elif genre == "vg_medaillon":
        import cv2
        import numpy as np
        img2 = cv2.imread(opts["chemin"]) if opts.get("chemin") else None
        if img2 is None:                                     # pas encore d'image : un dégradé sobre, on le dit dans le cercle
            y = np.linspace(0, 1, 256, dtype=np.float32)[:, None, None]
            img2 = (np.array([70, 55, 45], np.float32) * (1 - y) + np.array([150, 120, 95], np.float32) * y).repeat(256, 1).astype(np.uint8)
            vide = True
        else:
            vide = False
        d = 0.86 * T

        def dessin(p):
            V._medaillon(p, img2, ((T - d) / 2, (T - d) / 2, (T + d) / 2, (T + d) / 2), kit, pal, T, T)
            if vide:
                from PySide6.QtCore import QRectF, Qt
                f = V._police(kit, T * 0.08)
                p.setFont(f)
                p.setPen(V._qcolor("#ffffff", 210))
                p.drawText(QRectF(0, 0, T, T), Qt.AlignCenter | Qt.TextWordWrap, _("Votre image"))
        c["medaillon"] = _peindre(T, dessin)
    elif genre == "vg_pinceau":
        from PySide6.QtCore import QRectF, Qt
        from PySide6.QtGui import QFontMetrics
        k = V.KITS.get(kit, V.KITS["punchy"])
        t = texte.upper() if k["majuscules"] else texte
        taille = T * 0.16
        f = V._police(kit, taille)
        while taille > 6 and QFontMetrics(f).horizontalAdvance(t) > T * 0.78:
            taille *= 0.92
            f = V._police(kit, taille)
        fm = QFontMetrics(f)
        w, h = fm.horizontalAdvance(t) + taille * 0.8, fm.height() * 1.15
        x, y = (T - w) / 2, (T - h) / 2
        c["trait"] = _peindre(T, lambda p: V._pinceau(p, x, y, w, h, pal["accent"], len(t)))

        def ecrit(p):
            p.setFont(f)
            p.setPen(V._qcolor("#000000", 120))
            p.drawText(QRectF(x + taille * 0.05, y + taille * 0.06, w, h), Qt.AlignCenter, t)
            p.setPen(V._qcolor("#ffffff"))
            p.drawText(QRectF(x, y, w, h), Qt.AlignCenter, t)
        c["texte"] = _peindre(T, ecrit)
        c["cadre"] = (x - h * 0.15, x + w + h * 0.2)
    cache["vg_cle"], cache["vg"] = cle, c
    return c


def _rebond(p, img, u, T, opacite):
    from PySide6.QtCore import QPointF
    from .cles import allure
    if u <= 0:
        return
    s = 0.55 + 0.45 * allure("rebond", min(1.0, u))
    p.save()
    p.setOpacity(opacite * min(1.0, u * 3))
    p.translate(T / 2, T / 2)
    p.scale(s, s)
    p.translate(-T / 2, -T / 2)
    p.drawImage(QPointF(0, 0), img)
    p.restore()


def dessiner(p, g, t, taille, cache):
    """Dessine le Goodie à l'instant t (secondes du montage) sur le peintre p (image carrée `taille`)."""
    from PySide6.QtCore import QPointF, QRectF
    from PySide6.QtGui import QPainterPath, QPolygonF
    from .cles import allure
    from .goodies import bornes
    T = int(taille)
    c = _couches(g, T, cache)
    d, f = bornes(g)
    e = t - d
    opacite = max(0.0, min(1.0, (f - t) / SORTIE)) if f - d > SORTIE * 2 else 1.0
    if e < 0 or opacite <= 0:
        return
    genre = g["genre"]
    u = e / ENTREE
    if genre == "vg_titre":
        _rebond(p, c["titre"], u, T, opacite)
    elif genre == "vg_medaillon":
        _rebond(p, c["medaillon"], u, T, opacite)
    elif genre == "vg_fleche":
        (ax, ay), (bx, by) = c["points"]
        lg = math.hypot(bx - ax, by - ay) or 1
        ux, uy = (bx - ax) / lg, (by - ay) / lg
        nx, ny = -uy, ux
        lim = -0.1 * T + (lg + 0.25 * T) * allure("douce", u * 0.8)
        pts = [(ax - ux * T + nx * 2 * T, ay - uy * T + ny * 2 * T), (ax - ux * T - nx * 2 * T, ay - uy * T - ny * 2 * T),
               (ax + ux * lim - nx * 2 * T, ay + uy * lim - ny * 2 * T), (ax + ux * lim + nx * 2 * T, ay + uy * lim + ny * 2 * T)]
        zone = QPainterPath()
        zone.addPolygon(QPolygonF([QPointF(*q) for q in pts]))
        p.save()
        p.setOpacity(opacite)
        p.setClipPath(zone)
        p.drawImage(QPointF(0, 0), c["fleche"])
        p.restore()
    elif genre == "vg_pinceau":
        x0, x1 = c["cadre"]
        v = allure("douce", min(1.0, u))
        p.save()
        p.setOpacity(opacite)
        p.setClipRect(QRectF(0, 0, x0 + (x1 - x0) * v + 2, T))
        p.drawImage(QPointF(0, 0), c["trait"])
        p.restore()
        _rebond(p, c["texte"], (e - ENTREE * 0.6) / ENTREE, T, opacite)
    elif genre == "vg_liste":
        v = allure("douce", min(1.0, u))
        p.save()
        p.setOpacity(opacite)
        p.setClipRect(QRectF(0, 0, T, T * v + 2))           # la liste se découvre de haut en bas
        p.drawImage(QPointF(0, 0), c["vide"])
        p.restore()
        for i, (y, hl) in enumerate(c["lignes"]):            # puis les cases se cochent une à une
            ui = (e - ENTREE - 0.15 - 0.4 * i) / 0.2
            if ui <= 0:
                continue
            p.save()
            p.setOpacity(opacite * min(1.0, ui))
            p.setClipRect(QRectF(0, y - hl * 0.1, T, hl * 1.2))
            p.drawImage(QPointF(0, 0), c["plein"])
            p.restore()


def duree_conseillee(g):
    """Assez long pour que tout soit arrivé et se lise : la liste dure plus si elle est longue."""
    if g["genre"] == "vg_liste":
        from . import vignette as V
        n = len(V._elements(str((g.get("options") or {}).get("texte") or DEFAUTS["vg_liste"][3])))
        return max(4.0, ENTREE + 0.4 * n + 2.5)
    return 4.0
