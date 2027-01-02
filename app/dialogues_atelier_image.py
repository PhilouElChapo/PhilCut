"""Atelier image (1.4.67) : la fenêtre, commune à PhilCut et PhilPic. Le logiciel passe un « hôte » qui reçoit le résultat.

1.4.69 (Philippe, 08/12 22h34) : zoom, « Revenir » et « Rétablir » toujours visibles (Ctrl+Z, Ctrl+Y), objets avec poignées
(taille, angle, supprimer), inclinaison 3D en perspective et nouvel angle par l'IA, « Détacher en objet », projecteurs
déplaçables (source et point visé) avec pipette, ajout depuis la bibliothèque, « Placer un élément de ma bibliothèque »."""
import math
import os
import re
import tempfile
import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QImage, QKeySequence, QPainter, QPainterPath, QPen, QPixmap, QShortcut, QTransform
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QGraphicsEllipseItem, QGraphicsItem,
                               QGraphicsLineItem, QGraphicsPathItem, QGraphicsPixmapItem, QGraphicsRectItem, QGraphicsScene,
                               QGraphicsSimpleTextItem, QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMenu,
                               QMessageBox, QPushButton, QRadioButton, QScrollArea, QSlider, QTabWidget, QVBoxLayout, QWidget)

from . import atelier_image as AI
from .langue import _
from .taches import Tache, texte_erreur


class Hote:
    garder = None            # garder(chemin_png)
    garder_video = None      # 1.4.129 : garder_video(chemin_mp4), la vidéo de l'éclaté
    titre = ""


# 1.4.73 : ambiances d'IC-Light (la phrase envoyée au moteur, en anglais, n'est pas traduite)
AMBIANCES_LUMIERE = ((_("Lumière naturelle douce"), "soft natural lighting"), (_("Soleil couchant, chaud"), "warm sunset light"),
                     (_("Soleil de midi"), "bright sunlight, hard shadows"), (_("Studio"), "studio lighting, softbox"),
                     (_("Fenêtre"), "light from a window"), (_("Nuit, clair de lune"), "moonlight, night, cold blue light"),
                     (_("Bougie, feu"), "candlelight, warm orange glow"), (_("Néon bleu et rose"), "neon light, blue and pink"),
                     (_("Ciel gris"), "overcast, diffuse grey light"))


def _qpix(img):
    import cv2
    rgba = cv2.cvtColor(img, cv2.COLOR_BGRA2RGBA)
    h, w = rgba.shape[:2]
    return QPixmap.fromImage(QImage(rgba.data, w, h, 4 * w, QImage.Format_RGBA8888).copy())


def _ici(item):
    """Une poignée ou un repère garde la même taille à l'écran, quel que soit le zoom."""
    item.setFlag(QGraphicsItem.ItemIgnoresTransformations, True)
    item.setZValue(30)
    return item


class Calque(QGraphicsPixmapItem):
    """Un objet ajouté ou détaché : il garde son image d'origine (ou son dessin SVG) ; position, taille, angle et inclinaison
    3D ne sont qu'une transformation, recalculée depuis l'original au moment de poser : rien ne se pixellise."""
    def __init__(self, img, chemin, dlg=None):
        super().__init__(_qpix(img))
        self.img, self.chemin, self.dlg = img, chemin, dlg
        self.k, self.rot, self.lacet, self.tangage, self.miroir = 1.0, 0.0, 0.0, 0.0, False
        self.opacite = 1.0                                   # 1.4.130 : opacité du calque (0 à 1)
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemSendsGeometryChanges)
        self.setTransformationMode(Qt.SmoothTransformation)
        self.setCursor(Qt.OpenHandCursor)
        self.setToolTip(_("Glisser : placer · coins : taille · rond : angle · ✕ ou Suppr : retirer · molette : taille"))
        self.appliquer()

    def appliquer(self):
        h, w = self.img.shape[:2]
        t = QTransform()
        t.rotate(self.rot)
        t.rotate(self.lacet, Qt.YAxis)
        t.rotate(self.tangage, Qt.XAxis)
        t.scale(-self.k if self.miroir else self.k, self.k)
        t.translate(-w / 2, -h / 2)
        self.setTransform(t)
        self.setOpacity(self.opacite)
        if self.dlg is not None:
            self.dlg.maj_poignees()

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged and self.dlg is not None:
            self.dlg.maj_poignees()
        return super().itemChange(change, value)

    def wheelEvent(self, e):
        d = e.delta()
        if e.modifiers() & Qt.ShiftModifier or e.orientation() == Qt.Horizontal:      # Maj + molette (devient horizontale sous Windows)
            self.rot += 5 if d > 0 else -5
        else:
            self.k = max(0.03, min(12.0, self.k * (1.08 if d > 0 else 1 / 1.08)))
        self.appliquer()
        e.accept()

    def centre(self):
        return self.pos()

    def quad(self):
        """Les 4 coins (haut-gauche, haut-droit, bas-droit, bas-gauche) en pixels de l'image."""
        h, w = self.img.shape[:2]
        return [(p.x(), p.y()) for p in (self.mapToScene(QPointF(0, 0)), self.mapToScene(QPointF(w, 0)),
                                         self.mapToScene(QPointF(w, h)), self.mapToScene(QPointF(0, h)))]

    def pour_poser(self):
        """(image, quad) : un SVG est recalculé à sa taille finale ; une image garde son original."""
        q = self.quad()
        src = self.img
        if self.chemin.lower().endswith(".svg"):
            larg = max(math.dist(q[0], q[1]), math.dist(q[3], q[2]), 8)
            src = AI.lire(self.chemin, largeur_svg=int(larg))
        if self.miroir:
            src = src[:, ::-1].copy()
            q = [q[1], q[0], q[3], q[2]]
        if self.opacite < 0.995:                             # 1.4.130 : l'objet se fond dans l'image
            src = src.copy()
            src[:, :, 3] = (src[:, :, 3].astype("float32") * max(0.0, self.opacite)).astype("uint8")
        return src, q


class Projecteur:
    """Un projecteur : la source (l'icône) et le point visé, déplaçables à la souris, reliés par le faisceau."""
    def __init__(self, scene, source, cible, couleur="#ffd9a0", force=0.6, largeur=0.35):
        self.couleur, self.force, self.largeur = couleur, force, largeur
        self.trait = QGraphicsLineItem()
        self.trait.setPen(QPen(QColor(255, 220, 80, 200), 0, Qt.DashLine))
        self.trait.setZValue(29)
        self.source = _ici(QGraphicsEllipseItem(-11, -11, 22, 22))
        self.cible = _ici(QGraphicsEllipseItem(-9, -9, 18, 18))
        for it, tip in ((self.source, _("Projecteur : glissez-le là d'où vient la lumière")),
                        (self.cible, _("Point visé : glissez-le là où la lumière tombe"))):
            it.setFlags(it.flags() | QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable)
            it.setCursor(Qt.SizeAllCursor)
            it.setToolTip(tip)
            it.setData(0, self)
        self.cible.setPen(QPen(QColor(255, 255, 255), 2, Qt.DashLine))
        self.icone = QGraphicsSimpleTextItem("☀", self.source)
        self.icone.setPos(-7, -10)
        for it in (self.trait, self.source, self.cible):
            scene.addItem(it)
        self.source.setPos(*source)
        self.cible.setPos(*cible)
        self.peindre()

    def peindre(self, choisi=False):
        c = QColor(self.couleur)
        self.source.setBrush(QBrush(c))
        self.source.setPen(QPen(QColor(255, 255, 255) if choisi else QColor(40, 40, 40), 3 if choisi else 1.5))
        self.cible.setBrush(QBrush(QColor(c.red(), c.green(), c.blue(), 90)))
        self.maj()

    def maj(self):
        self.trait.setLine(self.source.pos().x(), self.source.pos().y(), self.cible.pos().x(), self.cible.pos().y())

    def donnees(self):
        return {"source": (self.source.pos().x(), self.source.pos().y()), "cible": (self.cible.pos().x(), self.cible.pos().y()),
                "couleur": self.couleur, "force": self.force, "largeur": self.largeur}

    def retirer(self, scene):
        for it in (self.trait, self.source, self.cible):
            scene.removeItem(it)


class Toile(QGraphicsView):
    def __init__(self, dlg):
        super().__init__()
        self.dlg = dlg
        self.scene_ = QGraphicsScene(self)
        self.setScene(self.scene_)
        self.setRenderHint(QPainter.SmoothPixmapTransform)
        self.setRenderHint(QPainter.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.fond = QGraphicsPixmapItem()
        self.voile = QGraphicsPixmapItem()
        self.voile.setZValue(5)
        self.trace = QGraphicsPathItem()
        self.trace.setZValue(20)
        self.trace.setPen(QPen(QColor(255, 220, 0), 0, Qt.DashLine))
        self.scene_.addItem(self.fond)
        self.scene_.addItem(self.voile)
        self.scene_.addItem(self.trace)
        from .avant_apres import Comparaison
        self.compare = Comparaison()                # 1.4.75 : avant / après
        self.compare.hide()
        self.scene_.addItem(self.compare)
        self._compare_glisse = False
        self.masque = None
        self._peint = False
        self._lasso = None
        self._poignee = None
        self._glisse = None
        self.ajuste = True

    def drawBackground(self, p, rect):
        """1.4.185 (Philippe, 22/12 23h24 : « zone rouge faite, comment enlever le décor, rien ne se passe ») : le vrai damier sous
        l'image. Les messages en parlaient, mais il n'était pas dessiné : le fond retiré ne se voyait pas."""
        super().drawBackground(p, rect)
        r = self.scene_.sceneRect().intersected(rect)
        if r.isEmpty():
            return
        if not hasattr(self, "_damier"):
            pm = QPixmap(20, 20)
            pm.fill(QColor(235, 235, 235))
            q = QPainter(pm)
            q.fillRect(0, 0, 10, 10, QColor(190, 190, 190))
            q.fillRect(10, 10, 10, 10, QColor(190, 190, 190))
            q.end()
            self._damier = QBrush(pm)
        k = self.facteur() or 1.0                             # des carreaux de même taille à l'écran, quel que soit le zoom
        self._damier.setTransform(QTransform().scale(1 / k, 1 / k))
        p.fillRect(r, self._damier)

    # ---------------------------------------------------------------- zoom
    def charger(self, img):
        self.fond.setPixmap(_qpix(img))
        h, w = img.shape[:2]
        self.masque = QImage(w, h, QImage.Format_Grayscale8)
        self.masque.fill(0)
        self._maj_voile()
        self.scene_.setSceneRect(QRectF(0, 0, w, h))
        self.ajuster()

    def ajuster(self):
        self.ajuste = True
        self.fitInView(self.scene_.sceneRect(), Qt.KeepAspectRatio)

    def zoomer(self, f):
        self.ajuste = False
        self.scale(f, f)

    def facteur(self):
        return self.transform().m11()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.ajuste:
            self.ajuster()

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:                 # Ctrl + molette : zoom, sous la souris
            self.zoomer(1.15 if e.angleDelta().y() > 0 else 1 / 1.15)
            e.accept()
            return
        super().wheelEvent(e)

    # ---------------------------------------------------------------- masque
    def _maj_voile(self):
        v = QImage(self.masque.size(), QImage.Format_ARGB32)
        v.fill(QColor(0, 0, 0, 0))
        p = QPainter(v)
        rouge = QImage(self.masque.size(), QImage.Format_ARGB32)
        rouge.fill(QColor(255, 40, 40, 150))
        rouge.setAlphaChannel(self.masque)
        p.drawImage(0, 0, rouge)
        p.end()
        self.voile.setPixmap(QPixmap.fromImage(v))

    def masque_np(self):
        import numpy as np
        m = self.masque.convertToFormat(QImage.Format_Grayscale8)
        w, h, bpl = m.width(), m.height(), m.bytesPerLine()
        return np.frombuffer(bytes(m.constBits())[: bpl * h], dtype=np.uint8).reshape(h, bpl)[:, :w].copy()

    def poser_masque(self, m):
        import numpy as np
        m = np.ascontiguousarray(m.astype(np.uint8))
        h, w = m.shape
        self.masque = QImage(m.data, w, h, w, QImage.Format_Grayscale8).copy()
        self._maj_voile()

    def ajouter_masque(self, m, retirer=False):
        import numpy as np
        cour = self.masque_np()
        self.poser_masque(np.where(m > 127, 0 if retirer else 255, cour))

    def vider_masque(self):
        self.masque.fill(0)
        self._maj_voile()

    def _peindre(self, pos, efface):
        p = QPainter(self.masque)
        r = self.dlg.taille.value()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0) if efface else QColor(255, 255, 255))
        if self._dernier is not None:
            p.setPen(QPen(QColor(0, 0, 0) if efface else QColor(255, 255, 255), 2 * r, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(self._dernier, pos)
        else:
            p.drawEllipse(pos, r, r)
        p.end()
        self._dernier = pos
        self._maj_voile()

    def fermer_lasso(self, chemin, efface):
        chemin.closeSubpath()
        p = QPainter(self.masque)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0) if efface else QColor(255, 255, 255))
        p.drawPath(chemin)
        p.end()
        self._maj_voile()

    # ---------------------------------------------------------------- souris
    def mousePressEvent(self, e):
        pos = self.mapToScene(e.position().toPoint())
        if e.button() == Qt.MiddleButton:                      # clic du milieu : se déplacer dans l'image zoomée
            self._glisse = e.position().toPoint()
            self.setCursor(Qt.ClosedHandCursor)
            return
        if self.compare.isVisible() and e.button() == Qt.LeftButton:     # avant / après : la barre suit la souris
            if self.compare.mode == "bascule":
                self.compare.basculer()
            else:
                self._compare_glisse = True
                self.compare.glisser(pos)
            return
        it = self.itemAt(e.position().toPoint())
        role = it.data(1) if it is not None else None
        if role in ("coin", "angle", "suppr"):
            self.dlg.poignee_saisie(role, it, pos)
            self._poignee = role
            return
        o = self.dlg.outil()
        if o == "pipette":
            self.dlg.pipette(pos.x(), pos.y())
            return
        if o == "pinceau":
            self._peint, self._dernier = True, None
            self._efface = e.button() == Qt.RightButton
            self.dlg.trait_commence(_("Gomme") if self._efface else _("Pinceau"))
            self._peindre(pos, self._efface)
            return
        if o == "lasso":
            self._lasso = QPainterPath(pos)
            self._efface = e.button() == Qt.RightButton
            self.trace.setPath(self._lasso)
            return
        if o == "clic":
            self.dlg.choisir_objet(pos.x(), pos.y(), e.button() == Qt.RightButton)
            return
        if o in ("plume", "couleur", "fluidite", "epingles", "plan"):      # 1.4.133
            self._outil_actif = o
            self.dlg.outil_presse(o, pos, e.button() == Qt.RightButton)
            return
        super().mousePressEvent(e)
        self.dlg.selection_changee()

    def mouseMoveEvent(self, e):
        if self._glisse is not None:
            d = e.position().toPoint() - self._glisse
            self._glisse = e.position().toPoint()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - d.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - d.y())
            return
        pos = self.mapToScene(e.position().toPoint())
        if self._compare_glisse:
            self.compare.glisser(pos)
            return
        if self._poignee:
            self.dlg.poignee_tiree(self._poignee, pos)
            return
        if self._peint:
            self._peindre(pos, self._efface)
            return
        if self._lasso is not None:
            self._lasso.lineTo(pos)
            self.trace.setPath(self._lasso)
            return
        if getattr(self, "_outil_actif", None):
            self.dlg.outil_tire(self._outil_actif, pos)
            return
        super().mouseMoveEvent(e)
        self.dlg.projecteurs_bougent()

    def mouseReleaseEvent(self, e):
        if self._glisse is not None:
            self._glisse = None
            self.unsetCursor()
            return
        if self._compare_glisse:
            self._compare_glisse = False
            return
        if self._poignee:
            self._poignee = None
            return
        if self._peint:
            self._peint = False
            return
        if self._lasso is not None:
            ch, self._lasso = self._lasso, None
            self.trace.setPath(QPainterPath())
            if ch.elementCount() > 2:
                self.dlg.trait_commence(_("Lasso"))
                self.fermer_lasso(ch, self._efface)
            return
        if getattr(self, "_outil_actif", None):
            o, self._outil_actif = self._outil_actif, None
            self.dlg.outil_lache(o, self.mapToScene(e.position().toPoint()))
            return
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        o = self.dlg.outil()
        if o == "plume":
            self.dlg.outil_double_clic(o, self.mapToScene(e.position().toPoint()))
            return
        super().mouseDoubleClickEvent(e)
        self.dlg.projecteurs_bougent()


def _bouton_couleur(couleur):
    b = QPushButton(couleur)
    b.setStyleSheet(f"background:{couleur};color:#000;padding:3px 10px")
    return b


def wc_combos(dlg):
    return [dlg.moteur, dlg.c_angle, dlg.l_ou, dlg.c_elem, dlg.c_orient]


ANGLES = (("trois_quarts_gauche", _("Trois quarts vers la gauche")), ("trois_quarts_droite", _("Trois quarts vers la droite")),
          ("gauche", _("De profil, tourné vers la gauche")), ("droite", _("De profil, tourné vers la droite")),
          ("dos", _("De dos")), ("dessus", _("Vu un peu d'en haut")),
          ("tete3d", _("Choisir l'angle avec une tête 3D…")))


