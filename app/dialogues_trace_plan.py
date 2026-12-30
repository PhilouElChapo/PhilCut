"""1.4.199 : « Régler les déplacements » : on trace sur l'image du plan (à gauche) et vu de dessus (à droite) ; les deux vues montrent le même
trajet, ▶ le joue tout de suite, et « Voir en gris » le rend par Blender (gratuit, sur ce poste). Rien n'est envoyé ni payé ici."""
import copy
import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSlider,
                               QVBoxLayout, QWidget)

from . import trace_plan as T
from .langue import _
from .surbrillance import encre


class Vue(QWidget):
    """Ce que les deux vues ont en commun : tirer un point, tracer à la main levée depuis une personne, ajouter ou retirer un point."""
    change = Signal()
    choisi = Signal(int, int)

    def __init__(self, dlg):
        super().__init__()
        self.d, self._pris, self._trait = dlg, None, None
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def _dans_image(self):
        return QRectF(self.rect())

    def _proche(self, pos, rayon=13):
        """(sujet, point) sous la souris ; le sujet choisi d'abord."""
        S = self.d.trace["sujets"]
        for i in sorted(range(len(S)), key=lambda k: k != self.d.s):
            for j in reversed(range(len(S[i]["points"]))):
                q = self.ecran(S[i]["points"][j])
                if q is not None and math.hypot(q.x() - pos.x(), q.y() - pos.y()) <= rayon:
                    return i, j
        return None

    def mousePressEvent(self, e):
        pos, p = e.position(), self._proche(e.position())
        if e.button() == Qt.RightButton:
            if p and p[1] > 0:
                self.d.retirer(p[0], p[1])
            return
        if p is None:
            p0 = self.corps(pos)
            if p0 is not None:                                    # sur la personne elle-même : son trait commence là
                p = (p0, 0)
        if p is None:
            if self.d.s >= 0:                                     # ailleurs : un point de plus au bout de son trajet
                self.d.ajouter(self.sol(pos))
            return
        self.choisi.emit(*p)
        if p[1] == 0 and not self.d.deplacer_depart.isChecked():
            self._trait = [pos]
        else:
            self._pris = p

    def mouseMoveEvent(self, e):
        if self._trait is not None:
            self._trait.append(e.position())
            self.update()
        elif self._pris:
            i, j = self._pris
            pt = self.d.trace["sujets"][i]["points"][j]
            pt["x"], pt["y"] = self.sol(e.position(), pt.get("z", 0.0))
            self.change.emit()

    def mouseReleaseEvent(self, _e):
        if self._trait is not None:
            t, self._trait = self._trait, None
            long = sum(math.hypot(b.x() - a.x(), b.y() - a.y()) for a, b in zip(t, t[1:]))
            if long > 25:
                self.d.tracer([self.sol(q) for q in self._simple(t)])
            self.update()
        self._pris = None

    def _simple(self, t):
        return [QPointF(x, y) for x, y in T.trait([(q.x(), q.y()) for q in t], 6.0)]

    def corps(self, _pos):
        return None

    # ---- dessin commun
    def _dessiner_trajets(self, p):
        d = self.d
        for i, s in enumerate(d.trace["sujets"]):
            coul, actif = QColor(s["couleur"]), i == d.s
            if len(s["points"]) > 1:
                ch, premier = QPainterPath(), True
                for m in T.courbe(s["points"]):
                    for x, y, z in m:
                        q = self.ecran({"x": x, "y": y, "z": z})
                        if q is None:
                            continue
                        ch.moveTo(q) if premier else ch.lineTo(q)
                        premier = False
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(0, 0, 0, 150), 7 if actif else 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPath(ch)
                p.setPen(QPen(coul, 4 if actif else 3, Qt.SolidLine if i % 2 == 0 else Qt.DashLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPath(ch)
                if ch.elementCount() > 2:
                    a, b = ch.pointAtPercent(0.93), ch.currentPosition()
                    ang = math.atan2(b.y() - a.y(), b.x() - a.x())
                    p.setPen(QPen(QColor(0, 0, 0, 150), 1))
                    p.setBrush(coul)
                    p.drawPolygon(QPolygonF([b + QPointF(math.cos(ang), math.sin(ang)) * 9] + [
                        b + QPointF(math.cos(ang + k), math.sin(ang + k)) * 13 for k in (2.4, -2.4)]))
            h = T.horaires(s, d.trace["duree"])
            for j, pt in enumerate(s["points"]):
                q = self.ecran(pt)
                if q is None or j == 0 and len(s["points"]) < 2:
                    continue
                p.setPen(QPen(coul, 3))
                p.setBrush(QColor("#ffffff") if not (actif and j == d.p) else coul)
                p.drawEllipse(q, 6, 6)
                if actif and j:
                    self._etiquette(p, q + QPointF(10, -10), f"{h[j][0]:.1f} s".replace(".", ",") + (" ✋" if pt.get("geste") else ""), coul)

    def _etiquette(self, p, q, texte, coul):
        f = QFont(self.font())
        f.setPointSize(max(8, f.pointSize() - 1))
        p.setFont(f)
        r = QRectF(p.fontMetrics().boundingRect(texte)).adjusted(-4, -2, 4, 2)
        r.moveBottomLeft(QPointF(min(max(2.0, q.x()), self.width() - r.width() - 2), max(r.height() + 2, q.y())))
        p.setPen(Qt.NoPen)
        p.setBrush(coul)
        p.drawRoundedRect(r, 4, 4)
        p.setPen(QColor(encre(coul.name())))
        p.drawText(r, Qt.AlignCenter, texte)

    def _fin_dessin(self, p):
        if self._trait and len(self._trait) > 1:
            p.setPen(QPen(QColor(self.d.trace["sujets"][self.d.s]["couleur"]), 3))
            p.setBrush(Qt.NoBrush)
            p.drawPolyline(QPolygonF(self._trait))


class VueImage(Vue):
    def __init__(self, dlg, image):
        super().__init__(dlg)
        self.pix = QPixmap(image)
        self._horizon = False
        self.setMinimumSize(420, 260)
        self.setToolTip(_("Tirez un trait depuis une personne : c'est son trajet. Un clic ajoute un point au bout, un point se déplace en le tirant, "
                          "un clic droit le retire. La ligne pointillée est l'horizon : tirez-la par sa poignée si le sol ne tombe pas juste."))

    def cadre(self):
        t = self.pix.size().scaled(self.size(), Qt.KeepAspectRatio)
        return QRectF((self.width() - t.width()) / 2, (self.height() - t.height()) / 2, t.width(), t.height())

    def sol(self, pos, z=0.0):
        c = self.cadre()
        x, y = self.d.camera().sol((pos.x() - c.x()) / c.width(), (pos.y() - c.y()) / c.height(), z)
        return round(x, 3), round(max(0.4, y), 3)

    def ecran(self, pt):
        c = self.cadre()
        u, v, prof = self.d.camera().ecran(pt["x"], pt["y"], pt.get("z", 0.0))
        return QPointF(c.x() + u * c.width(), c.y() + v * c.height()) if prof > 0.05 else None

    def _silhouette(self, s, x, y, z):
        haut = s["dims"][2] if s["genre"] == "objet" else s["taille"]
        a, b = self.ecran({"x": x, "y": y, "z": z}), self.ecran({"x": x, "y": y, "z": z + haut})
        if a is None or b is None:
            return None
        h = a.y() - b.y()
        l = h * (s["dims"][0] / max(0.05, s["dims"][2]) if s["genre"] == "objet" else 0.34)
        return QRectF(a.x() - l / 2, b.y(), l, h)

    def corps(self, pos):
        S = self.d.trace["sujets"]
        dessous = [(r.width() * r.height(), i) for i, s in enumerate(S)
                   for r in [self._silhouette(s, s["points"][0]["x"], s["points"][0]["y"], s["points"][0]["z"])] if r and r.contains(pos)]
        return min(dessous)[1] if dessous else None

    def _y_horizon(self):
        c = self.cadre()
        return c.y() + self.d.trace["horizon"] * c.height()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.position().x() > self.cadre().right() - 26 and abs(e.position().y() - self._y_horizon()) < 12:
            self._horizon = True
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._horizon:
            c = self.cadre()
            self.d.changer_horizon((e.position().y() - c.y()) / c.height())
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._horizon = False
        super().mouseReleaseEvent(e)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        c = self.cadre()
        p.drawPixmap(c.toRect(), self.pix)
        p.setClipRect(c)
        t = self.d.instant()
        for i, s in enumerate(self.d.trace["sujets"]):
            x, y, z, _c = T.ou(s, t, self.d.trace["duree"])
            r = self._silhouette(s, x, y, z)
            if r is None:
                continue
            coul = QColor(s["couleur"])
            p.setPen(QPen(coul, 3 if i == self.d.s else 2, Qt.SolidLine if t else Qt.DashLine))
            coul.setAlpha(110 if t else 30)
            p.setBrush(coul)
            p.drawRect(r) if s["genre"] == "objet" else p.drawRoundedRect(r, r.width() / 2, r.width() / 2)
            coul.setAlpha(255)
            self._etiquette(p, r.topLeft() + QPointF(0, -3), s["nom"], coul)
        y = self._y_horizon()
        p.setPen(QPen(QColor(255, 255, 255, 170), 1, Qt.DashLine))
        p.drawLine(QPointF(c.left(), y), QPointF(c.right() - 22, y))
        p.setPen(QPen(QColor("#222222"), 1))
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(QRectF(c.right() - 22, y - 7, 18, 14), 4, 4)
        self._dessiner_trajets(p)
        self._camera(p, c)
        self._fin_dessin(p)

    def _camera(self, p, c):
        """La caméra du storyboard : une grosse flèche au bord de l'image (les traits des personnes, eux, sont sur elles)."""
        m = self.d.trace.get("camera") or "fixe"
        sens = {"gauche": (-1, 0), "droite": (1, 0), "monte": (0, -1)}.get(m)
        p.setPen(QPen(QColor(0, 0, 0, 160), 1))
        p.setBrush(QColor("#ffd54a"))

        def fleche(q, dx, dy):
            n = QPointF(-dy, dx)
            v = QPointF(dx, dy)
            p.drawPolygon(QPolygonF([q - v * 20 + n * 5, q + n * 5, q + n * 12, q + v * 18, q - n * 12, q - n * 5, q - v * 20 - n * 5]))
        if sens:
            fleche(QPointF(c.center().x(), c.bottom() - 18) if sens[0] else QPointF(c.left() + 20, c.center().y()), *sens)
        elif m in ("avance", "recule", "vers_visage"):
            for x, y in ((c.left(), c.top()), (c.right(), c.top()), (c.left(), c.bottom()), (c.right(), c.bottom())):
                v = QPointF(c.center().x() - x, c.center().y() - y)
                v = v / math.hypot(v.x(), v.y())
                k = -1 if m == "recule" else 1
                fleche(QPointF(x, y) + v * 34, v.x() * k, v.y() * k)


class VueDessus(Vue):
    def __init__(self, dlg):
        super().__init__(dlg)
        self.setMinimumSize(300, 260)
        self.setToolTip(_("Le même trajet vu de dessus, à l'échelle : tirez un point là où la distance est fausse. En bas, la caméra et ce qu'elle voit."))
        self._etendue = None

    def etendue(self):
        """(demi-largeur, profondeur) montrées, en mètres ; figées pendant qu'on tire un point."""
        if self._etendue is None or not (self._pris or self._trait):
            P = [q for s in self.d.trace["sujets"] for q in s["points"]]
            fond = max([q["y"] for q in P] + [5]) * 1.25
            large = max([abs(q["x"]) for q in P] + [2]) * 1.25
            r = self.width() / max(1, self.height() - 24)
            fond = max(fond, 2 * large / r)
            self._etendue = (fond * r / 2, fond)
        return self._etendue

    def _k(self):
        return (self.height() - 24) / self.etendue()[1]

    def sol(self, pos, _z=0.0):
        k = self._k()
        return round((pos.x() - self.width() / 2) / k, 3), round(max(0.4, (self.height() - 24 - pos.y()) / k), 3)

    def ecran(self, pt):
        k = self._k()
        return QPointF(self.width() / 2 + pt["x"] * k, self.height() - 24 - pt["y"] * k)

    def _boite(self, s, x, y):
        k, q = self._k(), self.ecran({"x": x, "y": y})
        l, h = (s["dims"][0] * k, s["dims"][1] * k) if s["genre"] == "objet" else (max(18, 0.5 * k),) * 2
        return QRectF(q.x() - l / 2, q.y() - h / 2, l, h)

    def corps(self, pos):
        S = self.d.trace["sujets"]
        dessous = [(r.width(), i) for i, s in enumerate(S) for r in [self._boite(s, s["points"][0]["x"], s["points"][0]["y"])] if r.contains(pos)]
        return min(dessous)[1] if dessous else None

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#d6d8db"))
        k, (large, fond) = self._k(), self.etendue()
        pas = next((n for n in (1, 2, 5, 10, 20) if n * k >= 26), 50)
        p.setPen(QPen(QColor("#bfc3c8"), 1))
        n = int(max(large, fond) / pas) + 1
        for i in range(-n, n + 1):
            x = self.width() / 2 + i * pas * k
            p.drawLine(QPointF(x, 0), QPointF(x, self.height()))
            y = self.height() - 24 - i * pas * k
            p.drawLine(QPointF(0, y), QPointF(self.width(), y))
        cam = self.d.camera()
        ouv = 0.5 * cam.L / cam.f
        o = QPointF(self.width() / 2, self.height() - 24)
        p.setPen(QPen(QColor("#555555"), 1, Qt.DashLine))
        for s_ in (-1, 1):
            p.drawLine(o, o + QPointF(s_ * ouv * fond * 1.2, -fond * 1.2) * k)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2c2c2c"))
        p.drawRect(QRectF(o.x() - 10, o.y() + 3, 20, 13))
        p.drawPolygon(QPolygonF([o + QPointF(-4, 3), o + QPointF(4, 3), o + QPointF(8, -4), o + QPointF(-8, -4)]))
        p.setPen(QColor("#333333"))
        p.drawText(QRectF(4, self.height() - 21, 160, 18), Qt.AlignLeft | Qt.AlignVCenter, _("un carreau = {n} m", n=pas))
        t = self.d.instant()
        for i, s in enumerate(self.d.trace["sujets"]):
            x, y, _z, _c = T.ou(s, t, self.d.trace["duree"])
            coul = QColor(s["couleur"])
            r = self._boite(s, x, y)
            p.setPen(QPen(QColor("#222222"), 2 if i == self.d.s else 1))
            p.setBrush(coul)
            p.drawRect(r) if s["genre"] == "objet" else p.drawEllipse(r)
        self._dessiner_trajets(p)
        for i, s in enumerate(self.d.trace["sujets"]):
            x, y, _z, _c = T.ou(s, t, self.d.trace["duree"])
            self._etiquette(p, self._boite(s, x, y).topLeft() + QPointF(0, -2), s["nom"], QColor(s["couleur"]))
        self._fin_dessin(p)


class DialogueTracePlan(QDialog):
    def __init__(self, parent, titre, image, sujets, duree=6.0, trace=None, note=""):
        super().__init__(parent)
        self.setWindowTitle(titre)
        self.image, self.assoit = image, False
        px = QPixmap(image)
        self.taille = (max(1, px.width()), max(1, px.height()))
        self.trace = T.accorder(copy.deepcopy(trace), sujets, self.taille) if trace else T.nouveau(sujets, self.taille, max(4.0, min(15.0, float(duree))))
        self.s, self.p, self._t, self._avant = (0 if self.trace["sujets"] else -1), 0, 0.0, []
        v = QVBoxLayout(self)
        a = QLabel(_("Tirez un trait depuis une personne ou un objet : c'est son trajet, exactement. Choisissez un point pour dire l'heure, une "
                     "pause, un geste. ▶ montre le résultat tout de suite. Tout est gratuit ici."))
        a.setWordWrap(True)
        self.l_aide = a
        v.addWidget(a)
        hs = QHBoxLayout()
        self.c_sujet = QComboBox()
        self.c_sujet.setAccessibleName(_("Personne ou objet"))
        for s in self.trace["sujets"]:
            q = QPixmap(14, 14)
            q.fill(QColor(s["couleur"]))
            self.c_sujet.addItem(q, s["nom"])
        self.c_sujet.currentIndexChanged.connect(lambda i: self.choisir(i, len(self.trace["sujets"][i]["points"]) - 1) if i >= 0 else None)
        hs.addWidget(self.c_sujet)
        self.deplacer_depart = QCheckBox(_("Déplacer sa place de départ"))
        self.deplacer_depart.setToolTip(_("Coché : tirer la personne la replace, au lieu de tracer son trajet"))
        hs.addWidget(self.deplacer_depart)
        self.b_effacer = QPushButton(_("Effacer son trajet"))
        self.b_effacer.clicked.connect(lambda: self.effacer())
        hs.addWidget(self.b_effacer)
        self.b_annuler = QPushButton(_("↶ Annuler"))
        self.b_annuler.clicked.connect(lambda: self.annuler())
        hs.addWidget(self.b_annuler)
        hs.addStretch(1)
        v.addLayout(hs)
        hv = QHBoxLayout()
        self.vue, self.dessus = VueImage(self, image), VueDessus(self)
        for w, n in ((self.vue, 3), (self.dessus, 2)):
            w.change.connect(self.maj)
            w.choisi.connect(self.choisir)
            hv.addWidget(w, n)
        v.addLayout(hv, 1)
        ht = QHBoxLayout()
        self.b_jouer = QPushButton("▶")
        self.b_jouer.setAccessibleName(_("Jouer le déplacement"))
        self.b_jouer.clicked.connect(lambda: self.jouer())
        ht.addWidget(self.b_jouer)
        self.temps = QSlider(Qt.Horizontal)
        self.temps.setRange(0, 1000)
        self.temps.valueChanged.connect(self._temps_change)
        ht.addWidget(self.temps, 1)
        self.l_temps = QLabel("")
        ht.addWidget(self.l_temps)
        v.addLayout(ht)
        g = QGridLayout()
        self.l_point = QLabel("")
        g.addWidget(self.l_point, 0, 0)
        self.a_t = QCheckBox(_("à l'instant"))
        self.a_t.setToolTip(_("Décoché : un pas naturel, réparti tout seul"))
        self.t = self._nombre(0, 15, " s")
        self.pause = self._nombre(0, 10, " s")
        self.z = self._nombre(0, 12, " m")
        self.z.setToolTip(_("0 = au sol ; en haut d'un escalier d'avion d'affaires : environ 1,2 m"))
        self.geste, self.expr = QComboBox(), QComboBox()
        for k, lib in T.GESTES:
            self.geste.addItem(lib, k)
        for k, lib, _en in T.EXPRESSIONS:
            self.expr.addItem(lib, k)
        self.expr.setToolTip(_("Le pantin n'a pas de visage : l'expression est dite à l'IA vidéo, avec son instant"))
        for n, (lib, w) in enumerate((("", self.a_t), ("", self.t), (_("Pause"), self.pause), (_("Hauteur"), self.z), (_("Geste"), self.geste),
                                      (_("Expression"), self.expr))):
            if lib:
                g.addWidget(QLabel(lib), 1 if n > 3 else 0, {2: 3, 3: 5, 4: 1, 5: 3}[n], Qt.AlignRight)
            g.addWidget(w, 1 if n > 3 else 0, {0: 1, 1: 2, 2: 4, 3: 6, 4: 2, 5: 4}[n])
        self.regard = QComboBox()
        for k, lib in T.REGARDS:
            self.regard.addItem(lib, k)
        g.addWidget(QLabel(_("Finit tourné")), 1, 5, Qt.AlignRight)
        g.addWidget(self.regard, 1, 6)
        v.addLayout(g)
        hc = QHBoxLayout()
        hc.addWidget(QLabel(_("Caméra")))
        self.c_cam = QComboBox()
        for k, lib in T.CAMERAS:
            self.c_cam.addItem(lib, k)
        for s in self.trace["sujets"]:
            self.c_cam.addItem(_("Suit {n}", n=s["nom"]), "suit:" + s["id"])
        self.c_cam.setCurrentIndex(max(0, self.c_cam.findData(self.trace.get("camera"))))
        self.c_cam.setToolTip(_("« Recule jusqu'au plan large » : environ 0,5 m par seconde, 4 m au plus, pour découvrir la pièce. Le plan doit déjà "
                                "commencer large ? Fermez, puis « Cadrage du départ… »."))
        hc.addWidget(self.c_cam)
        hc.addWidget(QLabel(_("Durée du plan")))
        self.duree = self._nombre(4, 15, " s")
        self.duree.setValue(self.trace["duree"])
        hc.addWidget(self.duree)
        hc.addStretch(1)
        v.addLayout(hc)
        self.l_alertes = QLabel("")
        self.l_alertes.setWordWrap(True)
        self.l_alertes.setStyleSheet("color:#e0a030")
        v.addWidget(self.l_alertes)
        if note:
            ln = QLabel(note)
            ln.setWordWrap(True)
            ln.setStyleSheet("color:#9a9a9a")
            v.addWidget(ln)
        hb = QHBoxLayout()
        hb.addStretch(1)
        b0 = QPushButton(_("Fermer (le tracé est gardé)"))
        b0.clicked.connect(self.reject)
        hb.addWidget(b0)
        self.b_gris = QPushButton(_("Voir en gris dans Blender (gratuit)"))
        self.b_gris.setStyleSheet("font-weight:600;padding:6px 14px")
        self.b_gris.setDefault(True)
        self.b_gris.clicked.connect(self.accept)
        hb.addWidget(self.b_gris)
        v.addLayout(hb)
        self._charge = False
        self.a_t.toggled.connect(self._champ)
        for w in (self.t, self.pause, self.z, self.duree):
            w.valueChanged.connect(self._champ)
        for w in (self.geste, self.expr, self.regard, self.c_cam):
            w.currentIndexChanged.connect(self._champ)
        self.minuterie = QTimer(self)
        self.minuterie.setInterval(40)
        self.minuterie.timeout.connect(self._avancer)
        self.resize(1000, 690)
        self.maj()

    def _nombre(self, a, b, suffixe):
        w = QDoubleSpinBox()
        w.setRange(a, b)
        w.setDecimals(1)
        w.setSingleStep(0.5)
        w.setSuffix(suffixe)
        return w

    def annoncer(self, texte):
        self.l_aide.setText("<b>" + texte + "</b>")

    # ---- état
    def camera(self):
        return T.camera(self.trace, self.taille)

    def instant(self):
        return self._t

    def _sujet(self):
        return self.trace["sujets"][self.s] if 0 <= self.s < len(self.trace["sujets"]) else None

    def _noter(self):
        self._avant = (self._avant + [copy.deepcopy(self.trace)])[-40:]

    def annuler(self):
        if self._avant:
            self.trace = self._avant.pop()
            self.p = min(self.p, len(self._sujet()["points"]) - 1) if self._sujet() else 0
            self.maj()

    def choisir(self, i, j):
        self._noter()                                             # un point qu'on va tirer : on pourra y revenir
        self.s, self.p = i, j
        self.c_sujet.blockSignals(True)
        self.c_sujet.setCurrentIndex(i)
        self.c_sujet.blockSignals(False)
        self.maj()

    def tracer(self, places):
        """Le trait à la main levée remplace le trajet ; la place de départ reste."""
        s = self._sujet()
        if s is None or len(places) < 2:
            return
        s["points"] = [s["points"][0]] + [T.point(x, y) for x, y in places[1:]]
        self.p = len(s["points"]) - 1
        if self.assoit and sum(x["genre"] != "objet" for x in self.trace["sujets"]) == 1 and s["genre"] != "objet":
            s["points"][-1]["geste"] = "assis"               # la phrase le dit : proposé à l'arrivée, à changer dans « Geste »
            self.annoncer(_("{n} s'assoit à l'arrivée, comme dans la phrase du plan : finissez le trait sur le siège.", n=s["nom"]))
        self.maj()

    def ajouter(self, place):
        s = self._sujet()
        if s is None or len(s["points"]) >= T.MAX_POINTS:
            return
        self._noter()
        s["points"].append(T.point(*place, z=s["points"][-1].get("z", 0.0)))
        self.p = len(s["points"]) - 1
        self.maj()

    def retirer(self, i, j):
        self._noter()
        self.trace["sujets"][i]["points"].pop(j)
        self.s, self.p = i, min(self.p, len(self.trace["sujets"][i]["points"]) - 1)
        self.maj()

    def effacer(self):
        s = self._sujet()
        if s:
            self._noter()
            s["points"], self.p = s["points"][:1], 0
            self.maj()

    def changer_horizon(self, v):
        """Le sol change : chacun garde sa place à l'écran, sa distance est recalculée."""
        cam = self.camera()
        places = [[cam.ecran(q["x"], q["y"], q["z"]) for q in s["points"]] for s in self.trace["sujets"]]
        self.trace["horizon"] = round(min(0.75, max(0.02, v)), 3)
        cam = self.camera()
        for s, P in zip(self.trace["sujets"], places):
            for q, (u, w, prof) in zip(s["points"], P):
                if prof > 0.05:
                    x, y = cam.sol(u, max(w, self.trace["horizon"] + 0.01) if q["z"] < 0.1 else w, q["z"])
                    q["x"], q["y"] = round(x, 3), round(max(0.4, y), 3)
        self.maj()

    # ---- champs
    def maj(self):
        s = self._sujet()
        self._charge = True
        pt = s["points"][self.p] if s else None
        for w in (self.a_t, self.t, self.pause, self.z, self.geste, self.expr, self.regard, self.b_effacer):
            w.setEnabled(pt is not None)
        if pt is not None:
            h = T.horaires(s, self.trace["duree"])[self.p]
            self.l_point.setText(_("Départ") if self.p == 0 else _("Point {n} sur {t}", n=self.p, t=len(s["points"]) - 1))
            self.a_t.setEnabled(self.p > 0)
            self.a_t.setChecked(pt.get("t") is not None)
            self.t.setValue(h[0])
            self.t.setEnabled(self.p > 0 and pt.get("t") is not None)
            self.pause.setValue(float(pt.get("pause") or 0))
            self.z.setValue(float(pt.get("z") or 0))
            self.geste.setCurrentIndex(max(0, self.geste.findData(pt.get("geste") or "")))
            self.expr.setCurrentIndex(max(0, self.expr.findData(pt.get("expression") or "")))
            self.regard.setCurrentIndex(max(0, self.regard.findData(s.get("regard") or "trajet")))
            for w in (self.geste, self.expr, self.regard):
                w.setEnabled(s["genre"] != "objet")
        self._charge = False
        self.b_annuler.setEnabled(bool(self._avant))
        al = T.alertes(self.trace, self.taille)
        self.l_alertes.setText("\n".join("⚠ " + a for a in al[:3]))
        self.l_alertes.setVisible(bool(al))
        self.l_temps.setText(f"{self._t:.1f} / {self.trace['duree']:.1f} s".replace(".", ","))
        self.vue.update()
        self.dessus.update()

    def _champ(self, *_a):
        if self._charge:
            return
        s = self._sujet()
        self.trace["duree"], self.trace["camera"] = self.duree.value(), self.c_cam.currentData()
        if s:
            pt = s["points"][self.p]
            if self.p > 0:
                pt["t"] = round(self.t.value(), 2) if self.a_t.isChecked() else None
            pt["pause"], pt["z"] = round(self.pause.value(), 2), round(self.z.value(), 2)
            pt["geste"], pt["expression"], s["regard"] = self.geste.currentData(), self.expr.currentData(), self.regard.currentData()
        self.maj()

    # ---- lecture immédiate
    def jouer(self):
        if self.minuterie.isActive():
            self.minuterie.stop()
            self.b_jouer.setText("▶")
            return
        if self._t >= self.trace["duree"] - 0.05:
            self._t = 0.0
        self.b_jouer.setText("⏸")
        self.minuterie.start()

    def _avancer(self):
        self._t = min(self.trace["duree"], self._t + 0.04)
        self.temps.blockSignals(True)
        self.temps.setValue(round(1000 * self._t / self.trace["duree"]))
        self.temps.blockSignals(False)
        if self._t >= self.trace["duree"]:
            self.jouer()
        self.maj_vues()

    def _temps_change(self, v):
        self._t = v / 1000 * self.trace["duree"]
        self.maj_vues()

    def maj_vues(self):
        self.l_temps.setText(f"{self._t:.1f} / {self.trace['duree']:.1f} s".replace(".", ","))
        self.vue.update()
        self.dessus.update()

    def done(self, r):
        self.minuterie.stop()
        super().done(r)
