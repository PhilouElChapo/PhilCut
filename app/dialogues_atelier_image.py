"""Atelier image (1.4.67) : la fenêtre, commune à PhilCut et PhilPic. Le logiciel passe un « hôte » qui reçoit le résultat."""
import os
import tempfile

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QDialog, QGraphicsItem, QGraphicsPathItem, QGraphicsPixmapItem,
                               QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QRadioButton,
                               QScrollArea, QSlider, QTabWidget, QVBoxLayout, QWidget)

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
    """Un objet ajouté : glisser pour le placer, molette pour sa taille, Maj + molette pour le tourner. Il garde son fichier
    source : au moment de le poser, il est recalculé depuis l'original (un dessin SVG à la taille exacte), donc agrandir ou
    réduire ne le pixellise pas."""
    def __init__(self, img, chemin):
        super().__init__(_qpix(img))
        self.img, self.chemin = img, chemin
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable)
        self.setTransformOriginPoint(self.boundingRect().center())
        self.setTransformationMode(Qt.SmoothTransformation)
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

    def pour_poser(self):
        """(image, échelle) : un SVG est recalculé à sa taille finale (échelle 1), une image garde son original."""
        if self.chemin.lower().endswith(".svg"):
            return AI.lire(self.chemin, largeur_svg=max(8, int(self.img.shape[1] * self.scale()))), 1.0
        return self.img, self.scale()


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
        self.trace = QGraphicsPathItem()
        self.trace.setZValue(20)
        self.trace.setPen(QPen(QColor(255, 220, 0), 0, Qt.DashLine))
        self.scene_.addItem(self.fond)
        self.scene_.addItem(self.voile)
        self.scene_.addItem(self.trace)
        self.masque = None
        self._peint = False
        self._lasso = None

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

    def ajouter_masque(self, m, retirer=False):
        """Ajoute (ou retire) un masque numpy au masque peint."""
        import numpy as np
        cour = self.masque_np()
        cour = np.where(m > 127, 0 if retirer else 255, cour).astype(np.uint8)
        h, w = cour.shape
        self.masque = QImage(cour.data, w, h, w, QImage.Format_Grayscale8).copy()
        self._maj_voile()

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

    def mousePressEvent(self, e):
        o = self.dlg.outil()
        pos = self.mapToScene(e.position().toPoint())
        if o == "pinceau":
            self._peint, self._dernier = True, None
            self._efface = e.button() == Qt.RightButton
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
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._peint:
            self._peindre(self.mapToScene(e.position().toPoint()), self._efface)
            return
        if self._lasso is not None:
            self._lasso.lineTo(self.mapToScene(e.position().toPoint()))
            self.trace.setPath(self._lasso)
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._peint:
            self._peint = False
            return
        if self._lasso is not None:
            ch, self._lasso = self._lasso, None
            self.trace.setPath(QPainterPath())
            if ch.elementCount() > 2:
                self.fermer_lasso(ch, self._efface)
            return
        super().mouseReleaseEvent(e)


def _bouton_couleur(couleur):
    b = QPushButton(couleur)
    b.setStyleSheet(f"background:{couleur};color:#000;padding:3px 10px")
    return b