class DialogueAtelierImage(QDialog):
    def __init__(self, parent, chemin, hote=None, params=None, onglet=None, masque=None):
        super().__init__(parent)
        self.hote = hote or Hote()
        self.params = params or {}
        self.setWindowTitle(_("Atelier image") + (" — " + self.hote.titre if self.hote.titre else ""))
        from PySide6.QtGui import QGuiApplication
        ecran = QGuiApplication.primaryScreen().availableGeometry() if QGuiApplication.primaryScreen() else None
        self.resize(min(1280, ecran.width() - 40) if ecran else 1280, min(860, ecran.height() - 60) if ecran else 860)
        self.taches = []
        self.img = AI.lire(chemin)
        self.chemin_source = chemin                      # 1.4.143 : nom des copies exportées
        self.img0 = self.img
        self.historique, self.refaire = [], []
        self.calques, self.projecteurs = [], []
        self.poignees = []
        v = QVBoxLayout(self)
        aide = QLabel(_("Choisissez la zone (pinceau, lasso, ou un clic sur l'objet ; clic droit : retirer), puis un onglet. Les objets "
                        "ajoutés ou détachés se placent à la souris : coins pour la taille, rond pour l'angle, ✕ pour les retirer. "
                        "Ctrl + molette : zoom ; clic du milieu : se déplacer. Le fichier d'origine n'est jamais modifié."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        h = QHBoxLayout()
        gauche = QVBoxLayout()
        # 1.4.184 (Philippe, 22/12 : « manque la flèche pour annuler les actions et la liste des actions à annuler ») : en haut
        # à gauche, au-dessus de l'image
        ha = QHBoxLayout()
        self.b_annuler = QPushButton(_("↶ Annuler"))
        self.b_annuler.setToolTip(_("Revenir d'une étape (Ctrl+Z) : un trait de pinceau, un lasso, un effacement…"))
        self.b_annuler.clicked.connect(self.revenir)
        ha.addWidget(self.b_annuler)
        self.b_refaire = QPushButton(_("↷ Rétablir"))
        self.b_refaire.setToolTip("Ctrl+Y")
        self.b_refaire.clicked.connect(self.retablir)
        ha.addWidget(self.b_refaire)
        self.b_historique = QPushButton(_("Historique ▾"))
        self.b_historique.setToolTip(_("La liste des actions faites : cliquez-en une pour revenir juste avant"))
        self.b_historique.clicked.connect(self.menu_historique)
        ha.addWidget(self.b_historique)
        ha.addStretch(1)
        gauche.addLayout(ha)
        hz = QHBoxLayout()
        for lib, bulle, f_ in (("−", _("Dézoomer (Ctrl + molette)"), lambda: self.toile.zoomer(1 / 1.25)),
                               ("+", _("Zoomer (Ctrl + molette)"), lambda: self.toile.zoomer(1.25)),
                               (_("Ajuster"), _("Toute l'image dans la fenêtre"), lambda: self.toile.ajuster()),
                               ("1:1", _("Taille réelle : un pixel de l'image par pixel de l'écran"),
                                lambda: (self.toile.resetTransform(), setattr(self.toile, "ajuste", False)))):
            b = QPushButton(lib)
            b.setToolTip(bulle)
            b.clicked.connect(f_)
            b.setMaximumWidth(90)
            hz.addWidget(b)
        hz.addStretch(1)
        gauche.addLayout(hz)
        self.toile = Toile(self)
        gauche.addWidget(self.toile, 1)
        h.addLayout(gauche, 1)
        col = QVBoxLayout()
        g = QButtonGroup(self)
        self.outils = {}
        for k, lib, bulle in (("pinceau", _("Pinceau"), _("Peindre la zone (clic droit : gommer)")),
                              ("lasso", _("Lasso"), _("Entourer la zone à main levée (clic droit : retirer la zone entourée)")),
                              ("clic", _("Un clic sur l'objet"), _("L'objet sous le clic est choisi (clic droit : le retirer). SAM 2 "
                                                                  "le découpe précisément s'il est sur ce poste ; sinon un découpage "
                                                                  "approximatif")),
                              ("deplacer", _("Placer les objets et les projecteurs"), _("Glisser les objets ajoutés ou détachés, et les "
                                                                                       "projecteurs de lumière")),
                              ("pipette", _("Pipette (couleur de la lumière)"), _("Un clic dans l'image : sa couleur devient celle "
                                                                                 "du projecteur choisi")),
                              # 1.4.133 : outils des onglets « Déformer » et « Sélection »
                              ("plume", _("Plume"), _("Un clic par point le long du contour ; un clic sur le premier point ferme la "
                                                      "zone (onglet Sélection)")),
                              ("couleur", _("Par couleur"), _("Un clic choisit tout ce qui a cette couleur (clic droit : retirer)")),
                              ("fluidite", _("Fluidité"), _("Glisser pour pousser, gonfler, pincer ou tourner (onglet Déformer)")),
                              ("epingles", _("Epingles (marionnette)"), _("Un clic pose une épingle, glisser la déplace (onglet "
                                                                          "Déformer)")),
                              ("plan", _("Plan (perspective)"), _("Quatre clics aux coins d'une surface plate (onglet Déformer)"))):
            r = QRadioButton(lib)
            r.setToolTip(bulle)
            g.addButton(r)
            col.addWidget(r)
            self.outils[k] = r
        self.outils["pinceau"].setChecked(True)
        # 1.4.133 : quitter l'outil « Epingles » garde la déformation en cours
        self.outils["epingles"].toggled.connect(lambda on: None if on or not getattr(self, "epingles", None)
                                                else (self.appliquer_marionnette() if any(math.dist(d, a) > 0.5
                                                                                          for d, a in self.epingles)
                                                      else self.retirer_epingles()))
        self.r_pinceau, self.r_deplacer = self.outils["pinceau"], self.outils["deplacer"]
        self.taille = QSlider(Qt.Horizontal)
        self.taille.setRange(3, 120)
        self.taille.setValue(24)
        col.addWidget(QLabel(_("Taille du pinceau")))
        col.addWidget(self.taille)
        b_vider = QPushButton(_("Vider la zone choisie"))
        b_vider.clicked.connect(lambda: (self.trait_commence(_("Zone vidée")), self.toile.vider_masque()))
        col.addWidget(b_vider)
        # 1.4.184 (Philippe, 22/12 : « quand j'enlève la zone qui garde du fond, après aucune action pour retirer le fond ») :
        # l'inverse de « Garder seulement la zone » : ce qui est peint s'en va, ou revient de l'image d'origine
        # 1.4.185 : les deux gestes du détourage, toujours visibles sous le pinceau, et l'inversion entre les deux
        col.addWidget(QLabel("<b>" + _("Avec la zone rouge") + "</b>"))
        self.b_garder_zone = QPushButton(_("✂ Garder le rouge, enlever tout le reste"))
        self.b_garder_zone.setToolTip(_("Le décor devient transparent (damier) ; seul ce qui est en rouge reste"))
        self.b_garder_zone.setStyleSheet("font-weight:600")
        self.b_garder_zone.clicked.connect(self.garder_zone_seule)
        col.addWidget(self.b_garder_zone)
        self.b_inverser_zone = QPushButton(_("⇄ Inverser la zone (tout sauf le rouge)"))
        self.b_inverser_zone.setToolTip(_("Le personnage est en rouge ? Après l'inversion, c'est le décor : « Enlever la zone peinte » "
                                          "l'efface, « Effacer », « Lumière » ou « Réglages » n'agissent que sur lui (Ctrl+I)"))
        self.b_inverser_zone.clicked.connect(self.inverser_zone)
        QShortcut(QKeySequence("Ctrl+I"), self, activated=self.inverser_zone)
        col.addWidget(self.b_inverser_zone)
        hz_ = QHBoxLayout()
        self.b_enlever_zone = QPushButton(_("Enlever la zone peinte"))
        self.b_enlever_zone.setToolTip(_("Un bout de fond resté autour du sujet : peignez-le, puis cliquez ici"))
        self.b_enlever_zone.clicked.connect(self.enlever_zone)
        hz_.addWidget(self.b_enlever_zone)
        self.b_remettre_zone = QPushButton(_("Remettre la zone peinte"))
        self.b_remettre_zone.setToolTip(_("Un morceau du sujet parti avec le fond : peignez-le, il revient de l'image d'origine"))
        self.b_remettre_zone.clicked.connect(self.remettre_zone)
        hz_.addWidget(self.b_remettre_zone)
        col.addLayout(hz_)
        self.moteur = QComboBox()
        a_gemini = bool((self.params.get("clef_gemini") or "").strip())
        a_fal = bool((self.params.get("clef_fal") or "").strip())
        if a_gemini or a_fal:                                  # 1.4.95 : une zone retouchée, le reste intact
            self.moteur.addItem("Nano Banana 3", "nano3")
            self.moteur.setItemData(0, _("Google, décembre 2026 : retouche un seul objet sans toucher au reste ; fond transparent "
                                         "(clef fal, avec le vrai masque, ou clef Gemini)"), Qt.ToolTipRole)
        self.moteur.addItem("Gemini", "gemini")
        self.moteur.addItem("Grok", "grok")
        if not a_gemini and not a_fal and (self.params.get("clef_xai") or "").strip():
            self.moteur.setCurrentIndex(self.moteur.findData("grok"))
        hm = QHBoxLayout()
        hm.addWidget(QLabel(_("IA cloud")))
        hm.addWidget(self.moteur, 1)
        col.addLayout(hm)
        from .widgets import OngletsEnBoutons, en_flux
        self.onglets = OngletsEnBoutons()               # 1.4.82 : onglets jamais coupés (ils vont à la ligne)
        prix = f"{AI.PRIX_CLOUD:.2f}".replace(".", ",")
        # ---- effacer
        we = QWidget()
        ve = QVBoxLayout(we)
        b_el = QPushButton(_("Effacer sur ce poste (gratuit)"))
        b_el.setToolTip(_("LaMa s'il est sur ce poste (Préférences › IA locale), sinon OpenCV"))
        b_el.clicked.connect(self.effacer_local)
        ve.addWidget(b_el)
        b_ec = QPushButton(_("Effacer en cloud (environ {p} $)", p=prix))
        b_ec.clicked.connect(self.effacer_cloud)
        ve.addWidget(b_ec)
        # 1.4.77 : l'ombre et le reflet repérés sur ce poste, ajoutés à la zone (cases pour les garder ou non)
        b_ef = QPushButton(_("Chercher son ombre, son reflet et sa lumière (gratuit)"))
        b_ef.setToolTip(_("Après avoir choisi l'objet : l'ombre portée (nette) et le reflet (eau calme, vitre, sol brillant) sont "
                          "cherchés et ajoutés à la zone, en rouge. Une ombre très douce peut passer inaperçue : un clic dessus "
                          "avec « Un clic sur l'objet » l'ajoute"))
        b_ef.clicked.connect(self.chercher_effets)
        ve.addWidget(b_ef)
        he = QHBoxLayout()
        self.c_ombre, self.c_reflet = QCheckBox(_("Ombre trouvée")), QCheckBox(_("Reflet trouvé"))
        self.c_lumiere = QCheckBox(_("Lumière trouvée"))                  # 1.4.82 : le halo d'un objet lumineux
        for c_ in (self.c_ombre, self.c_reflet, self.c_lumiere):
            c_.hide()
            c_.toggled.connect(self._appliquer_effets)
            he.addWidget(c_)
        he.addStretch(1)
        ve.addLayout(he)
        self.avec_ombre = QCheckBox(_("Avec son ombre et son reflet (cloud)"))
        self.avec_ombre.setChecked(True)
        self.avec_ombre.setToolTip(_("L'IA cloud efface aussi l'ombre portée, le reflet (eau, vitre) et les traces de l'objet "
                                     "choisi ; inutile de les peindre"))
        ve.addWidget(self.avec_ombre)
        self.avec_lumiere = QCheckBox(_("Et la lumière qu'il émet (cloud)"))
        self.avec_lumiere.setChecked(True)
        self.avec_lumiere.setToolTip(_("Un objet lumineux (spot, lampe, écran, phare) : son halo, la tache de lumière qu'il pose sur "
                                       "le sol et les murs, ses rayons partent avec lui"))
        ve.addWidget(self.avec_lumiere)
        ve.addSpacing(6)                                   # 1.4.82 : reflets (vitre, lunettes, objet brillant, objectif)
        ve.addWidget(QLabel("<b>" + _("Reflets") + "</b>"))
        hr = QHBoxLayout()
        self.c_reflets = QComboBox()
        for k, lib in (("vitre", _("Sur une vitre")), ("lunettes", _("Sur des lunettes")),
                       ("brillant", _("Sur un verre ou un objet brillant")), ("flare", _("Reflet d'objectif (flare)"))):
            self.c_reflets.addItem(lib, k)
        hr.addWidget(self.c_reflets, 1)
        b_rf = QPushButton(_("Enlever (environ {p} $)", p=prix))
        b_rf.setToolTip(_("L'IA cloud enlève les reflets choisis ; avec une zone peinte, seulement dans cette zone"))
        b_rf.clicked.connect(self.enlever_reflets)
        hr.addWidget(b_rf)
        ve.addLayout(hr)
        ve.addSpacing(6)
        ve.addWidget(QLabel("<b>" + _("Par une phrase (IA générative)") + "</b>"))
        self.phrase = QLineEdit()
        self.phrase.setPlaceholderText(_("ex. : enlève les fils électriques et les oiseaux"))
        self.phrase.setToolTip(_("Ce qu'il faut enlever, ajouter ou changer. Avec une zone choisie, l'IA ne change que la zone ; sans "
                                 "zone, toute l'image."))
        ve.addWidget(self.phrase)
        self.c_recette = QComboBox()                       # 1.4.129 : ciel, vieille photo, colorisation, portrait, esquisse
        self.c_recette.addItem(_("Retouches toutes prêtes…"), "")
        for k, lib, _c in sorted(AI.RECETTES, key=lambda x: x[1].lower()):
            self.c_recette.addItem(lib, k)
        self.c_recette.setToolTip(_("Choisissez une retouche : elle s'écrit dans la case au-dessus, que vous pouvez compléter ; "
                                    "rien ne part avant « Retoucher en cloud »"))
        self.c_recette.activated.connect(lambda i: self.phrase.setText(self.c_recette.itemText(i)) if self.c_recette.itemData(i)
                                         else None)
        ve.addWidget(self.c_recette)
        b_var = QPushButton(_("Variantes proches de la dernière retouche (3, environ {p} $)…",
                                p=f"{3 * AI.PRIX_CLOUD:.2f}".replace(".", ",")))      # 1.4.133
        b_var.setToolTip(_("La même demande refaite trois fois : on choisit la meilleure, ou l'on garde l'actuelle"))
        b_var.clicked.connect(lambda: self.variantes_proches())
        self._b_variantes = b_var
        b_ph = QPushButton(_("Retoucher en cloud (environ {p} $)", p=prix))
        b_ph.clicked.connect(self.retoucher_phrase)
        ve.addWidget(b_ph)
        self.garder_reste = QCheckBox(_("Hors de la zone, garder l'image d'origine (rien d'autre ne change)"))
        self.garder_reste.setChecked(True)
        self.garder_reste.setToolTip(_("PhilCut recolle l'image d'origine autour de la zone, bords adoucis : seule la zone choisie "
                                       "change, quel que soit le modèle. Décochez si l'ombre ou le reflet autour doit changer aussi."))
        ve.addWidget(self.garder_reste)
        ve.addSpacing(6)                                   # 1.4.95 : la zone redessinée dans un style, seule
        ve.addWidget(QLabel("<b>" + _("Redessiner la zone dans un style") + "</b>"))
        hs = QHBoxLayout()
        self.c_style = QComboBox()
        for k, lib, _d in AI.STYLES:
            self.c_style.addItem(lib, k)
        self.c_style.setAccessibleName(_("Style du rendu"))
        hs.addWidget(self.c_style)
        self.style_libre = QLineEdit()
        self.style_libre.setAccessibleName(_("Précisions du style"))
        self.style_libre.setPlaceholderText(_("ex. : vu de profil, couleurs pastel"))
        hs.addWidget(self.style_libre, 1)
        ve.addLayout(hs)
        self.style_transparent = QCheckBox(_("Fond transparent"))
        self.style_transparent.setChecked(True)
        ve.addWidget(self.style_transparent)
        hf = QHBoxLayout()                                 # 1.4.133 : force du style
        hf.addWidget(QLabel(_("Force du style")))
        self.s_force_style = QSlider(Qt.Horizontal)
        self.s_force_style.setRange(10, 100)
        self.s_force_style.setValue(100)
        self.s_force_style.setToolTip(_("A gauche : une touche du style, le dessin et les couleurs d'origine presque gardés ; à "
                                        "droite : le style entier"))
        hf.addWidget(self.s_force_style, 1)
        ve.addLayout(hf)
        b_st = QPushButton(_("Redessiner (environ {p} $)", p=prix))
        b_st.setToolTip(_("La zone choisie (ou toute l'image) redessinée seule dans ce style ; elle arrive comme un objet à placer, "
                          "à enregistrer, ou à garder dans la bibliothèque si vous le voulez"))
        b_st.clicked.connect(self.styliser_zone)
        ve.addWidget(b_st)
        ve.addWidget(self._b_variantes)                  # 1.4.133
        # 1.4.127 (Philippe, 14/12) : la tête d'une personne en logo, de profil, fond transparent, en un seul passage
        b_tl = QPushButton(_("Tête en logo : profil, fond transparent (environ {p} $)…", p=prix))
        b_tl.setToolTip(_("Entourez un visage : il est redessiné seul dans le style choisi, tourné vers la droite, la gauche ou de "
                          "face, sur fond transparent ; puis « Garder dans ma bibliothèque (Logo) » pour le réutiliser"))
        b_tl.clicked.connect(lambda: self.tete_logo())
        ve.addWidget(b_tl)
        self.b_tete_biblio = QPushButton(_("Garder dans ma bibliothèque (Logo)…"))
        self.b_tete_biblio.clicked.connect(lambda: self.tete_vers_biblio())
        self.b_tete_biblio.hide()
        ve.addWidget(self.b_tete_biblio)
        ve.addSpacing(6)                                   # 1.4.85 : agrandir le cadre, les bords inventés par l'IA
        ve.addWidget(QLabel("<b>" + _("Agrandir le cadre (l'IA invente les bords)") + "</b>"))
        hc = QHBoxLayout()
        self.c_cadre = QComboBox()
        self.c_cadre.addItem(_("Même format, plus large de partout"), None)
        for nom, r in AI.CADRES:
            self.c_cadre.addItem(_("Au format {f}", f=nom), r)
        self.c_cadre.setToolTip(_("Une photo verticale devient horizontale (16:9), ou l'inverse : l'IA peint ce qui manque sur les "
                                  "côtés, la photo d'origine reste intacte au milieu"))
        hc.addWidget(self.c_cadre, 1)
        self.c_marge = QComboBox()
        for lib, m in ((_("Sans marge en plus"), 0.0), (_("+ 10 % autour"), 0.10), (_("+ 25 % autour"), 0.25), (_("+ 50 % autour"), 0.50)):
            self.c_marge.addItem(lib, m)
        self.c_marge.setCurrentIndex(2)
        hc.addWidget(self.c_marge, 1)
        ve.addLayout(hc)
        hc2 = QHBoxLayout()
        self.c_ancre = QComboBox()
        for lib, a in ((_("Photo au milieu"), (0.5, 0.5)), (_("Photo à gauche (invente à droite)"), (0.0, 0.5)),
                       (_("Photo à droite (invente à gauche)"), (1.0, 0.5)), (_("Photo en haut (invente en bas)"), (0.5, 0.0)),
                       (_("Photo en bas (invente en haut)"), (0.5, 1.0))):
            self.c_ancre.addItem(lib, a)
        hc2.addWidget(self.c_ancre, 1)
        b_cd = QPushButton(_("Agrandir (environ {p} $)", p=prix))
        b_cd.setToolTip(_("L'IA cloud choisie en haut peint les bords ; la phrase ci-dessus, si elle est remplie, dit quoi y mettre "
                          "(ex. : un ciel bleu, la suite de la plage) ; prix demandé avant l'envoi"))
        b_cd.clicked.connect(self.agrandir_cadre)
        hc2.addWidget(b_cd)
        ve.addLayout(hc2)
        ve.addSpacing(6)                                   # 1.4.77 : distractions repérées par le cloud, effacées ici
        ve.addWidget(QLabel("<b>" + _("Distractions") + "</b>"))
        b_rep = QPushButton(_("Repérer les distractions (cloud, environ {p} $)", p=f"{AI.PRIX_REPERAGE:.2f}".replace(".", ",")))
        b_rep.setToolTip(_("L'IA cloud liste ce qui encombre la photo (passants, voitures, poubelles, panneaux, fils, cônes, "
                           "taches…), jamais le sujet principal. Chaque trouvaille est entourée ; vous cochez ce qui part"))
        b_rep.clicked.connect(self.reperer)
        ve.addWidget(b_rep)
        self.l_distr = QListWidget()
        self.l_distr.setMaximumHeight(150)
        self.l_distr.itemChanged.connect(lambda _it: self._maj_cadres())
        self.l_distr.hide()
        ve.addWidget(self.l_distr)
        self.b_eff_distr = QPushButton(_("Effacer les distractions cochées"))
        self.b_eff_distr.setToolTip(_("Sur ce poste et gratuit (SAM 2 + LaMa) ; les fils et câbles cochés partent en cloud"))
        self.b_eff_distr.clicked.connect(self.effacer_distractions)
        self.b_eff_distr.hide()
        ve.addWidget(self.b_eff_distr)
        self.distractions, self.cadres = [], []
        ve.addSpacing(6)                                   # 1.4.75 : débruiter (SCUNet sur ce poste)
        ve.addWidget(QLabel("<b>" + _("Débruiter, déflouter (sur ce poste, gratuit)") + "</b>"))
        hd = QHBoxLayout()
        hd.addWidget(QLabel(_("Force")))
        self.s_debruit = QSlider(Qt.Horizontal)
        self.s_debruit.setRange(10, 100)
        self.s_debruit.setValue(80)
        self.s_debruit.setToolTip(_("A 100 %, tout le bruit retiré ; moins, un peu de grain naturel gardé"))
        hd.addWidget(self.s_debruit, 1)
        b_db = QPushButton(_("Débruiter"))
        b_db.setToolTip(_("Grain et bruit réduits (photo de nuit, JPEG compressé). Avec une zone choisie, seulement la zone ; "
                          "sinon toute l'image. SCUNet s'il est sur ce poste (Préférences › IA locale), sinon OpenCV"))
        b_db.clicked.connect(self.debruiter)
        hd.addWidget(b_db)
        b_df = QPushButton(_("Déflouter"))                  # 1.4.82 : flou de bougé ou de mise au point
        b_df.setToolTip(_("Flou de bougé ou de mise au point réduit. Avec une zone choisie, seulement la zone ; sinon toute "
                          "l'image. NAFNet s'il est sur ce poste (Préférences › IA locale), sinon OpenCV (plus modeste)"))
        b_df.clicked.connect(self.deflouter)
        self._b_poussieres = QPushButton(_("Poussières et rayures"))          # 1.4.133
        self._b_poussieres.setToolTip(_("Petites taches et rayures fines (photo scannée, vieux tirage) repérées et bouchées, sur ce "
                                        "poste et gratuitement. « Force » : plus haut, plus de défauts trouvés. Avec une zone, "
                                        "seulement la zone"))
        self._b_poussieres.clicked.connect(self.enlever_poussieres)
        hd.addWidget(b_df)
        ve.addLayout(hd)
        ve.addWidget(self._b_poussieres)
        b_dfc = QPushButton(_("Déflouter en cloud (environ {p} $)", p=prix))     # 1.4.84 : plus net que NAFNet, payant
        b_dfc.setToolTip(_("L'IA cloud choisie en haut (Gemini ou Grok) rend la photo nette : plus fort que sur ce poste, "
                           "surtout pour un gros bougé ou du texte. Avec une zone peinte, seulement cette zone ; prix demandé "
                           "avant l'envoi"))
        b_dfc.clicked.connect(self.deflouter_cloud)
        ve.addWidget(b_dfc)
        ve.addStretch(1)
        self.onglets.addTab(we, _("Effacer"))
        # ---- objets
        wa = QWidget()
        va = QVBoxLayout(wa)
        ha = QHBoxLayout()
        b_aj = QPushButton(_("Ajouter…"))
        ma = QMenu(b_aj)
        ma.addAction(_("Une image de ce poste (PNG détouré ou SVG)…"), self.ajouter)
        ma.addAction(_("De ma bibliothèque (personnage, objet, logo)…"), self.ajouter_biblio)
        ma.addAction(_("Créer par une phrase (Gemini ou Grok)…"), lambda: self.ajouter_par_phrase())
        b_aj.setMenu(ma)
        ha.addWidget(b_aj)
        b_det = QPushButton(_("Détacher en objet"))
        b_det.setToolTip(_("La zone choisie (une personne, un objet) devient un objet qu'on déplace, agrandit, tourne ; le trou derrière "
                           "se remplit"))
        b_det.clicked.connect(self.detacher)
        ha.addWidget(b_det)
        va.addLayout(ha)
        b_dup = QPushButton(_("Dupliquer la zone (tampon)"))            # 1.4.130 : le tampon de duplication, en objet
        b_dup.setToolTip(_("La zone choisie est copiée en objet, l'image ne change pas : glissez la copie sur un défaut pour le "
                           "cacher, ou ailleurs pour répéter un motif ; « Opacité » la fond dans l'image"))
        b_dup.clicked.connect(self.dupliquer_zone)
        va.addWidget(b_dup)
        ho = QHBoxLayout()
        ho.addWidget(QLabel(_("Opacité de l'objet choisi")))
        self.s_opacite = QSlider(Qt.Horizontal)
        self.s_opacite.setRange(5, 100)
        self.s_opacite.setValue(100)
        self.s_opacite.setToolTip(_("A 100 %, l'objet cache ce qui est dessous ; moins, il le laisse voir (superposer sans écraser)"))
        self.s_opacite.valueChanged.connect(self.regler_opacite)
        ho.addWidget(self.s_opacite, 1)
        va.addLayout(ho)
        # 1.4.102 (Philippe, 11/12 22h11 : l'objet de départ « aurait dû être effacé alors que c'est comme flouté » ; « objet
        # effacé par IA pour reconstituer […] est le mieux ») : le trou laissé par l'objet détaché, refait par l'IA cloud
        self.b_reconstituer = QPushButton(_("Reconstituer le fond derrière l'objet (IA cloud, environ {p} $)",
                                            p=f"{AI.PRIX_CLOUD:.2f}".replace(".", ",")))
        self.b_reconstituer.setToolTip(_("Sur ce poste, le trou est rempli en flou ; l'IA cloud redessine vraiment ce qu'il y avait "
                                         "derrière (décor, personnes), le reste de l'image intact. Les objets posés ne bougent pas."))
        self.b_reconstituer.clicked.connect(self.reconstituer_fond)
        self.b_reconstituer.setEnabled(False)
        va.addWidget(self.b_reconstituer)
        self._trou = None
        va.addWidget(QLabel(_("Incliner (perspective 3D)")))
        self.s_lacet, self.s_tangage = QSlider(Qt.Horizontal), QSlider(Qt.Horizontal)
        for sl, lib in ((self.s_lacet, _("Gauche / droite")), (self.s_tangage, _("Avant / arrière"))):
            sl.setRange(-70, 70)
            sl.setValue(0)
            hl_ = QHBoxLayout()
            hl_.addWidget(QLabel(lib))
            hl_.addWidget(sl, 1)
            va.addLayout(hl_)
        self.s_lacet.valueChanged.connect(lambda x: self._regler_calque(lacet=x))
        self.s_tangage.valueChanged.connect(lambda x: self._regler_calque(tangage=x))
        hb2 = QHBoxLayout()
        b_mir = QPushButton(_("Retourner"))
        b_mir.setToolTip(_("Miroir gauche / droite"))
        b_mir.clicked.connect(lambda: self._regler_calque(miroir=None))
        hb2.addWidget(b_mir)
        b_suppr = QPushButton(_("Retirer l'objet"))
        b_suppr.clicked.connect(self.retirer_calque_choisi)
        hb2.addWidget(b_suppr)
        va.addLayout(hb2)
        b_fus = QPushButton(_("Fusionner les objets dans l'image"))        # 1.4.75 : « calques : les fusionner, faire simple »
        b_fus.setToolTip(_("Les objets posés deviennent partie de l'image (une seule étape, « Revenir » pour les retrouver)"))
        b_fus.clicked.connect(self.fusionner)
        va.addWidget(b_fus)
        va.addWidget(QLabel(_("Le montrer d'un autre angle (IA cloud)")))
        hn = QHBoxLayout()
        self.c_angle = QComboBox()
        for k, lib in ANGLES:
            self.c_angle.addItem(lib, k)
        hn.addWidget(self.c_angle, 1)
        b_ang = QPushButton(_("Redessiner (environ {p} $)", p=prix))
        b_ang.setToolTip(_("Une personne vue d'un autre angle doit être redessinée : l'IA garde son visage et ses vêtements"))
        b_ang.clicked.connect(self.nouvel_angle)
        hn.addWidget(b_ang)
        va.addLayout(hn)
        # 1.4.82 : un vrai objet 3D qu'on tourne à la souris (comme « Rotate Object » de Photoshop)
        va.addWidget(QLabel("<b>" + _("Tourner en vraie 3D") + "</b>"))
        h3 = QHBoxLayout()
        from . import objet3d as O3
        self.c_3d = QComboBox()
        for k, m in O3.MODELES.items():
            self.c_3d.addItem(m["nom"], k)
        self.c_3d.addItem(_("Ce poste (TripoSR, gratuit, moins fin)"), "local")
        if O3.modele_local(self.params):
            self.c_3d.setCurrentIndex(self.c_3d.count() - 1)
        h3.addWidget(self.c_3d, 1)
        b_3d = QPushButton(_("Tourner en 3D…"))
        b_3d.setToolTip(_("L'objet choisi devient un objet 3D (IA cloud, prix demandé la première fois, ou sur ce poste "
                          "gratuitement), puis se tourne à la souris ; ensuite, le retourner ne coûte plus rien"))
        b_3d.clicked.connect(self.tourner_3d)
        h3.addWidget(b_3d)
        b_glb = QPushButton(_("Ouvrir un objet 3D (.glb)…"))
        b_glb.setToolTip(_("Un objet 3D que vous avez déjà (GLB) : il arrive dans l'image et se tourne de la même façon"))
        b_glb.clicked.connect(self.ouvrir_glb)
        h3.addWidget(b_glb)
        va.addLayout(h3)
        va.addWidget(QLabel("<b>" + _("Harmoniser avec le décor") + "</b>"))
        b_hi = QPushButton(_("Harmoniser (IC-Light, sur ce poste)"))
        b_hi.setToolTip(_("L'objet reprend la lumière du décor qui l'entoure (direction, couleur, reflets), avec une ombre de "
                          "contact. Gratuit ; carte NVIDIA conseillée"))
        b_hi.clicked.connect(self.harmoniser_ic)
        va.addWidget(b_hi)
        b_hl = QPushButton(_("Harmoniser vite (couleurs et ombre)"))
        b_hl.setToolTip(_("Accord des couleurs et ombre de contact, en un instant ; ne refait pas la lumière"))
        b_hl.clicked.connect(self.harmoniser_local)
        va.addWidget(b_hl)
        b_hc = QPushButton(_("En cloud : 3 variantes (environ {p} $)", p=f"{3 * AI.PRIX_CLOUD:.2f}".replace(".", ",")))
        b_hc.setToolTip(_("Harmoniser la lumière par l'IA cloud : 3 variantes au choix"))
        b_hc.clicked.connect(self.harmoniser_cloud)
        va.addWidget(b_hc)
        # 1.4.73 : IC-Light, sur ce poste (Philippe, 09/12 : « IC-Light, à faire et code maintenant »)
        va.addWidget(QLabel(_("Refaire sa lumière (IC-Light, sur ce poste, gratuit)")))
        hi = QHBoxLayout()
        self.ic_dir = QComboBox()
        from . import labo_local as LL
        for k, lib in LL.DIRECTIONS:
            self.ic_dir.addItem(lib, k)
        self.ic_dir.setToolTip(_("D'où vient la lumière"))
        hi.addWidget(self.ic_dir, 1)
        self.ic_amb = QComboBox()
        for lib, en in AMBIANCES_LUMIERE:
            self.ic_amb.addItem(lib, en)
        self.ic_amb.setToolTip(_("L'ambiance de la nouvelle lumière"))
        hi.addWidget(self.ic_amb, 1)
        va.addLayout(hi)
        self.ic_autre = QLineEdit()
        self.ic_autre.setPlaceholderText(_("Ou décrivez-la (en anglais de préférence), ex. : soft blue light from a window"))
        va.addWidget(self.ic_autre)
        b_ic = QPushButton(_("Refaire la lumière de l'objet"))
        b_ic.setToolTip(_("L'objet ajouté (ou choisi) est rééclairé ; son contour ne change pas. Plusieurs essais donnent des "
                          "résultats différents."))
        b_ic.clicked.connect(self.refaire_lumiere)
        va.addWidget(b_ic)
        self._groupe_eclate(va)                          # 1.4.129 : éclaté en couches
        va.addStretch(1)
        self.onglets.addTab(wa, _("Objets"))
        # ---- lumière
        wl = QWidget()
        vl = QVBoxLayout(wl)
        hp = QHBoxLayout()
        b_padd = QPushButton(_("+ Un projecteur"))
        b_padd.clicked.connect(self.ajouter_projecteur)
        hp.addWidget(b_padd)
        b_pdel = QPushButton(_("Retirer"))
        b_pdel.clicked.connect(self.retirer_projecteur)
        hp.addWidget(b_pdel)
        vl.addLayout(hp)
        self.l_proj = QListWidget()
        self.l_proj.setMaximumHeight(90)
        self.l_proj.currentRowChanged.connect(self._projecteur_choisi)
        vl.addWidget(self.l_proj)
        hc = QHBoxLayout()
        hc.addWidget(QLabel(_("Couleur")))
        self.b_couleur = _bouton_couleur("#ffd9a0")
        self.b_couleur.clicked.connect(self._choisir_couleur)
        hc.addWidget(self.b_couleur, 1)
        b_pip = QPushButton(_("Pipette"))
        b_pip.setToolTip(_("Puis un clic dans l'image"))
        b_pip.clicked.connect(lambda: self.outils["pipette"].setChecked(True))
        hc.addWidget(b_pip)
        vl.addLayout(hc)
        for lib, attr, val in ((_("Force"), "l_force", 60), (_("Largeur du faisceau"), "l_largeur", 35)):
            vl.addWidget(QLabel(lib))
            sl = QSlider(Qt.Horizontal)
            sl.setRange(5, 100)
            sl.setValue(val)
            sl.valueChanged.connect(self._regler_projecteur)
            setattr(self, attr, sl)
            vl.addWidget(sl)
        self.l_ou = QComboBox()
        for k, lib in (("tout", _("Sur toute l'image")), ("objet", _("Sur l'objet ajouté")), ("zone", _("Sur la zone choisie"))):
            self.l_ou.addItem(lib, k)
        vl.addWidget(self.l_ou)
        b_l = QPushButton(_("Eclairer sur ce poste"))
        b_l.clicked.connect(self.eclairer)
        vl.addWidget(b_l)
        nl = QLabel(_("Pour un plan vidéo : effet « Lumière » (volet Effets, Look et couleur)."))
        nl.setWordWrap(True)
        nl.setStyleSheet("color:#999")
        vl.addWidget(nl)
        vl.addStretch(1)
        self.onglets.addTab(wl, _("Lumière"))
        # ---- 1.4.133 : déformer (fluidité, marionnette, perspective) et sélections fines
        self._onglets_deformer_selection()
        self._onglet_retouche()                          # 1.4.143 : peau, maquillage, déplacer, filigrane, tailles, actions
        # ---- bibliothèque : placer ou remplacer
        wbib = QWidget()
        vbib = QVBoxLayout(wbib)
        nb = QLabel(_("Tracez le cadre où il va (lasso ou pinceau) : sa hauteur donne la taille, tête en haut, pieds en bas. Sans "
                      "cadre, dites ce qui disparaît : Gemini le trouve tout seul et met l'élément à sa place."))
        nb.setWordWrap(True)
        vbib.addWidget(nb)
        self.c_elem = QComboBox()
        try:
            from . import remplacer_element as R
            self._entrees = R.entrees(self.params)
        except Exception:      # noqa: BLE001
            self._entrees = []
        for e in self._entrees:
            self.c_elem.addItem(e.get("nom", ""), e.get("id"))
        if not self._entrees:
            self.c_elem.addItem(_("Bibliothèque vide : gardez d'abord un personnage ou un objet"))
            self.c_elem.setEnabled(False)
        vbib.addWidget(QLabel(_("Elément de ma bibliothèque")))
        vbib.addWidget(self.c_elem)
        self.e_attitude = QLineEdit()
        self.e_attitude.setPlaceholderText(_("ex. : marche à côté de la personne de gauche, regarde dans la même direction"))
        vbib.addWidget(QLabel(_("Ce qu'il fait, comment il se tient")))
        vbib.addWidget(self.e_attitude)
        self.e_quoi = QLineEdit()
        self.e_quoi.setPlaceholderText(_("vide s'il n'y a rien à enlever"))
        vbib.addWidget(QLabel(_("Ce qui disparaît (facultatif)")))
        vbib.addWidget(self.e_quoi)
        self.c_orient = QComboBox()
        try:
            from . import remplacer_element as R
            for k, (lib, _en) in R.ORIENTATIONS.items():
                self.c_orient.addItem(lib, k)
        except Exception:      # noqa: BLE001
            pass
        vbib.addWidget(self.c_orient)
        self.accord = QCheckBox(_("Personnes de l'image d'accord (ou c'est moi)"))
        self.accord.setToolTip(_("Les personnes de l'image sont d'accord pour qu'elle soit modifiée par l'IA (ou c'est moi)"))
        vbib.addWidget(self.accord)
        b_rep = QPushButton(_("Placer en cloud (environ {p} $)", p=prix))
        b_rep.clicked.connect(self.placer_biblio)
        vbib.addWidget(b_rep)
        vbib.addStretch(1)
        self.onglets.addTab(wbib, _("Bibliothèque"))
        self._onglet_reglages()                          # 1.4.129 : réglages de base (lumière, couleurs, format, texte)
        # ---- labo
        wb = QWidget()
        vb = QVBoxLayout(wb)
        etat = AI.etat_labo(self.params)
        for k, nom, desc in AI.LABO:
            connu, inst = etat.get(k, (False, False))
            lb = QLabel(f"• <b>{nom}</b> — " + (_("installé") if inst else _("à télécharger depuis Préférences › IA locale") if connu
                                                 else _("bientôt au catalogue de l'IA locale")) + f"<br><span style='color:#999'>{desc}</span>")
            lb.setWordWrap(True)
            vb.addWidget(lb)
        b_pref = QPushButton(_("Ouvrir Préférences › IA locale…"))
        b_pref.clicked.connect(self._preferences)
        vb.addWidget(b_pref)
        for nom, desc in AI.A_VENIR:
            lb = QLabel(f"• {nom} — " + _("à venir") + f"<br><span style='color:#999'>{desc}</span>")
            lb.setWordWrap(True)
            lb.setStyleSheet("color:#999")
            vb.addWidget(lb)
        vb.addStretch(1)
        self.onglets.addTab(wb, _("Labo"))
        col.addWidget(self.onglets, 1)
        for cb in wc_combos(self):
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(12)
        wc = QWidget()
        wc.setLayout(col)
        en_flux(wc)                                     # 1.4.82 : les rangées vont à la ligne, rien ne sort du volet
        sc = QScrollArea()
        sc.setWidget(wc)
        sc.setWidgetResizable(True)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sc.setMinimumWidth(max(360, wc.minimumSizeHint().width() + 24))
        sc.setMaximumWidth(560)
        self._volet = sc
        h.addWidget(sc)
        v.addLayout(h, 1)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        hb = QHBoxLayout()                      # 1.4.69 : toujours visibles, quel que soit l'onglet
        from .avant_apres import MODES
        self.b_miroir = QPushButton(_("⇋ Retourner l'image (miroir)"))       # 1.4.127 : le Piper « pas du bon côté »
        self.b_miroir.setToolTip(_("Toute l'image retournée gauche-droite, objets posés compris ; « Revenir d'une étape » annule"))
        self.b_miroir.clicked.connect(self.retourner_image)
        hb.addWidget(self.b_miroir)
        self.b_compare = QPushButton(_("Avant / après"))
        self.b_compare.setCheckable(True)
        self.b_compare.setToolTip(_("Montre l'image d'origine d'un côté d'une barre à glisser (ou en bascule d'un clic)"))
        self.b_compare.toggled.connect(self.comparer)
        hb.addWidget(self.b_compare)
        self.c_compare = QComboBox()
        for k, lib in MODES:
            self.c_compare.addItem(lib, k)
        self.c_compare.currentIndexChanged.connect(lambda _i: self.comparer(self.b_compare.isChecked()))
        hb.addWidget(self.c_compare)
        self.c_ref = QComboBox()
        self.c_ref.addItem(_("avec l'image d'ouverture"), "ouverture")
        self.c_ref.addItem(_("avec l'étape d'avant"), "etape")
        self.c_ref.currentIndexChanged.connect(lambda _i: self.comparer(self.b_compare.isChecked()))
        hb.addWidget(self.c_ref)
        hb.addStretch(1)
        self.b_enregistrer = QPushButton(_("Enregistrer ▾"))          # 1.4.135
        self.b_enregistrer.setToolTip(_("L'objet choisi (une tête en cartoon, un logo…) ou toute l'image, dans Ma bibliothèque "
                                        "ou sur le disque ; l'atelier reste ouvert"))
        self.b_enregistrer.clicked.connect(self._menu_enregistrer)
        hb.addWidget(self.b_enregistrer)
        b_f = QPushButton(_("Fermer sans garder"))
        b_f.clicked.connect(self.reject)
        self.b_garder = QPushButton(_("Garder cette image"))
        self.b_garder.setDefault(True)
        self.b_garder.clicked.connect(self.garder)
        hb.addWidget(b_f)
        hb.addWidget(self.b_garder)
        v.addLayout(hb)
        QShortcut(QKeySequence.Undo, self, self.revenir)
        QShortcut(QKeySequence.Redo, self, self.retablir)
        QShortcut(QKeySequence(Qt.Key_Delete), self, self.retirer_calque_choisi)
        QShortcut(QKeySequence(Qt.Key_Backspace), self, self.retirer_calque_choisi)
        self.toile.charger(self.img)
        if masque is not None:                       # 1.4.135 : une zone déjà choisie (sujet trouvé par « Retirer le fond »)
            self.toile.poser_masque(masque)
        self.r_deplacer.toggled.connect(self._outil_change)
        self._outil_change(False)
        self._maj_boutons()
        if onglet:
            i = [self.onglets.tabText(k) for k in range(self.onglets.count())].index(onglet) if onglet in [
                self.onglets.tabText(k) for k in range(self.onglets.count())] else -1
            if i >= 0:
                self.onglets.setCurrentIndex(i)

    # ---------------------------------------------------------------- outils
    def outil(self):
        return next((k for k, r in self.outils.items() if r.isChecked()), "pinceau")

    def _outil_change(self, on):
        for c in self.calques:
            c.setFlag(QGraphicsItem.ItemIsMovable, on)
            c.setAcceptedMouseButtons(Qt.AllButtons if on else Qt.NoButton)
        for p in self.projecteurs:
            for it in (p.source, p.cible):
                it.setFlag(QGraphicsItem.ItemIsMovable, on)
                it.setAcceptedMouseButtons(Qt.AllButtons if on else Qt.NoButton)

    def _preferences(self):
        f = self.parent().window() if self.parent() else None
        if f is not None and hasattr(f, "preferences"):
            f.preferences(_("IA locale"))

    # ---------------------------------------------------------------- étapes
    # 1.4.102 (Philippe, 11/12 22h11 : « manque le fait de pouvoir revenir en arrière » après la 3D) : une étape garde l'image
    # ET les objets posés (image, place, taille, angle, inclinaison, objet 3D) ; « Revenir » défait aussi un objet tourné en
    # 3D, redessiné sous un autre angle, ajouté, détaché ou retiré.
    def _etat(self, nom=None):
        return {"img": self.img, "nom": nom or self._nom_action(), "masque": self.toile.masque.copy(), "calques": [
            {"img": c.img, "chemin": c.chemin, "pos": (c.pos().x(), c.pos().y()), "k": c.k, "rot": c.rot, "lacet": c.lacet,
             "tangage": c.tangage, "miroir": c.miroir, "glb": getattr(c, "glb", None), "obj3d": getattr(c, "obj3d", None),
             "angles3d": getattr(c, "angles3d", None), "repos": getattr(c, "repos", None),
             "origine3d": getattr(c, "origine3d", None), "refs3d": getattr(c, "refs3d", ()),
             "rang": getattr(c, "rang", None), "opacite": c.opacite} for c in self.calques]}

    def _remettre(self, e):
        avant = self.img.shape[:2]
        self.img = e["img"]
        self.toile.fond.setScale(1.0)
        self.toile.charger(self.img) if self.img.shape[:2] != avant else self.toile.fond.setPixmap(_qpix(self.img))
        for c in list(self.calques):
            self.toile.scene_.removeItem(c)
        self.calques = []
        for d in e["calques"]:
            c = Calque(d["img"], d["chemin"], self)
            c.k, c.rot, c.lacet, c.tangage, c.miroir = d["k"], d["rot"], d["lacet"], d["tangage"], d["miroir"]
            c.glb, c.obj3d, c.angles3d = d["glb"], d["obj3d"], d["angles3d"]
            c.repos, c.rang = d.get("repos"), d.get("rang")
            c.origine3d, c.refs3d = d.get("origine3d"), d.get("refs3d") or ()
            c.opacite = d.get("opacite", 1.0)
            c.appliquer()
            c.setPos(*d["pos"])
            c.setZValue(10)
            self.toile.scene_.addItem(c)
            self.calques.append(c)
        m = e.get("masque")
        if m is not None and m.size() == self.toile.masque.size():       # 1.4.184 : la zone peinte revient aussi
            self.toile.masque = m.copy()
            self.toile._maj_voile()
        self.maj_poignees()
        self._apercu_reglages()

    def _nom_action(self):
        """Le nom de l'action en cours pour la liste : la tâche qui vient de finir, sinon le bouton cliqué."""
        nom = getattr(self, "_titre_tache", "")
        if not nom:
            b = self.sender()
            nom = b.text() if isinstance(b, QPushButton) else ""
        return re.sub(r"\s*(\([^)]*\))?\s*…?\s*$", "", nom).strip() or _("Retouche")

    def menu_historique(self):
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        for k in range(len(self.historique) - 1, max(-1, len(self.historique) - 21), -1):
            m.addAction(f"↶ {k + 1}. {self.historique[k].get('nom') or _('Retouche')}", lambda k=k: self.revenir_a(k))
        if not self.historique:
            m.addAction(_("Aucune action à annuler")).setEnabled(False)
        elif len(self.historique) > 1:
            m.addSeparator()
            m.addAction(_("Tout annuler (image d'ouverture)"), lambda: self.revenir_a(0))
        self._menu_h = m                                  # essais
        m.popup(self.b_historique.mapToGlobal(self.b_historique.rect().bottomLeft()))
        return m

    def revenir_a(self, k):
        """Juste avant l'action k de la liste (« Rétablir » les remet une à une)."""
        while len(self.historique) > k:
            self.revenir()

    def trait_commence(self, nom):
        """Un trait de pinceau, de gomme ou un lasso : une étape, comme les autres."""
        self.historique.append(self._etat(nom))
        self.refaire.clear()
        del self.historique[:-60]
        self._maj_boutons()

    def memoriser(self):
        """Une étape avant de changer les objets posés (l'image ne change pas)."""
        self.historique.append(self._etat())
        self.refaire.clear()
        self._maj_boutons()

    def _changer(self, img):
        self.historique.append(self._etat())
        self.refaire.clear()
        self.img = img
        self.toile.fond.setScale(1.0)                 # 1.4.133 : fin d'un aperçu réduit (fluidité, marionnette)
        self.toile.fond.setPixmap(_qpix(img))
        self.toile.vider_masque()
        self._maj_boutons()
        self._apercu_reglages()

    def revenir(self):
        if self.historique:
            self.refaire.append(self._etat(self.historique[-1].get("nom")))
            self._remettre(self.historique.pop())
        self._maj_boutons()

    def retablir(self):
        if self.refaire:
            self.historique.append(self._etat(self.refaire[-1].get("nom")))
            self._remettre(self.refaire.pop())
        self._maj_boutons()

    def _maj_boutons(self):
        self.b_annuler.setEnabled(bool(self.historique))
        self.b_refaire.setEnabled(bool(self.refaire))
        if self.b_compare.isChecked():
            self.comparer(True)

    def comparer(self, on):
        """Avant / après : l'image d'ouverture (ou l'étape d'avant) d'un côté de la barre."""
        t = self.toile
        if not on:
            t.compare.hide()
            return
        ref = self.img0 if self.c_ref.currentData() == "ouverture" or not self.historique else self.historique[-1]["img"]
        if ref.shape[:2] != self.img.shape[:2]:                 # 1.4.129 : après un recadrage ou une rotation, même taille
            import cv2
            ref = cv2.resize(ref, (self.img.shape[1], self.img.shape[0]), interpolation=cv2.INTER_AREA)
        t.compare.regler(_qpix(ref), self.c_compare.currentData())
        t.compare.montrer_avant = True
        t.compare.show()
        self.etat.setText(_("Avant / après : glissez la barre sur l'image (en bascule : un clic). Rien n'est modifié."))

    def _tache(self, f, titre, fin):
        t = Tache(f, titre)
        self.taches.append(t)
        t.progression.connect(lambda fr, txt: self.etat.setText(txt or titre))
        t.fini.connect(lambda r, e: self.etat.setText(_("✕ {e}", e=texte_erreur(e))) if e else self._finir_tache(titre, fin, r))
        t.start()
        return t

    def _finir_tache(self, titre, fin, r):
        self._titre_tache = titre
        try:
            fin(r)
        finally:
            self._titre_tache = ""

    def _masque(self, obligatoire=True):
        m = self.toile.masque_np()
        if not (m > 127).any():
            if obligatoire:
                self.etat.setText(_("Choisissez d'abord la zone (pinceau, lasso ou un clic sur l'objet)."))
            return None
        return m

    def choisir_objet(self, x, y, retirer=False):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            m, meth = AI.masque_clic(self.img, x, y, self.params)
        finally:
            QApplication.restoreOverrideCursor()
        self.toile.ajouter_masque(m, retirer)
        self.etat.setText(_("Objet choisi par SAM 2.") if meth == "sam2" else
                          _("Objet choisi approximativement (SAM 2 le découpe précisément : Préférences › IA locale). Retouchez au "
                            "pinceau si besoin."))

    # ---------------------------------------------------------------- effacer
    def effacer_local(self):
        m = self._masque()
        if m is not None:
            img, meth = AI.effacer_local_methode(self.img, m, params=self.params)
            self._changer(img)
            self.etat.setText((_("Effacé par LaMa sur ce poste.") if meth == "lama" else _("Effacé sur ce poste.")) + " " +
                              _("Pas assez naturel ? « Revenir d'une étape » puis « Effacer en cloud »."))

    def _confirmer(self, n, objet, prix=None):
        if self.params.get("ia_confirmer_cout", True) is False:
            return True
        if prix is not None:
            return QMessageBox.question(self, _("Envoi à l'IA cloud"), _("{o}\n{n} image(s) envoyée(s), environ {p} $ (facturé sur votre clef). Envoyer ?",
                                                                         o=objet, n=n, p=f"{prix:.2f}".replace(".", ","))) == QMessageBox.Yes
        return QMessageBox.question(self, _("Envoi à l'IA cloud"), _("{o}\n{n} image(s) envoyée(s) à {m}, environ {p} $ (facturé sur votre clef). Envoyer ?",
                                                                     o=objet, n=n, m=self.moteur.currentText(),
                                                                     p=f"{n * AI.PRIX_CLOUD:.2f}".replace(".", ","))) == QMessageBox.Yes

    # ---------------------------------------------------------------- 1.4.77 : ombre et reflet, distractions
    def chercher_effets(self):
        m = self._masque()
        if m is None:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self._effets = AI.trouver_effets(self.img, m)
        finally:
            QApplication.restoreOverrideCursor()
        self._base_effets = m
        trouve = []
        for c_, k, nom in ((self.c_ombre, "ombre", _("ombre")), (self.c_reflet, "reflet", _("reflet")),
                           (self.c_lumiere, "lumiere", _("lumière"))):
            c_.blockSignals(True)
            c_.setChecked(self._effets.get(k) is not None)
            c_.setVisible(self._effets.get(k) is not None)
            c_.blockSignals(False)
            if self._effets.get(k) is not None:
                trouve.append(nom)
        self._appliquer_effets()
        self.etat.setText(_("Ajouté à la zone : {t}. Décochez ce qui n'en fait pas partie, puis effacez.", t=", ".join(trouve)) if trouve
                          else _("Ni ombre nette ni reflet trouvés. Si l'ombre est douce, un clic dessus avec « Un clic sur l'objet » "
                                 "l'ajoute."))

    def _appliquer_effets(self, *_a):
        import numpy as np
        if getattr(self, "_base_effets", None) is None:
            return
        m = self._base_effets.copy()
        for c_, k in ((self.c_ombre, "ombre"), (self.c_reflet, "reflet"), (self.c_lumiere, "lumiere")):
            if c_.isChecked() and self._effets.get(k) is not None:
                m = np.maximum(m, self._effets[k])
        self.toile.poser_masque(m)

    def reperer(self):
        if not self._confirmer(1, _("Repérer les distractions"), AI.PRIX_REPERAGE):
            return
        img, params = self.img, self.params

        def fin(liste):
            from PySide6.QtWidgets import QListWidgetItem
            self.distractions = liste
            self.l_distr.blockSignals(True)
            self.l_distr.clear()
            for e in liste:
                it = QListWidgetItem(f"{e['nom']}" + (" — " + _("en cloud") if e["type"] == "fil" else ""))
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(Qt.Checked)
                self.l_distr.addItem(it)
            self.l_distr.blockSignals(False)
            self.l_distr.setVisible(bool(liste))
            self.b_eff_distr.setVisible(bool(liste))
            self._maj_cadres()
            self.etat.setText(_("{n} distraction(s) trouvée(s), entourées sur l'image. Décochez ce qu'il faut garder.", n=len(liste))
                              if liste else _("Aucune distraction trouvée : la photo est propre."))
        self._tache(lambda t: AI.reperer_distractions(params, img), _("Repérage des distractions…"), fin)

    def _cochees(self):
        return [e for i, e in enumerate(self.distractions) if self.l_distr.item(i) and self.l_distr.item(i).checkState() == Qt.Checked]

    def _maj_cadres(self):
        for c in self.cadres:
            self.toile.scene_.removeItem(c)
        self.cadres = []
        for i, e in enumerate(self.distractions):
            oui = self.l_distr.item(i) is not None and self.l_distr.item(i).checkState() == Qt.Checked
            x0, y0, x1, y1 = e["boite"]
            r = QGraphicsRectItem(x0, y0, x1 - x0, y1 - y0)
            pen = QPen(QColor("#40e070") if oui else QColor("#a0a0a0"), 0, Qt.DashLine)
            pen.setCosmetic(True)
            pen.setWidth(2)
            r.setPen(pen)
            r.setZValue(25)
            self.toile.scene_.addItem(r)
            self.cadres.append(r)

    def effacer_distractions(self):
        el = self._cochees()
        if not el:
            self.etat.setText(_("Aucune distraction cochée."))
            return
        fils = [e for e in el if e["type"] == "fil"]
        if fils and not self._confirmer(1, _("Effacer les fils et câbles")):
            return
        img, params, mot = self.img, self.params, self.moteur.currentData()

        def faire(t):
            r = img
            m = AI.masque_distractions(r, el, params)
            if m.any():
                t.avancer(0.2, _("Effacement sur ce poste…"))
                r, _m = AI.effacer_local_methode(r, m, params=params)
            if fils:
                t.avancer(0.6, _("Fils et câbles en cloud…"))
                r = AI.retoucher_phrase(params, r, AI.masque_fils(r, fils), AI.CONSIGNE_FILS, mot)
            return r

        def fin(r):
            self._changer(r)
            self.distractions = []
            self.l_distr.clear()
            self.l_distr.hide()
            self.b_eff_distr.hide()
            self._maj_cadres()
            self.etat.setText(_("{n} distraction(s) effacée(s). « Avant / après » pour comparer ; « Revenir d'une étape » pour "
                                "annuler.", n=len(el)))
        self._tache(faire, _("Effacement des distractions…"), fin)

    def deflouter(self):
        m = self._masque(obligatoire=False)
        img, params, force = self.img, self.params, self.s_debruit.value() / 100.0

        def fin(r):
            out, meth = r
            if m is not None:
                a = (m.astype("float32") / 255.0)[..., None]
                out = out.copy()
                out[:, :, :3] = (out[:, :, :3] * a + img[:, :, :3] * (1 - a)).astype("uint8")
            self._changer(out)
            self.etat.setText((_("Défloué par NAFNet sur ce poste.") if meth == "nafnet" else
                               _("Détails accentués par OpenCV (NAFNet, qui défait vraiment le flou, s'installe dans "
                                 "Préférences › IA locale).")) + " " + _("« Avant / après » pour comparer."))
        self._tache(lambda t: AI.deflouter(img, force, params), _("Défloutage…"), fin)

    def agrandir_cadre(self):
        ratio, marge, ancre = self.c_cadre.currentData(), self.c_marge.currentData(), self.c_ancre.currentData()
        img = self.img
        t, _x, _y = AI.toile_agrandie(img, ratio, marge, ancre)
        if t.shape[:2] == img.shape[:2]:
            self.etat.setText(_("✕ L'image est déjà à ce format : choisissez un autre format ou une marge."))
            return
        if not self._confirmer(1, _("Agrandir le cadre : {a} × {b} devient {c} × {d}", a=img.shape[1], b=img.shape[0],
                                    c=t.shape[1], d=t.shape[0])):
            return
        params, mot, demande = self.params, self.moteur.currentData(), self.phrase.text()

        def fin(r):
            self._changer(r)
            self.toile.charger(r)
            self.etat.setText(_("Cadre agrandi par {m} : la photo d'origine est intacte au milieu. « Revenir d'une étape » si les "
                                "bords ne vont pas.", m=self.moteur.currentText()))
        self._tache(lambda t_: AI.agrandir_cadre(params, img, ratio, marge, ancre, demande, mot), _("Cadre agrandi en cloud…"), fin)

    def deflouter_cloud(self):
        m = self._masque(obligatoire=False)
        if not self._confirmer(1, _("Déflouter la photo")):
            return
        img, params, mot = self.img, self.params, self.moteur.currentData()
        self._tache(lambda t: AI.deflouter_cloud(params, img, m, mot), _("Défloutage en cloud…"),
                    lambda r: (self._changer(r), self.etat.setText(_("Défloué par {m}. « Avant / après » pour comparer.",
                                                                     m=self.moteur.currentText()))))

    def enlever_poussieres(self):
        m = self._masque(obligatoire=False)
        img, f = self._image_reglee(), self.s_debruit.value() / 100.0
        r, n = AI.poussieres(img, f, m)
        if not n:
            self.etat.setText(_("Aucune poussière ni rayure trouvée ; montez la « Force » pour être plus sévère."))
            return
        self._changer(r)
        self.etat.setText(_("{n} défaut(s) bouché(s). « Avant / après » pour vérifier ; trop ? « Revenir d'une étape » et baissez "
                            "la force.", n=n))

    def debruiter(self):
        m = self._masque(obligatoire=False)
        img, params, force = self.img, self.params, self.s_debruit.value() / 100.0

        def fin(r):
            out, meth = r
            if m is not None:                       # seulement la zone choisie
                a = (m.astype("float32") / 255.0)[..., None]
                out = out.copy()
                out[:, :, :3] = (out[:, :, :3] * a + img[:, :, :3] * (1 - a)).astype("uint8")
            self._changer(out)
            self.etat.setText((_("Débruité par SCUNet sur ce poste.") if meth == "scunet" else
                               _("Débruité par OpenCV (SCUNet, plus fin, s'installe dans Préférences › IA locale).")) + " " +
                              _("« Avant / après » pour comparer."))
        self._tache(lambda t: AI.debruiter(img, force, params), _("Débruitage…"), fin)

    def fusionner(self):
        if not self.calques:
            self.etat.setText(_("Aucun objet posé à fusionner."))
            return
        img = self.img
        for c in list(self.calques):
            img, _m = self._poser(img, c)
        for c in list(self.calques):
            self._retirer_calque(c)
        self._changer(img)
        self.etat.setText(_("Objets fusionnés dans l'image (« Revenir d'une étape » pour les retrouver séparés)."))

    def effacer_cloud(self):
        m = self._masque()
        if m is None or not self._confirmer(1, _("Effacer la zone peinte")):
            return
        img, params, mot = self.img, self.params, self.moteur.currentData()
        ombre, lum = self.avec_ombre.isChecked(), self.avec_lumiere.isChecked()
        if ombre or lum:            # 1.4.75 : ombre, reflet et traces ; 1.4.82 : la lumière émise, avec l'objet
            self._tache(lambda t: AI.effacer_cloud(params, img, m, mot, avec_effets=ombre, avec_lumiere=lum),
                        _("Effacement en cloud…"),
                        lambda r: (self._changer(r), self.etat.setText(_("Effacé par {m}, avec ce qu'il laisse autour.",
                                                                         m=self.moteur.currentText()))))
            return
        self._derniere_ia = {"appel": lambda: AI.effacer_cloud(params, img, m, mot), "objet": False,
                             "titre": _("Effacement en cloud…")}
        self._tache(lambda t: AI.effacer_cloud(params, img, m, mot), _("Effacement en cloud…"),
                    lambda r: (self._changer(r), self.etat.setText(_("Effacé par {m}.", m=self.moteur.currentText()))))

    def enlever_reflets(self):
        genre, lib = self.c_reflets.currentData(), self.c_reflets.currentText()
        m = self._masque(obligatoire=False)
        if not self._confirmer(1, _("Reflets : {r}", r=lib.lower())):
            return
        img, params, mot = self.img, self.params, self.moteur.currentData()
        self._tache(lambda t: AI.enlever_reflets(params, img, genre, m, mot), _("Reflets enlevés en cloud…"),
                    lambda r: (self._changer(r), self.etat.setText(_("Reflets enlevés par {m}. Avant / après pour comparer.",
                                                                     m=self.moteur.currentText()))))

    def retoucher_phrase(self):
        demande = self.phrase.text().strip()
        if not demande:
            self.etat.setText(_("Ecrivez d'abord ce qu'il faut enlever, ajouter ou changer."))
            return
        m = self._masque(obligatoire=False)
        if not self._confirmer(1, _("Retouche : « {d} »", d=demande)):
            return
        img, params, mot = self.img, self.params, self.moteur.currentData()
        garder = self.garder_reste.isChecked()
        envoi = AI.consigne_recette(demande)           # 1.4.129 : une retouche toute prête part dans sa consigne en anglais
        appel = lambda: AI.retoucher_phrase(params, img, m, envoi, mot, garder_reste=garder)     # noqa: E731
        self._derniere_ia = {"appel": appel, "objet": False, "titre": _("Retouche en cloud…")}
        self._tache(lambda t: appel(), _("Retouche en cloud…"),
                    lambda r: (self._changer(r), self.etat.setText(_("Retouché par {m}. Pas comme voulu ? « Revenir d'une étape ».",
                                                                     m=self.moteur.currentText()))))

    def variantes_proches(self, n=3):
        """1.4.133 (Philippe, 14/12 : « variations proches d'un résultat ») : la dernière retouche par l'IA cloud refaite n fois
        avec la même demande ; on choisit parmi elles (ou on garde l'actuelle)."""
        d = getattr(self, "_derniere_ia", None)
        if not d:
            self.etat.setText(_("Faites d'abord une retouche par l'IA cloud (effacer, par une phrase, redessiner) : ses variantes "
                                "viendront ensuite."))
            return None
        if not self._confirmer(n, _("Variantes proches de la dernière retouche")):
            return None

        def calcul(t):
            out = []
            for k in range(n):
                t.avancer(k / n, _("Variante {k} sur {n}…", k=k + 1, n=n))
                out.append(d["appel"]())
            return out

        def fini(vs):
            actuelle = self.calques[-1].img if d["objet"] and self.calques else self.img
            k = self._choisir_vue([actuelle] + list(vs))
            if not k:
                self.etat.setText(_("Retouche actuelle gardée."))
                return
            if d["objet"] and self.calques:
                c = self.calques[-1]
                self.memoriser()
                c.img = vs[k - 1]
                c.setPixmap(_qpix(c.img))
                c.appliquer()
            else:
                self._changer(vs[k - 1])
            self.etat.setText(_("Variante {k} gardée (« Revenir d'une étape » rend la précédente).", k=k))
        return self._tache(calcul, d["titre"], fini)

    def retourner_image(self):
        """1.4.127 : l'image et les objets posés retournés gauche-droite ; une étape de l'historique."""
        L = self.img.shape[1]
        self._changer(AI.miroir(self.img))
        for c in self.calques:
            c.miroir = not c.miroir
            c.appliquer()
            c.setPos(L - c.pos().x(), c.pos().y())
        self.maj_poignees()
        self.etat.setText(_("Image retournée (miroir). « Garder cette image » l'enregistre ; l'original reste."))

    def tete_logo(self, sens=None):
        """1.4.127 : la tête entourée, redessinée seule en logo (style de la liste, profil ou face, fond transparent)."""
        m = self._masque(obligatoire=False)
        if m is None:
            self.etat.setText(_("Entourez d'abord le visage (outil « Choisir une zone »), puis « Tête en logo »."))
            return None
        if sens is None:
            from .widgets import choisir_element
            libs = [_("Tournée vers la droite"), _("Tournée vers la gauche"), _("De face")]
            lib, ok = choisir_element(self, _("Tête en logo"), _("Elle regarde :"), libs, 0, False)
            if not ok:
                return None
            sens = ("droite", "gauche", "face")[libs.index(lib)]
        style, libre = self.c_style.currentData(), self.style_libre.text().strip()
        if style == "libre" and not libre:
            style = "cartoon60"
        if not self._confirmer(1, _("Tête en logo : {s}", s=self.c_style.currentText() + (f", {libre}" if libre else ""))):
            return None
        img, params, mot = self.img, self.params, self.moteur.currentData()
        d = tempfile.mkdtemp(prefix="atelier-tete-")

        def fini(r):
            ch = AI.ecrire(r, os.path.join(d, f"tete_{sens}.png"))
            self._derniere_tete = ch
            h, w = r.shape[:2]
            H, L = self.img.shape[:2]
            self.memoriser()
            self._nouveau_calque(r, ch, (L / 2, H / 2), min(1.0, 0.5 * min(L / w, H / h)))
            self.etat.setText(_("Tête en logo prête (objet posé). « Garder dans ma bibliothèque (Logo) » pour la réutiliser "
                                "(vignette, animation)."))
            self._action_logo(ch)
        return self._tache(lambda t: AI.tete_logo(params, img, m, sens, style, libre, mot, d), _("Tête en logo…"), fini)

    def _action_logo(self, ch):
        self.b_tete_biblio.show()

    def tete_vers_biblio(self, nom=None):
        from . import bibliotheque_creations as B
        ch = getattr(self, "_derniere_tete", None)
        if not ch or not os.path.exists(ch):
            return None
        if nom is None:
            from PySide6.QtWidgets import QInputDialog
            nom, ok = QInputDialog.getText(self, _("Ma bibliothèque"), _("Nom du logo (ex. : Pilote Maxime, profil) :"))
            if not ok or not nom.strip():
                return None
        e = B.garder(self.params, "logo", nom.strip(), _("Tête en logo, faite dans l'Atelier image"), {"image": ch})
        self.etat.setText(_("✓ « {n} » est dans Ma bibliothèque › Logo.", n=e["nom"]))
        return e

    def styliser_zone(self):
        """1.4.95 : la zone (ou toute l'image) redessinée seule dans le style choisi ; posée comme un objet."""
        m = self._masque(obligatoire=False)
        style, libre = self.c_style.currentData(), self.style_libre.text().strip()
        if style == "libre" and not libre:
            self.etat.setText(_("Ecrivez le style voulu à côté de la liste."))
            return
        if not self._confirmer(1, _("Redessiner {z} : {s}", z=_("la zone") if m is not None else _("toute l'image"),
                                    s=self.c_style.currentText() + (f", {libre}" if libre else ""))):
            return
        img, params, mot, tr = self.img, self.params, self.moteur.currentData(), self.style_transparent.isChecked()
        couleurs = ""
        try:
            from . import charte as CH
            c = (CH.active(params) or {}).get("couleurs") or {}
            couleurs = ", ".join(f"{k} {c[k]}" for k in ("accent", "accent2", "fond", "texte") if c.get(k))
        except Exception:      # noqa: BLE001
            couleurs = ""
        d = tempfile.mkdtemp(prefix="atelier-style-")

        def fini(r):
            ch = AI.ecrire(r, os.path.join(d, f"style_{style}.png"))
            h, w = r.shape[:2]
            H, L = self.img.shape[:2]
            self.memoriser()
            self._nouveau_calque(r, ch, (L / 2, H / 2), min(1.0, 0.6 * min(L / w, H / h)))
            self.etat.setText(_("Redessiné par {m} : un objet à placer. « Enregistrer ▾ » le range dans la bibliothèque ou sur le "
                                "disque. Pas comme voulu ? Changez le style ou les précisions, et recommencez.",
                                m=self.moteur.currentText()))
        force = self.s_force_style.value() / 100.0
        appel = lambda: AI.styliser_zone(params, img, m, style, libre, tr, mot, d, couleurs, force)   # noqa: E731
        self._derniere_ia = {"appel": appel, "objet": True, "titre": _("Redessin en cloud…")}
        self._tache(lambda t: appel(), _("Redessin en cloud…"), fini)

    # ---------------------------------------------------------------- objets
    def _nouveau_calque(self, img, chemin, pos=None, k=None):
        c = Calque(img, chemin, self)
        H, L = self.img.shape[:2]
        c.k = k if k is not None else min(1.0, 0.4 * min(L / img.shape[1], H / img.shape[0]))
        c.appliquer()
        c.setPos(*(pos or (L / 2, H / 2)))
        c.setZValue(10)
        self.toile.scene_.addItem(c)
        self.calques.append(c)
        self.r_deplacer.setChecked(True)
        self._outil_change(True)
        self.toile.scene_.clearSelection()
        c.setSelected(True)
        self.selection_changee()
        return c

    def ajouter(self):
        from .widgets import ouvrir_fichier
        f = ouvrir_fichier(self, _("Image à ajouter"), _("Images (*.png *.jpg *.jpeg *.webp *.svg)"), "images", self.params)
        if f:
            self._ajouter_fichier(f)

    def ajouter_par_phrase(self):
        """1.4.252 : une image créée par Gemini ou Grok, posée en objet."""
        from .dialogues_images_film import par_phrase
        return par_phrase(self, self.params, self._ajouter_fichier, seul=True, format_="1:1")

    def _ajouter_fichier(self, f):
        try:
            img = AI.lire(f)
        except ValueError as e:
            self.etat.setText(_("✕ {e}", e=texte_erreur(e)))
            return None
        self.memoriser()
        c = self._nouveau_calque(img, f)
        if img[:, :, 3].min() > 250:
            self.etat.setText(_("Cette image n'a pas de transparence : détourez-la d'abord (clic droit sur une image du volet des "
                                "médias › Retirer le fond) pour ne garder que l'objet."))
        return c

    def ajouter_biblio(self):
        if not self._entrees:
            self.etat.setText(_("Bibliothèque vide : gardez d'abord un personnage ou un objet"))
            return
        from . import bibliotheque_creations as B
        m = QMenu(self)
        for e in self._entrees:
            ap = B.apercu(e)
            a = m.addAction(QIcon(ap) if ap else QIcon(), e.get("nom", ""))
            a.setData(ap)
        a = m.exec(self.cursor().pos())
        if a is not None and a.data():
            self._ajouter_fichier(a.data())

    def detacher(self):
        m = self._masque()
        if m is None:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            fond, obj, (x0, y0) = AI.detacher(self.img, m, self.params)
        finally:
            QApplication.restoreOverrideCursor()
        d = tempfile.mkdtemp(prefix="atelier-objet-")
        ch = AI.ecrire(obj, os.path.join(d, "objet.png"))
        self._changer(fond)
        h, w = obj.shape[:2]
        self._nouveau_calque(obj, ch, (x0 + w / 2, y0 + h / 2), 1.0)
        self._trou = m
        self.b_reconstituer.setEnabled(self.moteur.count() > 0)
        self.etat.setText(_("Objet détaché : déplacez-le, agrandissez-le (coins), tournez-le (rond) ou inclinez-le. Le trou derrière "
                            "est rempli sur ce poste (flou) : « Reconstituer le fond derrière l'objet » le fait redessiner "
                            "proprement par l'IA cloud."))

    def dupliquer_zone(self):
        """1.4.130 : la zone copiée en objet (l'image ne change pas), comme un tampon de duplication qu'on pose où l'on veut."""
        m = self._masque()
        if m is None:
            return
        _fond, obj, (x0, y0) = AI.detacher(self.img, m, self.params, remplir=False)
        self.memoriser()
        h, w = obj.shape[:2]
        H, L = self.img.shape[:2]
        dx = w * 0.6 if x0 + w * 1.6 < L else -w * 0.6
        self._nouveau_calque(obj, "", (x0 + w / 2 + dx, y0 + h / 2), 1.0)
        self.toile.vider_masque()
        self.etat.setText(_("Zone copiée : glissez la copie où il faut (sur un défaut, par exemple). « Fusionner » la fixe."))

    def regler_opacite(self, v):
        c = self._calque(dire=False)
        if c is None:
            return
        c.opacite = max(0.05, min(1.0, v / 100.0))
        c.appliquer()

    def reconstituer_fond(self):
        """1.4.102 : le trou de l'objet détaché redessiné par l'IA cloud (le décor qu'il cachait), hors zone intact."""
        if self._trou is None or not self._confirmer(1, _("Reconstituer le fond derrière l'objet")):
            return
        import cv2
        import numpy as np
        m = cv2.dilate((self._trou > 0).astype(np.uint8) * 255, np.ones((9, 9), np.uint8))   # les bords flous aussi
        img, params, mot = self.img, self.params, self.moteur.currentData()

        def fin(r):
            self._changer(r)
            self._trou = None
            self.b_reconstituer.setEnabled(False)
            self.etat.setText(_("Fond reconstitué par {m}. Pas comme voulu ? « Revenir d'une étape ».", m=self.moteur.currentText()))
        self._tache(lambda t: AI.effacer_cloud(params, img, m, mot, avec_effets=True), _("Le fond est redessiné en cloud…"), fin)

    def _calque(self, dire=True):
        cs = [c for c in self.calques if c.isSelected()] or self.calques[-1:]
        if not cs:
            if dire:
                self.etat.setText(_("Ajoutez d'abord une image (« Ajouter… ») ou détachez un objet."))
            return None
        return cs[0]

    def _regler_calque(self, lacet=None, tangage=None, miroir=False):
        c = self._calque(dire=False)
        if c is None:
            return
        if lacet is not None:
            c.lacet = float(lacet)
        if tangage is not None:
            c.tangage = float(tangage)
        if miroir is None:
            c.miroir = not c.miroir
        c.appliquer()

    def _retirer_calque(self, c):
        self.toile.scene_.removeItem(c)
        self.calques.remove(c)
        self.maj_poignees()

    def retirer_calque_choisi(self):
        if self.toile.hasFocus() or True:
            cs = [c for c in self.calques if c.isSelected()]
            if cs:
                self.memoriser()
            for c in cs:
                self._retirer_calque(c)
            if cs:
                self.etat.setText(_("Objet retiré."))

    def selection_changee(self):
        c = self._calque(dire=False)
        if c is not None:
            for sl, val in ((self.s_lacet, c.lacet), (self.s_tangage, c.tangage), (self.s_opacite, c.opacite * 100)):
                sl.blockSignals(True)
                sl.setValue(int(val))
                sl.blockSignals(False)
        self.maj_poignees()

    # ---- poignées : 4 coins (taille), un rond au-dessus (angle), une croix (retirer)
    def maj_poignees(self):
        sc = self.toile.scene_
        for it in self.poignees:
            sc.removeItem(it)
        self.poignees = []
        cs = [c for c in self.calques if c.isSelected()]
        if not cs:
            return
        c = cs[0]
        q = c.quad()
        cadre = QGraphicsPathItem()
        ch = QPainterPath(QPointF(*q[0]))
        for p in q[1:] + q[:1]:
            ch.lineTo(QPointF(*p))
        cadre.setPath(ch)
        cadre.setPen(QPen(QColor(120, 170, 255), 0, Qt.DashLine))
        cadre.setZValue(29)
        sc.addItem(cadre)
        self.poignees.append(cadre)
        for p in q:
            r = _ici(QGraphicsRectItem(-6, -6, 12, 12))
            r.setBrush(QBrush(QColor(255, 255, 255)))
            r.setPen(QPen(QColor(60, 110, 230), 2))
            r.setPos(*p)
            r.setData(1, "coin")
            r.setCursor(Qt.SizeFDiagCursor)
            r.setToolTip(_("Tirer : agrandir ou réduire"))
            sc.addItem(r)
            self.poignees.append(r)
        hx, hy = (q[0][0] + q[1][0]) / 2, (q[0][1] + q[1][1]) / 2
        cx, cy = c.pos().x(), c.pos().y()
        d = math.hypot(hx - cx, hy - cy) or 1.0
        ecart = 30 / max(0.05, self.toile.facteur())
        rond = _ici(QGraphicsEllipseItem(-8, -8, 16, 16))
        rond.setBrush(QBrush(QColor(60, 200, 120)))
        rond.setPen(QPen(QColor(255, 255, 255), 2))
        rond.setPos(hx + (hx - cx) / d * ecart, hy + (hy - cy) / d * ecart)
        rond.setData(1, "angle")
        rond.setCursor(Qt.PointingHandCursor)
        rond.setToolTip(_("Tirer : tourner"))
        sc.addItem(rond)
        self.poignees.append(rond)
        croix = _ici(QGraphicsSimpleTextItem("✕"))
        croix.setBrush(QBrush(QColor(255, 80, 80)))
        f = croix.font()
        f.setPointSize(14)
        f.setBold(True)
        croix.setFont(f)
        croix.setPos(q[1][0] + 6, q[1][1] - 26)
        croix.setData(1, "suppr")
        croix.setCursor(Qt.PointingHandCursor)
        croix.setToolTip(_("Retirer cet objet"))
        sc.addItem(croix)
        self.poignees.append(croix)

    def poignee_saisie(self, role, it, pos):
        c = self._calque(dire=False)
        if c is None:
            return
        if role == "suppr":
            self._retirer_calque(c)
            self.etat.setText(_("Objet retiré."))
            return
        cx, cy = c.pos().x(), c.pos().y()
        self._saisie = {"k": c.k, "rot": c.rot, "d": max(1.0, math.hypot(pos.x() - cx, pos.y() - cy)),
                        "a": math.degrees(math.atan2(pos.y() - cy, pos.x() - cx))}

    def poignee_tiree(self, role, pos):
        c = self._calque(dire=False)
        s = getattr(self, "_saisie", None)
        if c is None or not s:
            return
        cx, cy = c.pos().x(), c.pos().y()
        if role == "coin":
            c.k = max(0.03, min(12.0, s["k"] * math.hypot(pos.x() - cx, pos.y() - cy) / s["d"]))
        elif role == "angle":
            c.rot = s["rot"] + math.degrees(math.atan2(pos.y() - cy, pos.x() - cx)) - s["a"]
        c.appliquer()

    def _poser(self, img, c):
        src, q = c.pour_poser()
        return AI.poser_quad(img, src, q)

    def choisir_angle_tete(self):
        """1.4.108 : la tête 3D de repère, tournée à la souris ; renvoie (png, angle en mots) ou None."""
        if getattr(self, "_test_angles_tete", None) is not None:
            angles = self._test_angles_tete
        else:
            from . import objet3d as O3
            from .dialogues_objet3d import DialogueTournerObjet
            d = DialogueTournerObjet(self, O3.tete_repere(), getattr(self, "_angles_tete", (-35.0, 0.0, 0.0, 0.45)),
                                     titre=_("Angle voulu : tournez la tête"),
                                     aide=_("Tournez cette tête comme la personne doit être tournée (glisser : gauche / droite, "
                                            "haut / bas ; « Pencher » : incliner). Elle est montrée à l'IA comme repère "
                                            "d'angle seulement ; la personne garde son visage et ses vêtements."),
                                     ok=_("Utiliser cet angle"))
            if not d.exec():
                return None
            angles = d.angles()
        self._angles_tete = tuple(angles)
        return AI.image_repere(*angles[:3])

    def nouvel_angle(self):
        c = self._calque()
        if c is None:
            return
        repere, sens = None, ""
        if self.c_angle.currentData() == "tete3d":
            r = self.choisir_angle_tete()
            if r is None:
                return
            repere, sens = r
        if not self._confirmer(2 if repere else 1, _("Redessiner l'objet : {a}", a=sens or self.c_angle.currentText())):
            return
        obj, params, mot, angle = c.img, self.params, self.moteur.currentData(), self.c_angle.currentData()

        def fin(nouv):
            self.memoriser()
            d = tempfile.mkdtemp(prefix="atelier-angle-")
            ch = AI.ecrire(nouv, os.path.join(d, "objet.png"))
            pos, k, rot = (c.pos().x(), c.pos().y()), c.k * c.img.shape[0] / max(1, nouv.shape[0]), c.rot
            self._retirer_calque(c)
            n = self._nouveau_calque(nouv, ch, pos, k)
            n.rot = rot
            n.appliquer()
            self.etat.setText(_("Redessiné par {m}. Pas comme voulu ? Retirez-le et recommencez.", m=self.moteur.currentText()))
        self._tache(lambda t: AI.nouvel_angle(params, obj, angle, mot, repere, sens), _("L'IA redessine l'objet…"), fin)

    # ---------------------------------------------------------------- 1.4.82 : objets en vraie 3D
    @staticmethod
    def _objet3d(source):
        """L'objet 3D : déjà lu (fait sur ce poste) ou à lire dans son fichier GLB."""
        from . import objet3d as O3
        return source if isinstance(source, O3.Objet3D) else O3.Objet3D.depuis_glb(source)

    def _poser_rendu3d(self, c, source, angles, glb=None):
        """Le calque prend le rendu de son objet 3D sous ces angles (sa place et sa taille à l'écran gardées)."""
        from . import objet3d as O3
        obj = self._objet3d(source)
        hauteur = int(max(c.img.shape[:2]) * 1.3)
        QApplication.setOverrideCursor(Qt.WaitCursor)              # 1.4.181 : une ou deux secondes en grande taille
        try:
            rendu = O3.recadrer_bgra(O3.rendre(obj, *angles[:3], taille=max(512, min(2048, hauteur)), lumiere=angles[3]))
        finally:
            QApplication.restoreOverrideCursor()
        d = tempfile.mkdtemp(prefix="atelier-3d-")
        ch = AI.ecrire(rendu, os.path.join(d, "objet3d.png"))
        pos = (c.pos().x(), c.pos().y())
        k = c.k * max(c.img.shape[:2]) / max(1, max(rendu.shape[:2]))
        self._retirer_calque(c)
        n = self._nouveau_calque(rendu, ch, pos, k)
        n.glb = source if isinstance(source, str) else (glb or getattr(c, "glb", None))
        n.obj3d, n.angles3d = obj, tuple(angles)
        n.origine3d, n.refs3d = getattr(c, "origine3d", None), getattr(c, "refs3d", ())
        return n

    def _tourner(self, c, source):
        from .dialogues_objet3d import DialogueTournerObjet
        try:
            obj = self._objet3d(source)
        except Exception as e:      # noqa: BLE001
            self.etat.setText(_("✕ Objet 3D illisible : {e}", e=texte_erreur(e)))
            return
        d = DialogueTournerObjet(self, obj, getattr(c, "angles3d", None) or (0.0, 0.0, 0.0, 0.35), finition=AI.PRIX_CLOUD,
                                 refs=getattr(c, "refs3d", ()), choisir_photos=self._photos_reference)
        if d.exec() != QDialog.Accepted:
            return
        self.memoriser()
        n = self._poser_rendu3d(c, obj, d.angles(), glb=source if isinstance(source, str) else None)
        n.refs3d = tuple(d.refs)
        if d.finir:
            self.finir_3d(n)
            return
        self.etat.setText(_("Objet tourné. « Harmoniser » accorde sa lumière au décor ; « Tourner en 3D… » le retourne sans frais."))

    def _photos_reference(self):
        from .widgets import ouvrir_fichiers
        return ouvrir_fichiers(self, _("Photos du même sujet (4 au plus)"), _("Images (*.png *.jpg *.jpeg *.webp)"), "images",
                               self.params)

    def finir_3d(self, c):
        """1.4.181 : l'objet tourné (basse définition) refait net par l'IA : le rendu 3D donne la pose, l'image d'origine et les
        photos en plus donnent l'aspect. L'objet garde sa 3D : on peut le retourner et refaire."""
        refs = [r for r in getattr(c, "refs3d", ()) if os.path.isfile(r)]
        origine = getattr(c, "origine3d", None)
        if not self._confirmer(1 + (origine is not None) + len(refs), _("Finir par l'IA l'objet tourné"), AI.PRIX_CLOUD):
            self.etat.setText(_("Objet tourné, sans la finition de l'IA."))
            return
        params, mot, rendu = self.params, self.moteur.currentData(), c.img

        def fin(net):
            if c not in self.calques:                      # retiré entre-temps : rien à remplacer
                return
            self.memoriser()
            ch = AI.ecrire(net, os.path.join(tempfile.mkdtemp(prefix="atelier-3d-"), "objet_fini.png"))
            k = c.k * max(c.img.shape[:2]) / max(1, max(net.shape[:2]))
            pos, rot = (c.pos().x(), c.pos().y()), c.rot
            self._retirer_calque(c)
            n = self._nouveau_calque(net, ch, pos, k)
            n.rot = rot
            n.glb, n.obj3d, n.angles3d = getattr(c, "glb", None), getattr(c, "obj3d", None), getattr(c, "angles3d", None)
            n.origine3d, n.refs3d = origine, tuple(refs)
            n.appliquer()
            self.etat.setText(_("Objet tourné et refait net par {m}. Pas ressemblant ? « Revenir d'une étape », ajoutez une photo de "
                                "plus et recommencez. « Harmoniser » accorde sa lumière au décor.", m=self.moteur.currentText()))
        self._tache(lambda t: AI.finir_angle(params, origine, rendu, refs, mot), _("L'IA refait l'objet net…"), fin)

    def tourner_3d(self):
        c = self._calque()
        if c is None:
            self.etat.setText(_("Choisissez d'abord un objet ajouté ou détaché (onglet Objets)."))
            return
        if getattr(c, "origine3d", None) is None and getattr(c, "obj3d", None) is None and not getattr(c, "glb", None):
            c.origine3d = c.img                            # l'aspect vrai, gardé pour la finition
        if getattr(c, "obj3d", None) is not None:
            self._tourner(c, c.obj3d)                  # déjà en 3D : rien à refaire ni à repayer
            return
        if getattr(c, "glb", None) and os.path.exists(c.glb):
            self._tourner(c, c.glb)
            return
        from . import objet3d as O3
        modele = self.c_3d.currentData()
        img, params = c.img, self.params
        if modele == "local":                          # 1.4.82 : TripoSR sur ce poste, gratuit
            m = O3.manque_local(params)
            if m:
                self.etat.setText("✕ " + m)
                return

            def fin_local(obj):
                c.obj3d = obj
                self._tourner(c, obj)
            self._tache(lambda t: O3.fabriquer_local(img, params, progression=t.avancer, arret=lambda: t.arret),
                        _("Fabrication de l'objet 3D sur ce poste…"), fin_local)
            return
        if not self._confirmer(1, _("Faire l'objet 3D ({m})", m=self.c_3d.currentText()), O3.prix(modele)):
            return
        sortie = os.path.join(tempfile.mkdtemp(prefix="atelier-3d-"), "objet.glb")

        def fin(glb):
            c.glb = glb
            self._tourner(c, glb)
        self._tache(lambda t: O3.fabriquer_cloud(params, img, sortie, modele, t.avancer, lambda: t.arret),
                    _("Fabrication de l'objet 3D…"), fin)

    def ouvrir_glb(self):
        from . import objet3d as O3
        from .widgets import ouvrir_fichier
        chemin = ouvrir_fichier(self, _("Ouvrir un objet 3D"), _("Objets 3D (*.glb)"), "objets3d", self.params)
        if not chemin:
            return
        try:
            rendu = O3.recadrer_bgra(O3.rendre(O3.Objet3D.depuis_glb(chemin), 0, 0, 0, 768))
        except Exception as e:      # noqa: BLE001
            self.etat.setText(_("✕ Objet 3D illisible : {e}", e=texte_erreur(e)))
            return
        d = tempfile.mkdtemp(prefix="atelier-3d-")
        self.memoriser()
        c = self._nouveau_calque(rendu, AI.ecrire(rendu, os.path.join(d, "objet3d.png")))
        c.glb, c.angles3d = chemin, (0.0, 0.0, 0.0, 0.35)
        self._tourner(c, chemin)

    def harmoniser_local(self):
        c = self._calque()
        if c is None:
            return
        compo, masque = self._poser(self.img, c)
        self._changer(AI.harmoniser_compo(self.img, compo, masque))
        self._retirer_calque(c)
        self.etat.setText(_("Lumière harmonisée sur ce poste. Pas assez naturel ? « Revenir d'une étape » puis « En cloud »."))

    def harmoniser_ic(self):
        """1.4.75 : IC-Light « fbc » : l'objet prend la lumière du décor, puis ombre de contact (sur ce poste)."""
        from . import labo_local as LL
        c = self._calque()
        if c is None:
            return
        m = LL.manque("lumiere")
        if m:
            self.etat.setText("✕ " + m)
            return
        manque_fbc = LL.a_completer("lumiere", "iclight_fbc")
        if manque_fbc:
            if QMessageBox.question(self, _("Harmoniser"), _("Harmoniser demande un complément du modèle « Refaire la lumière » : "
                                                             "environ {t} Mo à télécharger une fois. Télécharger maintenant ?",
                                                             t=max(1, manque_fbc // 1_000_000))) != QMessageBox.Yes:
                return
            self._tache(lambda t: LL.completer("lumiere", t.avancer, lambda: t.arret), _("Téléchargement du complément…"),
                        lambda _r: self.harmoniser_ic())
            return
        lent = LL.lent()
        if lent and QMessageBox.question(self, _("Harmoniser"), lent + "\n\n" + _("Lancer quand même ?")) != QMessageBox.Yes:
            return
        compo, masque = self._poser(self.img, c)
        fond = self.img
        self._graine = getattr(self, "_graine", 12345) + 1
        graine = self._graine

        def fin(r):
            self._changer(r)
            self._retirer_calque(c)
            self.etat.setText(_("Objet harmonisé avec le décor (IC-Light). Pas comme voulu ? « Revenir d'une étape » et relancez : "
                                "chaque essai diffère. « Avant / après » pour comparer."))
        self._tache(lambda t: LL.harmoniser(fond, compo, masque, "", graine, progression=t.avancer, arret=lambda: t.arret),
                    _("IC-Light harmonise l'objet avec le décor…"), fin)

    def harmoniser_cloud(self):
        c = self._calque()
        if c is None or not self._confirmer(3, _("Harmoniser la lumière de l'objet ajouté (3 variantes)")):
            return
        compo, masque = self._poser(self.img, c)
        params, mot = self.params, self.moteur.currentData()

        def fin(variantes):
            k = ChoixVariante(self, variantes).choisir()
            if k is not None:
                self._changer(variantes[k])
                self._retirer_calque(c)
                self.etat.setText(_("Variante {k} gardée.", k=k + 1))
        self._tache(lambda t: AI.harmoniser_cloud(params, compo, masque, mot, 3), _("Harmonisation en cloud (3 variantes)…"), fin)

    def refaire_lumiere(self):
        """1.4.73 : IC-Light sur ce poste ; l'objet garde sa place, sa taille et son angle."""
        from . import labo_local as LL
        c = self._calque()
        if c is None:
            return
        m = LL.manque("lumiere")
        if m:
            self.etat.setText("✕ " + m)
            return
        lent = LL.lent()
        if lent and QMessageBox.question(self, _("Refaire la lumière"), lent + "\n\n" + _("Lancer quand même ?")) != QMessageBox.Yes:
            return
        import cv2
        obj = c.img if c.img.shape[2] == 4 else cv2.cvtColor(c.img, cv2.COLOR_BGR2BGRA)
        direction = self.ic_dir.currentData()
        consigne = self.ic_autre.text().strip() or self.ic_amb.currentData()
        self._graine = getattr(self, "_graine", 12345) + 1           # un nouvel essai donne une autre variante
        graine = self._graine

        def fin(nouv):
            self.memoriser()
            d = tempfile.mkdtemp(prefix="atelier-lumiere-")
            ch = AI.ecrire(nouv, os.path.join(d, "objet.png"))
            pos, k, rot, lacet, tangage, miroir = (c.pos().x(), c.pos().y()), c.k, c.rot, c.lacet, c.tangage, c.miroir
            self._retirer_calque(c)
            n = self._nouveau_calque(nouv, ch, pos, k)
            n.rot, n.lacet, n.tangage, n.miroir = rot, lacet, tangage, miroir
            n.appliquer()
            self.etat.setText(_("Lumière de l'objet refaite. Pas comme voulu ? Retirez-le, ou relancez : chaque essai diffère."))
        self._tache(lambda t: LL.refaire_lumiere(obj, direction, consigne, graine, progression=t.avancer, arret=lambda: t.arret),
                    _("IC-Light refait la lumière de l'objet…"), fin)

    # ---------------------------------------------------------------- lumière : projecteurs
    def ajouter_projecteur(self):
        H, L = self.img.shape[:2]
        n = len(self.projecteurs)
        p = Projecteur(self.toile.scene_, (L * (0.12 + 0.2 * n) % L, H * 0.12), (L * 0.5, H * 0.55), self.b_couleur.text(),
                       self.l_force.value() / 100, self.l_largeur.value() / 100)
        self.projecteurs.append(p)
        self.l_proj.addItem(_("Projecteur {n}", n=len(self.projecteurs)))
        self.l_proj.setCurrentRow(len(self.projecteurs) - 1)
        self.r_deplacer.setChecked(True)
        self._outil_change(True)
        self.etat.setText(_("Glissez le projecteur (☀) là d'où vient la lumière, et le cercle là où elle tombe ; puis « Eclairer »."))

    def retirer_projecteur(self):
        i = self.l_proj.currentRow()
        if 0 <= i < len(self.projecteurs):
            self.projecteurs.pop(i).retirer(self.toile.scene_)
            self.l_proj.takeItem(i)
            for k in range(self.l_proj.count()):
                self.l_proj.item(k).setText(_("Projecteur {n}", n=k + 1))

    def _projecteur(self):
        i = self.l_proj.currentRow()
        return self.projecteurs[i] if 0 <= i < len(self.projecteurs) else None

    def _projecteur_choisi(self, i):
        for k, p in enumerate(self.projecteurs):
            p.peindre(k == i)
        p = self._projecteur()
        if p is None:
            return
        self._mettre_couleur(p.couleur, maj=False)
        for sl, val in ((self.l_force, p.force), (self.l_largeur, p.largeur)):
            sl.blockSignals(True)
            sl.setValue(int(val * 100))
            sl.blockSignals(False)

    def _regler_projecteur(self, *_a):
        p = self._projecteur()
        if p is not None:
            p.force, p.largeur = self.l_force.value() / 100, self.l_largeur.value() / 100

    def projecteurs_bougent(self):
        for p in self.projecteurs:
            p.maj()

    def _mettre_couleur(self, nom, maj=True):
        self.b_couleur.setText(nom)
        self.b_couleur.setStyleSheet(f"background:{nom};color:#000;padding:3px 10px")
        p = self._projecteur()
        if maj and p is not None:
            p.couleur = nom
            p.peindre(True)

    def _choisir_couleur(self):
        from PySide6.QtWidgets import QColorDialog
        q = QColorDialog.getColor(QColor(self.b_couleur.text()), self, _("Couleur de la lumière"))
        if q.isValid():
            self._mettre_couleur(q.name())

    def pipette(self, x, y):
        H, L = self.img.shape[:2]
        xi, yi = int(min(max(x, 0), L - 1)), int(min(max(y, 0), H - 1))
        zone = self.img[max(0, yi - 2):yi + 3, max(0, xi - 2):xi + 3, :3].reshape(-1, 3).mean(0)
        b, g, r = (int(v) for v in zone)
        self._mettre_couleur(f"#{r:02x}{g:02x}{b:02x}")
        self.etat.setText(_("Couleur prise : {c}.", c=f"#{r:02x}{g:02x}{b:02x}"))

    def eclairer(self):
        if not self.projecteurs:
            self.ajouter_projecteur()
            return
        ou = self.l_ou.currentData()
        img, masque = self.img, None
        c = None
        if ou == "objet":
            c = self._calque()
            if c is None:
                return
            img, masque = self._poser(self.img, c)
        elif ou == "zone":
            masque = self._masque()
            if masque is None:
                return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            r = AI.eclairer_projecteurs(img, [p.donnees() for p in self.projecteurs], masque, self.params)
        finally:
            QApplication.restoreOverrideCursor()
        if c is not None:
            self._retirer_calque(c)
        self._changer(r)
        self.etat.setText(_("Lumière posée. Trop forte ? « Revenir d'une étape » et baissez la force."))

    # ---------------------------------------------------------------- bibliothèque : placer / remplacer
    def placer_biblio(self):
        if not self._entrees:
            return
        m = self._masque(obligatoire=not self.e_quoi.text().strip())
        if m is None and not self.e_quoi.text().strip():
            return
        if not self.accord.isChecked():
            self.etat.setText(_("Cochez d'abord l'accord des personnes de l'image."))
            return
        import numpy as np
        zone, mode = None, "auto"
        if m is not None:
            ys, xs = np.nonzero(m > 127)
            H, L = m.shape
            zone, mode = (xs.min() / L, ys.min() / H, (xs.max() + 1) / L, (ys.max() + 1) / H), "place"
        entree = self._entrees[self.c_elem.currentIndex()]
        if not self._confirmer(1, _("Placer « {n} »", n=entree.get("nom", ""))):
            return
        from . import remplacer_element as R
        d = tempfile.mkdtemp(prefix="atelier-biblio-")
        src = AI.ecrire(self.img, os.path.join(d, "image.png"))
        params, quoi, att, ori = self.params, self.e_quoi.text(), self.e_attitude.text(), self.c_orient.currentData() or "fiche"
        self._tache(lambda t: R.remplacer(params, src, zone, quoi, entree, t.avancer, mode, ori, att),
                    _("Gemini place l'élément…"),
                    lambda ch: (self._changer(AI._a_la_taille(AI.lire(ch), self.img)),
                                self.etat.setText(_("Placé. Pas comme voulu ? « Revenir d'une étape », corrigez le cadre ou la phrase."))))

    # ---------------------------------------------------------------- réglages de base (1.4.129)
    # Philippe, 14/12 10h26 : « on a oublié des choses simples » ; rangé ici (sa réponse), brique reglages_image reprise par
    # PhilPic. Les curseurs montrent le résultat tout de suite, sans rien changer : « Appliquer » en fait une étape.
    def _onglet_reglages(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QFontComboBox, QSpinBox
        from . import reglages_image as RI
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(QLabel("<b>" + _("Lumière et couleurs") + "</b>"))
        lb = QLabel(_("Glissez un curseur : l'image change tout de suite, rien n'est encore modifié. Avec une zone peinte, seule "
                      "la zone change."))
        lb.setWordWrap(True)
        v.addWidget(lb)
        self.s_reglages, self._l_reglages = {}, {}
        self._minuteur_reglages = QTimer(self)
        self._minuteur_reglages.setSingleShot(True)
        self._minuteur_reglages.setInterval(60)
        self._minuteur_reglages.timeout.connect(self._apercu_reglages)
        for k, lib, bulle in (
                ("luminosite", _("Luminosité"), _("Eclaircit ou assombrit toute l'image")),
                ("contraste", _("Contraste"), _("Ecarte ou rapproche les tons clairs et les tons foncés")),
                ("ombres", _("Ombres"), _("Eclaircit ou assombrit seulement les parties sombres")),
                ("lumieres", _("Hautes lumières"), _("Eclaircit ou assombrit seulement les parties claires")),
                ("saturation", _("Saturation"), _("Couleurs plus vives ou plus ternes ; tout à gauche : noir et blanc")),
                ("vibrance", _("Vibrance"), _("Ravive surtout les couleurs ternes, sans forcer celles déjà vives (la peau reste "
                                              "naturelle)")),
                ("temperature", _("Température"), _("Balance des blancs : vers la gauche plus froid (bleu), vers la droite plus "
                                                    "chaud (orangé)")),
                ("teinte", _("Teinte"), _("Balance des blancs : vers la gauche plus vert, vers la droite plus magenta")),
                ("nettete", _("Netteté"), _("Vers la droite : contours plus nets ; vers la gauche : flou doux"))):
            h = QHBoxLayout()
            l1 = QLabel(lib)
            l1.setMinimumWidth(110)
            l1.setToolTip(bulle)
            s = QSlider(Qt.Horizontal)
            s.setRange(-100, 100)
            s.setToolTip(bulle)
            l2 = QLabel("0")
            l2.setMinimumWidth(34)
            l2.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            s.valueChanged.connect(lambda val, l2=l2: (l2.setText(f"{val:+d}" if val else "0"), self._minuteur_reglages.start()))
            h.addWidget(l1)
            h.addWidget(s, 1)
            h.addWidget(l2)
            v.addLayout(h)
            self.s_reglages[k], self._l_reglages[k] = s, l2
        h = QHBoxLayout()
        b = QPushButton(_("Auto"))
        b.setToolTip(_("Propose des réglages : tons étalés du plus sombre au plus clair, dominante de couleur adoucie ; les "
                       "curseurs se placent, vous corrigez"))
        b.clicked.connect(self.reglages_auto)
        h.addWidget(b)
        b = QPushButton(_("Remettre à zéro"))
        b.clicked.connect(self.reglages_zero)
        h.addWidget(b)
        self.b_appliquer_reglages = QPushButton(_("Appliquer les réglages"))
        self.b_appliquer_reglages.setToolTip(_("Les réglages deviennent une étape de l'image (« Revenir d'une étape » l'annule) ; "
                                               "les curseurs reviennent à zéro"))
        self.b_appliquer_reglages.clicked.connect(self.appliquer_reglages)
        h.addWidget(self.b_appliquer_reglages)
        v.addLayout(h)
        # ---- format
        v.addWidget(QLabel("<b>" + _("Format et taille") + "</b>"))
        h = QHBoxLayout()
        self.c_format = QComboBox()
        self.c_format.addItem(_("La zone peinte"), None)
        for nom, ratio in RI.FORMATS:
            self.c_format.addItem(nom, ratio)
        self.c_format.setToolTip(_("« La zone peinte » : le cadre qui entoure la zone. Un format : le plus grand cadre à ce "
                                   "format, centré sur la zone peinte s'il y en a une, sinon au milieu"))
        h.addWidget(self.c_format, 1)
        b = QPushButton(_("Recadrer"))
        b.setToolTip(_("Coupe les bords ; « Revenir d'une étape » les rend"))
        b.clicked.connect(self.recadrer)
        h.addWidget(b)
        v.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Largeur")))
        self.sp_largeur = QSpinBox()
        self.sp_largeur.setRange(16, 16000)
        self.sp_largeur.setSuffix(" px")
        self.sp_largeur.valueChanged.connect(lambda _v: self._maj_taille())
        h.addWidget(self.sp_largeur)
        self.l_hauteur = QLabel("")
        h.addWidget(self.l_hauteur, 1)
        b = QPushButton(_("Changer la taille"))
        b.setToolTip(_("L'image entière à cette largeur ; la hauteur suit, sans déformation"))
        b.clicked.connect(self.changer_taille)
        h.addWidget(b)
        v.addLayout(h)
        h = QHBoxLayout()
        for lib, bulle, f_ in ((_("↺ Quart de tour"), _("Un quart de tour vers la gauche"), lambda: self.tourner(-1)),
                               (_("↻ Quart de tour"), _("Un quart de tour vers la droite"), lambda: self.tourner(1)),
                               (_("⇅ Haut-bas"), _("Retourne l'image de haut en bas (gauche-droite : bouton « Retourner l'image "
                                                   "(miroir) » en bas)"), lambda: self.tourner(0))):
            b = QPushButton(lib)
            b.setToolTip(bulle)
            b.clicked.connect(f_)
            h.addWidget(b)
        v.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Redresser")))
        self.s_redresser = QSlider(Qt.Horizontal)
        self.s_redresser.setRange(-150, 150)
        self.s_redresser.setToolTip(_("Pour un horizon penché : de -15° à +15° ; les coins vides sont coupés"))
        self.l_redresser = QLabel("0°")
        self.l_redresser.setMinimumWidth(40)
        self.s_redresser.valueChanged.connect(lambda val: self.l_redresser.setText(f"{val / 10:+.1f}°".replace(".", ",") if val
                                                                                   else "0°"))
        h.addWidget(self.s_redresser, 1)
        h.addWidget(self.l_redresser)
        b = QPushButton(_("Redresser"))
        b.clicked.connect(self.redresser)
        h.addWidget(b)
        v.addLayout(h)
        # ---- texte
        v.addWidget(QLabel("<b>" + _("Texte") + "</b>"))
        self.e_texte = QLineEdit()
        self.e_texte.setPlaceholderText(_("Titre, légende, mention…"))
        v.addWidget(self.e_texte)
        h = QHBoxLayout()
        self.c_police = QFontComboBox()
        h.addWidget(self.c_police, 1)
        self._couleur_texte = "#ffffff"
        self.b_couleur_texte = QPushButton(_("Couleur"))
        self.b_couleur_texte.setStyleSheet("background:#ffffff; color:#000000")
        self.b_couleur_texte.clicked.connect(lambda: self.choisir_couleur_texte())
        h.addWidget(self.b_couleur_texte)
        self.x_contour = QCheckBox(_("Contour"))
        self.x_contour.setChecked(True)
        self.x_contour.setToolTip(_("Un contour sombre (ou clair sous un texte foncé) : lisible sur n'importe quel fond"))
        h.addWidget(self.x_contour)
        v.addLayout(h)
        b = QPushButton(_("Poser ce texte sur l'image"))
        b.setToolTip(_("Le texte arrive comme un objet : glissez-le, coins pour la taille, rond pour l'angle ; il reste modifiable "
                       "jusqu'à « Fusionner » ou « Garder cette image »"))
        b.clicked.connect(self.poser_texte)
        v.addWidget(b)
        # ---- copie
        v.addWidget(QLabel("<b>" + _("Enregistrer une copie") + "</b>"))
        b = QPushButton(_("Enregistrer sous (JPEG, PNG, WebP, PDF)…"))
        b.setToolTip(_("JPEG : photo légère ; PNG : transparence gardée ; WebP : léger pour le web ; PDF : à imprimer. L'atelier "
                       "reste ouvert"))
        b.clicked.connect(lambda: self.enregistrer_sous())
        v.addWidget(b)
        # ---- par lots (1.4.131)
        v.addWidget(QLabel("<b>" + _("Les mêmes réglages sur d'autres images (par lots)") + "</b>"))
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Enregistrées en")))
        self.c_lot = QComboBox()
        for nom, e in (("JPEG", ".jpg"), ("PNG", ".png"), ("WebP", ".webp")):
            self.c_lot.addItem(nom, e)
        h.addWidget(self.c_lot)
        b = QPushButton(_("Choisir les images…"))
        b.setToolTip(_("Les curseurs tels qu'ils sont, et la « Largeur » si elle est plus petite que l'image, sont appliqués à "
                       "chaque image choisie ; les copies vont dans un dossier que vous indiquez, les originaux ne changent pas"))
        b.clicked.connect(lambda: self.par_lots())
        h.addWidget(b, 1)
        v.addLayout(h)
        v.addStretch(1)
        self.onglets.addTab(w, _("Réglages"))
        self._maj_taille(initial=True)

    def _reglages(self):
        return {k: s.value() for k, s in getattr(self, "s_reglages", {}).items()}

    def _image_reglee(self):
        """L'image avec les réglages des curseurs (la zone peinte seule s'il y en a une)."""
        from . import reglages_image as RI
        r = self._reglages()
        if RI.est_neutre(r):
            return self.img
        m = self.toile.masque_np()
        return RI.appliquer(self.img, r, m if (m > 127).any() else None)

    def _apercu_reglages(self):
        from . import reglages_image as RI
        if not getattr(self, "s_reglages", None) or RI.est_neutre(self._reglages()):
            if getattr(self, "_apercu_actif", False):
                self._apercu_actif = False
                self.toile.fond.setPixmap(_qpix(self.img))
            return
        self._apercu_actif = True
        self.toile.fond.setPixmap(_qpix(self._image_reglee()))

    def reglages_zero(self):
        for s in self.s_reglages.values():
            s.setValue(0)
        self._apercu_reglages()

    def reglages_auto(self):
        from . import reglages_image as RI
        for k, val in RI.auto(self.img).items():
            self.s_reglages[k].setValue(val)
        self._apercu_reglages()
        self.etat.setText(_("Réglages proposés : corrigez les curseurs, puis « Appliquer les réglages »."))

    def appliquer_reglages(self):
        from . import reglages_image as RI
        if RI.est_neutre(self._reglages()):
            self.etat.setText(_("Aucun réglage à appliquer : glissez d'abord un curseur."))
            return
        img = self._image_reglee()
        m = self.toile.masque_np()
        if not (m > 127).any():
            self._noter({"quoi": "reglages", "r": dict(self._reglages())})
        for s in self.s_reglages.values():
            s.blockSignals(True)
            s.setValue(0)
            s.blockSignals(False)
        for l2 in self._l_reglages.values():
            l2.setText("0")
        self._apercu_actif = False
        self._changer(img)
        self.etat.setText(_("Réglages appliqués. « Avant / après » pour comparer ; « Revenir d'une étape » pour annuler."))

    def _changer_forme(self, img, texte):
        """Une étape qui change la taille de l'image (recadrage, taille, rotation)."""
        self.historique.append(self._etat())
        self.refaire.clear()
        self.img = img
        self.toile.charger(img)
        self._maj_boutons()
        self._maj_taille(initial=True)
        self._apercu_reglages()
        self.etat.setText(texte)

    def _forme_possible(self):
        if self.calques:
            self.etat.setText(_("Fusionnez d'abord les objets posés (onglet Objets › « Fusionner les objets dans l'image »)."))
            return False
        return True

    def _maj_taille(self, initial=False):
        H, L = self.img.shape[:2]
        if initial:
            self.sp_largeur.blockSignals(True)
            self.sp_largeur.setValue(L)
            self.sp_largeur.blockSignals(False)
        self.l_hauteur.setText(_("× {h} px (à présent {l} × {H})", h=max(1, round(H * self.sp_largeur.value() / L)), l=L, H=H))

    def recadrer(self):
        from . import reglages_image as RI
        if not self._forme_possible():
            return
        m = self.toile.masque_np()
        zone = RI.boite_du_masque(m)
        ratio = self.c_format.currentData()
        H, L = self.img.shape[:2]
        if ratio is None:
            if zone is None:
                self.etat.setText(_("Peignez d'abord la zone à garder (pinceau ou lasso), ou choisissez un format dans la liste."))
                return
            boite = zone
        else:
            boite = RI.boite_format((L, H), ratio, ((zone[0] + zone[2]) / 2, (zone[1] + zone[3]) / 2) if zone else None)
        if (boite[2] - boite[0], boite[3] - boite[1]) == (L, H):
            self.etat.setText(_("✕ L'image est déjà à ce format."))
            return
        try:
            img = RI.recadrer(self._image_sans_apercu(), boite)
        except ValueError:
            self.etat.setText(_("✕ La zone est trop petite pour recadrer."))
            return
        self._changer_forme(img, _("Recadrée : {l} × {h} px. « Revenir d'une étape » rend les bords.", l=img.shape[1],
                                   h=img.shape[0]))

    def _image_sans_apercu(self):
        return self.img

    def changer_taille(self):
        from . import reglages_image as RI
        if not self._forme_possible():
            return
        if self.sp_largeur.value() == self.img.shape[1]:
            self.etat.setText(_("✕ L'image a déjà cette largeur : changez d'abord le nombre."))
            return
        img = RI.redimensionner(self.img, largeur=self.sp_largeur.value())
        self._noter({"quoi": "taille", "largeur": int(self.sp_largeur.value())})
        self._changer_forme(img, _("Nouvelle taille : {l} × {h} px.", l=img.shape[1], h=img.shape[0]))

    def tourner(self, quarts):
        from . import reglages_image as RI
        if not self._forme_possible():
            return
        img = RI.tourner(self.img, quarts) if quarts else RI.retourner_haut_bas(self.img)
        self._noter({"quoi": "tourner", "quarts": int(quarts)} if quarts else {"quoi": "retourner"})
        self._changer_forme(img, _("Image tournée.") if quarts else _("Image retournée de haut en bas."))

    def redresser(self):
        from . import reglages_image as RI
        if not self._forme_possible():
            return
        a = self.s_redresser.value() / 10.0
        if not a:
            self.etat.setText(_("Glissez d'abord le curseur « Redresser » (de -15° à +15°)."))
            return
        img = RI.redresser(self.img, a)
        self.s_redresser.setValue(0)
        self._changer_forme(img, _("Image redressée ; les coins vides ont été coupés."))

    def choisir_couleur_texte(self, couleur=None):
        if not couleur:
            from PySide6.QtWidgets import QColorDialog
            c = QColorDialog.getColor(QColor(self._couleur_texte), self, _("Couleur du texte"))
            if not c.isValid():
                return
            couleur = c.name()
        self._couleur_texte = couleur
        clair = QColor(couleur).lightness() > 140
        self.b_couleur_texte.setStyleSheet(f"background:{couleur}; color:{'#000000' if clair else '#ffffff'}")

    def poser_texte(self):
        from . import reglages_image as RI
        t = self.e_texte.text().strip()
        if not t:
            self.etat.setText(_("Ecrivez d'abord le texte."))
            return
        clair = QColor(self._couleur_texte).lightness() > 140
        contour = ("#000000" if clair else "#ffffff") if self.x_contour.isChecked() else ""
        H, L = self.img.shape[:2]
        img = RI.texte_image(t, self.c_police.currentFont().family(), max(24, int(min(L, H) / 8)), self._couleur_texte, contour)
        self.memoriser()
        self._nouveau_calque(img, "", k=min(1.0, 0.8 * L / img.shape[1]))
        self.etat.setText(_("Texte posé : glissez-le, coins pour la taille. « Fusionner » ou « Garder cette image » le fixe."))

    def par_lots(self, fichiers=None, dossier=None):
        """1.4.131 : les réglages des curseurs, la largeur et le format, sur une série d'images."""
        from . import reglages_image as RI
        if fichiers is None:
            from .widgets import ouvrir_fichiers
            fichiers = ouvrir_fichiers(self, _("Images à régler"), _("Images (*.png *.jpg *.jpeg *.webp)"), "images", self.params)
        if not fichiers:
            return None
        if dossier is None:
            from .choix_dossier import choisir_dossier
            dossier = choisir_dossier(self, _("Dossier où ranger les copies"), os.path.dirname(fichiers[0]))
        if not dossier:
            return None
        r, ext = self._reglages(), self.c_lot.currentData()
        largeur = self.sp_largeur.value() if self.sp_largeur.value() < self.img.shape[1] else None

        def fait(res):
            faits, rates = res
            self.lot_resultat = res
            self.etat.setText(_("{n} image(s) enregistrée(s) dans {d}.", n=len(faits), d=dossier)
                              + (" " + _("{k} illisible(s) : {l}.", k=len(rates),
                                         l=", ".join(os.path.basename(f) for f, _e in rates[:4])) if rates else ""))
        return self._tache(lambda t: RI.par_lots(fichiers, dossier, r, largeur, ext, lambda fr: t.avancer(fr, ""), lambda: t.arret),
                           _("Réglage des images…"), fait)

    def enregistrer_sous(self, chemin=None):
        from . import reglages_image as RI
        if not chemin:
            from .widgets import enregistrer_fichier
            chemin = enregistrer_fichier(self, _("Enregistrer une copie"), "image.jpg",
                                         _("JPEG (*.jpg);;PNG (*.png);;WebP (*.webp);;PDF (*.pdf)"), "images", self.params)
            if not chemin:
                return None
        if os.path.splitext(chemin)[1].lower() not in RI.EXTENSIONS:
            chemin += ".jpg"
        img = self._image_reglee()
        for c in list(self.calques):
            img, _m = self._poser(img, c)
        try:
            RI.enregistrer(img, chemin)
        except Exception as e:
            self.etat.setText(_("✕ {e}", e=texte_erreur(e)))
            return None
        self.etat.setText(_("Copie enregistrée : {f}", f=chemin))
        return chemin

    # ---------------------------------------------------------------- éclaté en couches (1.4.129)
    # Philippe, 14/12 : l'effet « pile d'images » (le hamburger). Réponse : les couches de la photo, gratuit, sur ce poste.
    def _groupe_eclate(self, va):
        from PySide6.QtWidgets import QSpinBox
        va.addSpacing(6)
        # 1.4.250 (Philippe, 02/01/2027 : « tu mets l'image du hamburger et la fonction éclaté, tu as plusieurs images de l'éclaté ») : la façon conseillée
        va.addWidget(QLabel("<b>" + _("Eclaté par Blender (conseillé)") + "</b>"))
        lb = QLabel(_("L'IA regarde l'objet, retrouve ses pièces et invente celles qu'on ne voit pas ; Blender les écarte. Vous recevez plusieurs images "
                      "et la vidéo."))
        lb.setWordWrap(True)
        va.addWidget(lb)
        self.b_eclate_blender = QPushButton(_("Eclater cet objet…"))
        self.b_eclate_blender.setToolTip(_("Peignez l'objet s'il n'est pas seul dans l'image. Rien ne part avant votre clic dans la fenêtre suivante"))
        self.b_eclate_blender.clicked.connect(lambda: self.eclate_blender())
        va.addWidget(self.b_eclate_blender)
        va.addSpacing(6)
        va.addWidget(QLabel("<b>" + _("Eclaté en couches (pile d'images)") + "</b>"))
        lb = QLabel(_("L'objet est coupé en tranches là où sa couleur change (le pain, la salade, la viande…), puis les tranches "
                      "s'écartent. Gratuit, sur ce poste. Peignez l'objet, ou rien si son fond est uni ou transparent."))
        lb.setWordWrap(True)
        va.addWidget(lb)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Couches")))
        self.sp_couches = QSpinBox()
        self.sp_couches.setRange(2, 12)
        self.sp_couches.setValue(5)
        h.addWidget(self.sp_couches)
        self.c_sens_eclate = QComboBox()
        self.c_sens_eclate.addItem(_("De haut en bas"), "vertical")
        self.c_sens_eclate.addItem(_("De gauche à droite"), "horizontal")
        h.addWidget(self.c_sens_eclate, 1)
        va.addLayout(h)
        b = QPushButton(_("Découper en couches"))
        b.setToolTip(_("Chaque couche devient un objet : vous pouvez encore la déplacer, l'agrandir ou la retirer. « Revenir "
                       "d'une étape » rend l'image entière"))
        b.clicked.connect(self.decouper_couches)
        va.addWidget(b)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Ecart")))
        self.s_ecart = QSlider(Qt.Horizontal)
        self.s_ecart.setRange(0, 100)
        self.s_ecart.setValue(60)
        self.s_ecart.setToolTip(_("A gauche : l'objet assemblé ; à droite : les couches écartées au plus large"))
        self.s_ecart.valueChanged.connect(lambda _v: self._ecarter())
        h.addWidget(self.s_ecart, 1)
        va.addLayout(h)
        self.b_video_eclate = QPushButton(_("Vidéo de l'éclaté (les couches s'écartent)…"))
        self.b_video_eclate.setToolTip(_("Une vidéo de 3,5 s : l'objet assemblé, les couches qui s'écartent jusqu'à leur place "
                                         "actuelle, puis l'éclaté qui tient. Gratuit, sur ce poste"))
        self.b_video_eclate.clicked.connect(lambda: self.video_eclate())
        va.addWidget(self.b_video_eclate)
        # ---- 1.4.132 : l'éclaté par la vraie 3D (Philippe, 14/12 15h25 : « c'est l'histoire du Blender »)
        va.addSpacing(4)
        va.addWidget(QLabel("<b>" + _("Eclaté en vraie 3D (Blender), puis l'IA d'après la photo") + "</b>"))
        lb = QLabel(_("L'IA refait l'objet en pièces 3D d'après la photo, Blender les écarte et rend l'image (gratuit, sur ce "
                      "poste) ; au choix, l'IA repeint ce rendu avec la vraie matière de la photo. « Avant / après » compare."))
        lb.setWordWrap(True)
        va.addWidget(lb)
        h = QHBoxLayout()
        self.c_mouvement = QComboBox()
        from . import eclate_3d as E3
        for k, lib in E3.MOUVEMENTS:
            self.c_mouvement.addItem(lib, k)
        h.addWidget(self.c_mouvement, 1)
        self.c_hauteur_vue = QComboBox()
        for v, lib in E3.HAUTEURS:
            self.c_hauteur_vue.addItem(lib, v)
        self.c_hauteur_vue.setCurrentIndex(1)
        h.addWidget(self.c_hauteur_vue)
        va.addLayout(h)
        from . import pieces3d as P3
        self.b_e3d = QPushButton(_("Eclater en 3D (pièces par l'IA, environ {p} $)…", p=f"{P3.PRIX:.2f}".replace(".", ",")))
        self.b_e3d.setToolTip(_("Peignez l'objet (ou rien si son fond est uni). Les pièces 3D sont gardées : refaire avec un autre "
                                "écart ou une autre vue est ensuite gratuit"))
        self.b_e3d.clicked.connect(lambda: self.eclater_3d())
        va.addWidget(self.b_e3d)
        h = QHBoxLayout()
        self.b_e3d_refaire = QPushButton(_("Refaire (écart, vue) — gratuit"))
        self.b_e3d_refaire.setToolTip(_("Le même objet 3D rendu de nouveau avec l'« Ecart », le mouvement et la hauteur de vue choisis"))
        self.b_e3d_refaire.clicked.connect(lambda: self.rendre_3d())
        h.addWidget(self.b_e3d_refaire)
        self.b_e3d_video = QPushButton(_("Vidéo de l'explosion 3D…"))
        self.b_e3d_video.setToolTip(_("L'objet monté, puis les pièces qui partent et l'éclaté qui tient (3 s, gratuit, sur ce poste)"))
        self.b_e3d_video.clicked.connect(lambda: self.video_3d())
        h.addWidget(self.b_e3d_video)
        self.b_e3d_video_reel = QPushButton(_("Vidéo réaliste (Muse)…"))       # 1.4.162
        self.b_e3d_video_reel.setToolTip(_("La vidéo de l'explosion refaite par Muse Video 2 : chaque pièce garde sa place et "
                                           "son mouvement, et prend la vraie matière de la photo (clef fal.ai ; prix demandé "
                                           "avant)"))
        self.b_e3d_video_reel.clicked.connect(lambda: self.video_reelle_3d())
        h.addWidget(self.b_e3d_video_reel)
        va.addLayout(h)
        self.c_texture = QComboBox()                                        # 1.4.171 : textures rapides par défaut, fines au clic
        self.c_texture.addItem(_("Textures rapides (1K)"), "1K")
        self.c_texture.addItem(_("Textures fines (2K, un peu plus cher)"), "2K")
        self.c_texture.setToolTip(_("Rapide : image 1K, environ 0,04 $. Fine : 2K, environ 0,06 $ (Nano Banana 3 seulement)."))
        va.addWidget(self.c_texture)
        self.b_e3d_reel = QPushButton(_("Rendre réaliste d'après la photo (environ {p} $ + contrôle de l'IA)", p=f"{AI.PRIX_CLOUD:.2f}".replace(".", ",")))
        self.b_e3d_reel.setToolTip(_("L'IA cloud choisie en haut garde la place de chaque pièce et lui donne la matière de la photo "
                                     "(pain, salade, métal…). « Avant / après » avec l'étape d'avant compare"))
        self.b_e3d_reel.clicked.connect(lambda: self.realiser_3d())
        va.addWidget(self.b_e3d_reel)
        self._e3d = None
        self._maj_e3d()

    def eclate_blender(self):
        """L'objet peint (ou toute l'image) part dans la fenêtre de l'éclaté ; l'image ouverte ici ne change pas."""
        from types import SimpleNamespace
        from .dialogues_eclate import DialogueEclate
        import numpy as np
        from .config import dossier_donnees
        img, m = self._image_reglee(), self.toile.masque_np()
        if (m > 127).any():
            ys, xs = np.nonzero(m > 127)
            img = img[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        d = os.path.join(dossier_donnees(), "eclates")
        os.makedirs(d, exist_ok=True)
        photo = AI.ecrire(img, os.path.join(d, f"photo_{int(time.time() * 1000)}.png"))
        ajouter = getattr(self.hote, "garder_video", None)
        d = DialogueEclate(self, self.params, SimpleNamespace(ajouter=ajouter) if ajouter else None, photo)
        if not getattr(self, "_test_sans_question", False):
            d.exec()
        return d

    def _couches(self):
        return sorted((c for c in self.calques if getattr(c, "rang", None) is not None), key=lambda c: c.rang)

    def _masque_sujet(self, img, m):
        """Le sujet à éclater : la zone peinte, sinon ce qui n'est pas transparent, sinon le sujet trouvé sur ce poste."""
        import numpy as np
        if m is not None and (m > 127).any():
            return m
        if img.shape[2] == 4 and (img[:, :, 3] < 16).mean() > 0.05:
            return np.where(img[:, :, 3] > 16, 255, 0).astype(np.uint8)
        from . import fond
        return np.where(fond.retirer_fond(img)[0][:, :, 3] > 127, 255, 0).astype(np.uint8)

    def decouper_couches(self):
        from . import eclate_image as E
        if not self._forme_possible():
            return
        img, m = self._image_reglee(), self.toile.masque_np()
        n, sens = self.sp_couches.value(), self.c_sens_eclate.currentData()

        def calcul(t):
            masque = self._masque_sujet(img, m)
            if (masque > 127).mean() > 0.97 or not (masque > 127).any():
                raise ValueError(_("Je ne trouve pas l'objet : peignez-le (pinceau, lasso ou un clic dessus), puis recommencez."))
            try:
                return masque, E.tranches(img, masque, n, sens)
            except ValueError:
                raise ValueError(_("L'objet est trop petit pour {n} couches : peignez-le en entier ou demandez moins de couches.",
                                   n=n)) from None
        return self._tache(calcul, _("Découpage en couches…"), lambda r: self._poser_couches(img, r[0], r[1], sens))

    def _poser_couches(self, img, masque, tr, sens):
        from . import eclate_image as E
        H, L = img.shape[:2]
        toile, dx, dy = E.toile((L, H), E.couleur_fond(img, masque), 1.0, sens)
        self.historique.append(self._etat())
        self.refaire.clear()
        for s in getattr(self, "s_reglages", {}).values():          # les réglages visibles sont déjà dans les couches
            s.blockSignals(True), s.setValue(0), s.blockSignals(False)
        for l2 in getattr(self, "_l_reglages", {}).values():
            l2.setText("0")
        self._apercu_actif = False
        self.img = toile
        self.toile.charger(toile)
        self._eclate = {"sens": sens, "etendue": float(H if sens == "vertical" else L)}
        for i, (c, cx, cy) in enumerate(tr):
            q = self._nouveau_calque(c, "", pos=(cx + dx, cy + dy), k=1.0)
            q.repos, q.rang = (cx + dx, cy + dy), i
        self._maj_boutons()
        self._maj_taille(initial=True)
        self._ecarter()
        self.etat.setText(_("{n} couches. Réglez « Ecart », déplacez une couche à la main si besoin ; puis « Garder cette image » "
                            "ou « Vidéo de l'éclaté… ».", n=len(tr)))

    def _ecarter(self):
        from . import eclate_image as E
        cs, e = self._couches(), getattr(self, "_eclate", None)
        if not cs or not e:
            return
        for c, (x, y) in zip(cs, E.positions([c.repos for c in cs], self.s_ecart.value() / 100.0, e["etendue"], e["sens"])):
            c.setPos(x, y)
        self.maj_poignees()

    def video_eclate(self, sortie=None):
        from . import eclate_image as E
        cs = self._couches()
        if len(cs) < 2:
            self.etat.setText(_("Découpez d'abord l'objet en couches (« Découper en couches »)."))
            return None
        if not sortie:
            from .creations import dossier
            sortie = os.path.join(dossier(), f"éclaté {len(os.listdir(dossier()))}.mp4")
        fond, couches = self.img, [c.img for c in cs]
        depart, arrivee = [c.repos for c in cs], [(c.pos().x(), c.pos().y()) for c in cs]

        def fait(f):
            self.video_resultat = f
            if getattr(self.hote, "garder_video", None):
                self.hote.garder_video(f)
                self.etat.setText(_("Vidéo de l'éclaté ajoutée aux médias du projet : {f}", f=os.path.basename(f)))
            else:
                self.etat.setText(_("Vidéo de l'éclaté enregistrée : {f}", f=f))
        return self._tache(lambda t: E.video(fond, couches, depart, arrivee, sortie, progression=lambda fr: t.avancer(fr, "")),
                           _("Fabrication de la vidéo de l'éclaté…"), fait)

    # ---------------------------------------------------------------- éclaté en vraie 3D (1.4.132)
    def _maj_e3d(self):
        ok = self._e3d is not None
        for b in (self.b_e3d_refaire, self.b_e3d_video, self.b_e3d_reel, self.b_e3d_video_reel):
            b.setEnabled(ok)

    def _ecart_3d(self):
        return 0.2 + 1.3 * self.s_ecart.value() / 100.0

    def _blender_pret(self):
        """Blender sur ce poste, ou l'accord pour l'installer (gratuit, depuis blender.org) pendant le calcul."""
        from . import blender as BL
        if BL.trouver(self.params) or getattr(self, "_test_sans_question", False):
            return True
        return QMessageBox.question(self, _("Blender"), _("Blender n'est pas encore sur ce poste. L'installer maintenant depuis "
                                                          "blender.org (gratuit, environ {t} Mo) ?", t=BL.TAILLE_MO)) == QMessageBox.Yes

    def _choisir_vue(self, images):
        """L'indice de la face qui ressemble à la photo (None : abandon)."""
        return ChoixVariante(self, images).choisir()

    def eclater_3d(self):
        from . import eclate_3d as E3, pieces3d as P3
        if not self._forme_possible():
            return None
        m = self.toile.masque_np()
        img = self._image_reglee()
        d = tempfile.mkdtemp(prefix="atelier-eclate3d-")
        try:
            sujet = E3.sujet_pour_pieces(img, m if (m > 127).any() else None, d)
        except ValueError as e:
            self.etat.setText(str(e))
            return None
        paye = not P3.deja(sujet)
        if paye and not self._confirmer(1, _("Objet 3D en pièces d'après la photo (OmniPart)"), prix=P3.PRIX):
            return None
        if not self._blender_pret():
            return None
        params, fond, H = self.params, E3.couleur_fond(img), self.c_hauteur_vue.currentData()

        def calcul(t):
            from . import blender as BL
            if not BL.trouver(params):
                BL.installer(lambda f, txt="": t.avancer(0.05 + 0.25 * f, txt), lambda: t.arret)
            glb = P3.creer(params, sujet, lambda f, txt="": t.avancer(0.3 + 0.4 * f, txt), lambda: t.arret)
            t.avancer(0.75, _("Les quatre faces de l'objet (Blender)…"))
            return glb, E3.vues(params, glb, (img.shape[1], img.shape[0]), fond, H)

        def fini(r):
            glb, faces = r
            k = self._choisir_vue(faces)
            if k is None:
                self.etat.setText(_("Objet 3D gardé : « Refaire (écart, vue) » le rend sans nouvel envoi."))
                k = 0
            self._e3d = {"glb": glb, "photo": img, "fond": fond, "azimut": E3.VUES[k][0]}
            self._maj_e3d()
            self.rendre_3d()
        return self._tache(calcul, _("Objet 3D en pièces…"), fini)

    def rendre_3d(self):
        from . import eclate_3d as E3
        e = self._e3d
        if not e:
            return None
        params, ecart, mvt, H = self.params, self._ecart_3d(), self.c_mouvement.currentData(), self.c_hauteur_vue.currentData()
        photo = e["photo"]
        return self._tache(lambda t: E3.image(params, e["glb"], (photo.shape[1], photo.shape[0]), e["fond"], ecart, mvt,
                                              e["azimut"], H, lambda f, txt="": t.avancer(f, txt)),
                           _("Blender rend l'éclaté…"),
                           lambda rendu: self._changer_forme(rendu, _("Eclaté rendu par Blender. « Rendre réaliste d'après la "
                                                                      "photo » lui donne la vraie matière ; « Avant / après » "
                                                                      "compare.")))

    def realiser_3d(self):
        from . import eclate_3d as E3
        e = self._e3d
        if not e or not self._confirmer(2, _("Eclaté 3D repeint d'après la photo")):
            return None
        params, rendu, mot = self.params, self.img, self.moteur.currentData()
        self.c_ref.setCurrentIndex(self.c_ref.findData("etape"))
        reso = self.c_texture.currentData()

        def calcul(t):
            r = E3.realiser(params, rendu, e["photo"], mot, resolution=reso)
            try:
                verdict = E3.controler_realiste(params, r, e["photo"])         # 1.4.171 : l'IA contrôle le résultat
            except Exception:      # noqa: BLE001 : un contrôle raté ne perd pas l'image
                verdict = None
            return r, verdict

        def fini(rv):
            from . import controle_rendu as CR
            r, verdict = rv
            self._changer(r)
            self.etat.setText(_("Eclaté repeint. « Avant / après » (étape d'avant) compare avec le rendu 3D ; pas comme voulu : "
                                "« Revenir d'une étape ». ") + (CR.phrase(*verdict) if verdict else ""))
        return self._tache(calcul, _("L'IA repeint l'éclaté d'après la photo…"), fini)

    def video_3d(self, sortie=None):
        from . import eclate_3d as E3
        e = self._e3d
        if not e:
            return None
        if not sortie:
            from .creations import dossier
            sortie = os.path.join(dossier(), f"explosion 3D {len(os.listdir(dossier()))}.mp4")
        params, ecart, mvt, H = self.params, self._ecart_3d(), self.c_mouvement.currentData(), self.c_hauteur_vue.currentData()
        photo = e["photo"]

        def fait(f):
            self.video_resultat = f
            if getattr(self.hote, "garder_video", None):
                self.hote.garder_video(f)
                self.etat.setText(_("Vidéo de l'explosion 3D ajoutée aux médias du projet : {f}", f=os.path.basename(f)))
            else:
                self.etat.setText(_("Vidéo de l'explosion 3D enregistrée : {f}", f=f))
        return self._tache(lambda t: E3.video(params, e["glb"], (photo.shape[1], photo.shape[0]), e["fond"], sortie, ecart, mvt,
                                              e["azimut"], H, progression=lambda f, txt="": t.avancer(f, txt)),
                           _("Blender fabrique la vidéo de l'explosion…"), fait)

    def video_reelle_3d(self, sortie=None):
        """1.4.162 : la vidéo de l'explosion, rendue réelle par Muse d'après la photo."""
        from . import eclate_3d as E3
        e = self._e3d
        video = getattr(self, "video_resultat", None)
        if not e or not (video and os.path.exists(video)):
            self.etat.setText(_("Faites d'abord la « Vidéo de l'explosion 3D » : Muse la refait ensuite en vraie matière."))
            return None
        if not self.params.get("clef_fal"):
            self.etat.setText(_("Il faut une clef fal.ai : Edition › Préférences › IA."))
            return None
        p = E3.prix_video_reelle(video)
        ok = getattr(self, "_test_oui", None)
        if ok is None:
            ok = QMessageBox.question(self, _("Vidéo réaliste"), _(
                "Muse Video 2 refait la vidéo de l'explosion avec la vraie matière de la photo, chaque pièce à sa place. "
                "Environ {p} $ (votre compte fal.ai). Continuer ?", p=f"{p:.2f}".replace(".", ","))) == QMessageBox.Yes
        if not ok:
            return None
        if not sortie:
            sortie = os.path.splitext(video)[0] + " realiste.mp4"
        params, photo = self.params, e["photo"]

        def calcul(t):
            f = E3.video_reelle(params, video, photo, sortie, lambda fr, txt="": t.avancer(fr * 0.9, txt))
            try:
                t.avancer(0.93, _("L'IA contrôle la vidéo…"))
                verdict = E3.controler_video_reelle(params, f, photo)           # 1.4.171
            except Exception:      # noqa: BLE001
                verdict = None
            return f, verdict

        def fait(fv):
            from . import controle_rendu as CR
            f, verdict = fv
            self.video_resultat = f
            if getattr(self.hote, "garder_video", None):
                self.hote.garder_video(f)
            self.etat.setText(_("✓ Vidéo réaliste de l'explosion : {f}", f=os.path.basename(f)) + " "
                              + (CR.phrase(*verdict) if verdict else ""))
        return self._tache(calcul, _("Muse rend l'explosion réelle…"), fait)

    # ---------------------------------------------------------------- 1.4.143 : retouche (liste de Philippe du 15/12)
    def _onglet_retouche(self):
        from . import retouche_plus as RP
        w = QWidget()
        v = QVBoxLayout(w)
        # ---- 1.4.180 : retouches rapides (Philippe, 22/12 : « yeux rouges… plein de petites choses, en code on n'a rien »)
        v.addWidget(QLabel("<b>" + _("Retouches rapides (gratuit, sur ce poste)") + "</b>"))
        lb = QLabel(_("Un clic. Pour plus de précision, peignez d'abord la zone (les yeux, les dents, le visage, le ciel). "
                      "Résultat insuffisant ? « Revenir d'une étape », puis onglet Effacer › retouche toute prête du même nom, "
                      "en cloud : avec la zone peinte, rien d'autre ne change."))
        lb.setWordWrap(True)
        v.addWidget(lb)
        h = QHBoxLayout()
        for lib, fn, bulle in (
                (_("Yeux rouges"), self.yeux_rouges, _("Les pupilles rouges du flash redeviennent sombres ; le reflet reste")),
                (_("Boutons et taches"), self.imperfections, _("Les petites taches de la peau sont remplies par la peau voisine ; "
                                                               "le curseur « Lissage » règle la sensibilité")),
                (_("Blanchir les dents"), self.blanchir_dents, _("Peignez les dents : le jaune est retiré, les lèvres ne bougent pas")),
                (_("Trouver les fils et câbles"), self.trouver_fils, _("Les fils trouvés sont montrés en rouge : corrigez au pinceau "
                                                                       "ou à la gomme, puis onglet Effacer › « Effacer sur ce poste » "
                                                                       "ou « Effacer en cloud »"))):
            bq = QPushButton(lib)
            bq.setToolTip(bulle)
            bq.clicked.connect(fn)
            h.addWidget(bq)
        v.addLayout(h)
        v.addSpacing(4)
        # ---- peau
        v.addWidget(QLabel("<b>" + _("Peau (séparation de fréquences)") + "</b>"))
        lb = QLabel(_("Les taches et rougeurs sont lissées, le grain et les pores gardés : la peau reste vraie. Peignez le visage "
                      "(sans les yeux ni la bouche) ; sans zone, toute l'image."))
        lb.setWordWrap(True)
        v.addWidget(lb)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Lissage")))
        self.s_peau = QSlider(Qt.Horizontal)
        self.s_peau.setRange(10, 100)
        self.s_peau.setValue(60)
        h.addWidget(self.s_peau, 1)
        h.addWidget(QLabel(_("Grain gardé")))
        self.s_grain = QSlider(Qt.Horizontal)
        self.s_grain.setRange(0, 150)
        self.s_grain.setValue(100)
        h.addWidget(self.s_grain, 1)
        v.addLayout(h)
        b = QPushButton(_("Lisser la peau"))
        b.clicked.connect(self.lisser_peau)
        v.addWidget(b)
        v.addSpacing(4)
        # ---- maquillage
        v.addWidget(QLabel("<b>" + _("Maquillage") + "</b>"))
        lb = QLabel(_("Peignez les lèvres, les paupières ou les joues, choisissez une teinte : la lumière et le grain restent. "
                      "Pour un maquillage complet par l'IA : onglet Effacer, retouche dite en clair (« maquillage de soirée »)."))
        lb.setWordWrap(True)
        v.addWidget(lb)
        h = QHBoxLayout()
        self.c_teinte = QComboBox()
        for k, lib, bgr in RP.TEINTES:
            self.c_teinte.addItem(lib, bgr)
        self.c_teinte.addItem(_("Autre couleur…"), None)
        h.addWidget(self.c_teinte, 1)
        h.addWidget(QLabel(_("Intensité")))
        self.s_teinte = QSlider(Qt.Horizontal)
        self.s_teinte.setRange(5, 100)
        self.s_teinte.setValue(45)
        h.addWidget(self.s_teinte, 1)
        v.addLayout(h)
        b = QPushButton(_("Teinter la zone"))
        b.clicked.connect(self.maquiller)
        v.addWidget(b)
        v.addSpacing(4)
        # ---- déplacer
        v.addWidget(QLabel("<b>" + _("Déplacer un objet") + "</b>"))
        lb = QLabel(_("Peignez l'objet : il devient un objet à glisser, et sa place vide est remplie (LaMa sur ce poste s'il est "
                      "installé). « Fusionner » le pose à sa nouvelle place."))
        lb.setWordWrap(True)
        v.addWidget(lb)
        b = QPushButton(_("Déplacer la zone (sa place est remplie)"))
        b.clicked.connect(self.deplacer_zone)
        v.addWidget(b)
        v.addSpacing(4)
        # ---- filigrane
        v.addWidget(QLabel("<b>" + _("Filigrane") + "</b>"))
        h = QHBoxLayout()
        self.e_filigrane = QLineEdit()
        self.e_filigrane.setPlaceholderText(_("Texte (ex. : © Votre nom 2026)"))
        h.addWidget(self.e_filigrane, 1)
        self.b_logo_filigrane = QPushButton(_("Logo…"))
        self.b_logo_filigrane.setToolTip(_("Une image (PNG transparent de préférence) à la place du texte ; cliquez encore pour "
                                           "revenir au texte"))
        self.b_logo_filigrane.clicked.connect(lambda: self.choisir_logo_filigrane())
        h.addWidget(self.b_logo_filigrane)
        v.addLayout(h)
        h = QHBoxLayout()
        self.c_pos_filigrane = QComboBox()
        for k, lib in RP.POSITIONS:
            self.c_pos_filigrane.addItem(lib, k)
        h.addWidget(self.c_pos_filigrane, 1)
        h.addWidget(QLabel(_("Opacité")))
        self.s_op_filigrane = QSlider(Qt.Horizontal)
        self.s_op_filigrane.setRange(5, 100)
        self.s_op_filigrane.setValue(35)
        h.addWidget(self.s_op_filigrane, 1)
        h.addWidget(QLabel(_("Taille")))
        self.s_t_filigrane = QSlider(Qt.Horizontal)
        self.s_t_filigrane.setRange(5, 80)
        self.s_t_filigrane.setValue(22)
        h.addWidget(self.s_t_filigrane, 1)
        v.addLayout(h)
        b = QPushButton(_("Poser le filigrane"))
        b.clicked.connect(self.poser_filigrane)
        v.addWidget(b)
        self._logo_filigrane = ""
        v.addSpacing(4)
        # ---- exports
        v.addWidget(QLabel("<b>" + _("Exporter en plusieurs tailles") + "</b>"))
        from PySide6.QtWidgets import QGridLayout
        grille = QGridLayout()
        self.x_tailles = {}
        for n, (k, lib, _L, _H) in enumerate(RP.TAILLES):
            x = QCheckBox(lib)
            x.setChecked(k in ("web", "insta"))
            self.x_tailles[k] = x
            grille.addWidget(x, n // 2, n % 2)
        v.addLayout(grille)
        h = QHBoxLayout()
        self.c_ext_tailles = QComboBox()
        for e, lib in ((".jpg", "JPEG"), (".png", "PNG"), (".webp", "WebP")):
            self.c_ext_tailles.addItem(lib, e)
        h.addWidget(self.c_ext_tailles)
        b = QPushButton(_("Exporter les tailles cochées…"))
        b.clicked.connect(lambda: self.exporter_tailles())
        h.addWidget(b, 1)
        v.addLayout(h)
        v.addSpacing(4)
        # ---- suites d'actions
        v.addWidget(QLabel("<b>" + _("Suites d'actions") + "</b>"))
        lb = QLabel(_("« Enregistrer » puis faites vos retouches (réglages, peau, filigrane, taille, rotation) ; « Arrêter » les "
                      "garde sous un nom. Rejouez-les sur une image ou sur un dossier entier. Les retouches d'une zone peinte "
                      "ne s'enregistrent pas (elles dépendent de l'image)."))
        lb.setWordWrap(True)
        v.addWidget(lb)
        h = QHBoxLayout()
        self.b_enreg = QPushButton(_("● Enregistrer"))
        self.b_enreg.clicked.connect(lambda: self.basculer_enregistrement())
        h.addWidget(self.b_enreg)
        self.c_actions = QComboBox()
        h.addWidget(self.c_actions, 1)
        v.addLayout(h)
        h = QHBoxLayout()
        b = QPushButton(_("Jouer sur cette image"))
        b.clicked.connect(lambda: self.jouer_action())
        h.addWidget(b)
        b = QPushButton(_("Jouer sur des fichiers…"))
        b.clicked.connect(lambda: self.jouer_action_lots())
        h.addWidget(b)
        b = QPushButton(_("Oublier"))
        b.clicked.connect(self.oublier_action)
        h.addWidget(b)
        v.addLayout(h)
        self.l_action = QLabel("")
        self.l_action.setWordWrap(True)
        self.l_action.setStyleSheet("color:#999")
        v.addWidget(self.l_action)
        self.c_actions.currentIndexChanged.connect(lambda _i: self._maj_action())
        v.addStretch(1)
        self._enreg = None
        self._remplir_actions()
        self.onglets.addTab(w, _("Retouche"))

    def _noter(self, etape):
        if getattr(self, "_enreg", None) is not None:
            self._enreg.append(etape)
            self.b_enreg.setText(_("■ Arrêter ({n})", n=len(self._enreg)))

    def lisser_peau(self):
        from . import retouche_plus as RP
        m = self.toile.masque_np()
        zone = m if (m > 127).any() else None
        f, g = self.s_peau.value() / 100.0, self.s_grain.value() / 100.0
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            img = RP.lisser_peau(self._image_reglee(), zone, f, g)
        finally:
            QApplication.restoreOverrideCursor()
        if zone is None:
            self._noter({"quoi": "peau", "force": f, "grain": g})
        self._changer(img)
        self.etat.setText(_("Peau lissée, grain gardé. « Avant / après » pour comparer ; trop lisse : baissez « Lissage » ou montez "
                            "« Grain gardé » et recommencez après « Revenir d'une étape »."))

    # ---- 1.4.180 : retouches rapides
    def _zone_peinte(self):
        m = self.toile.masque_np()
        return m if (m > 127).any() else None

    def yeux_rouges(self):
        from . import retouche_plus as RP
        img, n = RP.yeux_rouges(self._image_reglee(), self._zone_peinte())
        if not n:
            self.etat.setText(_("Aucune pupille rouge trouvée. Peignez les yeux et recommencez, ou onglet Effacer › retouche toute "
                                "prête « Yeux rouges » (cloud)."))
            return 0
        self._changer(img)
        self.etat.setText(_("Yeux rouges corrigés ({n}). « Avant / après » pour comparer.", n=n))
        return n

    def imperfections(self):
        from . import retouche_plus as RP
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            img, n = RP.imperfections(self._image_reglee(), self._zone_peinte(), self.s_peau.value() / 100.0)
        finally:
            QApplication.restoreOverrideCursor()
        if not n:
            self.etat.setText(_("Aucune petite tache trouvée. Montez « Lissage » (sensibilité) ou peignez la zone, puis recommencez."))
            return 0
        self._changer(img)
        self.etat.setText(_("{n} petite(s) tache(s) retirée(s). Trop ou pas assez ? « Revenir d'une étape », réglez « Lissage », "
                            "ou peignez seulement le visage.", n=n))
        return n

    def blanchir_dents(self):
        from . import retouche_plus as RP
        m = self._zone_peinte()
        if m is None:
            self.etat.setText(_("Peignez d'abord les dents (un trait large suffit : les lèvres ne sont pas touchées)."))
            return False
        self._changer(RP.blanchir_dents(self._image_reglee(), m, 0.6))
        self.etat.setText(_("Dents blanchies. Encore ? Recommencez ; trop : « Revenir d'une étape »."))
        return True

    def trouver_fils(self):
        from . import retouche_plus as RP
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            m = RP.trouver_fils(self._image_reglee(), self._zone_peinte())
        finally:
            QApplication.restoreOverrideCursor()
        if not m.any():
            self.etat.setText(_("Aucun fil trouvé sur ce poste (fond trop chargé ?). Onglet Effacer : « Repérer les distractions » "
                                "ou la retouche toute prête « Fils et câbles » (cloud)."))
            return False
        self.toile.poser_masque(m)
        self.etat.setText(_("Fils trouvés, en rouge : vérifiez, corrigez au pinceau ou à la gomme, puis onglet Effacer › « Effacer "
                            "sur ce poste » (gratuit) ou « Effacer en cloud »."))
        return True

    def maquiller(self):
        from . import retouche_plus as RP
        m = self.toile.masque_np()
        if not (m > 127).any():
            self.etat.setText(_("Peignez d'abord la zone à maquiller (lèvres, paupières, joues)."))
            return
        bgr = self.c_teinte.currentData()
        if bgr is None:
            from PySide6.QtWidgets import QColorDialog
            c = getattr(self, "_test_teinte", None) or QColorDialog.getColor(QColor(190, 30, 40), self, _("Teinte du maquillage"))
            if not c.isValid():
                return
            bgr = (c.blue(), c.green(), c.red())
        self._changer(RP.teinter(self._image_reglee(), m, tuple(int(x) for x in bgr), self.s_teinte.value() / 100.0))
        self.etat.setText(_("Zone teintée. Trop fort : « Revenir d'une étape » et baissez « Intensité »."))

    def deplacer_zone(self):
        """La zone devient un objet à glisser ; sa place est remplie (LaMa sur ce poste s'il est installé, sinon OpenCV) :
        c'est « Détacher » de l'onglet Objets, mis ici sous son nom de Photoshop (« déplacement basé sur le contenu »)."""
        self.detacher()

    def choisir_logo_filigrane(self, chemin=None):
        if self._logo_filigrane and not chemin:
            self._logo_filigrane = ""
            self.b_logo_filigrane.setText(_("Logo…"))
            return
        if not chemin:
            from .widgets import ouvrir_fichier
            chemin = ouvrir_fichier(self, _("Logo du filigrane"), _("Images (*.png *.jpg *.jpeg *.webp)"), "images", self.params)
        if chemin:
            self._logo_filigrane = chemin
            self.b_logo_filigrane.setText(_("Logo : {f} ✕", f=os.path.basename(chemin)[:18]))

    def poser_filigrane(self):
        from . import retouche_plus as RP
        texte = self.e_filigrane.text().strip()
        if not texte and not self._logo_filigrane:
            self.etat.setText(_("Ecrivez le texte du filigrane, ou choisissez un logo."))
            return
        etape = {"quoi": "filigrane", "texte": texte, "logo": self._logo_filigrane, "couleur": self._couleur_texte
                 if getattr(self, "_couleur_texte", None) else "#ffffff",
                 "position": self.c_pos_filigrane.currentData(), "opacite": self.s_op_filigrane.value() / 100.0,
                 "taille": self.s_t_filigrane.value() / 100.0}
        try:
            img = RP.jouer(self._image_reglee(), [etape])
        except Exception as e:      # noqa: BLE001
            self.etat.setText(_("✕ {e}", e=texte_erreur(e)))
            return
        self._noter(etape)
        self._changer(img)
        self.etat.setText(_("Filigrane posé. La couleur du texte est celle de l'onglet Réglages (« Couleur du texte »)."))

    def exporter_tailles(self, dossier=None):
        from . import retouche_plus as RP
        cles = [k for k, x in self.x_tailles.items() if x.isChecked()]
        if not cles:
            self.etat.setText(_("Cochez au moins une taille."))
            return None
        if dossier is None:
            from .choix_dossier import choisir_dossier
            dossier = choisir_dossier(self, _("Dossier des copies"), os.path.dirname(self.chemin_source or ""))
        if not dossier:
            return None
        img = self._image_reglee()
        for c in list(self.calques):
            img, _m = self._poser(img, c)
        nom = os.path.splitext(os.path.basename(self.chemin_source or "image"))[0] or "image"
        try:
            faits = RP.exporter_tailles(img, dossier, nom, cles, self.c_ext_tailles.currentData())
        except Exception as e:      # noqa: BLE001
            self.etat.setText(_("✕ {e}", e=texte_erreur(e)))
            return None
        self.etat.setText(_("{n} copie(s) enregistrée(s) dans {d}.", n=len(faits), d=dossier))
        return faits

    def _remplir_actions(self, choisir=None):
        from . import retouche_plus as RP
        self.c_actions.blockSignals(True)
        self.c_actions.clear()
        for nom in sorted(RP.actions(), key=str.lower):
            self.c_actions.addItem(nom, nom)
        if not self.c_actions.count():
            self.c_actions.addItem(_("(aucune suite enregistrée)"), None)
        i = self.c_actions.findData(choisir) if choisir else 0
        self.c_actions.setCurrentIndex(max(0, i))
        self.c_actions.blockSignals(False)
        self._maj_action()

    def _maj_action(self):
        from . import retouche_plus as RP
        nom = self.c_actions.currentData()
        self.l_action.setText(RP.resume(RP.actions().get(nom, [])) if nom else "")

    def basculer_enregistrement(self, nom=None):
        from . import retouche_plus as RP
        if self._enreg is None:
            self._enreg = []
            self.b_enreg.setText(_("■ Arrêter (0)"))
            self.etat.setText(_("Enregistrement : faites vos retouches, puis « Arrêter »."))
            return None
        etapes, self._enreg = self._enreg, None
        self.b_enreg.setText(_("● Enregistrer"))
        if not etapes:
            self.etat.setText(_("Rien n'a été enregistré."))
            return None
        if nom is None:
            from PySide6.QtWidgets import QInputDialog
            nom, ok = QInputDialog.getText(self, _("Suite d'actions"), _("Nom de la suite :"), QLineEdit.Normal,
                                           _("Ma suite"))
            if not ok or not nom.strip():
                return None
        RP.garder_action(nom.strip(), etapes)
        self._remplir_actions(nom.strip())
        self.etat.setText(_("Suite « {n} » gardée : {r}.", n=nom.strip(), r=RP.resume(etapes)))
        return nom.strip()

    def jouer_action(self):
        from . import retouche_plus as RP
        etapes = RP.actions().get(self.c_actions.currentData() or "", [])
        if not etapes:
            self.etat.setText(_("Choisissez d'abord une suite enregistrée."))
            return
        if not self._forme_possible():
            return
        img = RP.jouer(self.img, etapes)
        self._changer_forme(img, _("Suite « {n} » jouée : {r}.", n=self.c_actions.currentData(), r=RP.resume(etapes)))

    def jouer_action_lots(self, fichiers=None, dossier=None):
        from . import retouche_plus as RP
        etapes = RP.actions().get(self.c_actions.currentData() or "", [])
        if not etapes:
            self.etat.setText(_("Choisissez d'abord une suite enregistrée."))
            return None
        if fichiers is None:
            from .widgets import ouvrir_fichiers
            fichiers = ouvrir_fichiers(self, _("Images à traiter"), _("Images (*.png *.jpg *.jpeg *.webp)"), "images", self.params)
        if not fichiers:
            return None
        if dossier is None:
            from .choix_dossier import choisir_dossier
            dossier = choisir_dossier(self, _("Dossier où ranger les copies"), os.path.dirname(fichiers[0]))
        if not dossier:
            return None
        ext = self.c_ext_tailles.currentData()

        def fait(res):
            faits, rates = res
            self.lot_resultat = res
            self.etat.setText(_("{n} image(s) enregistrée(s) dans {d}.", n=len(faits), d=dossier)
                              + (" " + _("{k} illisible(s) : {l}.", k=len(rates),
                                         l=", ".join(os.path.basename(f) for f, _e in rates[:4])) if rates else ""))
        return self._tache(lambda t: RP.jouer_lots(fichiers, dossier, etapes, ext, lambda fr: t.avancer(fr, ""), lambda: t.arret),
                           _("Suite d'actions sur les images…"), fait)

    def oublier_action(self):
        from . import retouche_plus as RP
        nom = self.c_actions.currentData()
        if not nom:
            return
        if not getattr(self, "_test_oui", False) and QMessageBox.question(
                self, _("Suite d'actions"), _("Oublier la suite « {n} » ?", n=nom)) != QMessageBox.Yes:
            return
        RP.oublier_action(nom)
        self._remplir_actions()

    # ---------------------------------------------------------------- déformer et sélectionner finement (1.4.133)
    # Philippe, 14/12 15h25 : « fluidité, marionnette, point de fuite ; sélections fines (plume, cheveux) : de suite à faire ».
    def _onglets_deformer_selection(self):
        from . import deformer_image as DF
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(QLabel("<b>" + _("Fluidité") + "</b>"))
        lb = QLabel(_("Outil « Fluidité » (à gauche), puis glissez dans l'image : chaque trait est une étape (« Revenir » "
                      "l'annule). Taille : le curseur « Taille du pinceau »."))
        lb.setWordWrap(True)
        v.addWidget(lb)
        h = QHBoxLayout()
        self.c_fluide = QComboBox()
        for k, lib in zip(DF.MODES, (_("Pousser"), _("Gonfler"), _("Pincer"), _("Tourner"))):
            self.c_fluide.addItem(lib, k)
        h.addWidget(self.c_fluide, 1)
        h.addWidget(QLabel(_("Force")))
        self.s_fluide = QSlider(Qt.Horizontal)
        self.s_fluide.setRange(5, 100)
        self.s_fluide.setValue(50)
        h.addWidget(self.s_fluide, 1)
        v.addLayout(h)
        self.x_proteger = QCheckBox(_("Protéger la zone rouge (rien n'y bouge)"))
        self.x_proteger.setToolTip(_("Peignez d'abord ce qui ne doit pas se déformer (un visage, un logo, un bord droit) : la "
                                     "fluidité s'arrête doucement à son bord"))
        v.addWidget(self.x_proteger)
        v.addSpacing(4)
        v.addWidget(QLabel("<b>" + _("Marionnette") + "</b>"))
        lb = QLabel(_("Outil « Epingles » : un clic pose une épingle, glisser la déplace, clic droit la retire. Posez-en sur ce "
                      "qui ne doit pas bouger, puis déplacez les autres : le reste suit sans se tordre."))
        lb.setWordWrap(True)
        v.addWidget(lb)
        h = QHBoxLayout()
        self.b_mario_ok = QPushButton(_("Appliquer la marionnette"))
        self.b_mario_ok.clicked.connect(self.appliquer_marionnette)
        h.addWidget(self.b_mario_ok)
        b = QPushButton(_("Retirer les épingles"))
        b.clicked.connect(self.retirer_epingles)
        h.addWidget(b)
        v.addLayout(h)
        v.addSpacing(4)
        v.addWidget(QLabel("<b>" + _("Perspective et point de fuite") + "</b>"))
        lb = QLabel(_("Outil « Plan » : quatre clics aux coins d'une surface plate (façade, tableau, sol, écran) ; les coins se "
                      "déplacent ensuite, clic droit en retire un."))
        lb.setWordWrap(True)
        v.addWidget(lb)
        b = QPushButton(_("Redresser la perspective"))
        b.setToolTip(_("Le plan devient un rectangle droit : une façade penchée se redresse, un tableau pris de biais se remet "
                       "de face"))
        b.clicked.connect(self.redresser_plan)
        v.addWidget(b)
        b = QPushButton(_("Poser l'objet choisi dans ce plan"))
        b.setToolTip(_("L'objet ajouté (onglet Objets : image, logo, texte) est posé dans le plan, en perspective, comme une "
                       "affiche sur un mur"))
        b.clicked.connect(self.poser_dans_plan)
        v.addWidget(b)
        b = QPushButton(_("Effacer le plan"))
        b.clicked.connect(self.effacer_plan)
        v.addWidget(b)
        v.addStretch(1)
        self.onglets.addTab(w, _("Déformer"))
        # ---- sélection
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(QLabel("<b>" + _("Plume") + "</b>"))
        lb = QLabel(_("Outil « Plume » : un clic par point le long du contour ; cliquer-glisser en posant un point tire ses "
                      "poignées de courbe ; glisser un point le déplace, Maj + glisser refait ses poignées. Un clic sur le premier "
                      "point (ou un double-clic) ferme la zone. Clic droit : retirer le dernier point."))
        lb.setWordWrap(True)
        v.addWidget(lb)
        self.x_plume_douce = QCheckBox(_("Courbes douces entre les points"))
        self.x_plume_douce.setChecked(True)
        self.x_plume_douce.toggled.connect(lambda _on: self._dessiner_plume())
        v.addWidget(self.x_plume_douce)
        b = QPushButton(_("Fermer le tracé en zone"))
        b.clicked.connect(lambda: self.fermer_plume())
        v.addWidget(b)
        v.addSpacing(4)
        v.addWidget(QLabel("<b>" + _("Affiner") + "</b>"))
        v.addWidget(QLabel("<b>" + _("Détourer (retirer le fond)") + "</b>"))          # 1.4.135
        lb = QLabel(_("Le sujet est trouvé tout seul (en rouge) ; corrigez au pinceau, à la gomme ou au lasso, collez au contour "
                      "avec « Affiner le contour », puis gardez seulement la zone."))
        lb.setWordWrap(True)
        v.addWidget(lb)
        b = QPushButton(_("Choisir le sujet automatiquement"))
        b.clicked.connect(lambda: self.sujet_automatique())
        v.addWidget(b)
        h = QHBoxLayout()
        b = QPushButton(_("Garder seulement la zone (fond transparent)"))
        b.setToolTip(_("Tout ce qui n'est pas en rouge devient transparent ; le bord progressif de « Affiner le contour » est gardé"))
        b.clicked.connect(self.garder_zone_seule)
        h.addWidget(b, 1)
        self.x_recadrer_sujet = QCheckBox(_("Recadrer au sujet"))
        self.x_recadrer_sujet.setChecked(True)
        h.addWidget(self.x_recadrer_sujet)
        v.addLayout(h)
        b = QPushButton(_("Affiner le contour (cheveux, fourrure, feuillage)"))
        b.setToolTip(_("Le bord de la zone choisie suit les détails de l'image et devient progressif ; « Détacher », « Effacer » "
                       "et « Retirer le fond » s'en servent"))
        b.clicked.connect(self.affiner_contour)
        v.addWidget(b)
        v.addSpacing(4)
        v.addWidget(QLabel("<b>" + _("Par couleur ou par lumière") + "</b>"))
        lb = QLabel(_("Outil « Par couleur » : un clic sur une couleur choisit tout ce qui lui ressemble (clic droit : retirer)."))
        lb.setWordWrap(True)
        v.addWidget(lb)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Tolérance")))
        self.s_tolerance = QSlider(Qt.Horizontal)
        self.s_tolerance.setRange(3, 80)
        self.s_tolerance.setValue(22)
        h.addWidget(self.s_tolerance, 1)
        self.x_contigu = QCheckBox(_("Seulement la tache cliquée"))
        h.addWidget(self.x_contigu)
        v.addLayout(h)
        h = QHBoxLayout()
        for k, lib in (("lumieres", _("Hautes lumières")), ("moyens", _("Tons moyens")), ("ombres", _("Ombres"))):
            b = QPushButton(lib)
            b.setToolTip(_("Choisit les zones claires, moyennes ou sombres de l'image, à bord progressif (pour les régler à part "
                           "dans l'onglet « Réglages »)"))
            b.clicked.connect(lambda _c=False, k=k: self.choisir_luminosite(k))
            h.addWidget(b)
        v.addLayout(h)
        v.addSpacing(4)
        v.addWidget(QLabel("<b>" + _("Par couche de couleur") + "</b>"))           # 1.4.143
        lb = QLabel(_("Une couche (rouge, vert, bleu, luminosité, saturation) devient la sélection : le ciel dans le bleu, la "
                      "peau dans le rouge, des cheveux sur un fond clair dans la luminosité."))
        lb.setWordWrap(True)
        v.addWidget(lb)
        from . import retouche_plus as RP
        h = QHBoxLayout()
        self.c_couche = QComboBox()
        for k, lib in RP.COUCHES:
            self.c_couche.addItem(lib, k)
        h.addWidget(self.c_couche, 1)
        h.addWidget(QLabel(_("Seuil")))
        self.s_couche = QSlider(Qt.Horizontal)
        self.s_couche.setRange(0, 255)
        self.s_couche.setValue(128)
        h.addWidget(self.s_couche, 1)
        self.x_couche_sombre = QCheckBox(_("Le sombre"))
        self.x_couche_sombre.setToolTip(_("Coché : ce qui est sous le seuil ; décoché : ce qui est au-dessus"))
        h.addWidget(self.x_couche_sombre)
        v.addLayout(h)
        b = QPushButton(_("Choisir par couche"))
        b.clicked.connect(self.choisir_par_couche)
        v.addWidget(b)
        v.addStretch(1)
        self.onglets.addTab(w, _("Sélection"))
        self._fluide = None
        self.epingles, self._epingle_tenue = [], None
        self.plan, self._plan_tenu, self._plan_items = [], None, []
        self.plume, self._plume_items = [], []
        self.plume_poignees, self._plume_tenu = {}, None

    # ---- outils de la toile (appelés par Toile)
    def outil_presse(self, o, pos, droit):
        x, y = pos.x(), pos.y()
        if o == "fluidite":
            from . import deformer_image as DF
            m = self.toile.masque_np() if self.x_proteger.isChecked() else None
            self._protege = m if m is not None and (m > 127).any() else None
            self._fluide = DF.Fluidite(self._image_reglee(), protege=self._protege)
            self._fluide_dernier = (x, y)
            self._fluide_pas((x, y))
        elif o == "epingles":
            self._epingle_presse(x, y, droit)
        elif o == "plan":
            self._plan_presse(x, y, droit)
        elif o == "plume":
            self._plume_presse(x, y, droit)
        elif o == "couleur":
            from . import selection_image as SI
            m = SI.par_couleur(self._image_reglee(), x, y, self.s_tolerance.value(), self.x_contigu.isChecked())
            self.toile.ajouter_masque(m, retirer=droit)
            self.etat.setText(_("Couleur choisie ; un autre clic ajoute, clic droit retire. « Tolérance » : plus ou moins large."))

    def outil_tire(self, o, pos):
        x, y = pos.x(), pos.y()
        if o == "fluidite" and self._fluide is not None:
            self._fluide_pas((x, y))
        elif o == "epingles" and self._epingle_tenue is not None:
            self.epingles[self._epingle_tenue][1] = (x, y)
            self._dessiner_epingles()
            self._apercu_marionnette()
        elif o == "plan" and self._plan_tenu is not None:
            self.plan[self._plan_tenu] = (x, y)
            self._dessiner_plan()
        elif o == "plume" and self._plume_tenu is not None:
            i, quoi, depart = self._plume_tenu
            if quoi == "point":
                dx, dy = x - self.plume[i][0], y - self.plume[i][1]
                self.plume[i] = (x, y)
                if i in self.plume_poignees:                 # la poignée suit son point
                    hx, hy = self.plume_poignees[i]
                    self.plume_poignees[i] = (hx + dx, hy + dy)
            elif math.dist(depart, (x, y)) > 3 / max(0.05, self.toile.facteur()):
                self.plume_poignees[i] = (x, y)
            self._dessiner_plume()

    def outil_lache(self, o, pos):
        if o == "fluidite" and self._fluide is not None:
            f, self._fluide = self._fluide, None
            self.toile.fond.setScale(1.0)
            if f.change:
                self._changer(f.finale())
                if getattr(self, "_protege", None) is not None:
                    self.toile.poser_masque(self._protege)          # la zone protégée reste pour le trait suivant
                self.etat.setText(_("Trait de fluidité appliqué (« Revenir d'une étape » l'annule)."))
            else:
                self.toile.fond.setPixmap(_qpix(self.img))
        self._epingle_tenue = None
        self._plan_tenu = None
        self._plume_tenu = None

    def outil_double_clic(self, o, pos):
        if o == "plume":
            self.fermer_plume()

    # ---- fluidité
    def _fluide_pas(self, b):
        f = self._fluide
        f.trait(self.c_fluide.currentData(), self._fluide_dernier, b, self.taille.value() * 2.5, self.s_fluide.value() / 100.0)
        self._fluide_dernier = b
        self.toile.fond.setPixmap(_qpix(f.apercu()))
        self.toile.fond.setScale(1.0 / f.k)

    # ---- marionnette
    def _epingle_proche(self, x, y):
        r = 14 / max(0.05, self.toile.facteur())
        for i, (_d, a) in enumerate(self.epingles):
            if math.dist(a, (x, y)) <= r:
                return i
        return None

    def _epingle_presse(self, x, y, droit):
        i = self._epingle_proche(x, y)
        if droit:
            if i is not None:
                self.epingles.pop(i)
                self._dessiner_epingles()
                self._apercu_marionnette()
            return
        if i is None:
            if not self.epingles:
                self._mario_base = self._image_reglee()
            self.epingles.append([(x, y), (x, y)])
            i = len(self.epingles) - 1
        self._epingle_tenue = i
        self._dessiner_epingles()
        self.etat.setText(_("{n} épingle(s). Glissez-en une pour déformer ; « Appliquer la marionnette » garde le résultat.",
                            n=len(self.epingles)))

    def _dessiner_epingles(self):
        sc = self.toile.scene_
        for it in getattr(self, "_epingle_items", []):
            sc.removeItem(it)
        self._epingle_items = []
        for d, a in self.epingles:
            p = _ici(QGraphicsEllipseItem(-6, -6, 12, 12))
            bouge = math.dist(d, a) > 0.5
            p.setBrush(QBrush(QColor(255, 200, 0) if bouge else QColor(255, 255, 255)))
            p.setPen(QPen(QColor(20, 20, 20), 2))
            p.setPos(*a)
            sc.addItem(p)
            self._epingle_items.append(p)

    def _apercu_marionnette(self):
        from . import deformer_image as DF
        if not self.epingles or getattr(self, "_mario_base", None) is None:
            return
        base = self._mario_base
        k = min(1.0, 900 / max(base.shape[:2]))
        import cv2
        petite = base if k >= 1 else cv2.resize(base, (int(base.shape[1] * k), int(base.shape[0] * k)), interpolation=cv2.INTER_AREA)
        dep = [(d[0] * k, d[1] * k) for d, _a in self.epingles]
        arr = [(a[0] * k, a[1] * k) for _d, a in self.epingles]
        self.toile.fond.setPixmap(_qpix(DF.marionnette(petite, dep, arr, pas=10)))
        self.toile.fond.setScale(1.0 / k)

    def appliquer_marionnette(self):
        from . import deformer_image as DF
        if not self.epingles or not any(math.dist(d, a) > 0.5 for d, a in self.epingles):
            self.etat.setText(_("Posez des épingles puis déplacez-en au moins une (outil « Epingles »)."))
            return
        img = DF.marionnette(self._mario_base, [d for d, _a in self.epingles], [a for _d, a in self.epingles])
        self.epingles, self._mario_base = [], None
        self._dessiner_epingles()
        self.toile.fond.setScale(1.0)
        self._changer(img)
        self.etat.setText(_("Marionnette appliquée (« Revenir d'une étape » l'annule)."))

    def retirer_epingles(self):
        self.epingles, self._mario_base = [], None
        self._dessiner_epingles()
        self.toile.fond.setScale(1.0)
        self.toile.fond.setPixmap(_qpix(self._image_reglee()))

    # ---- perspective
    def _plan_presse(self, x, y, droit):
        r = 14 / max(0.05, self.toile.facteur())
        i = next((k for k, p in enumerate(self.plan) if math.dist(p, (x, y)) <= r), None)
        if droit:
            if i is not None:
                self.plan.pop(i)
        elif i is not None:
            self._plan_tenu = i
        elif len(self.plan) < 4:
            self.plan.append((x, y))
            self._plan_tenu = len(self.plan) - 1
        self._dessiner_plan()
        if len(self.plan) < 4:
            self.etat.setText(_("Plan : {n} coin(s) sur 4.", n=len(self.plan)))
        else:
            self.etat.setText(_("Plan posé : « Redresser la perspective » ou « Poser l'objet choisi dans ce plan » (onglet Déformer)."))

    def _dessiner_plan(self):
        sc = self.toile.scene_
        for it in self._plan_items:
            sc.removeItem(it)
        self._plan_items = []
        if len(self.plan) >= 2:
            from . import deformer_image as DF
            pts = DF.ordonner(self.plan) if len(self.plan) == 4 else self.plan
            ch = QPainterPath(QPointF(*pts[0]))
            for p in pts[1:]:
                ch.lineTo(QPointF(*p))
            if len(self.plan) == 4:
                ch.closeSubpath()
            it = QGraphicsPathItem(ch)
            it.setPen(QPen(QColor(0, 220, 255), 0, Qt.DashLine))
            it.setZValue(25)
            sc.addItem(it)
            self._plan_items.append(it)
        for p in self.plan:
            c = _ici(QGraphicsRectItem(-6, -6, 12, 12))
            c.setBrush(QBrush(QColor(0, 220, 255)))
            c.setPen(QPen(QColor(20, 20, 20), 1.5))
            c.setPos(*p)
            sc.addItem(c)
            self._plan_items.append(c)

    def _plan_pret(self):
        if len(self.plan) != 4:
            self.etat.setText(_("Posez d'abord les quatre coins du plan (outil « Plan »)."))
            return False
        return True

    def redresser_plan(self):
        from . import deformer_image as DF
        if not self._plan_pret() or not self._forme_possible():
            return
        img = DF.redresser_perspective(self._image_reglee(), self.plan)
        self.effacer_plan()
        self._changer(img)
        self.etat.setText(_("Perspective redressée (« Revenir d'une étape » l'annule)."))

    def poser_dans_plan(self):
        from . import deformer_image as DF
        if not self._plan_pret():
            return
        c = self._calque()
        if c is None:
            return
        src, _q = c.pour_poser()
        img = DF.poser_dans_plan(self._image_reglee(), src, self.plan)
        avant = self._etat()                          # une seule étape : l'objet revient avec « Revenir »
        self._retirer_calque(c)
        self.effacer_plan()
        self._changer(img)
        self.historique[-1] = avant
        self.etat.setText(_("Objet posé dans le plan, en perspective (« Revenir d'une étape » le rend)."))

    def effacer_plan(self):
        self.plan = []
        self._dessiner_plan()

    # ---- plume
    def _plume_presse(self, x, y, droit):
        if droit:
            if self.plume:
                self.plume.pop()
                self.plume_poignees.pop(len(self.plume), None)
            self._dessiner_plume()
            return
        r = 12 / max(0.05, self.toile.facteur())
        maj = bool(QApplication.keyboardModifiers() & Qt.ShiftModifier)
        proche = next((i for i, p in enumerate(self.plume) if math.dist(p, (x, y)) <= r), None)
        if proche == 0 and len(self.plume) >= 3 and not maj:
            self.fermer_plume()
            return
        if proche is not None:                           # 1.4.143 : déplacer un point, ou (Maj) refaire ses poignées
            self._plume_tenu = (proche, "poignee" if maj else "point", (x, y))
            return
        self.plume.append((x, y))
        self._plume_tenu = (len(self.plume) - 1, "poignee", (x, y))
        self._dessiner_plume()
        self.etat.setText(_("Plume : {n} point(s). Un clic sur le premier point ferme la zone.", n=len(self.plume)))

    def _dessiner_plume(self):
        from . import selection_image as SI
        sc = self.toile.scene_
        for it in self._plume_items:
            sc.removeItem(it)
        self._plume_items = []
        from . import retouche_plus as RP
        if len(self.plume) >= 2:
            pts = RP.courbe_bezier(self.plume, self.plume_poignees, self.x_plume_douce.isChecked(), fermee=False)
            ch = QPainterPath(QPointF(*pts[0]))
            for p in pts[1:]:
                ch.lineTo(QPointF(*p))
            it = QGraphicsPathItem(ch)
            it.setPen(QPen(QColor(255, 220, 0), 0))
            it.setZValue(25)
            sc.addItem(it)
            self._plume_items.append(it)
        for i, (hx, hy) in self.plume_poignees.items():       # 1.4.143 : les poignées (sortie et entrée symétrique)
            if i >= len(self.plume):
                continue
            px, py = self.plume[i]
            ligne = QGraphicsPathItem()
            ch = QPainterPath(QPointF(2 * px - hx, 2 * py - hy))
            ch.lineTo(QPointF(hx, hy))
            ligne.setPath(ch)
            ligne.setPen(QPen(QColor(120, 200, 255), 0))
            ligne.setZValue(25)
            sc.addItem(ligne)
            self._plume_items.append(ligne)
            for q in ((hx, hy), (2 * px - hx, 2 * py - hy)):
                b = _ici(QGraphicsEllipseItem(-3.5, -3.5, 7, 7))
                b.setBrush(QBrush(QColor(120, 200, 255)))
                b.setPen(QPen(QColor(20, 20, 20), 1))
                b.setPos(*q)
                sc.addItem(b)
                self._plume_items.append(b)
        for i, p in enumerate(self.plume):
            c = _ici(QGraphicsEllipseItem(-5, -5, 10, 10))
            c.setBrush(QBrush(QColor(255, 220, 0) if i == 0 else QColor(255, 255, 255)))
            c.setPen(QPen(QColor(20, 20, 20), 1.5))
            c.setPos(*p)
            sc.addItem(c)
            self._plume_items.append(c)

    def fermer_plume(self):
        from . import selection_image as SI
        if len(self.plume) < 3:
            self.etat.setText(_("Il faut au moins trois points pour fermer le tracé."))
            return
        H, L = self.img.shape[:2]
        from . import retouche_plus as RP
        self.toile.ajouter_masque(RP.masque_bezier((L, H), self.plume, self.plume_poignees, self.x_plume_douce.isChecked()))
        self.plume, self.plume_poignees = [], {}
        self._dessiner_plume()
        self.etat.setText(_("Zone fermée et ajoutée à la sélection (rouge)."))

    # ---- affiner, luminosité
    def affiner_contour(self):
        from . import selection_image as SI
        m = self._masque()
        if m is None:
            return
        self.toile.poser_masque(SI.affiner(self._image_reglee(), m))
        self.etat.setText(_("Contour affiné : le bord suit les détails de l'image. « Détacher », « Effacer » ou « Retirer le fond » "
                            "s'en servent."))

    def choisir_par_couche(self):
        from . import retouche_plus as RP
        s = self.s_couche.value()
        sombre = self.x_couche_sombre.isChecked()
        m = RP.par_couche(self._image_reglee(), self.c_couche.currentData(), 0 if sombre else s, s if sombre else 255)
        self.toile.poser_masque(m)
        self.etat.setText(_("Sélection tirée de la couche « {c} » ({p} % de l'image). Changez le seuil et recommencez si besoin.",
                            c=self.c_couche.currentText(), p=int(round((m > 127).mean() * 100))))
        return m

    def choisir_luminosite(self, quoi):
        from . import selection_image as SI
        self.toile.poser_masque(SI.luminosite(self._image_reglee(), quoi))
        self.etat.setText(_("Zone choisie d'après la lumière : réglez-la à part dans l'onglet « Réglages »."))

    # ---------------------------------------------------------------- 1.4.135 : garder un résultat (bibliothèque ou disque)
    # Philippe, 14/12 22h39 : « j'arrive à faire les deux visages en cartoon et c'est réussi ; il aurait fallu pouvoir
    # enregistrer les résultats soit sur le disque soit dans la bibliothèque ».
    GENRES_GARDER = ("logo", "objet", "personnage", "image")

    def _a_garder(self, quoi):
        """(image BGRA, nom proposé) : l'objet choisi (ou le dernier posé), ou l'image entière avec ses objets."""
        if quoi == "objet":
            c = self._calque(dire=False) or (self.calques[-1] if self.calques else None)
            if c is None:
                return None, ""
            src, _q = c.pour_poser()
            return src, ""
        img = self._image_reglee()
        for c in list(self.calques):
            img, _m = self._poser(img, c)
        return img, self.hote.titre or ""

    def _menu_enregistrer(self):
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        a_obj = self._calque(dire=False) is not None or bool(self.calques)
        x = m.addAction(_("L'objet choisi dans ma bibliothèque…"), lambda: self.vers_bibliotheque("objet"))
        x.setEnabled(a_obj)
        m.addAction(_("Toute l'image dans ma bibliothèque…"), lambda: self.vers_bibliotheque("image"))
        m.addSeparator()
        x = m.addAction(_("L'objet choisi sur le disque (PNG transparent)…"), lambda: self.vers_disque("objet"))
        x.setEnabled(a_obj)
        m.addAction(_("Toute l'image sur le disque (JPEG, PNG, WebP, PDF)…"), lambda: self.enregistrer_sous())
        m.exec(self.b_enregistrer.mapToGlobal(self.b_enregistrer.rect().bottomLeft()))

    def vers_bibliotheque(self, quoi, genre=None, nom=None):
        from . import bibliotheque_creations as B
        img, propose = self._a_garder(quoi)
        if img is None:
            self.etat.setText(_("Choisissez d'abord un objet (outil « Déplacer », un clic dessus)."))
            return None
        if genre is None:
            from PySide6.QtWidgets import QInputDialog
            libs = [B.GENRES[g][0] for g in self.GENRES_GARDER]
            lib, ok = QInputDialog.getItem(self, _("Ma bibliothèque"), _("Ranger comme :"), libs, 0, False)
            if not ok:
                return None
            genre = self.GENRES_GARDER[libs.index(lib)]
        if nom is None:
            from PySide6.QtWidgets import QInputDialog
            nom, ok = QInputDialog.getText(self, _("Ma bibliothèque"), _("Nom (ex. : Pilote Maxime, profil) :"), text=propose)
            if not ok or not nom.strip():
                return None
        d = tempfile.mkdtemp(prefix="atelier-garder-")
        ch = AI.ecrire(img, os.path.join(d, "image.png"))
        e = B.garder(self.params, genre, nom.strip(), _("Gardé depuis l'Atelier image"), {"image": ch})
        self.etat.setText(_("✓ « {n} » est dans Ma bibliothèque › {g}.", n=e["nom"], g=B.GENRES[genre][0]))
        return e

    def vers_disque(self, quoi, chemin=None):
        img, _p = self._a_garder(quoi)
        if img is None:
            self.etat.setText(_("Choisissez d'abord un objet (outil « Déplacer », un clic dessus)."))
            return None
        if not chemin:
            from .widgets import enregistrer_fichier
            chemin = enregistrer_fichier(self, _("Enregistrer l'objet"), "objet.png", _("PNG transparent (*.png);;WebP (*.webp)"),
                                         "images", self.params)
            if not chemin:
                return None
        from . import reglages_image as RI
        if os.path.splitext(chemin)[1].lower() not in (".png", ".webp"):
            chemin += ".png"
        RI.enregistrer(img, chemin)
        self.etat.setText(_("Enregistré : {f}", f=chemin))
        return chemin

    # ---------------------------------------------------------------- 1.4.135 : détourer, puis corriger à la main
    # Philippe, 14/12 22h39 : « retirer le fond en automatique pas mal mais permettre de lisser en pinceau ou lasso, ou générer
    # l'automatique et améliorer, puis coller au contour, car la méthode ne marche pas à 100 % ».
    def sujet_automatique(self):
        from . import fond as F
        img = self._image_reglee()

        def calcul(t):
            out, _m = F.retirer_fond(img, "auto", progression=t.avancer)
            return (out[:, :, 3] > 127).astype("uint8") * 255
        return self._tache(calcul, _("Recherche du sujet…"),
                           lambda m: (self.toile.poser_masque(m), self.outils["pinceau"].setChecked(True),
                                      self.etat.setText(_("Sujet choisi en rouge. Corrigez : pinceau pour ajouter, gomme (ou clic droit) "
                                                          "pour retirer, lasso pour une grande zone ; puis « Affiner le contour » et "
                                                          "« Garder seulement la zone (fond transparent) »."))))

    def inverser_zone(self):
        """1.4.185 (Philippe : « prévoir intervertir : la zone passe à toute l'image sauf l'ancien rouge »)."""
        m = self._masque()
        if m is None:
            return False
        self.trait_commence(_("Zone inversée"))
        self.toile.poser_masque(255 - m)
        self.etat.setText(_("Zone inversée : c'est maintenant tout le reste qui est en rouge. « Enlever la zone peinte » l'efface ; "
                            "inversez de nouveau pour revenir au sujet."))
        return True

    def enlever_zone(self):
        import numpy as np
        m = self._masque()
        if m is None:
            return False
        img = self._image_reglee().copy()
        img[:, :, 3] = np.minimum(img[:, :, 3], 255 - m)
        self._changer(img)
        self.etat.setText(_("Zone enlevée (damier = transparent). Il en reste ? Peignez encore. Trop enlevé ? « ↶ Annuler », ou "
                            "peignez-le et « Remettre la zone peinte ». Puis « Garder cette image »."))
        return True

    def remettre_zone(self):
        import numpy as np
        m = self._masque()
        if m is None:
            return False
        src = self.img_origine if getattr(self, "img_origine", None) is not None else self.img0
        img = self._image_reglee().copy()
        if src.shape[:2] != img.shape[:2]:
            self.etat.setText(_("L'image a été recadrée ou redimensionnée depuis : « ↶ Annuler » jusqu'avant, puis recommencez."))
            return False
        a = (m.astype(np.float32) / 255.0)[:, :, None]
        neuf = img.astype(np.float32)
        neuf[:, :, :3] = np.where(img[:, :, 3:4] == 0, src[:, :, :3], img[:, :, :3] * (1 - a) + src[:, :, :3] * a)
        neuf[:, :, 3] = np.maximum(img[:, :, 3], np.minimum(src[:, :, 3], m))
        self._changer(np.clip(neuf, 0, 255).astype(np.uint8))
        self.etat.setText(_("Zone remise depuis l'image d'origine."))
        return True

    def garder_zone_seule(self):
        import numpy as np
        m = self._masque()
        if m is None:
            return
        img = self._image_reglee().copy()
        img[:, :, 3] = np.minimum(img[:, :, 3], m)
        if self.x_recadrer_sujet.isChecked():
            from . import fond as F
            img = F.recadrer_au_sujet(img)
        self._changer_forme(img, _("Fond retiré (damier = transparent). « Garder cette image » ou « Enregistrer ▾ » pour le "
                                   "réutiliser ; « Revenir d'une étape » pour corriger encore."))

    # ---------------------------------------------------------------- garder
    def garder(self):
        img = self._image_reglee()                  # 1.4.129 : les réglages visibles à l'écran sont gardés
        for c in list(self.calques):                # des objets encore posés : collés tels quels
            img, _m = self._poser(img, c)
        from .creations import dossier
        f = os.path.join(dossier(), f"image retouchée {len(os.listdir(dossier()))}.png")
        AI.ecrire(img, f)
        self.resultat = f
        if self.hote.garder:
            self.hote.garder(f)
        self.accept()

    def done(self, r):
        for t in self.taches:
            if t.isRunning():
                t.wait(30000)
        super().done(r)


class ChoixVariante(QDialog):
    def __init__(self, parent, variantes):
        super().__init__(parent)
        self.setWindowTitle(_("Choisir une variante"))
        self.k = None
        h = QHBoxLayout(self)
        for i, v in enumerate(variantes):
            b = QPushButton()
            px = _qpix(v).scaled(320, 200, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            b.setIcon(QIcon(px))
            b.setIconSize(px.size())
            b.setToolTip(_("Variante {k}", k=i + 1))
            b.clicked.connect(lambda _c=False, i=i: self._ok(i))
            h.addWidget(b)

    def _ok(self, i):
        self.k = i
        self.accept()

    def choisir(self):
        return self.k if self.exec() == QDialog.Accepted else None
