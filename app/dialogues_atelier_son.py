"""Atelier son (1.4.59) : la fenêtre, commune à PhilCut et PhilMusic (comme la Fabrique musique).

Elle ne dépend pas du montage : le logiciel lui passe un « hôte » (PhilCut : remplacer le son du plan ; PhilMusic :
ouvrir le rendu dans son éditeur). Sans hôte, le rendu est seulement enregistré.

La forme d'onde est celle du son d'origine ; les retouches s'y dessinent (coupes hachurées, passages muets grisés,
volumes, fondus, courbe de volume). « Ecouter le résultat » fait d'abord le rendu : on entend avant de garder.
"""
import os
import tempfile

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QProgressBar, QPushButton, QScrollArea, QScrollBar, QSlider, QSplitter, QVBoxLayout, QWidget)

from . import atelier_son as S
from .langue import _


class Hote:
    """Ce que la fenêtre fait du rendu ; chaque logiciel fournit le sien (None : enregistrer seulement)."""
    garder = None               # garder(chemin_du_rendu)
    titre = ""                  # « Son du plan « … » »


class Onde(QWidget):
    """Forme d'onde avec sélection (glisser), zoom (molette), et la courbe de volume (mode courbe : clic = point, glisser
    = déplacer, clic droit = retirer)."""
    selection_changee = Signal()
    courbe_changee = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(170)
        self.setMouseTracking(True)
        self.pics, self.duree = [], 1.0
        self.ech, self.taux = None, 8000          # 1.4.103 : échantillons pour dessiner l'onde en ligne, à tous les zooms
        self.v0, self.v1 = 0.0, 1.0
        self.sel = None                  # (a, b)
        self.retouches = []
        self.tete = None
        self.mode_courbe = False
        self.points = []                 # [(t, dB)]
        self.reperes = []                # 1.4.143 : [{"t", "fin", "nom"}] étiquettes posées sur le son
        self._glisse, self._point = None, None

    def charger(self, pics, duree, ech=None):
        self.pics, self.duree = pics, max(0.01, duree)
        self.ech = ech
        self.v0, self.v1 = 0.0, self.duree
        from PySide6.QtCore import QTimer
        self._defile = QTimer(self)                  # glisser hors de l'onde fait défiler (choisir un long passage zoomé)
        self._defile.setInterval(40)
        self._defile.timeout.connect(self._defiler_auto)
        self._x_souris = 0
        self.update()

    # ---------------------------------------------------------------- repères
    def x_de(self, t):
        return (t - self.v0) / max(1e-6, self.v1 - self.v0) * self.width()

    def t_de(self, x):
        return max(0.0, min(self.duree, self.v0 + x / max(1, self.width()) * (self.v1 - self.v0)))

    def y_de_db(self, db):
        return self.height() * (0.08 + 0.84 * (12 - max(-36.0, min(12.0, db))) / 48.0)

    def db_de_y(self, y):
        return max(-36.0, min(12.0, 12 - ((y / max(1, self.height())) - 0.08) / 0.84 * 48.0))

    def _gain(self, t):
        g = 1.0
        for x in self.retouches:
            if x["op"] in ("muet", "gain") and float(x["a"]) <= t <= float(x["b"]):
                g *= 0.0 if x["op"] == "muet" else 10 ** (float(x.get("db", 0)) / 20)
        return g

    # ---------------------------------------------------------------- dessin
    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(24, 26, 32))
        w, h = self.width(), self.height()
        mid = h / 2
        n = len(self.pics)
        p.setPen(QPen(QColor(90, 209, 255, 70), 1))
        p.drawLine(QPointF(0, mid), QPointF(w, mid))          # la ligne du zéro
        if self.ech is not None and len(self.ech):
            # 1.4.103 (Philippe, 11/12 : « la courbe par habitude est plutôt de type sinusoïdale en ligne, pas en plein ») :
            # zoomé, la vraie onde en ligne ; dézoomé, son enveloppe haute et basse en deux lignes
            import numpy as np
            e = self.ech
            i0 = max(0, int(self.v0 * self.taux))
            i1 = min(len(e), int(self.v1 * self.taux) + 2)
            par_px = (i1 - i0) / max(1, w)
            p.setPen(QPen(QColor("#5ad1ff"), 1.4))
            if par_px <= 4:
                idx = np.arange(i0, i1)
                xs = (idx / self.taux - self.v0) / max(1e-9, self.v1 - self.v0) * w
                gs = np.array([self._gain(t) for t in idx / self.taux]) if self.retouches else 1.0
                ys = mid - e[i0:i1] * gs * mid * 0.95
                p.drawPolyline(QPolygonF([QPointF(float(a), float(b)) for a, b in zip(xs, ys)]))
            else:
                bornes = np.linspace(i0, i1, w + 1).astype(int)
                haut, bas = [], []
                for x in range(w):
                    a, b = bornes[x], max(bornes[x] + 1, bornes[x + 1])
                    m = e[a:b]
                    g = self._gain(self.t_de(x)) if self.retouches else 1.0
                    haut.append(QPointF(x, mid - float(m.max()) * g * mid * 0.95))
                    bas.append(QPointF(x, mid - float(m.min()) * g * mid * 0.95))
                p.drawPolyline(QPolygonF(haut))
                p.drawPolyline(QPolygonF(bas))
        elif n:
            p.setPen(QPen(QColor("#5ad1ff"), 1.4))
            haut, bas = [], []
            for x in range(w):
                t = self.t_de(x)
                i = min(n - 1, int(t / self.duree * n))
                lo, hi = self.pics[i]
                g = self._gain(t)
                haut.append(QPointF(x, mid - hi * g * mid * 0.95))
                bas.append(QPointF(x, mid - lo * g * mid * 0.95))
            p.drawPolyline(QPolygonF(haut))
            p.drawPolyline(QPolygonF(bas))
        for x in self.retouches:                            # coupes hachurées, muets grisés, fondus
            if "a" not in x:
                continue
            xa, xb = self.x_de(float(x["a"])), self.x_de(float(x["b"]))
            r = QRectF(xa, 0, max(1.0, xb - xa), h)
            if x["op"] == "couper":
                p.fillRect(r, QColor(224, 90, 90, 90))
                p.save()
                p.setClipRect(r)
                p.setPen(QPen(QColor(224, 90, 90, 160), 1))
                k = -h
                while k < r.width():
                    p.drawLine(QPointF(xa + k, h), QPointF(xa + k + h, 0))
                    k += 10
                p.restore()
            elif x["op"] == "muet":
                p.fillRect(r, QColor(120, 120, 120, 110))
            elif x["op"] in ("fondu_entree", "fondu_sortie"):
                p.setPen(QPen(QColor("#ffd24a"), 2))
                a, b = (QPointF(xa, h), QPointF(xb, 0)) if x["op"] == "fondu_entree" else (QPointF(xa, 0), QPointF(xb, h))
                p.drawLine(a, b)
            elif x["op"] == "gain":
                p.fillRect(r, QColor(90, 200, 120, 40))
            elif x["op"] in ("effet", "inverser"):              # 1.4.103 : effet ou inversion d'un passage, en violet
                p.fillRect(r, QColor(167, 139, 250, 55))
                p.setPen(QPen(QColor("#c4b5fd")))
                p.drawText(QRectF(xa + 3, 2, max(40.0, xb - xa), 16), Qt.AlignLeft,
                           S.EFFETS.get(x.get("nom"), (_("Inversé"),))[0] if x["op"] == "effet" else _("Inversé"))
        for x in self.retouches:                            # 1.4.103 : ce qui est collé ou inséré : un fanion
            if x["op"] in ("coller", "silence"):
                xt = self.x_de(float(x["t"]))
                p.setPen(QPen(QColor("#a78bfa"), 2))
                p.drawLine(QPointF(xt, 0), QPointF(xt, h))
                p.fillRect(QRectF(xt, 0, 12, 9), QColor("#a78bfa"))
        if self.sel:
            xa, xb = self.x_de(self.sel[0]), self.x_de(self.sel[1])
            p.fillRect(QRectF(xa, 0, max(1.0, xb - xa), h), QColor(255, 210, 74, 60))
            p.setPen(QPen(QColor("#ffd24a"), 1))
            p.drawLine(QPointF(xa, 0), QPointF(xa, h))
            p.drawLine(QPointF(xb, 0), QPointF(xb, h))
        if self.points or self.mode_courbe:
            p.setPen(QPen(QColor("#b9a6ff"), 2))
            pts = sorted(self.points) or [(0.0, 0.0), (self.duree, 0.0)]
            poly = [QPointF(0, self.y_de_db(pts[0][1]))] + [QPointF(self.x_de(t), self.y_de_db(g)) for t, g in pts] + \
                   [QPointF(w, self.y_de_db(pts[-1][1]))]
            p.drawPolyline(QPolygonF(poly))
            p.setBrush(QColor("#b9a6ff"))
            for t, g in self.points:
                p.drawEllipse(QPointF(self.x_de(t), self.y_de_db(g)), 4, 4)
        for r in self.reperes:                           # 1.4.143 : repères nommés (fanion jaune + nom)
            x = self.x_de(r["t"])
            if -40 <= x <= w:
                if r.get("fin", r["t"]) > r["t"] + 0.01:
                    p.fillRect(QRectF(x, 0, max(1.0, self.x_de(r["fin"]) - x), h), QColor(255, 214, 90, 35))
                p.setPen(QPen(QColor("#ffd65a"), 1.2, Qt.DashLine))
                p.drawLine(QPointF(x, 0), QPointF(x, h))
                p.setPen(QColor("#ffd65a"))
                p.drawText(QPointF(x + 3, 12), r.get("nom") or "•")
        if self.tete is not None:
            p.setPen(QPen(QColor("#ff4d4d"), 2))
            xt = self.x_de(self.tete)
            p.drawLine(QPointF(xt, 0), QPointF(xt, h))
        p.end()

    # ---------------------------------------------------------------- souris
    def _point_proche(self, pos):
        for k, (t, g) in enumerate(self.points):
            if abs(self.x_de(t) - pos.x()) < 7 and abs(self.y_de_db(g) - pos.y()) < 7:
                return k
        return None

    def mousePressEvent(self, e):
        pos = e.position()
        if self.mode_courbe:
            k = self._point_proche(pos)
            if e.button() == Qt.RightButton and k is not None:
                self.points.pop(k)
                self.courbe_changee.emit()
                self.update()
                return
            if e.button() == Qt.LeftButton:
                if k is None:
                    self.points.append((round(self.t_de(pos.x()), 3), round(self.db_de_y(pos.y()), 1)))
                    self.points.sort()
                    k = self._point_proche(pos)
                self._point = k
                self.courbe_changee.emit()
                self.update()
            return
        if e.button() == Qt.LeftButton:
            t = self.t_de(pos.x())
            if e.modifiers() & Qt.ShiftModifier:             # 1.4.103 : Maj + clic étend le passage (à tout zoom)
                ancre = self.sel[0] if self.sel else (self.tete if self.tete is not None else 0.0)
                if self.sel and abs(t - self.sel[0]) < abs(t - self.sel[1]):
                    ancre = self.sel[1]
                self.sel = (min(ancre, t), max(ancre, t))
                self._glisse = ancre
                self.update()
                self.selection_changee.emit()
                return
            self._glisse = t
            self.sel = None
            self.update()

    def mouseMoveEvent(self, e):
        pos = e.position()
        if self.mode_courbe and self._point is not None and e.buttons() & Qt.LeftButton:
            self.points[self._point] = (round(self.t_de(pos.x()), 3), round(self.db_de_y(pos.y()), 1))
            self.update()
            return
        if self.mode_courbe:
            self.setCursor(Qt.PointingHandCursor if self._point_proche(pos) is not None else Qt.CrossCursor)
            return
        self.setCursor(Qt.IBeamCursor)
        if self._glisse is not None and e.buttons() & Qt.LeftButton:
            self._x_souris = pos.x()
            t = self.t_de(pos.x())
            self.sel = (min(self._glisse, t), max(self._glisse, t))
            if getattr(self, "_defile", None) is None:
                pass
            elif pos.x() < 0 or pos.x() > self.width():
                if not self._defile.isActive():
                    self._defile.start()
            else:
                self._defile.stop()
            self.update()
            self.selection_changee.emit()

    def _defiler_auto(self):
        """Pendant un glisser hors de l'onde : la vue avance (ou recule) et le passage suit."""
        lg = self.v1 - self.v0
        pas = lg * 0.06 * (1 if self._x_souris > self.width() else -1)
        a = max(0.0, min(self.duree - lg, self.v0 + pas))
        self.v0, self.v1 = a, a + lg
        if self._glisse is not None:
            t = self.v1 if pas > 0 else self.v0
            self.sel = (min(self._glisse, t), max(self._glisse, t))
        self.update()
        self.selection_changee.emit()

    def mouseReleaseEvent(self, _e):
        if getattr(self, "_defile", None) is not None:
            self._defile.stop()
        if self._point is not None:
            self.points.sort()
            self._point = None
            self.courbe_changee.emit()
        if self._glisse is not None and self.sel and self.sel[1] - self.sel[0] < 0.01:
            self.tete, self.sel = self._glisse, None
            self.selection_changee.emit()
        self._glisse = None
        self.update()

    def wheelEvent(self, e):
        """Molette : zoom autour de la souris."""
        t = self.t_de(e.position().x())
        k = 0.8 if e.angleDelta().y() > 0 else 1.25
        lg = max(0.05, min(self.duree, (self.v1 - self.v0) * k))
        a = max(0.0, min(self.duree - lg, t - (t - self.v0) * lg / max(1e-6, self.v1 - self.v0)))
        self.v0, self.v1 = a, a + lg
        self.update()
        self.selection_changee.emit()


