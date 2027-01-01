"""1.4.199 : « Régler les déplacements » : on trace sur l'image du plan (à gauche) et vu de dessus (à droite) ; les deux vues montrent le même
trajet, ▶ le joue tout de suite, et « Voir en gris » le rend par Blender (gratuit, sur ce poste). Rien n'est envoyé ni payé ici."""
import copy
import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollBar, QSizePolicy, QSlider,
                               QToolButton, QVBoxLayout, QWidget)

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
        # 1.4.238 (Philippe, 31/12 : « difficile de faire le tracé sans zoomer ») : molette = zoom sous la souris ; tirer le fond = se déplacer
        self.zoom, self.dec, self._fond_pris = 1.0, QPointF(0, 0), None
        self._boutons = []
        for texte, dit, faire in (("+", _("Agrandir (ou la molette)"), lambda: self.zoomer(1.25)), ("−", _("Réduire (ou la molette)"), lambda: self.zoomer(0.8)),
                                  ("⤢", _("Tout voir, même ce qui est hors de l'image"), lambda: self.tout_voir())):
            b = QToolButton(self)
            b.setText(texte)
            b.setToolTip(dit)
            b.setAccessibleName(dit)
            b.setCursor(Qt.ArrowCursor)
            b.setFixedSize(26, 24)
            b.clicked.connect(lambda _c=False, f=faire: f())
            self._boutons.append(b)
        # 1.4.246 (Philippe, 01/01 : « ton zoom molette est bien mais tu as oublié l'ascenseur »)
        self.barres = {}
        for sens, nom in ((Qt.Horizontal, _("Défilement horizontal")), (Qt.Vertical, _("Défilement vertical"))):
            b = QScrollBar(sens, self)
            b.setAccessibleName(nom)
            b.setCursor(Qt.ArrowCursor)
            b.hide()
            b.valueChanged.connect(lambda v, s=sens: self._defiler(s, v))
            self.barres[sens] = b

    def resizeEvent(self, e):
        super().resizeEvent(e)
        for n, b in enumerate(self._boutons):
            b.move(self.width() - (len(self._boutons) - n) * 28 - 2, 4)
        self.barres[Qt.Horizontal].setGeometry(0, self.height() - 12, self.width() - 12, 12)
        self.barres[Qt.Vertical].setGeometry(self.width() - 12, 32, 12, self.height() - 44)

    def _contenu(self):
        """Le rectangle, en pixels de la vue, de tout ce qu'il y a à voir."""
        return QRectF(self.rect())

    def _ascenseurs(self):
        """Une barre n'apparaît que si quelque chose dépasse de ce côté."""
        c, vue = self._contenu(), QRectF(self.rect())
        for sens, b in self.barres.items():
            if b.isSliderDown():
                continue                                       # on la tire : ses bornes ne bougent pas sous la souris
            a, z, large = (c.left(), c.right(), vue.width()) if sens == Qt.Horizontal else (c.top(), c.bottom(), vue.height())
            depasse = a < -12 or z > large + 12
            if depasse:
                debut, fin = min(0, round(a)), max(round(large), round(z))
                etat = (0, fin - debut - round(large), round(large), -debut)
                if etat != (b.minimum(), b.maximum(), b.pageStep(), b.value()):
                    b.blockSignals(True)
                    b.setRange(etat[0], etat[1])
                    b.setPageStep(etat[2])
                    b.setSingleStep(30)
                    b.setValue(etat[3])
                    b.blockSignals(False)
                b._avant = b.value()
            if b.isHidden() == depasse:
                b.setVisible(depasse)

    def _defiler(self, sens, v):
        b = self.barres[sens]
        pas, b._avant = v - getattr(b, "_avant", v), v
        self.dec = self.dec - (QPointF(pas, 0) if sens == Qt.Horizontal else QPointF(0, pas))
        self.update()

    def _bas(self):
        """Ce que la barre du bas cache."""
        return 0 if self.barres[Qt.Horizontal].isHidden() else 13

    def zoomer(self, facteur, pos=None):
        pos = pos or QPointF(self.width() / 2, self.height() / 2)
        z = min(6.0, max(0.3, self.zoom * facteur))
        centre = self._centre_zoom()
        # le point sous la souris reste sous la souris
        self.dec = (pos - centre) - (pos - centre - self.dec) * (z / self.zoom)
        self.zoom = z
        self.update()

    def wheelEvent(self, e):
        if e.angleDelta().y():
            self.zoomer(1.15 if e.angleDelta().y() > 0 else 1 / 1.15, e.position())
        e.accept()

    def _centre_zoom(self):
        return QPointF(self.width() / 2, self.height() / 2)

    def tout_voir(self):
        self.zoom, self.dec = 1.0, QPointF(0, 0)
        self.update()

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
        if e.button() == Qt.MiddleButton:
            self._fond_pris = [pos, QPointF(self.dec), True]
            return
        if e.button() == Qt.RightButton:
            if p and p[1] > 0:
                self.d.retirer(p[0], p[1])
            return
        if p is None:
            p0 = self.corps(pos)
            if p0 is not None:                                    # sur la personne elle-même : son trait commence là
                p = (p0, 0)
        if p is None:
            self._fond_pris = [pos, QPointF(self.dec), False]      # ailleurs : un clic ajoute un point au bout du trajet ; tirer déplace la vue
            return
        self.choisi.emit(*p)
        if p[1] == 0 and not self.d.deplacer_depart.isChecked():
            self._trait = [pos]
        else:
            self._pris = p

    def mouseMoveEvent(self, e):
        if self._fond_pris:
            v = e.position() - self._fond_pris[0]
            if self._fond_pris[2] or math.hypot(v.x(), v.y()) > 5:
                self._fond_pris[2] = True
                self.dec = self._fond_pris[1] + v
                self.update()
        elif self._trait is not None:
            self._trait.append(e.position())
            self.update()
        elif self._pris:
            i, j = self._pris
            pt = self.d.trace["sujets"][i]["points"][j]
            pt["x"], pt["y"] = self.sol(e.position(), pt.get("z", 0.0))
            self.change.emit()

    def mouseReleaseEvent(self, _e):
        if self._fond_pris:
            pos, bouge, self._fond_pris = self._fond_pris[0], self._fond_pris[2], None
            if not bouge and self.d.s >= 0:
                self.d.ajouter(self.sol(pos))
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
                p.drawEllipse(q, 8, 8)
                if j:                                             # 1.4.238 : un numéro dans chaque point ; l'heure du seul point choisi
                    f = QFont(self.font())
                    f.setPixelSize(11)
                    f.setBold(True)
                    p.setFont(f)
                    p.setPen(QColor(encre(coul.name())) if actif and j == d.p else QColor("#222222"))
                    p.drawText(QRectF(q.x() - 8, q.y() - 8, 16, 16), Qt.AlignCenter, str(j))
                if actif and j and j == d.p:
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
                          "un clic droit le retire. Molette : agrandir ou réduire ; tirer le fond : se déplacer."))

    def cadre(self):
        t = self.pix.size().scaled(self.size(), Qt.KeepAspectRatio)
        l, h = t.width() * self.zoom, t.height() * self.zoom
        return QRectF((self.width() - l) / 2 + self.dec.x(), (self.height() - h) / 2 + self.dec.y(), l, h)

    def _contenu(self):
        r = QRectF(self.cadre())
        for s in self.d.trace["sujets"]:
            for q in (self.ecran(x) for x in (s["points"] if len(s["points"]) > 1 else [])):
                if q is not None:
                    r = r.united(QRectF(max(-2 * r.width(), min(3 * r.width(), q.x())) - 14, max(-2 * r.height(), min(3 * r.height(), q.y())) - 14, 28, 28))
        return r

    def tout_voir(self):
        """L'image entière, et autour d'elle les points du trajet qui en sortent."""
        super().tout_voir()
        c = self.cadre()
        if c.width() < 2:
            return
        r = QRectF(c)
        for s in self.d.trace["sujets"]:
            for m in ([[(q["x"], q["y"], q.get("z", 0.0))] for q in s["points"]] if len(s["points"]) > 1 else []):
                q = self.ecran({"x": m[0][0], "y": m[0][1], "z": m[0][2]})
                if q is not None:
                    r = r.united(QRectF(max(-2 * c.width(), min(3 * c.width(), q.x())) - 14, max(-c.height(), min(2.5 * c.height(), q.y())) - 14, 28, 28))
        if r != c:
            self.zoom = max(0.3, min(1.0, self.width() / r.width(), self.height() / r.height()))
            centre = self._centre_zoom()
            self.dec = (centre - r.center()) * self.zoom
        self.update()

    def sol(self, pos, z=0.0):
        c = self.cadre()
        fond = self.d.trace.get("fond") or 0                   # 1.4.236 : derrière un meuble, on s'arrête au mur du fond
        x, y = self.d.camera().sol_piece((pos.x() - c.x()) / c.width(), (pos.y() - c.y()) / c.height(), z, max(0.0, fond - 0.3))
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
        if self.d.b_plus.isChecked() and e.button() == Qt.LeftButton and 0 < self.cadre().right() - e.position().x() < 26 and abs(e.position().y() - self._y_horizon()) < 12:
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
        self._ascenseurs()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        c = self.cadre()
        p.fillRect(self.rect(), QColor("#17191d"))
        p.drawPixmap(c.toRect(), self.pix)
        if self.zoom < 0.99:                                   # autour : ce que l'image de départ ne montre pas
            p.setPen(QPen(QColor("#8a8f98"), 1))
            p.setBrush(Qt.NoBrush)
            p.drawRect(c)
            p.drawText(QRectF(6, self.height() - 22 - self._bas(), self.width() - 12, 18), Qt.AlignLeft | Qt.AlignVCenter, _("autour : hors de l'image de départ"))
        t = self.d.instant()
        p.setBrush(Qt.NoBrush)
        for m in self.d.trace.get("decor") or []:             # les meubles lus sur l'image : leur trace au sol
            q = [self.ecran({"x": m["x"] + a * m["dims"][0] / 2, "y": max(0.3, m["y"] + b * m["dims"][1] / 2)}) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            if None not in q:
                p.setPen(QPen(QColor(0, 0, 0, 150), 3))
                p.drawPolygon(QPolygonF(q))
                p.setPen(QPen(QColor(255, 255, 255, 220), 1, Qt.DashLine))
                p.drawPolygon(QPolygonF(q))
            # 1.4.246 : son dessus, posé sur la photo : on voit tout de suite si le meuble gris a la taille du vrai
            h = [self.ecran({"x": m["x"] + a * m["dims"][0] / 2, "y": max(0.3, m["y"] + b * m["dims"][1] / 2), "z": m.get("z", 0.0) + m["dims"][2]})
                 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            if None not in h:
                p.setPen(QPen(QColor(0, 0, 0, 120), 3))
                p.drawPolygon(QPolygonF(h))
                p.setPen(QPen(QColor("#ffd54a"), 1))
                p.drawPolygon(QPolygonF(h))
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
        if self.d.b_plus.isChecked():                          # 1.4.238 : un réglage rare, dit en clair, montré seulement si on le demande
            y = self._y_horizon()
            p.setPen(QPen(QColor(255, 255, 255, 170), 1, Qt.DashLine))
            p.drawLine(QPointF(c.left(), y), QPointF(c.right() - 22, y))
            p.setPen(QPen(QColor("#222222"), 1))
            p.setBrush(QColor("#ffffff"))
            p.drawRoundedRect(QRectF(c.right() - 22, y - 7, 18, 14), 4, 4)
            self._etiquette(p, QPointF(c.left() + 6, y - 4), _("hauteur des yeux de la caméra"), QColor("#3a3f47"))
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
        self.setToolTip(_("Le même trajet vu de dessus, à l'échelle : tirez un point là où la distance est fausse. En jaune, ce que la caméra voit à l'instant affiché (▶ pour la suivre). "
                          "Tirez la caméra pour choisir où elle arrive à la fin du plan. Tirez un meuble pour le déplacer, ses carrés blancs pour l'étirer."))
        self._meuble = None                                 # 1.4.246 : (rang, bord ou None, souris, meuble d'avant, a bougé ?)
        self._etendue, self._cam = None, None               # _cam : (souris, x, y) au moment où l'on a saisi la caméra

    def _recul(self):
        """Mètres montrés derrière la caméra de départ : il en faut pour y tirer celle d'arrivée."""
        a = self.d.arrivee()
        return max(3.0, 1.5 - a["y"]) if a else 0.0

    def _sol_y(self):
        return (self.height() - 24 - self._recul() * self._k()) + self.dec.y() + (self.zoom - 1) * (self.height() - 24) / 2

    def _cx(self):
        return self.width() / 2 + self.dec.x()

    def _centre_zoom(self):
        return QPointF(self.width() / 2, (self.height() - 24) / 2)

    def _sur_camera(self, pos):
        a = self.d.arrivee()
        q = self.ecran(a) if a else QPointF(self._cx(), self._sol_y())
        return math.hypot(q.x() - pos.x(), q.y() - pos.y()) <= 15

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self._sur_camera(e.position()) and (self.d.trace.get("camera") == "libre" or not self._proche(e.position())):
            a = self.d.arrivee() or {"x": 0.0, "y": 0.0}
            self._cam = (e.position(), a["x"], a["y"])
            return
        sur = self._sur_meuble(e.position()) if e.button() == Qt.LeftButton else None
        if sur:
            self._meuble = [sur[0], sur[1], e.position(), copy.deepcopy(self.d.trace["decor"][sur[0]]), False]
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._cam:
            (q, x, y), v, k = self._cam, e.position(), self._k()
            if self.d.trace.get("camera") == "libre" or math.hypot(v.x() - q.x(), v.y() - q.y()) > 3:
                self.d.placer_arrivee(x + (v.x() - q.x()) / k, y - (v.y() - q.y()) / k)
            return
        if self._meuble:
            n, bord, q, avant, bouge = self._meuble
            v, k = e.position(), self._k()
            if bouge or math.hypot(v.x() - q.x(), v.y() - q.y()) > 3:
                if not bouge:
                    self.d._noter()
                    self._meuble[4] = True
                self.d.regler_meuble(n, avant, bord, (v.x() - q.x()) / k, -(v.y() - q.y()) / k)
            return
        if not e.buttons():
            sur = self._sur_meuble(e.position())
            self.setCursor(Qt.CrossCursor if sur is None else Qt.SizeAllCursor if sur[1] is None else Qt.SizeHorCursor if sur[1][0] else Qt.SizeVerCursor)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._cam = None
        if self._meuble:
            pos, bouge, self._meuble = self._meuble[2], self._meuble[4], None
            if not bouge and self.d.s >= 0:
                self.d.ajouter(self.sol(pos))                  # un simple clic reste un point du trajet, comme ailleurs
            self.update()
            return
        super().mouseReleaseEvent(e)

    def _rect_meuble(self, m):
        q, k = self.ecran(m), self._k()
        return QRectF(q.x() - m["dims"][0] * k / 2, q.y() - m["dims"][1] * k / 2, m["dims"][0] * k, m["dims"][1] * k)

    def _poignees(self, m):
        """{(côté, profondeur): centre du carré} ; un côté trop petit à l'écran n'en a pas : on agrandit d'abord."""
        r = self._rect_meuble(m)
        c = r.center()
        out = {(-1, 0): QPointF(r.left(), c.y()), (1, 0): QPointF(r.right(), c.y())} if r.width() >= 26 else {}
        if r.height() >= 26:                                   # en haut de la vue : le fond (profondeur 1)
            out.update({(0, 1): QPointF(c.x(), r.top()), (0, -1): QPointF(c.x(), r.bottom())})
        return out

    def _sur_meuble(self, pos):
        """(rang, bord ou None) du meuble sous la souris ; un point du trajet ou une personne passent devant."""
        D = self.d.trace.get("decor") or []
        if not D or self._proche(pos) or self.corps(pos) is not None:
            return None
        for n, m in enumerate(D):
            for bord, q in self._poignees(m).items():
                if math.hypot(q.x() - pos.x(), q.y() - pos.y()) <= 8:
                    return n, bord
        dessous = [(m["dims"][0] * m["dims"][1], n) for n, m in enumerate(D) if self._rect_meuble(m).contains(pos)]
        return (min(dessous)[1], None) if dessous else None

    def _contenu(self):
        """Les personnes, les meubles et les caméras, avec un peu d'air."""
        P = [self.ecran(q) for s in self.d.trace["sujets"] for q in s["points"]] + [QPointF(self._cx(), self._sol_y() + 16)]
        a, r = self.d.arrivee(), None
        P += [self.ecran(a)] if a else []
        for m in self.d.trace.get("decor") or []:
            b = self._rect_meuble(m)
            P += [b.topLeft(), b.bottomRight()]
        for q in P:
            r = QRectF(q, q) if r is None else QRectF(QPointF(min(r.left(), q.x()), min(r.top(), q.y())), QPointF(max(r.right(), q.x()), max(r.bottom(), q.y())))
        return r.adjusted(-8, -8, 8, 8)

    def etendue(self):
        """(demi-largeur, profondeur) montrées, en mètres ; figées pendant qu'on tire un point."""
        if self._etendue is None or not (self._pris or self._trait or self._cam or self._meuble):
            P = [q for s in self.d.trace["sujets"] for q in s["points"]] + [
                {"x": m["x"], "y": m["y"] + m["dims"][1] / 2} for m in self.d.trace.get("decor") or []]
            fond = max([q["y"] for q in P] + [5]) * 1.25
            large = max([abs(q["x"]) for q in P] + [2]) * 1.25
            r = self.width() / max(1, self.height() - 24)
            total = max(fond + self._recul(), 2 * large / r)
            self._etendue = (total * r / 2, total)
        return self._etendue

    def _k(self):
        return (self.height() - 24) / self.etendue()[1] * self.zoom

    def sol(self, pos, _z=0.0):
        k = self._k()
        return round((pos.x() - self._cx()) / k, 3), round(max(0.4, (self._sol_y() - pos.y()) / k), 3)

    def ecran(self, pt):
        k = self._k()
        return QPointF(self._cx() + pt["x"] * k, self._sol_y() - pt["y"] * k)

    def _boite(self, s, x, y):
        k, q = self._k(), self.ecran({"x": x, "y": y})
        l, h = (s["dims"][0] * k, s["dims"][1] * k) if s["genre"] == "objet" else (max(18, 0.5 * k),) * 2
        return QRectF(q.x() - l / 2, q.y() - h / 2, l, h)

    def corps(self, pos):
        S = self.d.trace["sujets"]
        dessous = [(r.width(), i) for i, s in enumerate(S) for r in [self._boite(s, s["points"][0]["x"], s["points"][0]["y"])] if r.contains(pos)]
        return min(dessous)[1] if dessous else None

    def paintEvent(self, _e):
        self._ascenseurs()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#d6d8db"))
        k, fond = self._k(), self.etendue()[1]
        pas = next((n for n in (1, 2, 5, 10, 20) if n * k >= 26), 50)
        p.setPen(QPen(QColor("#bfc3c8"), 1))
        n = int((self.width() + self.height()) / (pas * k)) + 2
        for i in range(-n, n + 1):
            x = self._cx() % (pas * k) + i * pas * k
            p.drawLine(QPointF(x, 0), QPointF(x, self.height()))
            y = self._sol_y() % (pas * k) + i * pas * k
            p.drawLine(QPointF(0, y), QPointF(self.width(), y))
        cam = self.d.camera()
        ouv = 0.5 * cam.L / cam.f
        o = QPointF(self._cx(), self._sol_y())
        p.setPen(QPen(QColor("#555555"), 1, Qt.DashLine))
        for s_ in (-1, 1):
            p.drawLine(o, o + QPointF(s_ * ouv * fond * 1.2, -fond * 1.2) * k)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2c2c2c"))
        p.drawRect(QRectF(o.x() - 10, o.y() + 3, 20, 13))
        p.drawPolygon(QPolygonF([o + QPointF(-4, 3), o + QPointF(4, 3), o + QPointF(8, -4), o + QPointF(-8, -4)]))
        self._decor(p)
        self._champ(p, cam)
        self._arrivee(p, o)
        p.setPen(QColor("#333333"))
        p.drawText(QRectF(4, self.height() - 21 - self._bas(), 160, 18), Qt.AlignLeft | Qt.AlignVCenter, _("un carreau = {n} m", n=pas))
        t = self.d.instant()
        for i, s in enumerate(self.d.trace["sujets"]):
            x, y, _z, _c = T.ou(s, t, self.d.trace["duree"])
            coul = QColor(s["couleur"])
            r = self._boite(s, x, y)
            p.setPen(QPen(QColor("#222222"), 2 if i == self.d.s else 1))
            p.setBrush(coul)
            p.drawRect(r) if s["genre"] == "objet" else p.drawEllipse(r)
            a = self.d.regard_vu(s, t)
            if a is not None:                                     # 1.4.235 : le nez, vers ce qu'elle regarde
                a, q = math.radians(a), r.center()
                p.drawLine(q, q + QPointF(math.sin(a), math.cos(a)) * (r.width() * 0.5 + 9))
        self._dessiner_trajets(p)
        p.setPen(QPen(QColor("#333333"), 1))
        p.setBrush(QColor("#ffffff"))
        for m in self.d.trace.get("decor") or []:
            for q in self._poignees(m).values():
                p.drawRect(QRectF(q.x() - 4, q.y() - 4, 8, 8))
        for i, s in enumerate(self.d.trace["sujets"]):
            x, y, _z, _c = T.ou(s, t, self.d.trace["duree"])
            self._etiquette(p, self._boite(s, x, y).topLeft() + QPointF(0, -2), s["nom"], QColor(s["couleur"]))
        self._fin_dessin(p)


    def _decor(self, p):
        """1.4.236 : les meubles de l'image, et le mur du fond."""
        fond = self.d.trace.get("fond")
        if fond:
            y = self.ecran({"x": 0, "y": fond}).y()
            p.setPen(QPen(QColor("#777777"), 3))
            p.drawLine(QPointF(0, y), QPointF(self.width(), y))
        for m in self.d.trace.get("decor") or []:
            r = self._rect_meuble(m)
            p.setPen(QPen(QColor("#6b6f75"), 1))
            p.setBrush(QColor("#b9bdc3"))
            p.drawRect(r)
            p.setPen(QColor("#333333"))
            p.drawText(r.adjusted(-30, -8, 30, 8), Qt.AlignCenter, m["nom"])

    def _champ(self, p, cam):
        """1.4.238 (Philippe, 31/12 : « le mouvement sur la gauche qu'on ne voit pas ») : en jaune, ce que la caméra voit à l'instant affiché."""
        cles = self.d.cles_camera()
        if len(cles) < 2:
            return
        t = self.d.instant()
        pos, vise, foc = (T._entre(cles, t, c) for c in ("pos", "vise", "focale"))
        a, demi, loin = math.atan2(vise[0] - pos[0], vise[1] - pos[1]), math.atan(0.5 * cam.L / (cam.f * foc / cam.focale)), 40.0
        ici = self.ecran({"x": pos[0], "y": pos[1]})
        bords = [self.ecran({"x": pos[0] + loin * math.sin(a + c), "y": pos[1] + loin * math.cos(a + c)}) for c in (-demi, demi)]
        p.setPen(QPen(QColor("#b8860b"), 1))
        p.setBrush(QColor(255, 213, 74, 70))
        p.drawPolygon(QPolygonF([ici] + bords))

    def _arrivee(self, p, o):
        """La caméra d'arrivée : son trajet, sa place et ce qu'elle vise."""
        a = self.d.arrivee()
        if not a:
            return
        q, v = self.ecran(a), T.visee(self.d.trace)
        b = self.ecran({"x": v[0], "y": v[1]}) if v else q + QPointF(0, -40)
        p.setPen(QPen(QColor("#b8860b"), 2, Qt.DashLine))
        p.drawLine(o, q)
        p.setPen(QPen(QColor("#b8860b"), 1, Qt.DotLine))
        p.drawLine(q, b)
        p.save()
        p.translate(q)
        p.rotate(math.degrees(math.atan2(b.x() - q.x(), -(b.y() - q.y()))))
        p.setPen(QPen(QColor("#222222"), 1))
        p.setBrush(QColor("#ffd54a"))
        p.drawRect(QRectF(-10, 0, 20, 13))
        p.drawPolygon(QPolygonF([QPointF(-4, 0), QPointF(4, 0), QPointF(8, -8), QPointF(-8, -8)]))
        p.restore()


class DialogueTracePlan(QDialog):
    def __init__(self, parent, titre, image, sujets, duree=6.0, trace=None, note=""):
        super().__init__(parent)
        self.setWindowTitle(titre)
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        self.image, self.assoit = image, False
        px = QPixmap(image)
        self.taille = (max(1, px.width()), max(1, px.height()))
        self.trace = T.accorder(copy.deepcopy(trace), sujets, self.taille) if trace else T.nouveau(sujets, self.taille, max(4.0, min(15.0, float(duree))))
        self._regards = {}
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
        self.regard.setToolTip(_("Comment son corps est tourné : à l'arrivée, ou de ce point jusqu'au suivant pendant qu'il avance"))
        self.l_regard = QLabel(_("Finit tourné"))
        g.addWidget(self.l_regard, 1, 5, Qt.AlignRight)
        g.addWidget(self.regard, 1, 6)
        self.voit, self.forme = QComboBox(), QComboBox()          # 1.4.235 : où elle regarde ; œuf ou pantin
        for k, lib in T.VOIT:
            self.voit.addItem(lib, k)
        for s in self.trace["sujets"]:
            self.voit.addItem(s["nom"], "s:" + s["id"])
        self.voit.setToolTip(_("Ce que la personne regarde de ce point jusqu'au suivant. « Automatique » : PhilCut décide, comme avant"))
        for k, lib in T.FORMES:
            self.forme.addItem(lib, k)
        self.forme.setToolTip(_("Dans le gris : l'œuf donne la place, le trajet et le regard, l'IA vidéo invente une démarche naturelle ; le pantin "
                                "impose des gestes précis. « Automatique » : l'œuf si la personne ne fait que marcher, le pantin dès qu'elle "
                                "fait un geste ou s'assoit"))
        g.addWidget(QLabel(_("Regarde")), 2, 1, Qt.AlignRight)
        g.addWidget(self.voit, 2, 2)
        g.addWidget(QLabel(_("Personne en")), 2, 3, Qt.AlignRight)
        g.addWidget(self.forme, 2, 4, 1, 2)
        self.b_plus = QPushButton(_("Plus de réglages"))
        self.b_plus.setCheckable(True)
        self.b_plus.setAutoDefault(False)
        g.addWidget(self.b_plus, 2, 6)
        v.addLayout(g)
        self.w_plus = QWidget()
        gp = QGridLayout(self.w_plus)
        gp.setContentsMargins(0, 0, 0, 0)
        self.tete = [self._curseur(gp, n, lib, a, 1.0, "°") for n, (lib, a) in enumerate(((_("Tourner la tête"), 60), (_("Lever la tête"), 40),
                                                                                      (_("Pencher la tête"), 30)))]
        self.cam_h = self._curseur(gp, 3, _("Hauteur de la caméra à l'arrivée"), (2, 40), 10.0, " m")
        self.cam_f = self._curseur(gp, 4, _("Zoom à l'arrivée"), (50, 300), 100.0, " ×")
        self.w_plus.hide()
        self.b_plus.toggled.connect(self.w_plus.setVisible)
        self.b_plus.toggled.connect(lambda _o: self.vue.update())
        v.addWidget(self.w_plus)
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
        self.l_vise, self.c_vise = QLabel(_("Elle finit sur")), QComboBox()
        self.c_vise.addItem(_("La personne principale"), "")
        for s in self.trace["sujets"]:
            self.c_vise.addItem(s["nom"], s["id"])
        self.c_vise.addItem(_("Tout droit"), "devant")
        hc.addWidget(self.l_vise)
        hc.addWidget(self.c_vise)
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
        for w in (self.geste, self.expr, self.regard, self.c_cam, self.voit, self.forme, self.c_vise):
            w.currentIndexChanged.connect(self._champ)
        for w in self.tete + [self.cam_h, self.cam_f]:
            w.valueChanged.connect(self._champ)
        self.minuterie = QTimer(self)
        self.minuterie.setInterval(40)
        self.minuterie.timeout.connect(self._avancer)
        self.resize(1000, 690)
        self.maj()
        QTimer.singleShot(0, self, self.vue.tout_voir)          # un trajet qui sort de l'image se voit dès l'ouverture

    def _curseur(self, grille, n, lib, bornes, echelle, unite):
        """Un curseur et sa valeur."""
        a, b = bornes if isinstance(bornes, tuple) else (-bornes, bornes)
        w, val = QSlider(Qt.Horizontal), QLabel("")
        w.setRange(a, b)
        w.setAccessibleName(lib)
        val.setMinimumWidth(44)
        w.valueChanged.connect(lambda x: val.setText(f"{x / echelle:g}{unite}".replace(".", ",")))
        w.setValue(0 if a < 0 else a)
        w.valueChanged.emit(w.value())
        lig, col = n // 3, (n % 3) * 3
        grille.addWidget(QLabel(lib), lig, col, Qt.AlignRight)
        grille.addWidget(w, lig, col + 1)
        grille.addWidget(val, lig, col + 2)
        grille.setColumnStretch(col + 1, 1)
        return w

    def _nombre(self, a, b, suffixe):
        w = QDoubleSpinBox()
        w.setRange(a, b)
        w.setDecimals(1)
        w.setSingleStep(0.5)
        w.setSuffix(suffixe)
        return w

    def partir(self, phrase):
        """1.4.236 : ce que dit la phrase du plan : s'asseoir à l'arrivée ; un trajet neuf part assis, ou après un court instant."""
        self.assoit = T.sassoit(phrase)
        if all(len(s["points"]) < 2 for s in self.trace["sujets"]):
            T.partir_de_l_image(self.trace, phrase)
        self.maj()

    def annoncer(self, texte):
        self.l_aide.setText("<b>" + texte + "</b>")

    # ---- état
    def camera(self):
        return T.camera(self.trace, self.taille)

    def instant(self):
        return self._t

    def cles_camera(self):
        """Les clefs de la caméra, recalculées seulement quand le tracé change."""
        clef = repr(self.trace)
        if getattr(self, "_cles_cam", ("",))[0] != clef:
            self._cles_cam = (clef, T.scene_camera(self.trace, self.taille))
        return self._cles_cam[1]

    def arrivee(self):
        """La caméra d'arrivée si elle est placée à la main, sinon None."""
        return dict(T.arrivee_proposee(self.trace), **(self.trace.get("arrivee") or {})) if self.trace.get("camera") == "libre" else None

    def placer_arrivee(self, x, y):
        """Tirer la caméra dans la vue de dessus la rend « placée à la main »."""
        if self.trace.get("camera") != "libre":
            self._noter()
        a = dict(T.arrivee_proposee(self.trace), **(self.trace.get("arrivee") or {}))
        self.trace.update(camera="libre", arrivee=dict(a, x=round(x, 2), y=round(max(-8.0, y), 2)))
        self.maj()

    def regler_meuble(self, n, avant, bord, dx, dy):
        """1.4.246 : tirer un meuble le déplace ; tirer un de ses bords l'étire, le bord d'en face reste. avant : le meuble quand on l'a saisi."""
        m, (l, p) = self.trace["decor"][n], avant["dims"][:2]
        if bord is None:
            x, y = avant["x"] + dx, max(0.4 + p / 2, avant["y"] + dy)
        else:
            l2 = min(12.0, max(0.2, l + bord[0] * dx)) if bord[0] else l
            p2 = min(12.0, max(0.2, p + bord[1] * dy)) if bord[1] else p
            if bord[1] < 0:
                p2 = min(p2, avant["y"] + p / 2 - 0.4)         # jamais derrière la caméra
            x, y, l, p = avant["x"] + bord[0] * (l2 - l) / 2, avant["y"] + bord[1] * (p2 - p) / 2, l2, p2
        m.update(x=round(x, 2), y=round(y, 2), dims=[round(l, 2), round(p, 2), avant["dims"][2]], regle=True)
        m.pop("coupe", None)
        self.maj()

    def regard_vu(self, s, t):
        """Où regarde la personne à l'instant t, vu de dessus (degrés ; 0 = vers la caméra), ou None si c'est automatique."""
        r = [x for x in self._regards.get(s["id"], []) if x["t"] <= t + 0.07]
        if not r or t - r[-1]["t"] > 0.2:
            return None
        return r[-1]["rot"][2] + T._entre(T.cles(s, float(self.trace["duree"])), t, "rot")[2]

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
            dernier = self.p == len(s["points"]) - 1
            self.l_regard.setText(_("Finit tourné") if dernier else _("Tourné"))
            self.regard.setCurrentIndex(max(0, self.regard.findData((s.get("regard") if dernier else pt.get("tourne")) or "trajet")))
            self.voit.setCurrentIndex(max(0, self.voit.findData(pt.get("voit") or "")))
            self.forme.setCurrentIndex(max(0, self.forme.findData(s.get("forme") or "")))
            for w, x in zip(self.tete, pt.get("tete") or (0, 0, 0)):
                w.setValue(int(x))
            for w in [self.geste, self.expr, self.regard, self.voit, self.forme] + self.tete:
                w.setEnabled(s["genre"] != "objet")
        a, cam = self.arrivee(), self.camera()
        self.c_cam.setCurrentIndex(max(0, self.c_cam.findData(self.trace.get("camera"))))
        for w in (self.l_vise, self.c_vise):
            w.setVisible(a is not None)
        for w in (self.cam_h, self.cam_f):
            w.setEnabled(a is not None)
        self.cam_h.setValue(round(10 * float((a or {}).get("h") or cam.h)))
        self.cam_f.setValue(round(100 * float((a or {}).get("focale") or cam.focale) / cam.focale))
        if a:
            self.c_vise.setCurrentIndex(max(0, self.c_vise.findData(a.get("vise") or "")))
        self._charge = False
        choisis = [x for x in self.trace["sujets"] if x["genre"] != "objet" and any(T._choix(q) for q in x["points"])]
        k = T.scene_camera(self.trace, self.taille) if choisis else []
        self._regards = {x["id"]: T.regards(self.trace, x, k) for x in choisis}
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
        if self.arrivee() and self.c_vise.isVisibleTo(self):
            a, cam = self.arrivee(), self.camera()
            a["vise"] = self.c_vise.currentData()
            for cle, w, ech, ref in (("h", self.cam_h, 10, cam.h), ("focale", self.cam_f, 100 / cam.focale, cam.focale)):
                a[cle] = None if w.value() == round(ech * ref) else round(w.value() / ech, 2)
            self.trace["arrivee"] = a
        if s:
            pt = s["points"][self.p]
            if self.p > 0:
                pt["t"] = round(self.t.value(), 2) if self.a_t.isChecked() else None
            pt["pause"], pt["z"] = round(self.pause.value(), 2), round(self.z.value(), 2)
            pt["geste"], pt["expression"] = self.geste.currentData(), self.expr.currentData()
            if self.p == len(s["points"]) - 1:
                s["regard"] = self.regard.currentData()
            elif self.regard.currentData() != "trajet":
                pt["tourne"] = self.regard.currentData()
            else:
                pt.pop("tourne", None)
            if s["genre"] != "objet":
                s["forme"] = self.forme.currentData()
                for cle, x in (("voit", self.voit.currentData()), ("tete", [w.value() for w in self.tete])):
                    if x if cle == "voit" else any(x):
                        pt[cle] = x
                    else:
                        pt.pop(cle, None)                         # rien de choisi : le tracé reste celui d'avant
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
