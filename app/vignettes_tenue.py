"""1.4.227 : l'image d'une pièce, tout de suite et gratuitement : sa photo si elle en a une (la mienne, celle du catalogue), sinon un dessin fait
ici, dans la matière, la couleur et la forme choisies (bijoux, lunettes, collants)."""
import math
import os

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap

from . import tenue_composee as TC

FOND = "#e6e7ec"
METAUX = {"or": "#d2a11e", "or_rose": "#d8917c", "argent_metal": "#aeb5bf", "acier": "#8b949e", "perles": "#f7f2ea", "diamants": "#d9f0fb",
          "cristal": "#c4e2f5", "bois": "#8a5a33", "cuir_bijou": "#5b3a24"}
GRAINS = ("perles", "diamants", "cristal", "bois")
MONTURES = {"ecaille": "#7a4a22", "monture_fine": "#b9954a", "sans_monture": "#9aa0aa", "monture_epaisse": "#1c1c1f"}
DESSINEES = ("bijou", "lunettes", "collants")


def photo(p):
    """La photo qui montre cette pièce, ou "" ; un bijou réglé autrement que son modèle est dessiné, pour ne pas montrer autre chose."""
    from . import catalogue_prompts as CP
    if p.get("image") and os.path.isfile(p["image"]):
        return p["image"]
    ident = p.get("cat") or p.get("modele") or ""
    if p.get("modele") and TC.famille(p) in DESSINEES and TC.regle(p["modele"]) != p:
        ident = ""
    ident = ident or (TC.PHOTOS.get(p["piece"], "") if p["piece"] != TC.PERSO else "")
    e = CP.entree(ident) if ident else None
    return CP.image(e) if e else ""


