"""Atelier image (1.4.67) : la fenêtre, commune à PhilCut et PhilPic. Le logiciel passe un « hôte » qui reçoit le résultat."""
import os
import tempfile

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QDialog, QGraphicsItem, QGraphicsPixmapItem, QGraphicsScene, QGraphicsView,
                               QHBoxLayout, QLabel, QMessageBox, QPushButton, QRadioButton, QSlider, QVBoxLayout, QWidget)

from . import atelier_image as AI
from .langue import _
from .taches import Tache, texte_erreur


class Hote:
    garder = None            # garder(chemin_png)
    titre = ""


def _qpix(img):
    import cv2
    rgba = cv2.cvtColor(img, cv2.COLOR_BGRA2RGBA)
    h, w = rgba.shape[:2]
    return QPixmap.fromImage(QImage(rgba.data, w, h, 4 * w, QImage.Format_RGBA8888).copy())


class Calque(QGraphicsPixmapItem):
    """Un objet ajouté : glisser pour le placer, molette pour sa taille, Maj + molette pour le tourner. Il garde son image
    source : la taille et l'angle ne l'abîment pas."""
    def __init__(self, img, chemin):
        super().__init__(_qpix(img))
        self.img, self.chemin = img, chemin
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable)
        self.setTransformOriginPoint(self.boundingRect().center())
        self.setCursor(Qt.OpenHandCursor)
        self.setToolTip(_("Glisser : placer · molette : taille · Maj + molette : tourner"))

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ShiftModifier:
            self.setRotation(self.rotation() + (5 if e.delta() > 0 else -5))
        else:
            self.setScale(max(0.05, min(8.0, self.scale() * (1.08 if e.delta() > 0 else 1 / 1.08))))
        e.accept()

    def centre(self):
        return self.mapToScene(self.boundingRect().center())


class Toile(QGraphicsView):
    def __init__(self, dlg):
        super().__init__()
        self.dlg = dlg
        self.scene_ = QGraphicsScene(self)
        self.setScene(self.scene_)
        self.setRenderHint(QPainter.SmoothPixmapTransform)
        self.fond = QGraphicsPixmapItem()
        self.voile = QGraphicsPixmapItem()
        self.voile.setZValue(5)
        self.scene_.addItem(self.fond)
        self.scene_.addItem(self.voile)
        self.masque = None
        self._peint = False

    def charger(self, img):
        self.fond.setPixmap(_qpix(img))
        h, w = img.shape[:2]
        self.masque = QImage(w, h, QImage.Format_Grayscale8)
        self.masque.fill(0)
        self._maj_voile()
        self.scene_.setSceneRect(QRectF(0, 0, w, h))
        self.fitInView(self.scene_.sceneRect(), Qt.KeepAspectRatio)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.fitInView(self.scene_.sceneRect(), Qt.KeepAspectRatio)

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

    def mousePressEvent(self, e):
        if self.dlg.outil() == "pinceau":
            self._peint, self._dernier = True, None
            self._efface = e.button() == Qt.RightButton
            self._peindre(self.mapToScene(e.position().toPoint()), self._efface)
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._peint:
            self._peindre(self.mapToScene(e.position().toPoint()), self._efface)
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._peint:
            self._peint = False
            return
        super().mouseReleaseEvent(e)