class DialogueAtelierSon(QDialog):
    def __init__(self, parent, fichier, hote=None, dossier_sortie=None):
        super().__init__(parent)
        self.params = getattr(hote, "params", None) or getattr(parent, "params", None) or {}     # 1.4.134 : clefs des IA
        self.hote = hote or Hote()
        d = S.lire_liste(fichier)                       # rouvrir un rendu : on retrouve la source et ses retouches
        self.source, self.retouches = d["source"], d["retouches"]
        self.dossier_sortie = dossier_sortie
        self.rendu_essai, self._version_essai = None, -1
        self._version = 0
        self.taches = []
        self.lecteur = None
        self.setWindowTitle(_("Atelier son") + (" — " + self.hote.titre if self.hote.titre else ""))
        from PySide6.QtGui import QGuiApplication
        ecran = QGuiApplication.primaryScreen().availableGeometry() if QGuiApplication.primaryScreen() else None
        self.resize(min(1100, ecran.width() - 40) if ecran else 1100, min(760, ecran.height() - 60) if ecran else 720)
        v = QVBoxLayout(self)
        aide = QLabel(_("Glissez sur la forme d'onde pour choisir un passage, puis une action. Molette : zoom. Le fichier d'origine n'est "
                        "jamais modifié : « Ecouter le résultat » avant de garder ; chaque retouche se retire dans la liste."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        sp = QSplitter(Qt.Horizontal)
        gauche = QWidget()
        vg = QVBoxLayout(gauche)
        vg.setContentsMargins(0, 0, 0, 0)
        ho = QHBoxLayout()
        self.onde = Onde()
        self.onde.selection_changee.connect(self._maj_selection)
        self.onde.courbe_changee.connect(self._courbe_changee)
        ho.addWidget(self.onde, 1)
        self.vu = QProgressBar()                          # vu-mètre : niveau à la tête de lecture
        self.vu.setOrientation(Qt.Vertical)
        self.vu.setRange(-60, 0)
        self.vu.setValue(-60)
        self.vu.setTextVisible(False)
        self.vu.setFixedWidth(14)
        self.vu.setToolTip(_("Niveau pendant l'écoute (dB)"))
        ho.addWidget(self.vu)
        vg.addLayout(ho)
        self.defil = QScrollBar(Qt.Horizontal)
        self.defil.valueChanged.connect(self._defiler)
        vg.addWidget(self.defil)
        self.l_sel = QLabel("")
        vg.addWidget(self.l_sel)
        # 1.4.103 (Philippe, 11/12 : « on ne peut pas sélectionner un début et une fin sauf si on dézoome ») : début et fin
        # tapés ou posés à la tête de lecture, « Tout », Maj + clic pour étendre ; glisser hors de l'onde la fait défiler
        hs = QHBoxLayout()
        hs.addWidget(QLabel(_("Passage : début")))
        self.s_debut, self.s_fin = QDoubleSpinBox(), QDoubleSpinBox()
        for c, nom in ((self.s_debut, _("Début du passage")), (self.s_fin, _("Fin du passage"))):
            c.setDecimals(2)
            c.setSingleStep(0.1)
            c.setSuffix(" s")
            c.setAccessibleName(nom)
            c.editingFinished.connect(self._sel_tapee)
        hs.addWidget(self.s_debut)
        b = QPushButton("[")
        b.setToolTip(_("Le passage commence à la tête de lecture (le trait rouge)"))
        b.setFixedWidth(30)
        b.clicked.connect(lambda: self._borne_tete(0))
        hs.addWidget(b)
        hs.addWidget(QLabel(_("fin")))
        hs.addWidget(self.s_fin)
        b = QPushButton("]")
        b.setToolTip(_("Le passage finit à la tête de lecture"))
        b.setFixedWidth(30)
        b.clicked.connect(lambda: self._borne_tete(1))
        hs.addWidget(b)
        b = QPushButton(_("Tout"))
        b.setToolTip(_("Choisir tout le son (Ctrl+A)"))
        b.clicked.connect(self.tout_choisir)
        hs.addWidget(b)
        b = QPushButton(_("Voir le passage"))
        b.setToolTip(_("Le zoom montre tout le passage choisi"))
        b.clicked.connect(self.voir_passage)
        hs.addWidget(b)
        hs.addStretch(1)
        vg.addLayout(hs)
        astuce = QLabel(_("Astuce : glissez sur l'onde (jusqu'au bord pour la faire défiler), ou Maj + clic pour étendre le passage."))
        astuce.setStyleSheet("color:palette(placeholder-text)")
        astuce.setWordWrap(True)
        vg.addWidget(astuce)
        # écoute
        he = QHBoxLayout()
        self.b_orig = QPushButton(_("▶ Ecouter l'original"))
        self.b_orig.clicked.connect(lambda: self.ecouter(False))
        self.b_res = QPushButton(_("▶ Ecouter le résultat"))
        self.b_res.clicked.connect(lambda: self.ecouter(True))
        self.b_stop = QPushButton(_("■ Arrêter"))
        self.b_stop.clicked.connect(self.arreter)
        for b in (self.b_orig, self.b_res, self.b_stop):
            he.addWidget(b)
        vg.addLayout(he)
        # les réglages défilent : la fenêtre tient sur un petit écran (1024 × 768)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        interieur = QWidget()
        vr = QVBoxLayout(interieur)
        vr.setContentsMargins(0, 0, 0, 0)
        zone.setWidget(interieur)
        vg.addWidget(zone, 1)
        # le passage choisi
        gp = QGroupBox(_("Le passage choisi"))
        gl = QGridLayout(gp)
        self.b_couper = QPushButton(_("Couper"))
        self.b_couper.clicked.connect(lambda: self._sur_passage("couper"))
        self.b_muet = QPushButton(_("Rendre muet"))
        self.b_muet.clicked.connect(lambda: self._sur_passage("muet"))
        self.b_fe = QPushButton(_("Fondu d'entrée"))
        self.b_fe.clicked.connect(lambda: self._sur_passage("fondu_entree"))
        self.b_fs = QPushButton(_("Fondu de sortie"))
        self.b_fs.clicked.connect(lambda: self._sur_passage("fondu_sortie"))
        self.db = QDoubleSpinBox()
        self.db.setRange(-30, 20)
        self.db.setValue(-6)
        self.db.setSuffix(" dB")
        self.b_gain = QPushButton(_("Volume du passage"))
        self.b_gain.clicked.connect(lambda: self._sur_passage("gain", db=self.db.value()))
        for k, b in enumerate((self.b_couper, self.b_muet, self.b_fe, self.b_fs)):
            gl.addWidget(b, k // 2, k % 2)
        hg = QHBoxLayout()
        hg.addWidget(self.b_gain, 1)
        hg.addWidget(self.db)
        gl.addLayout(hg, 2, 0, 1, 2)
        # 1.4.103 : fonctions de base façon Audacity
        self.b_garder_seul = QPushButton(_("Garder seulement le passage"))
        self.b_garder_seul.clicked.connect(self.garder_seulement)
        self.b_inverser = QPushButton(_("Inverser (à l'envers)"))
        self.b_inverser.clicked.connect(lambda: self._sur_passage("inverser"))
        self.b_copier = QPushButton(_("Copier"))
        self.b_copier.setToolTip(_("Ctrl+C : le passage est gardé pour « Coller »"))
        self.b_copier.clicked.connect(self.copier)
        self.b_coller = QPushButton(_("Coller à la tête de lecture"))
        self.b_coller.setToolTip(_("Ctrl+V : le passage copié est inséré au trait rouge ; la suite se décale"))
        self.b_coller.clicked.connect(self.coller)
        self.b_coller.setEnabled(False)
        gl.addWidget(self.b_garder_seul, 4, 0)
        gl.addWidget(self.b_inverser, 4, 1)
        gl.addWidget(self.b_copier, 5, 0)
        gl.addWidget(self.b_coller, 5, 1)
        hsil = QHBoxLayout()
        self.b_silence = QPushButton(_("Insérer un silence à la tête de lecture"))
        self.b_silence.clicked.connect(self.inserer_silence)
        self.d_silence = QDoubleSpinBox()
        self.d_silence.setRange(0.1, 60)
        self.d_silence.setValue(1.0)
        self.d_silence.setSuffix(" s")
        self.d_silence.setAccessibleName(_("Durée du silence"))
        hsil.addWidget(self.b_silence, 1)
        hsil.addWidget(self.d_silence)
        gl.addLayout(hsil, 6, 0, 1, 2)
        self.presse = None
        self.b_courbe = QPushButton(_("Courbe de volume (points)"))
        self.b_courbe.setCheckable(True)
        self.b_courbe.setToolTip(_("Clic sur l'onde : un point ; glisser : le déplacer ; clic droit : le retirer"))
        self.b_courbe.toggled.connect(self._mode_courbe)
        gl.addWidget(self.b_courbe, 3, 0, 1, 2)
        vr.addWidget(gp)
        # 1.4.103 : effets et nettoyage, sur le passage choisi ou sur tout le son
        for famille, titre in (("effet", _("Effets (sur le passage, ou tout le son si rien n'est choisi)")),
                               ("nettoyer", _("Nettoyer (sur le passage, ou tout le son)"))):
            ge = QGroupBox(titre)
            ve = QGridLayout(ge)
            combo = QComboBox()
            combo.setAccessibleName(_("Effet") if famille == "effet" else _("Nettoyage"))
            for k, (lib, fam, _t) in S.EFFETS.items():
                if fam == famille and S.effet_disponible(k):         # 1.4.129 : seulement ce que le FFmpeg du poste sait faire
                    combo.addItem(lib, k)
            force = self._curseur(0, 100, 50)
            force.setAccessibleName(_("Force"))
            b = QPushButton(_("Appliquer"))
            b.clicked.connect(lambda _c=False, cb=combo, fo=force: self.appliquer_effet(cb.currentData(), fo.value() / 100.0))
            ve.addWidget(combo, 0, 0, 1, 2)
            ve.addWidget(QLabel(_("Force")), 1, 0)
            ve.addWidget(force, 1, 1)
            ve.addWidget(b, 2, 0, 1, 2)
            if famille == "nettoyer":                    # 1.4.129 : fréquence à atténuer, passage de bruit, spectre
                self.l_freq = QLabel(_("Fréquence"))
                self.freq = self._spin(20, 20000, 1000, " Hz", 10)
                self.freq.setDecimals(0)
                self.freq.setToolTip(_("La fréquence à atténuer ; « Voir le spectre… » la trouve pour vous"))
                ve.addWidget(self.l_freq, 3, 0)
                ve.addWidget(self.freq, 3, 1)
                self.l_aide_nettoyer = QLabel("")
                self.l_aide_nettoyer.setWordWrap(True)
                ve.addWidget(self.l_aide_nettoyer, 4, 0, 1, 2)
                self.b_spectre = QPushButton(_("Voir le spectre…"))
                self.b_spectre.setToolTip(_("Montre les fréquences du son au fil du temps (spectrogramme) et celles qui "
                                            "dépassent : un sifflement ou un bourdonnement s'y repère et s'atténue d'un clic"))
                self.b_spectre.clicked.connect(self.voir_spectre)
                ve.addWidget(self.b_spectre, 5, 0, 1, 2)
                combo.currentIndexChanged.connect(lambda _i: self._maj_nettoyer())
            if famille == "effet":                       # 1.4.134 : dosage direct / traité
                self.f_dosage = self._curseur(0, 100, 100)
                self.f_dosage.setAccessibleName(_("Dosage"))
                self.f_dosage.setToolTip(_("A gauche : le son d'origine ; à droite : tout l'effet. Entre les deux, le mélange (wet / "
                                           "dry), pour un écho ou une réverbération qui ne noie pas la voix"))
                ve.addWidget(QLabel(_("Dosage (direct ← → traité)")), 3, 0)
                ve.addWidget(self.f_dosage, 3, 1)
                self.c_effet, self.f_effet, self.b_effet = combo, force, b
            else:
                self.c_nettoyer, self.f_nettoyer, self.b_nettoyer = combo, force, b
            vr.addWidget(ge)
        # 1.4.134 : la voix par un vrai modèle d'IA (fal.ai, payant, prix annoncé)
        gi = QGroupBox(_("Voix par l'IA cloud (fal.ai, sur le passage ou tout le son)"))
        vi = QGridLayout(gi)
        self.c_voix_ia = QComboBox()
        for k, lib in S.MODELES_VOIX:
            self.c_voix_ia.addItem(lib, k)
        self.c_voix_ia.setToolTip(_("Un vrai modèle d'IA nettoie ou reconstruit la voix ; le résultat est gardé et rejoué au rendu "
                                    "sans nouvel envoi. Pour une voix, pas pour une musique"))
        self.c_voix_ia.currentIndexChanged.connect(lambda _i: self._maj_prix_voix())
        vi.addWidget(self.c_voix_ia, 0, 0, 1, 2)
        self.b_voix_ia = QPushButton("")
        self.b_voix_ia.clicked.connect(lambda: self.voix_ia())
        vi.addWidget(self.b_voix_ia, 1, 0, 1, 2)
        vr.addWidget(gi)
        # tout le son
        gt = QGroupBox(_("Tout le son"))
        gt_l = QGridLayout(gt)
        self.f_debut = self._spin(0, 30, 0, " s")
        self.f_fin = self._spin(0, 30, 0, " s")
        gt_l.addWidget(QLabel(_("Fondu au début")), 0, 0)
        gt_l.addWidget(self.f_debut, 0, 1)
        gt_l.addWidget(QLabel(_("Fondu à la fin")), 0, 2)
        gt_l.addWidget(self.f_fin, 0, 3)
        self.bruit = self._curseur(0, 40, 0)
        gt_l.addWidget(QLabel(_("Réduire le bruit")), 1, 0)
        gt_l.addWidget(self.bruit, 1, 1, 1, 3)
        self.pan = self._curseur(-100, 100, 0)
        gt_l.addWidget(QLabel(_("Gauche / droite")), 2, 0)
        gt_l.addWidget(self.pan, 2, 1, 1, 3)
        self.vitesse = self._spin(0.25, 4.0, 1.0, " ×", 0.05)
        self.hauteur = self._spin(-12, 12, 0, _(" demi-tons"), 0.5)
        gt_l.addWidget(QLabel(_("Vitesse")), 3, 0)
        gt_l.addWidget(self.vitesse, 3, 1)
        gt_l.addWidget(QLabel(_("Hauteur")), 3, 2)
        gt_l.addWidget(self.hauteur, 3, 3)
        self.seuil = self._spin(-60, 0, 0, " dB", 1)
        self.ratio = self._spin(1, 20, 1, ":1", 0.5)
        gt_l.addWidget(QLabel(_("Compresseur : seuil")), 4, 0)
        gt_l.addWidget(self.seuil, 4, 1)
        gt_l.addWidget(QLabel(_("rapport")), 4, 2)
        gt_l.addWidget(self.ratio, 4, 3)
        self.attaque = self._spin(0.1, 500, 10, " ms", 1)          # 1.4.129 : attaque et relâchement du compresseur
        self.attaque.setToolTip(_("Temps que met le compresseur à agir : court, il écrase les attaques ; long, il les laisse "
                                  "passer"))
        self.relache = self._spin(10, 3000, 150, " ms", 10)
        self.relache.setDecimals(0)
        self.relache.setToolTip(_("Temps que met le compresseur à relâcher après un passage fort"))
        gt_l.addWidget(QLabel(_("attaque")), 5, 0)
        gt_l.addWidget(self.attaque, 5, 1)
        gt_l.addWidget(QLabel(_("relâchement")), 5, 2)
        gt_l.addWidget(self.relache, 5, 3)
        he2 = QHBoxLayout()
        self.eq = []
        for fr, lib in zip(S.BANDES, (_("Graves"), _("Bas médiums"), _("Médiums"), _("Présence"), _("Aigus"))):
            col = QVBoxLayout()
            c = self._curseur(-12, 12, 0, Qt.Vertical)
            c.setToolTip(f"{lib} ({fr} Hz)")
            self.eq.append(c)
            col.addWidget(c, 1, Qt.AlignHCenter)
            lb = QLabel(lib)
            lb.setAlignment(Qt.AlignCenter)
            lb.setWordWrap(True)
            col.addWidget(lb)
            he2.addLayout(col)
        geq = QGroupBox(_("Egaliseur"))
        geq.setLayout(he2)
        gt_l.addWidget(geq, 6, 0, 1, 4)
        self.b_norm = QPushButton(_("Normaliser (crête à -1 dB)"))
        self.b_norm.clicked.connect(self.normaliser)
        gt_l.addWidget(self.b_norm, 7, 0, 1, 4)
        from PySide6.QtWidgets import QMenu                       # 1.4.131 : volume de diffusion, silences, saturations
        self.b_lufs = QPushButton(_("Normaliser au volume de diffusion ▾"))
        self.b_lufs.setToolTip(_("Règle le volume perçu (et non la seule crête) au niveau attendu par la plateforme ; la crête "
                                 "reste sous -1 dB"))
        ml = QMenu(self.b_lufs)
        for val, lib in S.DIFFUSIONS:
            ml.addAction(lib, lambda val=val: self.normaliser_diffusion(val))
        self.b_lufs.setMenu(ml)
        gt_l.addWidget(self.b_lufs, 8, 0, 1, 4)
        self.b_silences = QPushButton(_("Couper les silences longs"))
        self.b_silences.setToolTip(_("Repère les silences de plus de 0,7 s et les coupe en gardant une respiration ; chaque coupe "
                                     "apparaît dans la liste des retouches et se retire une à une"))
        self.b_silences.clicked.connect(self.couper_silences)
        gt_l.addWidget(self.b_silences, 9, 0, 1, 2)
        self.b_satures = QPushButton(_("Trouver les saturations"))
        self.b_satures.setToolTip(_("Cherche les passages où le son tape au maximum ; le premier est choisi, « Réparer la "
                                    "saturation » (Nettoyer) le corrige"))
        self.b_satures.clicked.connect(self.trouver_saturations)
        gt_l.addWidget(self.b_satures, 9, 2, 1, 2)
        vr.addWidget(gt)
        self._groupe_outils(vr)                                     # 1.4.143 : son de test, contraste, repères, suites
        sp.addWidget(gauche)
        # les retouches
        droite = QWidget()
        vd = QVBoxLayout(droite)
        vd.setContentsMargins(0, 0, 0, 0)
        vd.addWidget(QLabel(_("Retouches (dans l'ordre)")))
        self.liste = QListWidget()
        self.liste.setWordWrap(True)
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.liste.itemDoubleClicked.connect(self._aller_retouche)
        vd.addWidget(self.liste, 1)
        self.b_retirer = QPushButton(_("Retirer la retouche choisie"))
        self.b_retirer.clicked.connect(self.retirer)
        vd.addWidget(self.b_retirer)
        self.b_tout = QPushButton(_("Tout retirer"))
        self.b_tout.clicked.connect(self.tout_retirer)
        vd.addWidget(self.b_tout)
        sp.addWidget(droite)
        sp.setStretchFactor(0, 3)
        sp.setStretchFactor(1, 1)
        v.addWidget(sp, 1)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        hb = QHBoxLayout()
        hb.addStretch(1)
        self.b_annuler = QPushButton(_("Fermer sans garder"))
        self.b_annuler.clicked.connect(self.reject)
        self.b_garder = QPushButton(_("Garder ce son"))
        self.b_garder.setDefault(True)
        self.b_garder.clicked.connect(self.garder)
        hb.addWidget(self.b_annuler)
        hb.addWidget(self.b_garder)
        v.addLayout(hb)
        self._minuteur = QTimer(self)
        self._minuteur.setInterval(50)
        self._minuteur.timeout.connect(self._suivre_lecture)
        self._niveaux = {}
        self._charger()
        from . import son_plus as SP
        self.onde.reperes = SP.lire_reperes(self.source)
        self._maj_reperes()
        self._reprendre_reglages()
        self._maj_nettoyer()
        self._maj_prix_voix()
        for w in (self.f_debut, self.f_fin, self.vitesse, self.hauteur, self.seuil, self.ratio, self.attaque, self.relache):
            w.editingFinished.connect(self._reglages_changes)
        for w in [self.bruit, self.pan] + self.eq:
            w.sliderReleased.connect(self._reglages_changes)

    # ---------------------------------------------------------------- 1.4.143 : liste son du 14/12
    def _groupe_outils(self, vr):
        from . import son_plus as SP
        # son de test
        g = QGroupBox(_("Son de test"))
        gl = QGridLayout(g)
        self.c_test = QComboBox()
        for k, lib in SP.GENRES:
            self.c_test.addItem(lib, k)
        gl.addWidget(self.c_test, 0, 0, 1, 4)
        self.t_freq = self._spin(20, 20000, 440, " Hz", 10)
        self.t_freq.setDecimals(0)
        self.t_duree = self._spin(0.1, 600, 3, " s", 0.5)
        self.t_niveau = self._spin(-60, 0, -12, " dB", 1)
        for i, (lib, w) in enumerate(((_("Fréquence"), self.t_freq), (_("Durée"), self.t_duree), (_("Niveau"), self.t_niveau))):
            gl.addWidget(QLabel(lib), 1 + i // 2, (i % 2) * 2)
            gl.addWidget(w, 1 + i // 2, (i % 2) * 2 + 1)
        b = QPushButton(_("Créer et écouter"))
        b.setToolTip(_("Le son est enregistré dans les données de PhilCut ; « Bip de censure » se pose ensuite sur un mot à cacher"))
        b.clicked.connect(lambda: self.creer_son_test())
        gl.addWidget(b, 2, 2, 1, 2)
        vr.addWidget(g)
        # contraste
        g = QGroupBox(_("Contraste voix / fond"))
        gv = QVBoxLayout(g)
        lb = QLabel(_("Mesure si la voix ressort du fond (musique, bruit) : 20 dB d'écart ou plus, elle se comprend bien. "
                      "Choisissez un passage où l'on parle (sinon : mesure automatique)."))
        lb.setWordWrap(True)
        gv.addWidget(lb)
        b = QPushButton(_("Mesurer le contraste"))
        b.clicked.connect(lambda: self.mesurer_contraste())
        gv.addWidget(b)
        vr.addWidget(g)
        # repères
        g = QGroupBox(_("Repères (étiquettes)"))
        gv = QVBoxLayout(g)
        h = QHBoxLayout()
        b = QPushButton(_("Poser un repère (M)"))
        b.setToolTip(_("A la tête de lecture, ou sur tout le passage choisi ; il reste avec le fichier"))
        b.clicked.connect(lambda: self.poser_repere())
        h.addWidget(b)
        self.c_reperes = QComboBox()
        self.c_reperes.activated.connect(self.aller_repere)
        h.addWidget(self.c_reperes, 1)
        gv.addLayout(h)
        h = QHBoxLayout()
        for lib, fn in ((_("Renommer"), self.renommer_repere), (_("Retirer"), self.retirer_repere),
                        (_("Exporter (Audacity)…"), lambda: self.exporter_reperes()),
                        (_("Importer…"), lambda: self.importer_reperes())):
            b = QPushButton(lib)
            b.clicked.connect(lambda _c=False, fn=fn: fn())
            h.addWidget(b)
        gv.addLayout(h)
        vr.addWidget(g)
        # suites d'actions
        g = QGroupBox(_("Suites d'actions"))
        gv = QVBoxLayout(g)
        lb = QLabel(_("Les retouches « sur tout le son » (égaliseur, compresseur, bruit, effets, volume de diffusion…) gardées "
                      "sous un nom, puis rejouées sur un autre son ou sur des fichiers. Les coupes et passages ne se gardent pas."))
        lb.setWordWrap(True)
        gv.addWidget(lb)
        h = QHBoxLayout()
        b = QPushButton(_("Garder comme suite…"))
        b.clicked.connect(lambda: self.garder_suite())
        h.addWidget(b)
        self.c_suites = QComboBox()
        h.addWidget(self.c_suites, 1)
        gv.addLayout(h)
        h = QHBoxLayout()
        for lib, fn in ((_("Appliquer à ce son"), self.appliquer_suite), (_("Appliquer à des fichiers…"), lambda: self.suite_lots()),
                        (_("Oublier"), self.oublier_suite)):
            b = QPushButton(lib)
            b.clicked.connect(lambda _c=False, fn=fn: fn())
            h.addWidget(b)
        gv.addLayout(h)
        vr.addWidget(g)
        self._remplir_suites()

    def creer_son_test(self):
        from . import son_plus as SP
        g = self.c_test.currentData()
        f = SP.ecrire_test(SP.nom_test(g, self.t_freq.value(), self.t_duree.value()), g, self.t_duree.value(),
                           self.t_freq.value(), self.t_niveau.value())
        self.son_test = f
        if not getattr(self, "_test_muet", False):
            self._jouer(f, 0.0, suivre=False)
        self.etat.setText(_("Son de test créé : {f}. Pour le poser : importez-le dans les médias.", f=f))
        return f

    def mesurer_contraste(self):
        from . import son_plus as SP
        from .taches import texte_erreur
        sel = self.onde.sel if self.onde.sel and self.onde.sel[1] - self.onde.sel[0] > 0.3 else None
        try:
            r = SP.contraste(self.source, voix=sel)
        except Exception as e:      # noqa: BLE001
            self.etat.setText(_("✕ {e}", e=texte_erreur(e)))
            return None
        self.contraste = r
        self.etat.setText((_("Voix {v} dB, fond {f} dB.", v=r["voix"], f=r["fond"]) + " " + SP.conseil_contraste(r)
                           + ("" if not r["auto"] else " " + _("(mesure automatique : choisissez un passage parlé pour "
                                                                "plus de précision)"))))
        return r

    def _maj_reperes(self):
        from .atelier_son import _tc
        self.c_reperes.clear()
        if not self.onde.reperes:
            self.c_reperes.addItem(_("(aucun repère : touche M)"), None)
        for i, r in enumerate(self.onde.reperes):
            self.c_reperes.addItem(f"{_tc(r['t'])}  {r.get('nom') or ''}", i)
        self.onde.update()

    def _garder_reperes(self):
        from . import son_plus as SP
        SP.ecrire_reperes(self.source, self.onde.reperes)
        self._maj_reperes()

    def poser_repere(self, nom=None):
        sel = self.onde.sel
        t0, t1 = (sel if sel and sel[1] - sel[0] > 0.05 else (self.onde.tete or 0.0, self.onde.tete or 0.0))
        if nom is None:
            from PySide6.QtWidgets import QInputDialog, QLineEdit
            nom, ok = QInputDialog.getText(self, _("Repère"), _("Nom du repère (refrain, prise 2, à couper…) :"), QLineEdit.Normal,
                                           _("Repère {n}", n=len(self.onde.reperes) + 1))
            if not ok:
                return None
        self.onde.reperes.append({"t": round(float(t0), 3), "fin": round(float(t1), 3), "nom": nom.strip()})
        self.onde.reperes.sort(key=lambda x: x["t"])
        self._garder_reperes()
        self.etat.setText(_("Repère « {n} » posé.", n=nom.strip()))
        return self.onde.reperes

    def aller_repere(self, i=None):
        k = self.c_reperes.itemData(self.c_reperes.currentIndex() if i is None or isinstance(i, int) and i < 0 else i)
        if k is None or not 0 <= k < len(self.onde.reperes):
            return
        r = self.onde.reperes[k]
        self.onde.tete = r["t"]
        if r.get("fin", r["t"]) > r["t"] + 0.01:
            self.onde.sel = (r["t"], r["fin"])
            self._maj_selection()
        larg = self.onde.v1 - self.onde.v0
        if not self.onde.v0 <= r["t"] <= self.onde.v1:
            self.onde.v0 = max(0.0, r["t"] - larg / 4)
            self.onde.v1 = min(self.duree, self.onde.v0 + larg)
        self.onde.update()

    def renommer_repere(self, nom=None):
        k = self.c_reperes.currentData()
        if k is None:
            return
        if nom is None:
            from PySide6.QtWidgets import QInputDialog, QLineEdit
            nom, ok = QInputDialog.getText(self, _("Repère"), _("Nouveau nom :"), QLineEdit.Normal, self.onde.reperes[k].get("nom", ""))
            if not ok:
                return
        self.onde.reperes[k]["nom"] = nom.strip()
        self._garder_reperes()
        self.c_reperes.setCurrentIndex(k)

    def retirer_repere(self):
        k = self.c_reperes.currentData()
        if k is not None:
            del self.onde.reperes[k]
            self._garder_reperes()

    def exporter_reperes(self, chemin=None):
        from . import son_plus as SP
        if not self.onde.reperes:
            self.etat.setText(_("Aucun repère à exporter."))
            return None
        if chemin is None:
            from .widgets import enregistrer_fichier
            chemin = enregistrer_fichier(self, _("Etiquettes (Audacity)"),
                                         os.path.splitext(self.source)[0] + " - repères.txt", _("Etiquettes (*.txt)"))
        if not chemin:
            return None
        SP.exporter_audacity(self.onde.reperes, chemin)
        self.etat.setText(_("{n} repère(s) exportés : {f}", n=len(self.onde.reperes), f=chemin))
        return chemin

    def importer_reperes(self, chemin=None):
        from . import son_plus as SP
        if chemin is None:
            from .widgets import ouvrir_fichier
            chemin = ouvrir_fichier(self, _("Etiquettes (Audacity)"), _("Etiquettes (*.txt)"), "sons", self.params)
        if not chemin:
            return
        lus = SP.importer_audacity(chemin)
        self.onde.reperes = sorted(self.onde.reperes + lus, key=lambda x: x["t"])
        self._garder_reperes()
        self.etat.setText(_("{n} repère(s) importé(s).", n=len(lus)))

    def _remplir_suites(self, choisir=None):
        from . import son_plus as SP
        self.c_suites.clear()
        for nom in sorted(SP.actions(), key=str.lower):
            self.c_suites.addItem(nom, nom)
        if not self.c_suites.count():
            self.c_suites.addItem(_("(aucune suite gardée)"), None)
        if choisir:
            self.c_suites.setCurrentIndex(max(0, self.c_suites.findData(choisir)))

    def garder_suite(self, nom=None):
        from . import son_plus as SP
        if not SP.globales(self.retouches):
            self.etat.setText(_("Aucune retouche « sur tout le son » à garder (égaliseur, compresseur, effets…)."))
            return None
        if nom is None:
            from PySide6.QtWidgets import QInputDialog, QLineEdit
            nom, ok = QInputDialog.getText(self, _("Suite d'actions"), _("Nom de la suite :"), QLineEdit.Normal, _("Ma voix podcast"))
            if not ok or not nom.strip():
                return None
        g = SP.garder_action(nom.strip(), self.retouches)
        self._remplir_suites(nom.strip())
        self.etat.setText(_("Suite « {n} » gardée ({k} retouche(s)).", n=nom.strip(), k=len(g)))
        return g

    def appliquer_suite(self):
        from . import son_plus as SP
        suite = SP.actions().get(self.c_suites.currentData() or "")
        if not suite:
            self.etat.setText(_("Choisissez d'abord une suite gardée."))
            return
        self._changer(SP.appliquer_action(self.retouches, suite))
        self._reprendre_reglages()
        self.etat.setText(_("Suite « {n} » ajoutée : « Ecouter le résultat ».", n=self.c_suites.currentData()))

    def suite_lots(self, fichiers=None, dossier=None):
        from . import son_plus as SP
        suite = SP.actions().get(self.c_suites.currentData() or "")
        if not suite:
            self.etat.setText(_("Choisissez d'abord une suite gardée."))
            return None
        if fichiers is None:
            from .widgets import ouvrir_fichiers
            fichiers = ouvrir_fichiers(self, _("Sons à traiter"), _("Sons (*.wav *.mp3 *.flac *.ogg *.m4a *.aac)"), "sons",
                                       self.params)
        if not fichiers:
            return None
        if dossier is None:
            from .choix_dossier import choisir_dossier
            dossier = choisir_dossier(self, _("Dossier où ranger les copies"), os.path.dirname(fichiers[0]))
        if not dossier:
            return None
        self.etat.setText(_("Suite d'actions sur les sons…"))

        def fait(res):
            faits, rates = res
            self.lot_resultat = res
            self.etat.setText(_("{n} son(s) enregistré(s) dans {d}.", n=len(faits), d=dossier)
                              + (" " + _("{k} illisible(s) : {l}.", k=len(rates),
                                         l=", ".join(os.path.basename(f) for f, _e in rates[:4])) if rates else ""))
        return self._tache(lambda t: SP.jouer_lots(fichiers, dossier, suite, ".wav", lambda f: t.avancer(f), lambda: t.arret), fait)

    def oublier_suite(self):
        from . import son_plus as SP
        nom = self.c_suites.currentData()
        if nom:
            SP.oublier_action(nom)
            self._remplir_suites()

    # ---------------------------------------------------------------- petits widgets
    def _spin(self, a, b, val, suffixe="", pas=0.1):
        s = QDoubleSpinBox()
        s.setRange(a, b)
        s.setSingleStep(pas)
        s.setValue(val)
        s.setSuffix(suffixe)
        return s

    def _curseur(self, a, b, val, sens=Qt.Horizontal):
        c = QSlider(sens)
        c.setRange(a, b)
        c.setValue(val)
        if sens == Qt.Vertical:
            c.setMinimumHeight(100)
        return c

    # ---------------------------------------------------------------- chargement
    def _charger(self):
        from . import moteur
        self.duree = float(moteur.sonder(self.source).get("duree") or 0.0)
        try:
            pics = S.pics(self.source, 3000)
            ech = S.echantillons(self.source)
        except Exception:      # noqa: BLE001 : un son illisible : la fenêtre le dit
            pics, ech = [], None
            self.etat.setText(_("Ce fichier ne se lit pas comme un son."))
        self.onde.charger(pics, self.duree, ech)
        for c in (self.s_debut, self.s_fin):
            c.setRange(0.0, max(0.01, self.duree))
        self._maj()

    def _reprendre_reglages(self):
        par = {x["op"]: x for x in self.retouches}
        for x in self.retouches:
            if x["op"] == "fondu_entree" and "a" not in x:
                self.f_debut.setValue(float(x.get("duree", 0)))
            if x["op"] == "fondu_sortie" and "a" not in x:
                self.f_fin.setValue(float(x.get("duree", 0)))
        self.bruit.setValue(int(par.get("debruiter", {}).get("force", 0)))
        self.pan.setValue(int(round(float(par.get("pan", {}).get("valeur", 0)) * 100)))
        self.vitesse.setValue(float(par.get("vitesse", {}).get("facteur", 1)))
        self.hauteur.setValue(float(par.get("hauteur", {}).get("demi_tons", 0)))
        self.seuil.setValue(float(par.get("compresseur", {}).get("seuil", 0)))
        self.ratio.setValue(float(par.get("compresseur", {}).get("ratio", 1)))
        self.attaque.setValue(float(par.get("compresseur", {}).get("attaque", 10)))
        self.relache.setValue(float(par.get("compresseur", {}).get("relache", 150)))
        for c, g in zip(self.eq, par.get("egaliseur", {}).get("gains") or []):
            c.setValue(int(round(float(g))))
        self.onde.points = [tuple(p) for p in par.get("courbe", {}).get("points") or []]

    # ---------------------------------------------------------------- retouches
    def _changer(self, retouches):
        self.retouches = retouches
        self._version += 1
        self._maj()

    def _sur_passage(self, op, **v):
        sel = self.onde.sel
        if not sel or sel[1] - sel[0] < 0.02:
            self.etat.setText(_("Choisissez d'abord un passage : glissez sur la forme d'onde."))
            return
        self._changer(S.ajouter(self.retouches, op, a=round(sel[0], 3), b=round(sel[1], 3), **v))
        self.etat.setText(_("« {r} » ajouté.", r=S.libelle(self.retouches[-1])))

    # ---------------------------------------------------------------- 1.4.103 : passage, fonctions de base, effets
    def _sel_tapee(self):
        a, b = self.s_debut.value(), self.s_fin.value()
        if b - a >= 0.01:
            self.onde.sel = (a, b)
            self._maj_selection()
            self.onde.update()

    def _borne_tete(self, i):
        t = self.onde.tete if self.onde.tete is not None else 0.0
        a, b = self.onde.sel or (t, t)
        a, b = (t, max(t + 0.01, b)) if i == 0 else (min(a, t - 0.01), t)
        self.onde.sel = (max(0.0, a), min(self.duree, b))
        self._maj_selection()
        self.onde.update()

    def tout_choisir(self):
        self.onde.sel = (0.0, round(self.duree, 3))
        self._maj_selection()
        self.onde.update()

    def voir_passage(self):
        sel = self.onde.sel
        if not sel:
            return
        marge = max(0.05, (sel[1] - sel[0]) * 0.08)
        self.onde.v0 = max(0.0, sel[0] - marge)
        self.onde.v1 = min(self.duree, sel[1] + marge)
        self._maj_selection()
        self.onde.update()

    def garder_seulement(self):
        sel = self.onde.sel
        if not sel:
            self.etat.setText(_("Choisissez d'abord un passage : glissez sur la forme d'onde."))
            return
        r = list(self.retouches)
        if sel[0] > 0.01:
            r = S.ajouter(r, "couper", a=0.0, b=round(sel[0], 3))
        if sel[1] < self.duree - 0.01:
            r = S.ajouter(r, "couper", a=round(sel[1], 3), b=round(self.duree, 3))
        self._changer(r)
        self.etat.setText(_("Seul le passage est gardé (le reste est coupé)."))

    def copier(self):
        sel = self.onde.sel
        if not sel:
            self.etat.setText(_("Choisissez d'abord un passage : glissez sur la forme d'onde."))
            return
        self.presse = (round(sel[0], 3), round(sel[1], 3))
        self.b_coller.setEnabled(True)
        self.etat.setText(_("Passage copié : placez la tête de lecture (un clic sur l'onde), puis « Coller »."))

    def coller(self):
        if not self.presse:
            return
        t = self.onde.tete if self.onde.tete is not None else (self.onde.sel[1] if self.onde.sel else 0.0)
        self._changer(self.retouches + [{"op": "coller", "a": self.presse[0], "b": self.presse[1], "t": round(t, 3)}])
        self.etat.setText(_("« {r} » ajouté.", r=S.libelle(self.retouches[-1])))

    def inserer_silence(self):
        t = self.onde.tete if self.onde.tete is not None else (self.onde.sel[0] if self.onde.sel else 0.0)
        self._changer(self.retouches + [{"op": "silence", "t": round(t, 3), "duree": round(self.d_silence.value(), 2)}])
        self.etat.setText(_("« {r} » ajouté.", r=S.libelle(self.retouches[-1])))

    def _maj_nettoyer(self):
        """1.4.129 : la fréquence n'est montrée que pour « Atténuer une fréquence » ; une phrase dit quoi faire."""
        nom = self.c_nettoyer.currentData()
        self.l_freq.setVisible(nom == "coupe_bande")
        self.freq.setVisible(nom == "coupe_bande")
        aide = {"bruit_profil": _("Choisissez un passage où l'on n'entend QUE le bruit, puis « Appliquer » : tout le son est "
                                  "nettoyé d'après lui."),
                "coupe_bande": _("Indiquez la fréquence, ou laissez « Voir le spectre… » la trouver."),
                "bruit_ia": _("Pour une voix : le bruit qui change (rue, clavier, vent) est retiré sans passage de bruit seul."),
                "embellir": _("Baisse ce qui est dur, nasillard ou métallique seulement quand ça dépasse, puis redonne de la clarté. "
                              "Mieux sur la voix seule que sur tout le morceau."),
                "mp3": _("Refait l'aigu coupé par la compression, d'après ce qui reste. Sans effet si rien n'est coupé."),
                "dereverb": _("Pour une voix prise dans une pièce qui résonne ; essayez d'abord à mi-force.")}.get(nom, "")
        self.l_aide_nettoyer.setText(aide)
        self.l_aide_nettoyer.setVisible(bool(aide))

    def voir_spectre(self):
        d = DialogueSpectre(self, self.source, self.onde.sel if self.onde.sel and self.onde.sel[1] - self.onde.sel[0] >= 0.05
                            else None)
        d.attenuer.connect(self.attenuer_frequence)
        d.exec()

    def attenuer_frequence(self, freq):
        """Une fréquence choisie dans le spectre : elle est atténuée sur le passage choisi, ou sur tout le son."""
        self.freq.setValue(float(freq))
        i = self.c_nettoyer.findData("coupe_bande")
        if i < 0:
            self.etat.setText(_("✕ Le FFmpeg de ce poste ne sait pas atténuer une fréquence."))
            return
        self.c_nettoyer.setCurrentIndex(i)
        self.appliquer_effet("coupe_bande", max(0.5, self.f_nettoyer.value() / 100.0))

    def appliquer_effet(self, nom, force):
        x = {"op": "effet", "nom": nom, "force": round(float(force), 2)}
        sel = self.onde.sel
        if nom == "bruit_profil":                         # le passage choisi est le bruit ; tout le son est nettoyé
            if not sel or sel[1] - sel[0] < 0.25:
                self.etat.setText(_("Choisissez d'abord un passage d'au moins un quart de seconde où l'on n'entend que le bruit."))
                return
            x["profil"] = [round(sel[0], 3), round(sel[1], 3)]
            sel = None
        elif nom == "coupe_bande":
            x["freq"] = int(self.freq.value())
        if S.EFFETS.get(nom, ("", ""))[1] == "effet" and self.f_dosage.value() < 100:
            x["dosage"] = round(self.f_dosage.value() / 100.0, 2)
        if sel and sel[1] - sel[0] >= 0.02:
            x.update(a=round(sel[0], 3), b=round(sel[1], 3))
        self._changer(self.retouches + [x])
        self.etat.setText(_("« {r} » ajouté. « Ecouter le résultat » pour l'entendre.", r=S.libelle(x)))

    def _passage_voix(self):
        sel = self.onde.sel
        return (round(sel[0], 3), round(sel[1], 3)) if sel and sel[1] - sel[0] >= 0.2 else (None, None)

    def _maj_prix_voix(self):
        if not hasattr(self, "b_voix_ia"):
            return
        a, b = self._passage_voix()
        d = (b - a) if a is not None else float(getattr(self, "duree", 0) or 0)
        p = S.prix_voix(self.c_voix_ia.currentData(), d)
        self.b_voix_ia.setText(_("Envoyer {q} à l'IA (environ {p} $)", q=_("le passage") if a is not None else _("tout le son"),
                                 p=f"{max(p, 0.01):.2f}".replace(".", ",")))

    def _confirmer_voix(self, texte):
        if self.params.get("ia_confirmer_cout", True) is False:
            return True
        from PySide6.QtWidgets import QMessageBox
        return QMessageBox.question(self, _("Envoi à l'IA cloud"), texte) == QMessageBox.Yes

    def voix_ia(self):
        role = self.c_voix_ia.currentData()
        a, b = self._passage_voix()
        d = (b - a) if a is not None else float(self.duree or 0)
        p = f"{max(S.prix_voix(role, d), 0.01):.2f}".replace(".", ",")
        if not self._confirmer_voix(_("{m}\n{d} s de son envoyées à fal.ai, environ {p} $ (facturé sur votre clef). Envoyer ?",
                                      m=self.c_voix_ia.currentText(), d=f"{d:.1f}".replace(".", ","), p=p)):
            return None
        source, params = self.source, self.params
        nom = dict(S.MODELES_VOIX)[role]

        def fini(f):
            x = {"op": "effet", "nom": "ia_cloud", "force": 1.0, "fichier": f, "modele": nom}
            if a is not None:
                x.update(a=a, b=b)
            self._changer(self.retouches + [x])
            self.etat.setText(_("Voix rendue par l'IA. « Ecouter le résultat » pour comparer ; la retouche se retire dans la liste."))
        return self._tache(lambda t: S.voix_cloud(params, source, role, a, b, progression=lambda f, txt="": t.avancer(f, txt),
                                                  arret=lambda: t.arret), fini)

    def keyPressEvent(self, e):
        from PySide6.QtGui import QKeySequence
        if e.matches(QKeySequence.SelectAll):
            self.tout_choisir()
        elif e.matches(QKeySequence.Copy):
            self.copier()
        elif e.matches(QKeySequence.Paste):
            self.coller()
        elif e.matches(QKeySequence.Cut):
            self.copier()
            self._sur_passage("couper")
        elif e.key() in (Qt.Key_Delete, Qt.Key_Backspace) and self.onde.sel:
            self._sur_passage("couper")
        elif e.key() == Qt.Key_M and not e.modifiers():                 # 1.4.143 : repère à la tête de lecture
            self.poser_repere()
        else:
            super().keyPressEvent(e)

    def _mode_courbe(self, on):
        self.onde.mode_courbe = on
        if on and not self.onde.points:
            self.onde.points = [(0.0, 0.0), (round(self.duree, 3), 0.0)]
            self._courbe_changee()
        self.onde.update()

    def _courbe_changee(self):
        pts = [list(p) for p in self.onde.points]
        r = [x for x in self.retouches if x["op"] != "courbe"]
        if any(abs(g) >= 0.05 for _t, g in pts):
            r = S.ajouter(r, "courbe", points=pts)
        self._changer(r)

    def _reglages_changes(self):
        r = [x for x in self.retouches if x["op"] not in ("debruiter", "pan", "vitesse", "hauteur", "compresseur", "egaliseur")
             and not (x["op"] in ("fondu_entree", "fondu_sortie") and "a" not in x)]
        if self.f_debut.value() > 0:
            r = S.ajouter(r, "fondu_entree", duree=self.f_debut.value())
        if self.f_fin.value() > 0:
            r = S.ajouter(r, "fondu_sortie", duree=self.f_fin.value())
        if self.bruit.value() > 0:
            r = S.ajouter(r, "debruiter", force=self.bruit.value())
        if self.pan.value() != 0:
            r = S.ajouter(r, "pan", valeur=self.pan.value() / 100.0)
        if abs(self.vitesse.value() - 1) >= 0.005:
            r = S.ajouter(r, "vitesse", facteur=self.vitesse.value())
        if abs(self.hauteur.value()) >= 0.05:
            r = S.ajouter(r, "hauteur", demi_tons=self.hauteur.value())
        if self.ratio.value() > 1.01 and self.seuil.value() < 0:
            r = S.ajouter(r, "compresseur", seuil=self.seuil.value(), ratio=self.ratio.value(), attaque=self.attaque.value(),
                          relache=self.relache.value())
        gains = [c.value() for c in self.eq]
        if any(gains):
            r = S.ajouter(r, "egaliseur", gains=gains)
        if r != self.retouches:
            self._changer(r)

    def normaliser(self):
        self._changer(S.normaliser(self.retouches, None, -1.0))
        self.etat.setText(_("Normalisé : crête à -1 dB."))

    def normaliser_diffusion(self, lufs):
        self._changer(S.normaliser(self.retouches, None, lufs=lufs))
        self.etat.setText(_("Volume de diffusion : {l} LUFS, crête sous -1 dB. « Ecouter le résultat » pour l'entendre.",
                            l=int(lufs)))

    def couper_silences(self):
        sil = S.silences(self.source)
        if not sil:
            self.etat.setText(_("Aucun silence de plus de 0,7 s dans ce son."))
            return
        r = list(self.retouches)
        for a, b in sil:
            r = S.ajouter(r, "couper", a=a, b=b)
        self._changer(r)
        self.etat.setText(_("{n} silence(s) coupé(s), {d} s en moins. Chaque coupe se retire dans la liste des retouches.",
                            n=len(sil), d=f"{sum(b - a for a, b in sil):.1f}".replace(".", ",")))

    def trouver_saturations(self):
        sat = S.saturations(self.source)
        if not sat:
            self.etat.setText(_("Aucune saturation : le son ne tape jamais au maximum."))
            return
        a, b = sat[0]
        self.onde.sel = (max(0.0, a - 0.05), min(self.duree, b + 0.05))
        self.onde.update()
        self._maj_selection()
        i = self.c_nettoyer.findData("saturation")
        if i >= 0:
            self.c_nettoyer.setCurrentIndex(i)
        self.etat.setText(_("{n} passage(s) saturé(s) ; le premier est choisi. « Réparer la saturation » puis « Appliquer » le "
                            "corrige (ou sur tout le son, sans passage choisi).", n=len(sat)))

    def retirer(self):
        k = self.liste.currentRow()
        if 0 <= k < len(self.retouches):
            r = list(self.retouches)
            x = r.pop(k)
            if x["op"] == "courbe":
                self.onde.points = []
            self._changer(r)
            self._reprendre_reglages()

    def tout_retirer(self):
        self.onde.points = []
        self._changer([])
        self._reprendre_reglages()

    def _aller_retouche(self, it):
        x = self.retouches[self.liste.row(it)]
        if "a" in x:
            self.onde.sel = (float(x["a"]), float(x["b"]))
            self._maj_selection()
            self.onde.update()

    def _maj(self):
        self.onde.retouches = self.retouches
        self.liste.clear()
        for x in self.retouches:
            self.liste.addItem(QListWidgetItem(S.libelle(x)))
        self.b_retirer.setEnabled(bool(self.retouches))
        self.b_tout.setEnabled(bool(self.retouches))
        self._maj_selection()
        self.onde.update()

    def _maj_selection(self):
        self._maj_prix_voix()
        lg = max(0.05, self.onde.v1 - self.onde.v0)
        self.defil.blockSignals(True)
        self.defil.setRange(0, max(0, int((self.duree - lg) * 100)))
        self.defil.setPageStep(int(lg * 100))
        self.defil.setValue(int(self.onde.v0 * 100))
        self.defil.blockSignals(False)
        sel = self.onde.sel
        apres = S.duree_apres(self.retouches, self.duree)
        t = _("Durée : {d} ; après retouches : {a}", d=S._tc(self.duree), a=S._tc(apres))
        if sel:
            t = _("Passage : {a} → {b} ({d} s)", a=S._tc(sel[0]), b=S._tc(sel[1]), d=f"{sel[1] - sel[0]:.2f}".replace(".", ",")) + "   ·   " + t
        self.l_sel.setText(t)
        for b in (self.b_couper, self.b_muet, self.b_fe, self.b_fs, self.b_gain, self.b_garder_seul, self.b_inverser, self.b_copier):
            b.setEnabled(bool(sel))
        for c, v in ((self.s_debut, sel[0] if sel else 0.0), (self.s_fin, sel[1] if sel else 0.0)):
            c.blockSignals(True)
            c.setValue(v)
            c.blockSignals(False)

    def _defiler(self, val):
        lg = self.onde.v1 - self.onde.v0
        self.onde.v0 = val / 100.0
        self.onde.v1 = self.onde.v0 + lg
        self.onde.update()

    # ---------------------------------------------------------------- rendu et écoute
    def _tache(self, f, fin):
        from .taches import Tache
        t = Tache(f, _("Atelier son"))
        self.taches.append(t)

        def fini(r, e):
            if e:
                self.etat.setText(_("Echec : {e}", e=str(e)[-300:]))
                return
            fin(r)
        t.fini.connect(fini)
        t.start()
        return t

    def _rendu_essai(self, ensuite):
        """Le rendu pour l'écoute, refait seulement si les retouches ont changé."""
        if self.rendu_essai and self._version_essai == self._version and os.path.exists(self.rendu_essai):
            ensuite(self.rendu_essai)
            return
        sortie = os.path.join(tempfile.mkdtemp(prefix="atelier-son-"), "essai.wav")
        version = self._version
        self.etat.setText(_("Préparation du résultat…"))

        def fait(r):
            self.rendu_essai, self._version_essai = r, version
            self.etat.setText("")
            ensuite(r)
        self._tache(lambda t: S.rendre(self.source, self.retouches, sortie, garder_liste=False,
                                       progression=lambda f: t.avancer(f)), fait)

    def ecouter(self, resultat):
        if resultat:
            self._rendu_essai(lambda f: self._jouer(f, 0.0, suivre=False))
        else:
            sel = self.onde.sel
            self._jouer(self.source, sel[0] if sel else (self.onde.tete or 0.0), suivre=True, fin=sel[1] if sel else None)

    def _jouer(self, fichier, debut, suivre, fin=None):
        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        except ImportError:
            self.etat.setText(_("La lecture du son n'est pas disponible sur ce poste."))
            return
        self.arreter()
        if self.lecteur is None:
            self.lecteur, self._sortie = QMediaPlayer(self), QAudioOutput(self)
            self.lecteur.setAudioOutput(self._sortie)
        self._fichier_joue, self._suivre, self._fin = fichier, suivre, fin
        if fichier not in self._niveaux:
            try:
                self._niveaux[fichier] = S.niveaux(fichier)
            except Exception:      # noqa: BLE001
                self._niveaux[fichier] = []
        self.lecteur.setSource(QUrl.fromLocalFile(fichier))
        self.lecteur.setPosition(int(debut * 1000))
        self.lecteur.play()
        self._minuteur.start()

    def _suivre_lecture(self):
        if self.lecteur is None:
            return
        t = self.lecteur.position() / 1000.0
        niv = self._niveaux.get(self._fichier_joue) or []
        k = int(t / 0.05)
        self.vu.setValue(int(niv[k]) if 0 <= k < len(niv) else -60)
        if self._suivre:
            self.onde.tete = t
            self.onde.update()
        if self._fin is not None and t >= self._fin:
            self.arreter()

    def arreter(self):
        if self.lecteur is not None:
            self.lecteur.stop()
        self._minuteur.stop()
        self.vu.setValue(-60)

    def garder(self):
        if not self.retouches:
            self.reject()
            return
        sortie = S.nom_rendu(self.source, self.dossier_sortie)
        if not os.access(os.path.dirname(sortie) or ".", os.W_OK):
            from .creations import dossier
            sortie = S.nom_rendu(self.source, dossier())
        self.etat.setText(_("Enregistrement du son retouché…"))
        self.b_garder.setEnabled(False)

        def fait(r):
            self.resultat = r
            if self.hote.garder:
                self.hote.garder(r)
            self.accept()
        self._tache(lambda t: S.rendre(self.source, self.retouches, sortie, progression=lambda f: t.avancer(f)), fait)

    def done(self, r):
        self.arreter()
        for t in self.taches:
            if t.isRunning():
                t.wait(5000)
        super().done(r)


class DialogueSpectre(QDialog):
    """1.4.129 (Philippe, 14/12 : spectrogramme, tracé du spectre, filtre spectral) : les fréquences du son au fil du temps,
    celles qui dépassent, et un clic pour en atténuer une. Rien n'est modifié tant qu'on n'a pas cliqué « Atténuer »."""
    attenuer = Signal(float)

    def __init__(self, parent, source, passage=None):
        super().__init__(parent)
        from PySide6.QtGui import QImage, QPixmap
        self.setWindowTitle(_("Spectre du son"))
        a, b = passage or (None, None)
        v = QVBoxLayout(self)
        quoi = _("du passage choisi") if passage else _("de tout le son")
        lb = QLabel(_("En haut : les fréquences {q} au fil du temps (graves en bas, aigus en haut ; plus c'est clair, plus c'est "
                      "fort). Un trait horizontal net est un sifflement ou un bourdonnement. Un clic sur l'image choisit sa "
                      "fréquence.", q=quoi))
        lb.setWordWrap(True)
        v.addWidget(lb)
        self.H, self.L = 260, 760
        img = S.spectrogramme(source, self.L, self.H, a, b)
        self.image = QLabel()
        self.image.setPixmap(QPixmap.fromImage(QImage(img.tobytes(), self.L, self.H, 3 * self.L, QImage.Format_RGB888).copy()))
        self.image.setCursor(Qt.CrossCursor)
        self.image.mousePressEvent = lambda e: self.choisir(S.frequence_a(e.position().y(), self.H))
        v.addWidget(self.image)
        lb = QLabel(_("En bas : la répartition des fréquences (de 40 Hz à gauche à 12 000 Hz à droite). Les pointes rouges "
                      "dépassent nettement leurs voisines."))
        lb.setWordWrap(True)
        v.addWidget(lb)
        self.freqs, self.db = S.spectre(source, a, b)
        self.pics = S.pics_spectre(self.freqs, self.db)
        self.courbe = QLabel()
        self.courbe.setPixmap(self._dessin())
        v.addWidget(self.courbe)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Fréquence choisie")))
        from PySide6.QtWidgets import QSpinBox
        self.freq = QSpinBox()
        self.freq.setRange(20, 20000)
        self.freq.setSuffix(" Hz")
        self.freq.setValue(int(round(self.pics[0][0])) if self.pics else 1000)
        h.addWidget(self.freq)
        for f, _e in self.pics:
            bp = QPushButton(_("{f} Hz", f=int(round(f))))
            bp.setToolTip(_("Fréquence qui dépasse : la choisir"))
            bp.clicked.connect(lambda _c=False, f=f: self.choisir(f))
            h.addWidget(bp)
        h.addStretch(1)
        v.addLayout(h)
        self.etat = QLabel(_("Fréquences qui dépassent : {l}.", l=", ".join(f"{int(round(f))} Hz" for f, _e in self.pics))
                           if self.pics else _("Aucune fréquence ne dépasse nettement : rien à atténuer."))
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        hb = QHBoxLayout()
        hb.addStretch(1)
        bf = QPushButton(_("Fermer"))
        bf.clicked.connect(self.reject)
        self.b_attenuer = QPushButton(_("Atténuer cette fréquence"))
        self.b_attenuer.setToolTip(_("Ajoute la retouche « Atténuer une fréquence précise » sur le passage choisi (ou tout le "
                                     "son) ; elle se retire dans la liste des retouches"))
        self.b_attenuer.setDefault(True)
        self.b_attenuer.clicked.connect(self._attenuer)
        hb.addWidget(bf)
        hb.addWidget(self.b_attenuer)
        v.addLayout(hb)

    def _dessin(self):
        import math
        from PySide6.QtGui import QPixmap
        L, H = self.L, 150
        px = QPixmap(L, H)
        px.fill(QColor("#16181d"))
        p = QPainter(px)
        p.setRenderHint(QPainter.Antialiasing)
        fx = lambda f: (math.log(max(40.0, f) / 40.0) / math.log(12000 / 40.0)) * (L - 1)      # noqa: E731
        haut, bas = float(self.db.max()) + 3, float(self.db.max()) - 75
        fy = lambda d: (haut - max(bas, d)) / (haut - bas) * (H - 16)                          # noqa: E731
        p.setPen(QPen(QColor("#3a3f4a"), 1))
        for f in (100, 1000, 10000):
            p.drawLine(int(fx(f)), 0, int(fx(f)), H)
            p.drawText(int(fx(f)) + 3, H - 3, f"{f} Hz")
        p.setPen(QPen(QColor("#8fd0ff"), 1.4))
        pts = [QPointF(fx(f), fy(d)) for f, d in zip(self.freqs, self.db) if 40 <= f <= 12000]
        p.drawPolyline(QPolygonF(pts))
        p.setPen(QPen(QColor("#ff5a4f"), 2))
        for f, _e in self.pics:
            if f <= 12000:
                p.drawLine(int(fx(f)), 0, int(fx(f)), 14)
        p.end()
        return px

    def choisir(self, f):
        self.freq.setValue(int(round(f)))
        self.etat.setText(_("Fréquence choisie : {f} Hz. « Atténuer cette fréquence » l'ajoute aux retouches.", f=int(round(f))))

    def _attenuer(self):
        self.attenuer.emit(float(self.freq.value()))
        self.accept()