def _trait(q, c, l=4.0):
    q.setPen(QPen(QColor(c), l, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.setBrush(Qt.NoBrush)


def _rond(q, x, y, r, c, ry=None):
    q.setPen(QPen(QColor(c).darker(140), 1.2))
    q.setBrush(QColor(c))
    q.drawEllipse(QPointF(x, y), r, ry or r)
    q.setPen(Qt.NoPen)
    q.setBrush(QColor(255, 255, 255, 150))
    q.drawEllipse(QPointF(x - r * 0.3, y - r * 0.3), r * 0.28, r * 0.28)


def _suivre(q, ch, p, c):
    """Une chaîne, des perles ou de gros maillons le long d'un chemin."""
    fin, gros = "tres_fin" in p["details"], "gros_maillons" in p["details"]
    if p["matiere"] in GRAINS:
        r = 3.6 if fin else 6.5
        n = max(4, int(ch.length() / (2 * r)))
        for i in range(n + 1):
            pt = ch.pointAtPercent(i / n)
            _rond(q, pt.x(), pt.y(), r, c)
    elif gros:
        n = max(4, int(ch.length() / 15))
        for i in range(n + 1):
            pt, a = ch.pointAtPercent(i / n), ch.angleAtPercent(min(0.999, i / n))
            q.save()
            q.translate(pt)
            q.rotate(-a)
            _trait(q, QColor(c).darker(150), 6)
            q.drawEllipse(QPointF(0, 0), 9, 5.5)
            _trait(q, c, 4)
            q.drawEllipse(QPointF(0, 0), 9, 5.5)
            q.restore()
    else:
        l = 2.6 if fin else 6.0
        _trait(q, QColor(c).darker(150), l + 1.6)
        q.drawPath(ch)
        _trait(q, c, l)
        q.drawPath(ch)
        if not fin:
            s = QPen(QColor(255, 255, 255, 150), 1.6, Qt.DotLine)
            q.setPen(s)
            q.drawPath(ch)


def _motif(q, x, y, p, c, r=14):
    """La forme d'un pendentif ou d'une pierre."""
    ch, d = QPainterPath(), p["details"]
    if "avion" in d:
        ch.setFillRule(Qt.WindingFill)
        ch.addEllipse(QPointF(x, y), r * 0.26, r * 1.25)
        for s in (-1, 1):
            for y0, l, h in ((y - r * 0.25, 1.5, 0.45), (y + r * 0.85, 0.65, 0.25)):
                ch.addPolygon([QPointF(x, y0), QPointF(x + s * r * l, y0 + r * h), QPointF(x + s * r * l, y0 + r * (h + 0.22)), QPointF(x, y0 + r * 0.45)])
                ch.closeSubpath()
    elif "forme_coeur" in d:
        ch.moveTo(x, y + r)
        ch.cubicTo(x - 2.1 * r, y - r * 0.2, x - r * 0.9, y - 1.7 * r, x, y - r * 0.5)
        ch.cubicTo(x + r * 0.9, y - 1.7 * r, x + 2.1 * r, y - r * 0.2, x, y + r)
    elif "forme_croix" in d:
        ch.addRect(QRectF(x - r * 0.22, y - r, r * 0.44, r * 2.3))
        ch.addRect(QRectF(x - r * 0.8, y - r * 0.45, r * 1.6, r * 0.44))
        ch.setFillRule(Qt.WindingFill)
    elif "forme_goutte" in d:
        ch.moveTo(x, y - r * 1.4)
        ch.cubicTo(x + r * 0.4, y - r * 0.5, x + r, y, x + r * 0.95, y + r * 0.3)
        ch.cubicTo(x + r * 0.9, y + r * 1.3, x - r * 0.9, y + r * 1.3, x - r * 0.95, y + r * 0.3)
        ch.cubicTo(x - r, y, x - r * 0.4, y - r * 0.5, x, y - r * 1.4)
    else:
        ch.addEllipse(QPointF(x, y), r, r)
    q.setPen(QPen(QColor(c).darker(150), 2))
    q.setBrush(QColor(c))
    q.drawPath(ch)
    q.setPen(Qt.NoPen)
    q.setBrush(QColor(255, 255, 255, 120))
    q.drawEllipse(QPointF(x - r * 0.3, y - r * 0.2), r * 0.2, r * 0.25)


def _chemin(x0, y0, x1, y1, x2, y2, x3, y3):
    ch = QPainterPath(QPointF(x0, y0))
    ch.cubicTo(x1, y1, x2, y2, x3, y3)
    return ch


def _bijou(q, p, base):
    pierre = TC.COULEURS[p["couleur"]][2] if p["couleur"] else ""
    c = METAUX.get(p["matiere"]) or (pierre if base == "ras_de_cou" and pierre else METAUX["or"])
    eclat = pierre or (c if p["matiere"] in ("diamants", "cristal", "perles") else "")
    gros = 1.6 if "grande_pierre" in p["details"] else 1.0
    if base == "collier":
        ch = _chemin(36, 34, 36, 180, 164, 180, 164, 34)
        _suivre(q, ch, p, c)
        if pierre:
            _motif(q, 100, 152, p, pierre, 12 * gros)
    elif base == "ras_de_cou":
        _trait(q, c, 15)
        q.drawPath(_chemin(42, 78, 52, 140, 148, 140, 158, 78))
        if pierre and pierre != c:
            _motif(q, 100, 130, p, pierre, 9 * gros)
    elif base == "sautoir":
        for k in range(2 if "plusieurs" in p["details"] else 1):
            _suivre(q, _chemin(62 + 10 * k, 14, 16 + 24 * k, 235 - 50 * k, 184 - 24 * k, 235 - 50 * k, 138 - 10 * k, 14), p, c)
        if pierre:
            _motif(q, 100, 180, p, pierre, 11 * gros)
    elif base == "pendentif":
        _suivre(q, _chemin(40, 24, 50, 130, 88, 138, 100, 140), dict(p, details=["tres_fin"], matiere=""), c)
        _suivre(q, _chemin(160, 24, 150, 130, 112, 138, 100, 140), dict(p, details=["tres_fin"], matiere=""), c)
        _motif(q, 100, 158, p, eclat or c, 17 * gros)
    elif base == "bague":
        n = 3 if "plusieurs" in p["details"] else 1
        anneau = METAUX["argent_metal"] if p["matiere"] in ("diamants", "cristal") else c
        for k in range(n):
            y, l = 116 + (k - (n - 1) / 2) * 20, 6 if "tres_fin" in p["details"] else 12
            _trait(q, QColor(anneau).darker(150), l + 2)
            q.drawEllipse(QPointF(100, y), 50, 46 if n == 1 else 22)
            _trait(q, anneau, l)
            q.drawEllipse(QPointF(100, y), 50, 46 if n == 1 else 22)
        if eclat and p["matiere"] != "perles" or pierre:
            _motif(q, 100, 62 if n == 1 else 74, p, eclat, 15 * gros)
        elif p["matiere"] == "perles":
            _rond(q, 100, 62, 15, c)
    elif base in ("jonc", "bracelet"):
        n = 3 if "plusieurs" in p["details"] else 1
        for k in range(n):
            y = 104 + (k - (n - 1) / 2) * 24
            ch = QPainterPath()
            ch.addEllipse(QPointF(100, y), 66, 34)
            if base == "bracelet":
                _suivre(q, ch, p, c)
            else:
                _trait(q, QColor(c).darker(150), 11)
                q.drawPath(ch)
                _trait(q, c, 9)
                q.drawPath(ch)
        if pierre:
            _motif(q, 100, 138, p, pierre, 10 * gros)
    elif base == "creoles":
        for x in (58, 142):
            _trait(q, QColor(c).darker(150), 7 if "tres_fin" in p["details"] else 11)
            q.drawEllipse(QPointF(x, 108), 30, 36)
            _trait(q, c, 5 if "tres_fin" in p["details"] else 9)
            q.drawEllipse(QPointF(x, 108), 30, 36)
    elif base == "boucles_puces":
        for x in (64, 136):
            _motif(q, x, 100, p, eclat or c, 17 * gros)
    elif base == "boucles_pendantes":
        for x in (64, 136):
            _trait(q, c if p["matiere"] not in GRAINS else METAUX["argent_metal"], 4)
            q.drawArc(QRectF(x - 9, 28, 18, 22), -40 * 16, 260 * 16)
            q.drawLine(QPointF(x, 50), QPointF(x, 116))
            _motif(q, x, 134, p if set(p["details"]) & {"forme_coeur", "forme_croix", "forme_ronde"} else dict(p, details=["forme_goutte"]), eclat or c, 15 * gros)
    elif base == "broche":
        for k in range(8):
            a = k * math.pi / 4
            _rond(q, 100 + 32 * math.cos(a), 100 + 32 * math.sin(a), 15, c)
        _rond(q, 100, 100, 17, eclat or QColor(c).darker(125).name())
    elif base == "montre":
        cuir = "bracelet_cuir" in p["details"]
        q.setPen(QPen(QColor("#33241a" if cuir else c).darker(130), 2))
        q.setBrush(QColor("#5b3a24" if cuir else c))
        q.drawRoundedRect(QRectF(82, 14, 36, 172), 8, 8)
        _rond(q, 100, 100, 38, c)
        q.setPen(QPen(QColor("#555"), 1))
        q.setBrush(QColor(pierre or "#fbfbfb"))
        q.drawEllipse(QPointF(100, 100), 30, 30)
        _trait(q, "#222222" if QColor(pierre or "#fbfbfb").lightness() > 110 else "#ffffff", 3)
        q.drawLine(QPointF(100, 100), QPointF(100, 80))
        q.drawLine(QPointF(100, 100), QPointF(114, 106))


def _lunettes(q, p, base):
    d, m = p["details"], p["matiere"]
    c = TC.COULEURS[p["couleur"]][2] if p["couleur"] else MONTURES.get(m, "#2b2b30")
    l = {"monture_fine": 3.5, "sans_monture": 1.2, "monture_epaisse": 10}.get(m, 6)
    for s in (-1, 1):
        x, ch = 100 + s * 42, QPainterPath()
        if "lunettes_rondes" in d:
            ch.addEllipse(QPointF(x, 100), 29, 29)
        elif "forme_carree" in d or (m == "monture_epaisse" and not any(k.startswith("forme") for k in d)):
            ch.addRoundedRect(QRectF(x - 33, 76, 66, 48), 9, 9)
        elif "forme_oeil_de_chat" in d:
            ch.moveTo(x - s * 28, 84)
            ch.cubicTo(x, 76, x + s * 20, 74, x + s * 44, 66)
            ch.cubicTo(x + s * 40, 110, x + s * 20, 126, x, 126)
            ch.cubicTo(x - s * 22, 126, x - s * 30, 108, x - s * 28, 84)
        elif "forme_aviateur" in d:
            ch.moveTo(x - s * 28, 78)
            ch.cubicTo(x, 72, x + s * 20, 72, x + s * 34, 80)
            ch.cubicTo(x + s * 36, 118, x + s * 12, 134, x, 132)
            ch.cubicTo(x - s * 22, 128, x - s * 30, 100, x - s * 28, 78)
        else:
            ch.addEllipse(QPointF(x, 100), 33, 23)
        verre = QColor("#8fb7d9") if "verres_miroir" in d else QColor("#3a3230") if base == "lunettes_soleil" else QColor("#dbe9f2")
        verre.setAlpha(235 if base == "lunettes_soleil" else 170)
        q.setBrush(verre)
        q.setPen(QPen(QColor(c), l))
        q.drawPath(ch)
        q.setPen(QPen(QColor(255, 255, 255, 130), 3, Qt.SolidLine, Qt.RoundCap))
        q.drawLine(QPointF(x - 14, 104), QPointF(x - 2, 90))
        _trait(q, c, max(3, l * 0.8))
        q.drawLine(QPointF(100 + s * 75, 86), QPointF(100 + s * 90, 80))
    _trait(q, c, max(3, l * 0.8))
    q.drawPath(_chemin(88, 92, 94, 84, 106, 84, 112, 92))


def _jambes(q, p, base):
    c = QColor(TC.COULEURS[p["couleur"]][2] if p["couleur"] else "#1d1d20")
    haut = {"collants": 12, "bas_autofixants": 52, "mi_bas": 104, "chaussettes": 140}[base]
    for x in (72, 126):
        jambe = QPainterPath(QPointF(x - 21, 12))
        jambe.cubicTo(x - 20, 70, x - 12, 84, x - 13, 100)
        jambe.cubicTo(x - 18, 124, x - 8, 144, x - 8, 160)
        jambe.cubicTo(x - 8, 172, x - 10, 186, x + 4, 188)
        jambe.lineTo(x + 26, 188)
        jambe.cubicTo(x + 24, 176, x + 10, 174, x + 9, 160)
        jambe.cubicTo(x + 10, 140, x + 19, 122, x + 13, 100)
        jambe.cubicTo(x + 12, 84, x + 21, 70, x + 22, 12)
        jambe.closeSubpath()
        q.setPen(QPen(QColor("#b08d76"), 1.2))
        q.setBrush(QColor("#e8c9b4"))
        q.drawPath(jambe)
        q.save()
        q.setClipPath(jambe)
        q.setClipRect(QRectF(0, haut, 200, 200), Qt.IntersectClip)
        t = QColor(c)
        t.setAlpha({"voile": 120, "resille": 0, "satine": 215}.get(p["matiere"], 255))
        q.fillRect(QRectF(0, 0, 200, 200), t)
        if p["matiere"] == "resille":
            q.setPen(QPen(c, 1.3))
            for k in range(-200, 400, 9):
                q.drawLine(QPointF(k, 0), QPointF(k + 130, 200))
                q.drawLine(QPointF(k, 0), QPointF(k - 130, 200))
        m = QColor(TC.COULEURS[p["couleur2"]][2]) if p["couleur2"] else QColor("#ffffff")
        if p["motif"] == "pois":
            q.setPen(Qt.NoPen)
            q.setBrush(m)
            for y in range(6, 200, 14):
                for k in range((y // 14 % 2) * 7, 200, 14):
                    q.drawEllipse(QPointF(k, y), 2.4, 2.4)
        elif p["motif"] != "uni":
            q.setPen(QPen(m, 6 if p["motif"] == "rayures_larges" else 2))
            for y in range(0, 200, 16):
                q.drawLine(0, y, 200, y)
            if p["motif"] in ("carreaux", "ecossais", "prince_de_galles"):
                for k in range(0, 200, 16):
                    q.drawLine(k, 0, k, 200)
        if p["matiere"] == "satine":
            q.fillRect(QRectF(x - 6, 0, 5, 200), QColor(255, 255, 255, 70))
        if base == "bas_autofixants":
            q.fillRect(QRectF(0, haut, 200, 9), c.darker(130))
        q.restore()


def _lu(p):
    """Une pièce à soi sans photo : la matière et la forme dites par son texte, pour un dessin qui lui ressemble."""
    if p["piece"] != TC.PERSO:
        return p
    mots = " " + (p["en"] + " " + p["fr"] + " " + p["nom"]).lower() + " "
    p = dict(p, details=list(p["details"]))
    if not p["matiere"]:
        p["matiere"] = next((m for m, cles in (("or_rose", ("rose gold", "or rose")), ("argent_metal", ("silver", "argent")), ("perles", ("pearl", "perle")),
                                               ("cuir_bijou", ("leather", "cuir")), ("diamants", ("diamond", "diamant")), ("ecaille", ("tortoise", "écaille")))
                             if any(c in mots for c in cles)), "")
    if not any(d.startswith("forme") or d == "avion" for d in p["details"]):
        p["details"] += [f for f, cles in (("avion", ("aeroplane", "airplane", "avion")), ("forme_coeur", ("heart", "cœur", "coeur")), ("forme_croix", ("cross", "croix")),
                                           ("forme_goutte", ("teardrop", "goutte"))) if any(c in mots for c in cles)][:1]
    return p


def _base(p):
    """Le dessin qui ressemble à une pièce à soi sans photo."""
    if p["piece"] != TC.PERSO:
        return p["piece"]
    mots = (p["en"] + " " + p["fr"] + " " + p["nom"]).lower()
    for cle, mot in (("bague", "ring "), ("bague", "bague"), ("creoles", "hoop"), ("creoles", "créole"), ("pendentif", "pend"), ("pendentif", "locket"), ("boucles_pendantes", "earring"), ("boucles_pendantes", "boucle"),
                     ("bracelet", "bracelet"), ("montre", "watch"), ("montre", "montre"), ("broche", "broo"), ("broche", "broche"), ("pendentif", "pend"),
                     ("lunettes_vue", " vue"), ("mi_bas", "mi-bas"), ("chaussettes", "chaussette")):
        if mot in mots and TC.PIECES[cle][2] == p["fam"]:
            return cle
    return {"bijou": "collier", "lunettes": "lunettes_soleil", "collants": "collants"}.get(p["fam"], "")


_FAITES = {}


def vignette(p, l=96, h=96):
    """L'image de cette pièce, l × h, à ses réglages du moment ; gardée tant que PhilCut est ouvert."""
    clef = (repr(sorted(p.items())), l, h, os.path.getmtime(p["image"]) if p.get("image") and os.path.isfile(p["image"]) else 0)
    if clef not in _FAITES:
        if len(_FAITES) > 800:
            _FAITES.clear()
        _FAITES[clef] = _vignette(p, l, h)
    return _FAITES[clef]


def _vignette(p, l, h):
    px = QPixmap(l * 2, h * 2)
    px.fill(QColor(FOND))
    q = QPainter(px)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    fam, ph = TC.famille(p), photo(p)
    im = QPixmap(ph) if ph else QPixmap()
    if not im.isNull():
        im = im.scaled(px.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        q.drawPixmap((px.width() - im.width()) // 2, (px.height() - im.height()) // 2, im)
        from .tenue_composee import regle
        if p["couleur"] and not p.get("image") and not (p.get("modele") and regle(p["modele"]) == p):      # la photo a sa couleur : la mienne est en pastille
            q.setPen(QPen(QColor("#ffffff"), 4))
            q.setBrush(QColor(TC.COULEURS[p["couleur"]][2]))
            r = min(l, h) * 0.22
            q.drawEllipse(QPointF(px.width() - r - 8, px.height() - r - 8), r, r)
    elif fam in DESSINEES:
        e = min(px.width(), px.height()) / 200.0
        q.translate((px.width() - 200 * e) / 2, (px.height() - 200 * e) / 2)
        q.scale(e, e)
        {"bijou": _bijou, "lunettes": _lunettes, "collants": _jambes}[fam](q, _lu(p), _base(p))
    else:
        f = QFont()
        f.setPixelSize(max(13, int(h * 0.24)))
        q.setFont(f)
        q.setPen(QColor("#4a4e5a"))
        if p["couleur"]:
            q.fillRect(0, px.height() - 26, px.width(), 26, QColor(TC.COULEURS[p["couleur"]][2]))
        q.drawText(QRectF(10, 10, px.width() - 20, px.height() - 46), Qt.AlignCenter | Qt.TextWordWrap, p.get("nom") or TC.PIECES[p["piece"]][0])
    q.end()
    px.setDevicePixelRatio(2)
    return px