class DialogueAtelierImage(QDialog):
    def __init__(self, parent, chemin, hote=None, params=None):
        super().__init__(parent)
        self.hote = hote or Hote()
        self.params = params or {}
        self.setWindowTitle(_("Atelier image") + (" — " + self.hote.titre if self.hote.titre else ""))
        from PySide6.QtGui import QGuiApplication
        ecran = QGuiApplication.primaryScreen().availableGeometry() if QGuiApplication.primaryScreen() else None
        self.resize(min(1180, ecran.width() - 40) if ecran else 1180, min(780, ecran.height() - 60) if ecran else 780)
        self.taches = []
        self.img = AI.lire(chemin)
        self.historique = []
        self.calques = []
        v = QVBoxLayout(self)
        aide = QLabel(_("Peignez ce qu'il faut effacer (clic droit : gommer le masque), puis « Effacer ». « Ajouter une image… » pose un "
                        "objet qu'on glisse, agrandit (molette) et tourne (Maj + molette), puis « Harmoniser la lumière ». Le fichier "
                        "d'origine n'est jamais modifié."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        h = QHBoxLayout()
        self.toile = Toile(self)
        h.addWidget(self.toile, 1)
        col = QVBoxLayout()
        self.r_pinceau = QRadioButton(_("Pinceau : ce qu'il faut effacer"))
        self.r_deplacer = QRadioButton(_("Placer les objets ajoutés"))
        self.r_pinceau.setChecked(True)
        g = QButtonGroup(self)
        g.addButton(self.r_pinceau)
        g.addButton(self.r_deplacer)
        col.addWidget(self.r_pinceau)
        col.addWidget(self.r_deplacer)
        self.taille = QSlider(Qt.Horizontal)
        self.taille.setRange(3, 120)
        self.taille.setValue(24)
        col.addWidget(QLabel(_("Taille du pinceau")))
        col.addWidget(self.taille)
        b_vider = QPushButton(_("Vider le masque"))
        b_vider.clicked.connect(lambda: self.toile.vider_masque())
        col.addWidget(b_vider)
        col.addSpacing(8)
        col.addWidget(QLabel("<b>" + _("Effacer") + "</b>"))
        b_el = QPushButton(_("Sur ce poste (gratuit)"))
        b_el.clicked.connect(self.effacer_local)
        col.addWidget(b_el)
        self.moteur = QComboBox()
        self.moteur.addItem("Gemini", "gemini")
        self.moteur.addItem("Grok", "grok")
        if not (self.params.get("clef_gemini") or "").strip() and (self.params.get("clef_xai") or "").strip():
            self.moteur.setCurrentIndex(1)
        b_ec = QPushButton(_("En cloud (environ {p} $)", p=f"{AI.PRIX_CLOUD:.2f}".replace(".", ",")))
        b_ec.clicked.connect(self.effacer_cloud)
        hc = QHBoxLayout()
        hc.addWidget(b_ec, 1)
        hc.addWidget(self.moteur)
        col.addLayout(hc)
        col.addSpacing(8)
        col.addWidget(QLabel("<b>" + _("Ajouter") + "</b>"))
        b_aj = QPushButton(_("Ajouter une image…"))
        b_aj.clicked.connect(self.ajouter)
        col.addWidget(b_aj)
        b_hl = QPushButton(_("Harmoniser la lumière sur ce poste"))
        b_hl.clicked.connect(self.harmoniser_local)
        col.addWidget(b_hl)
        b_hc = QPushButton(_("En cloud : 3 variantes (environ {p} $)", p=f"{3 * AI.PRIX_CLOUD:.2f}".replace(".", ",")))
        b_hc.setToolTip(_("Harmoniser la lumière par l'IA cloud : 3 variantes au choix"))
        b_hc.clicked.connect(self.harmoniser_cloud)
        col.addWidget(b_hc)
        col.addSpacing(8)
        self.b_annuler = QPushButton(_("Revenir d'une étape"))
        self.b_annuler.clicked.connect(self.revenir)
        col.addWidget(self.b_annuler)
        col.addWidget(QLabel("<b>" + _("Labo : modèles sur ce poste") + "</b>"))
        etat = AI.etat_labo()
        for k, nom, desc, _role in AI.LABO:
            connu, inst = etat.get(k, (False, False))
            lb = QLabel(f"• {nom} — " + (_("installé") if inst else _("à télécharger depuis Préférences › IA locale") if connu
                                          else _("pas encore disponible : à essayer ensemble")))
            lb.setToolTip(desc)
            lb.setWordWrap(True)
            lb.setStyleSheet("color:#999")
            col.addWidget(lb)
        col.addStretch(1)
        wc = QWidget()
        wc.setLayout(col)
        wc.setFixedWidth(300)
        h.addWidget(wc)
        v.addLayout(h, 1)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        hb = QHBoxLayout()
        hb.addStretch(1)
        b_f = QPushButton(_("Fermer sans garder"))
        b_f.clicked.connect(self.reject)
        self.b_garder = QPushButton(_("Garder cette image"))
        self.b_garder.setDefault(True)
        self.b_garder.clicked.connect(self.garder)
        hb.addWidget(b_f)
        hb.addWidget(self.b_garder)
        v.addLayout(hb)
        self.toile.charger(self.img)
        self.r_deplacer.toggled.connect(self._outil_change)

    def outil(self):
        return "pinceau" if self.r_pinceau.isChecked() else "deplacer"

    def _outil_change(self, on):
        for c in self.calques:
            c.setFlag(QGraphicsItem.ItemIsMovable, on)

    # ---------------------------------------------------------------- étapes
    def _changer(self, img):
        self.historique.append(self.img)
        self.img = img
        self.toile.fond.setPixmap(_qpix(img))
        self.toile.vider_masque()

    def revenir(self):
        if self.historique:
            self.img = self.historique.pop()
            self.toile.fond.setPixmap(_qpix(self.img))

    def _tache(self, f, titre, fin):
        t = Tache(f, titre)
        self.taches.append(t)
        t.progression.connect(lambda fr, txt: self.etat.setText(txt or titre))
        t.fini.connect(lambda r, e: self.etat.setText(_("✕ {e}", e=texte_erreur(e))) if e else fin(r))
        t.start()

    def _masque(self):
        m = self.toile.masque_np()
        if not (m > 127).any():
            self.etat.setText(_("Peignez d'abord ce qu'il faut effacer."))
            return None
        return m

    def effacer_local(self):
        m = self._masque()
        if m is not None:
            self._changer(AI.effacer_local(self.img, m))
            self.etat.setText(_("Effacé sur ce poste. Pas assez naturel ? « Revenir d'une étape » puis « En cloud »."))

    def _confirmer(self, n, objet):
        if self.params.get("ia_confirmer_cout", True) is False:
            return True
        return QMessageBox.question(self, _("Envoi à l'IA cloud"), _("{o}\n{n} image(s) envoyée(s) à {m}, environ {p} $ (facturé sur votre clef). Envoyer ?",
                                                                     o=objet, n=n, m=self.moteur.currentText(),
                                                                     p=f"{n * AI.PRIX_CLOUD:.2f}".replace(".", ","))) == QMessageBox.Yes

    def effacer_cloud(self):
        m = self._masque()
        if m is None or not self._confirmer(1, _("Effacer la zone peinte")):
            return
        img, params, mot = self.img, self.params, self.moteur.currentData()
        self._tache(lambda t: AI.effacer_cloud(params, img, m, mot), _("Effacement en cloud…"),
                    lambda r: (self._changer(r), self.etat.setText(_("Effacé par {m}.", m=self.moteur.currentText()))))

    def ajouter(self):
        from .widgets import ouvrir_fichier
        f = ouvrir_fichier(self, _("Image à ajouter"), _("Images (*.png *.jpg *.jpeg *.webp)"), "images", self.params)
        if not f:
            return
        try:
            img = AI.lire(f)
        except ValueError as e:
            self.etat.setText(_("✕ {e}", e=texte_erreur(e)))
            return
        c = Calque(img, f)
        H, L = self.img.shape[:2]
        k = min(1.0, 0.4 * min(L / img.shape[1], H / img.shape[0]))
        c.setScale(k)
        c.setPos(L / 2 - img.shape[1] / 2, H / 2 - img.shape[0] / 2)
        c.setZValue(10)
        self.toile.scene_.addItem(c)
        self.calques.append(c)
        self.r_deplacer.setChecked(True)
        if img[:, :, 3].min() > 250:
            self.etat.setText(_("Cette image n'a pas de transparence : détourez-la d'abord (clic droit sur une image du volet des "
                                "médias › Retirer le fond) pour ne garder que l'objet."))

    def _calque(self):
        cs = [c for c in self.calques if c.isSelected()] or self.calques[-1:]
        if not cs:
            self.etat.setText(_("Ajoutez d'abord une image (« Ajouter une image… »)."))
            return None
        return cs[0]

    def _retirer_calque(self, c):
        self.toile.scene_.removeItem(c)
        self.calques.remove(c)

    def harmoniser_local(self):
        c = self._calque()
        if c is None:
            return
        p = c.centre()
        self._changer(AI.harmoniser_local(self.img, c.img, p.x(), p.y(), c.scale(), c.rotation()))
        self._retirer_calque(c)
        self.etat.setText(_("Lumière harmonisée sur ce poste. Pas assez naturel ? « Revenir d'une étape » puis « En cloud »."))

    def harmoniser_cloud(self):
        c = self._calque()
        if c is None or not self._confirmer(3, _("Harmoniser la lumière de l'objet ajouté (3 variantes)")):
            return
        p = c.centre()
        compo, masque = AI.poser_calque(self.img, c.img, p.x(), p.y(), c.scale(), c.rotation())
        params, mot = self.params, self.moteur.currentData()

        def fin(variantes):
            k = ChoixVariante(self, variantes).choisir()
            if k is not None:
                self._changer(variantes[k])
                self._retirer_calque(c)
                self.etat.setText(_("Variante {k} gardée.", k=k + 1))
        self._tache(lambda t: AI.harmoniser_cloud(params, compo, masque, mot, 3), _("Harmonisation en cloud (3 variantes)…"), fin)

    def garder(self):
        img = self.img
        for c in list(self.calques):                # des objets encore posés, sans harmonisation : collés tels quels
            p = c.centre()
            img, _m = AI.poser_calque(img, c.img, p.x(), p.y(), c.scale(), c.rotation())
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
