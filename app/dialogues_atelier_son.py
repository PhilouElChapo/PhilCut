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
from PySide6.QtWidgets import (QDialog, QDoubleSpinBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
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
        self.v0, self.v1 = 0.0, 1.0
        self.sel = None                  # (a, b)
        self.retouches = []
        self.tete = None
        self.mode_courbe = False
        self.points = []                 # [(t, dB)]
        self._glisse, self._point = None, None

    def charger(self, pics, duree):
        self.pics, self.duree = pics, max(0.01, duree)
        self.v0, self.v1 = 0.0, self.duree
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
        if n:
            p.setPen(QPen(QColor("#5ad1ff"), 1))
            for x in range(w):
                t = self.t_de(x)
                i = min(n - 1, int(t / self.duree * n))
                lo, hi = self.pics[i]
                g = self._gain(t)
                p.drawLine(QPointF(x, mid - hi * g * mid * 0.95), QPointF(x, mid - lo * g * mid * 0.95))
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
            self._glisse = self.t_de(pos.x())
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
            t = self.t_de(pos.x())
            self.sel = (min(self._glisse, t), max(self._glisse, t))
            self.update()
            self.selection_changee.emit()

    def mouseReleaseEvent(self, _e):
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
        self.b_courbe = QPushButton(_("Courbe de volume (points)"))
        self.b_courbe.setCheckable(True)
        self.b_courbe.setToolTip(_("Clic sur l'onde : un point ; glisser : le déplacer ; clic droit : le retirer"))
        self.b_courbe.toggled.connect(self._mode_courbe)
        gl.addWidget(self.b_courbe, 3, 0, 1, 2)
        vr.addWidget(gp)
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
        gt_l.addWidget(geq, 5, 0, 1, 4)
        self.b_norm = QPushButton(_("Normaliser (crête à -1 dB)"))
        self.b_norm.clicked.connect(self.normaliser)
        gt_l.addWidget(self.b_norm, 6, 0, 1, 4)
        vr.addWidget(gt)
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
        self._reprendre_reglages()
        for w in (self.f_debut, self.f_fin, self.vitesse, self.hauteur, self.seuil, self.ratio):
            w.editingFinished.connect(self._reglages_changes)
        for w in [self.bruit, self.pan] + self.eq:
            w.sliderReleased.connect(self._reglages_changes)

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
        except Exception:      # noqa: BLE001 : un son illisible : la fenêtre le dit
            pics = []
            self.etat.setText(_("Ce fichier ne se lit pas comme un son."))
        self.onde.charger(pics, self.duree)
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
            r = S.ajouter(r, "compresseur", seuil=self.seuil.value(), ratio=self.ratio.value())
        gains = [c.value() for c in self.eq]
        if any(gains):
            r = S.ajouter(r, "egaliseur", gains=gains)
        if r != self.retouches:
            self._changer(r)

    def normaliser(self):
        self.etat.setText(_("Mesure du niveau…"))
        self._tache(lambda t: S.normaliser(self.retouches, self.source, -1.0),
                    lambda r: (self._changer(r), self.etat.setText(_("Normalisé : crête à -1 dB."))))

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
        for b in (self.b_couper, self.b_muet, self.b_fe, self.b_fs, self.b_gain):
            b.setEnabled(bool(sel))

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