class DialogueAtelierImage(QDialog):
    def __init__(self, parent, chemin, hote=None, params=None):
        super().__init__(parent)
        self.hote = hote or Hote()
        self.params = params or {}
        self.setWindowTitle(_("Atelier image") + (" — " + self.hote.titre if self.hote.titre else ""))
        from PySide6.QtGui import QGuiApplication
        ecran = QGuiApplication.primaryScreen().availableGeometry() if QGuiApplication.primaryScreen() else None
        self.resize(min(1220, ecran.width() - 40) if ecran else 1220, min(800, ecran.height() - 60) if ecran else 800)
        self.taches = []
        self.img = AI.lire(chemin)
        self.historique = []
        self.calques = []
        v = QVBoxLayout(self)
        aide = QLabel(_("Choisissez ce qu'il faut changer (pinceau, lasso, ou un clic sur l'objet ; clic droit : retirer), puis "
                        "« Effacer » ou « Par une phrase ». « Ajouter une image… » pose un objet qu'on glisse, agrandit (molette) et "
                        "tourne (Maj + molette), sans perte. « Lumière » éclaire d'une direction et d'une couleur. Le fichier "
                        "d'origine n'est jamais modifié."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        h = QHBoxLayout()
        self.toile = Toile(self)
        h.addWidget(self.toile, 1)
        col = QVBoxLayout()
        g = QButtonGroup(self)
        self.outils = {}
        for k, lib, bulle in (("pinceau", _("Pinceau"), _("Peindre la zone (clic droit : gommer)")),
                              ("lasso", _("Lasso"), _("Entourer la zone à main levée (clic droit : retirer la zone entourée)")),
                              ("clic", _("Un clic sur l'objet"), _("L'objet sous le clic est choisi (clic droit : le retirer). SAM 2 "
                                                                  "le découpe précisément s'il est sur ce poste ; sinon un découpage "
                                                                  "approximatif")),
                              ("deplacer", _("Placer les objets ajoutés"), "")):
            r = QRadioButton(lib)
            r.setToolTip(bulle)
            g.addButton(r)
            col.addWidget(r)
            self.outils[k] = r
        self.outils["pinceau"].setChecked(True)
        self.r_pinceau, self.r_deplacer = self.outils["pinceau"], self.outils["deplacer"]
        self.taille = QSlider(Qt.Horizontal)
        self.taille.setRange(3, 120)
        self.taille.setValue(24)
        col.addWidget(QLabel(_("Taille du pinceau")))
        col.addWidget(self.taille)
        b_vider = QPushButton(_("Vider la zone choisie"))
        b_vider.clicked.connect(lambda: self.toile.vider_masque())
        col.addWidget(b_vider)
        self.moteur = QComboBox()
        self.moteur.addItem("Gemini", "gemini")
        self.moteur.addItem("Grok", "grok")
        if not (self.params.get("clef_gemini") or "").strip() and (self.params.get("clef_xai") or "").strip():
            self.moteur.setCurrentIndex(1)
        hm = QHBoxLayout()
        hm.addWidget(QLabel(_("IA cloud")))
        hm.addWidget(self.moteur, 1)
        col.addLayout(hm)
        onglets = QTabWidget()
        prix = f"{AI.PRIX_CLOUD:.2f}".replace(".", ",")
        # effacer et retoucher
        we = QWidget()
        ve = QVBoxLayout(we)
        b_el = QPushButton(_("Effacer sur ce poste (gratuit)"))
        b_el.setToolTip(_("LaMa s'il est sur ce poste (Préférences › IA locale), sinon OpenCV"))
        b_el.clicked.connect(self.effacer_local)
        ve.addWidget(b_el)
        b_ec = QPushButton(_("Effacer en cloud (environ {p} $)", p=prix))
        b_ec.clicked.connect(self.effacer_cloud)
        ve.addWidget(b_ec)
        ve.addSpacing(6)
        ve.addWidget(QLabel("<b>" + _("Par une phrase (IA générative)") + "</b>"))
        self.phrase = QLineEdit()
        self.phrase.setPlaceholderText(_("ex. : enlève les fils électriques et les oiseaux"))
        self.phrase.setToolTip(_("Ce qu'il faut enlever, ajouter ou changer. Avec une zone choisie, l'IA ne change que la zone ; sans "
                                 "zone, toute l'image."))
        ve.addWidget(self.phrase)
        b_ph = QPushButton(_("Retoucher en cloud (environ {p} $)", p=prix))
        b_ph.clicked.connect(self.retoucher_phrase)
        ve.addWidget(b_ph)
        ve.addStretch(1)
        onglets.addTab(we, _("Effacer"))
        # ajouter
        wa = QWidget()
        va = QVBoxLayout(wa)
        b_aj = QPushButton(_("Ajouter une image…"))
        b_aj.setToolTip(_("PNG détouré ou dessin SVG (toujours net, à toutes les tailles)"))
        b_aj.clicked.connect(self.ajouter)
        va.addWidget(b_aj)
        b_hl = QPushButton(_("Harmoniser la lumière sur ce poste"))
        b_hl.clicked.connect(self.harmoniser_local)
        va.addWidget(b_hl)
        b_hc = QPushButton(_("En cloud : 3 variantes (environ {p} $)", p=f"{3 * AI.PRIX_CLOUD:.2f}".replace(".", ",")))
        b_hc.setToolTip(_("Harmoniser la lumière par l'IA cloud : 3 variantes au choix"))
        b_hc.clicked.connect(self.harmoniser_cloud)
        va.addWidget(b_hc)
        na = QLabel(_("L'objet garde son fichier : agrandi ou réduit, il est recalculé depuis l'original au moment de le poser."))
        na.setWordWrap(True)
        na.setStyleSheet("color:#999")
        va.addWidget(na)
        va.addStretch(1)
        onglets.addTab(wa, _("Ajouter"))
        # lumière
        wl = QWidget()
        vl = QVBoxLayout(wl)
        vl.addWidget(QLabel(_("D'où vient la lumière")))
        self.l_dir = QComboBox()
        for k, lib, _v in AI.DIRECTIONS:
            self.l_dir.addItem(lib, k)
        self.l_dir.setCurrentIndex(1)
        vl.addWidget(self.l_dir)
        hl = QHBoxLayout()
        hl.addWidget(QLabel(_("Couleur")))
        self.l_couleur = "#ffd9a0"
        self.b_couleur = _bouton_couleur(self.l_couleur)
        self.b_couleur.clicked.connect(self._choisir_couleur)
        hl.addWidget(self.b_couleur, 1)
        vl.addLayout(hl)
        vl.addWidget(QLabel(_("Force")))
        self.l_force = QSlider(Qt.Horizontal)
        self.l_force.setRange(5, 100)
        self.l_force.setValue(55)
        vl.addWidget(self.l_force)
        self.l_ou = QComboBox()
        for k, lib in (("objet", _("Sur l'objet ajouté")), ("zone", _("Sur la zone choisie")), ("tout", _("Sur toute l'image"))):
            self.l_ou.addItem(lib, k)
        vl.addWidget(self.l_ou)
        b_l = QPushButton(_("Eclairer sur ce poste"))
        b_l.clicked.connect(self.eclairer)
        vl.addWidget(b_l)
        nl = QLabel(_("Pour un plan vidéo : effet « Lumière » (volet Effets, Look et couleur), mêmes réglages."))
        nl.setWordWrap(True)
        nl.setStyleSheet("color:#999")
        vl.addWidget(nl)
        vl.addStretch(1)
        onglets.addTab(wl, _("Lumière"))
        # labo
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
        onglets.addTab(wb, _("Labo"))
        col.addWidget(onglets, 1)
        self.b_annuler = QPushButton(_("Revenir d'une étape"))
        self.b_annuler.clicked.connect(self.revenir)
        col.addWidget(self.b_annuler)
        wc = QWidget()
        wc.setLayout(col)
        sc = QScrollArea()
        sc.setWidget(wc)
        sc.setWidgetResizable(True)
        sc.setFixedWidth(330)
        h.addWidget(sc)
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
        self._outil_change(False)

    def outil(self):
        return next((k for k, r in self.outils.items() if r.isChecked()), "pinceau")

    def _outil_change(self, on):
        for c in self.calques:
            c.setFlag(QGraphicsItem.ItemIsMovable, on)
            c.setFlag(QGraphicsItem.ItemIsSelectable, on)
            c.setAcceptedMouseButtons(Qt.AllButtons if on else Qt.NoButton)

    def _choisir_couleur(self):
        from PySide6.QtWidgets import QColorDialog
        q = QColorDialog.getColor(QColor(self.l_couleur), self, _("Couleur de la lumière"))
        if q.isValid():
            self.l_couleur = q.name()
            self.b_couleur.setText(q.name())
            self.b_couleur.setStyleSheet(f"background:{q.name()};color:#000;padding:3px 10px")

    def _preferences(self):
        f = self.parent().window() if self.parent() else None
        if f is not None and hasattr(f, "preferences"):
            f.preferences(_("IA locale"))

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

    def effacer_local(self):
        m = self._masque()
        if m is not None:
            img, meth = AI.effacer_local_methode(self.img, m, params=self.params)
            self._changer(img)
            self.etat.setText((_("Effacé par LaMa sur ce poste.") if meth == "lama" else _("Effacé sur ce poste.")) + " " +
                              _("Pas assez naturel ? « Revenir d'une étape » puis « Effacer en cloud »."))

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

    def retoucher_phrase(self):
        demande = self.phrase.text().strip()
        if not demande:
            self.etat.setText(_("Ecrivez d'abord ce qu'il faut enlever, ajouter ou changer."))
            return
        m = self._masque(obligatoire=False)
        if not self._confirmer(1, _("Retouche : « {d} »", d=demande)):
            return
        img, params, mot = self.img, self.params, self.moteur.currentData()
        self._tache(lambda t: AI.retoucher_phrase(params, img, m, demande, mot), _("Retouche en cloud…"),
                    lambda r: (self._changer(r), self.etat.setText(_("Retouché par {m}. Pas comme voulu ? « Revenir d'une étape ».",
                                                                     m=self.moteur.currentText()))))

    def ajouter(self):
        from .widgets import ouvrir_fichier
        f = ouvrir_fichier(self, _("Image à ajouter"), _("Images (*.png *.jpg *.jpeg *.webp *.svg)"), "images", self.params)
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
        self._outil_change(True)
        if img[:, :, 3].min() > 250:
            self.etat.setText(_("Cette image n'a pas de transparence : détourez-la d'abord (clic droit sur une image du volet des "
                                "médias › Retirer le fond) pour ne garder que l'objet."))

    def _calque(self, dire=True):
        cs = [c for c in self.calques if c.isSelected()] or self.calques[-1:]
        if not cs:
            if dire:
                self.etat.setText(_("Ajoutez d'abord une image (« Ajouter une image… »)."))
            return None
        return cs[0]

    def _retirer_calque(self, c):
        self.toile.scene_.removeItem(c)
        self.calques.remove(c)

    def _poser(self, img, c):
        p = c.centre()
        src, k = c.pour_poser()
        return AI.poser_calque(img, src, p.x(), p.y(), k, c.rotation())

    def harmoniser_local(self):
        c = self._calque()
        if c is None:
            return
        p = c.centre()
        src, k = c.pour_poser()
        self._changer(AI.harmoniser_local(self.img, src, p.x(), p.y(), k, c.rotation()))
        self._retirer_calque(c)
        self.etat.setText(_("Lumière harmonisée sur ce poste. Pas assez naturel ? « Revenir d'une étape » puis « En cloud »."))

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

    def eclairer(self):
        ou = self.l_ou.currentData()
        img, masque = self.img, None
        if ou == "objet":
            c = self._calque()
            if c is None:
                return
            img, masque = self._poser(self.img, c)
            self._retirer_calque(c)
        elif ou == "zone":
            masque = self._masque()
            if masque is None:
                return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            r = AI.eclairer(img, self.l_dir.currentData(), self.l_couleur, self.l_force.value() / 100, masque, self.params)
        finally:
            QApplication.restoreOverrideCursor()
        self._changer(r)
        self.etat.setText(_("Lumière posée. Trop forte ? « Revenir d'une étape » et baissez la force."))

    def garder(self):
        img = self.img
        for c in list(self.calques):                # des objets encore posés, sans harmonisation : collés tels quels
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
