"""Fenêtre « Vignette et image fixe » (0.9.3) : on entoure des zones de couleur sur une image du film, PhilCut
compose une vignette propre (kit de style cohérent), l'IA peut proposer titre, éléments et style.

Résultat : miniature YouTube de l'export, image enregistrée, ou image fixe posée dans le film (piste du dessus), que l'on
rouvre et modifie (clic droit sur le plan › « Modifier l'image composée… »)."""
import copy
import os
import re
import time

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QMenu, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSlider, QVBoxLayout,
                               QWidget, QToolButton)

from . import vignette as V
from .langue import _
from .taches import Tache
from .taches import texte_erreur


def _dossier():
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "vignettes")
    os.makedirs(d, exist_ok=True)
    return d


class Toile(QWidget):
    """L'image composée, avec les zones tracées par-dessus ; on trace à la souris (lasso ou rectangle)."""
    zones_changees = Signal()

    def __init__(self, recette):
        super().__init__()
        self.recette = recette
        self.image = None
        self.couleur = "rouge"
        self.mode = "lasso"
        self.montrer = True
        self._trace = []
        self.setMinimumSize(384, 216)                 # 0.9.55 (G7) : la fenêtre tient dans un écran de 1024 de large
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)

    def cadre(self):
        """Rectangle où l'image est dessinée (proportions gardées)."""
        if self.image is None or self.image.isNull():
            return QRectF(0, 0, self.width(), self.height())
        k = min(self.width() / self.image.width(), self.height() / self.image.height())
        w, h = self.image.width() * k, self.image.height() * k
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def _norm(self, pos):
        r = self.cadre()
        return [min(1.0, max(0.0, (pos.x() - r.left()) / r.width())), min(1.0, max(0.0, (pos.y() - r.top()) / r.height()))]

    def _ecran(self, pt):
        r = self.cadre()
        return QPointF(r.left() + pt[0] * r.width(), r.top() + pt[1] * r.height())

    def zone_sous(self, pos):
        x, y = self._norm(pos)
        for i in range(len(self.recette["zones"]) - 1, -1, -1):
            poly = QPolygonF([QPointF(*p) for p in self.recette["zones"][i]["points"]])
            if poly.containsPoint(QPointF(x, y), Qt.OddEvenFill):
                return i
        return None

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._trace = [self._norm(e.position())]
            self.update()

    def mouseMoveEvent(self, e):
        if self._trace:
            pt = self._norm(e.position())
            if self.mode == "rectangle":
                self._trace = [self._trace[0], pt]
            elif abs(pt[0] - self._trace[-1][0]) + abs(pt[1] - self._trace[-1][1]) > 0.004:
                self._trace.append(pt)
            self.update()
        else:
            i = self.zone_sous(e.position())
            self.setToolTip(_("Zone {c} : clic droit pour la supprimer ou changer sa couleur", c=self.recette["zones"][i]["couleur"]) if i is not None
                            else _("Tracez à la souris : la couleur choisie à gauche dit le rôle de la zone"))

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or not self._trace:
            return
        t = self._trace
        self._trace = []
        if self.mode == "rectangle" and len(t) == 2:
            (x0, y0), (x1, y1) = t
            t = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
        xs, ys = [p[0] for p in t], [p[1] for p in t]
        if len(t) >= 3 and max(xs) - min(xs) > 0.015 and max(ys) - min(ys) > 0.015:
            if len(t) > 80:                                  # tracé allégé
                pas = len(t) / 80
                t = [t[int(i * pas)] for i in range(80)]
            self.recette["zones"].append({"couleur": self.couleur, "points": [[round(x, 4), round(y, 4)] for x, y in t]})
            self.zones_changees.emit()
        self.update()

    def _menu(self, pos):
        i = self.zone_sous(pos)
        if i is None:
            return
        m = QMenu(self)
        m.addAction(_("Supprimer cette zone"), lambda: self._supprimer(i))
        sm = m.addMenu(_("Changer sa couleur"))
        for c, (_h, lib, _a) in V.COULEURS_ZONES.items():
            sm.addAction(lib, lambda c=c: self._recolorer(i, c))
        m.exec(self.mapToGlobal(pos))

    def _supprimer(self, i):
        del self.recette["zones"][i]
        self.zones_changees.emit()
        self.update()

    def _recolorer(self, i, c):
        self.recette["zones"][i]["couleur"] = c
        self.zones_changees.emit()
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#101010"))
        r = self.cadre()
        if self.image is not None and not self.image.isNull():
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(r, self.image)
        else:
            p.setPen(QColor("#9aa4b2"))
            p.drawText(self.rect(), Qt.AlignCenter, _("Préparation de l'image du film…"))
        p.setRenderHint(QPainter.Antialiasing)
        zs = list(self.recette["zones"]) if self.montrer else []
        if self._trace:
            t = self._trace
            if self.mode == "rectangle" and len(t) == 2:
                (x0, y0), (x1, y1) = t
                t = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
            zs.append({"couleur": self.couleur, "points": t, "en_cours": True})
        for z in zs:
            col = QColor(V.COULEURS_ZONES.get(z["couleur"], ("#ffffff", ""))[0])
            chemin = QPainterPath()
            for j, pt in enumerate(z["points"]):
                (chemin.moveTo if j == 0 else chemin.lineTo)(self._ecran(pt))
            if not z.get("en_cours"):
                chemin.closeSubpath()
            remp = QColor(col)
            remp.setAlpha(40)
            p.fillPath(chemin, remp)
            p.setPen(QPen(col, 2, Qt.DashLine if not z.get("en_cours") else Qt.SolidLine))
            p.drawPath(chemin)


class DialogueVignette(QDialog):
    def __init__(self, ed, recette=None, usage="vignette"):
        super().__init__(ed)
        self.ed = ed
        self.params = getattr(ed, "params", None) or {}
        self.usage = usage
        self.recette = copy.deepcopy(recette) if recette else V.nouvelle_recette("youtube" if usage == "vignette" else "projet")
        if not recette:
            self.recette["source_t"] = round(getattr(getattr(ed, "timeline", None), "position", 0.0) or 0.0, 3)
            if usage == "image":
                self.recette["nom"] = _("Image fixe")
        V.appliquer_charte(self.params)        # 1.4.87 : le kit « Ma charte » suit la charte des animations
        self.resultat = None          # QImage composée
        self.infos = {}
        self._images = {}              # instant -> image BGR du film
        self._gen = 0
        self.tache = None
        vignette = usage == "vignette"
        self.setWindowTitle(_("Vignette de la vidéo (miniature YouTube)") if vignette else _("Image fixe à poser dans le film"))
        self.resize(1360, 860)
        racine = QVBoxLayout(self)
        intro = QLabel(_("<b>La vignette, c'est l'image qu'on voit sur YouTube avant de cliquer sur la vidéo.</b> Partez d'une image du "
                         "film, entourez ce qui compte, ajoutez un titre et votre logo, puis « Utiliser comme vignette de la vidéo » : "
                         "elle part avec l'export et la publication.") if vignette else
                       _("<b>Une image fixe composée</b> (titre, flèche, pastilles, logo) à partir d'une image du film, posée au-dessus du "
                         "film à la ligne rouge."))
        intro.setWordWrap(True)
        intro.setTextFormat(Qt.RichText)
        racine.addWidget(intro)
        corps = QHBoxLayout()
        racine.addLayout(corps, 1)
        # ---- colonne de gauche : réglages (défile)
        zg = QScrollArea()
        zg.setWidgetResizable(True)
        zg.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        zg.setMinimumWidth(340)
        gauche = QWidget()
        vg = QVBoxLayout(gauche)
        zg.setWidget(gauche)
        corps.addWidget(zg)
        projet = getattr(ed, "projet", None)
        duree = max(0.1, float(projet.duree() if projet is not None else 0.1))
        g1 = QGroupBox(_("Image du film"))
        f1 = QFormLayout(g1)
        self.format = QComboBox()
        for k, (lib, _l, _h) in V.FORMATS.items():
            self.format.addItem(lib, k)
        self.format.setCurrentIndex(max(0, self.format.findData(self.recette.get("format"))))
        self.format.currentIndexChanged.connect(lambda: self._regle("format", self.format.currentData()))
        f1.addRow(_("Format"), self.format)
        self.temps, self.lbl_t = self._curseur_temps(duree, self.recette.get("source_t") or 0.0, "source_t")
        bt = QPushButton(_("Prendre l'image sous la ligne rouge"))
        bt.setToolTip(_("Prendre l'image sous la ligne rouge de la ligne de temps (l'instant affiché)"))
        bt.clicked.connect(lambda: self.temps.setValue(int(round(getattr(ed.timeline, "position", 0.0) * 10))))
        h = QHBoxLayout()
        h.addWidget(self.temps, 1)
        h.addWidget(self.lbl_t)
        f1.addRow(_("Instant"), h)
        f1.addRow("", bt)
        self.cadrage = QSlider(Qt.Horizontal)
        self.cadrage.setRange(0, 100)
        self.cadrage.setValue(int(self.recette.get("cadrage", 0.5) * 100))
        self.cadrage.setToolTip(_("Quelle partie de l'image garder quand le format ne correspond pas (gauche, centre, droite)"))
        self.cadrage.valueChanged.connect(lambda v: self._regle("cadrage", v / 100))
        f1.addRow(_("Cadrage"), self.cadrage)
        self.avant_apres = QCheckBox(_("Avant / après (image coupée en diagonale)"))
        self.avant_apres.setChecked(bool(self.recette.get("avant_apres")))
        self.avant_apres.toggled.connect(self._avant_apres)
        f1.addRow(self.avant_apres)
        t2 = self.recette.get("source2_t")
        self.temps2, self.lbl_t2 = self._curseur_temps(duree, duree * 0.9 if t2 is None else t2, "source2_t")
        h2 = QHBoxLayout()
        h2.addWidget(self.temps2, 1)
        h2.addWidget(self.lbl_t2)
        self.lig_apres = QWidget()
        self.lig_apres.setLayout(h2)
        f1.addRow(_("Autre instant"), self.lig_apres)
        self._f1 = f1
        f1.setRowVisible(self.lig_apres, self._autre_image())
        vg.addWidget(g1)
        # ---- votre logo (0.9.44 : l'Atelier de logo servi ici aussi)
        gl = QGroupBox(_("Votre logo"))
        fl = QFormLayout(gl)
        self.logo = QComboBox()
        self._remplir_logos()
        self.logo.currentIndexChanged.connect(lambda: self._regle("logo", self.logo.currentData() or ""))
        b_at = QPushButton(_("Atelier de logo…"))
        b_at.setToolTip(_("Créer ou modifier votre logo ; il est ensuite proposé ici et dans la Fabrique."))
        b_at.clicked.connect(self._atelier_logo)
        hl = QHBoxLayout()
        hl.addWidget(self.logo, 1)
        hl.addWidget(b_at)
        fl.addRow(_("Logo"), hl)
        self.logo_coin = QComboBox()
        for k, lib in (("haut_droite", _("En haut à droite")), ("haut_gauche", _("En haut à gauche")), ("bas_droite", _("En bas à droite")),
                       ("bas_gauche", _("En bas à gauche"))):
            self.logo_coin.addItem(lib, k)
        self.logo_coin.setCurrentIndex(max(0, self.logo_coin.findData(self.recette.get("logo_coin") or "haut_droite")))
        self.logo_coin.currentIndexChanged.connect(lambda: self._regle("logo_coin", self.logo_coin.currentData()))
        fl.addRow(_("Place"), self.logo_coin)
        vg.addWidget(gl)
        g2 = QGroupBox(_("Zones : entourez à la souris sur l'image"))
        v2 = QVBoxLayout(g2)
        self.groupe_couleurs = QButtonGroup(self)
        grille = QHBoxLayout()
        col1, col2 = QVBoxLayout(), QVBoxLayout()
        grille.addLayout(col1)
        grille.addLayout(col2)
        for i, (c, (hexa, lib, aide)) in enumerate(V.COULEURS_ZONES.items()):
            b = QToolButton()
            b.setCheckable(True)
            b.setText(lib)
            b.setToolTip(aide)
            pm = QPixmap(14, 14)
            pm.fill(QColor(hexa))
            from PySide6.QtGui import QIcon
            b.setIcon(QIcon(pm))
            b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            b.setStyleSheet("QToolButton{padding:4px 8px;text-align:left} QToolButton:checked{font-weight:600}")
            from PySide6.QtWidgets import QSizePolicy
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.clicked.connect(lambda _c=False, c=c: setattr(self.toile, "couleur", c))
            self.groupe_couleurs.addButton(b)
            col1.addWidget(b)                          # une seule colonne : les libellés tiennent en entier (0.9.56)
            if c == "rouge":
                b.setChecked(True)
        col2.addStretch(1)
        v2.addLayout(grille)
        self.aide_zone = QLabel(V.COULEURS_ZONES["rouge"][2])
        self.aide_zone.setWordWrap(True)
        self.aide_zone.setTextFormat(Qt.RichText)
        self.aide_zone.setStyleSheet("color:#c8ced8;background:#22262d;border-radius:6px;padding:8px")
        self.groupe_couleurs.buttonClicked.connect(lambda b: self.aide_zone.setText(b.toolTip()))
        v2.addWidget(self.aide_zone)
        # chaque zone tracée : sa couleur, son rôle et « Qu'y a-t-il ici ? » (la consigne de la zone, lue par PhilCut et l'IA)
        self.titre_liste = QLabel(_("<b>Vos zones</b> : une ligne par zone entourée sur l'image. Ecrivez ce qu'elle montre ou ce qu'il faut y mettre "
                                   "(rouge : « la fissure » ; bleu : le titre ; vert : la liste, ex. « Pistons OK, Soupapes NON »). "
                                   "PhilCut s'en sert pour dessiner, et l'IA pour ses propositions."))
        self.titre_liste.setWordWrap(True)
        v2.addWidget(self.titre_liste)
        self.boite_zones = QVBoxLayout()
        self.boite_zones.setSpacing(4)
        v2.addLayout(self.boite_zones)
        self.champs_zones = []
        hm = QHBoxLayout()
        self.mode = QComboBox()
        self.mode.addItem(_("Tracer à main levée"), "lasso")
        self.mode.addItem(_("Tracer un rectangle"), "rectangle")
        self.mode.currentIndexChanged.connect(lambda: setattr(self.toile, "mode", self.mode.currentData()))
        hm.addWidget(self.mode, 1)
        be = QPushButton(_("Effacer les zones"))
        be.clicked.connect(self._effacer_zones)
        hm.addWidget(be)
        v2.addLayout(hm)
        self.voir_zones = QCheckBox(_("Montrer les zones sur l'image"))
        self.voir_zones.setChecked(True)
        self.voir_zones.toggled.connect(lambda on: (setattr(self.toile, "montrer", on), self.toile.update()))
        v2.addWidget(self.voir_zones)
        vg.addWidget(g2)
        g3 = QGroupBox(_("Consigne pour l'IA (prompt)"))
        v3 = QVBoxLayout(g3)
        self.prompt_id = QComboBox()
        for k, (lib, _t) in V.PROMPTS.items():
            self.prompt_id.addItem(lib, k)
        self.prompt_id.setCurrentIndex(max(0, self.prompt_id.findData(self.recette.get("prompt_id"))))
        self.prompt_id.currentIndexChanged.connect(self._prompt_choisi)
        aide_p = QLabel(_("Choisissez un modèle de consigne, puis modifiez-la à votre idée, en français. Elle sert au bouton « Proposer par "
                          "l'IA », avec les textes de vos zones. Sans IA, PhilCut compose avec vos zones, votre titre et vos éléments."))
        aide_p.setWordWrap(True)
        aide_p.setStyleSheet("color:#9aa4b2")
        v3.addWidget(aide_p)
        v3.addWidget(self.prompt_id)
        self.prompt = QPlainTextEdit(self.recette.get("prompt") or "")
        self.prompt.setMinimumHeight(70)
        self.prompt.setMaximumHeight(110)
        self.prompt.setPlaceholderText(_("Ex. : montrer le moteur remis à neuf ; titre qui donne envie ; lister les pièces changées."))
        self.prompt.setToolTip(_("Modifiable : précisez le sujet et ce que la zone verte doit montrer (ex. « pistons, soupapes, arbre à cames »)."))
        self.prompt.textChanged.connect(lambda: self.recette.__setitem__("prompt", self.prompt.toPlainText()))
        v3.addWidget(self.prompt)
        hi = QVBoxLayout()
        self.niveau = QComboBox()
        self.niveau.addItem(_("IA locale (sur ce poste, gratuite)"), "locale")
        self.niveau.addItem(_("IA cloud (Claude / Gemini, votre clef)"), "cloud")
        self.niveau.setCurrentIndex(0 if (self.params.get("assistant_niveau") or "") == "locale" else 1)
        hi.addWidget(self.niveau)
        self.b_ia = QPushButton(_("Proposer par l'IA"))
        self.b_ia.setToolTip(_("L'IA regarde l'image et vos zones, puis propose le titre, les éléments et le style. Rien n'est envoyé sans ce clic."))
        self.b_ia.clicked.connect(self.proposer_ia)
        hi.addWidget(self.b_ia)
        v3.addLayout(hi)
        vg.addWidget(g3)
        g4 = QGroupBox(_("Contenu"))
        f4 = QFormLayout(g4)
        self.titre = QLineEdit(self.recette.get("titre") or "")
        self.titre.setPlaceholderText(_("Titre court (3 à 5 mots)"))
        self.titre.textChanged.connect(lambda t: self._regle("titre", t))
        f4.addRow(_("Titre (zone bleue)"), self.titre)
        self.accent = QLineEdit(self.recette.get("accent_mots") or "")
        self.accent.setPlaceholderText(_("Mot(s) du titre en couleur"))
        self.accent.textChanged.connect(lambda t: self._regle("accent_mots", t))
        f4.addRow(_("Mots en couleur"), self.accent)
        self.elements = QPlainTextEdit(self.recette.get("elements") or "")
        self.elements.setPlaceholderText(_("Un élément par ligne, suivi de OK (coche verte), NON (croix rouge) ou rien.\n"
                                           "Ex. :\nPistons OK\nSoupapes NON\nVidange"))
        self.elements.setMaximumHeight(96)
        self.elements.textChanged.connect(lambda: (self._regle("elements", self.elements.toPlainText()), self._lire_elements()))
        bloc = QVBoxLayout()
        bloc.addWidget(self.elements)
        hb = QHBoxLayout()
        for lib, mot, aide in (("✓ " + _("Fait"), " OK", _("Ajoute OK à la ligne du curseur : la pastille aura une coche verte")),
                               ("✗ " + _("Pas fait"), " NON", _("Ajoute NON à la ligne du curseur : la pastille aura une croix rouge"))):
            b = QPushButton(lib)
            b.setToolTip(aide)
            b.clicked.connect(lambda _c=False, mot=mot: self._marquer_ligne(mot))
            hb.addWidget(b)
        hb.addStretch(1)
        bloc.addLayout(hb)
        self.lu_elements = QLabel("")
        self.lu_elements.setWordWrap(True)
        self.lu_elements.setStyleSheet("color:#9aa4b2")
        bloc.addWidget(self.lu_elements)
        f4.addRow(_("Éléments (zone verte)"), bloc)
        self._lire_elements()
        vg.addWidget(g4)
        g5 = QGroupBox(_("Style"))
        f5 = QFormLayout(g5)
        self.kit = self._combo({k: v for k, v in V.KITS.items() if not v.get("_derive")}, "kit", lambda k: k["nom"])
        f5.addRow(_("Kit"), self.kit)
        self.police = self._combo_polices()                 # 0.9.59 : police du titre, chaque nom dans sa police
        f5.addRow(_("Police du titre"), self.police)
        self.kit.currentIndexChanged.connect(lambda *_a: self._maj_police_kit())
        self.effet = self._combo(V.EFFETS_ROUGE, "effet_rouge")
        f5.addRow(_("Zone rouge"), self.effet)
        self.fleche = self._combo(V.FLECHES, "fleche")
        f5.addRow(_("Zone jaune"), self.fleche)
        b_st = QPushButton(_("Voir tous les styles…"))             # 1.4.87 : chaque style montré sur CETTE vignette
        b_st.setToolTip(_("Votre vignette dans chaque style, côte à côte : cliquez celui qui vous plaît"))
        b_st.clicked.connect(self.galerie_styles)
        f5.addRow(b_st)
        self.b_fond = QPushButton(_("Embellir par l'IA (0,04 $)"))
        self.b_fond.setToolTip(_("L'image du film est refaite par l'IA d'image (Gemini, sinon Grok) : couleurs, lumière et netteté "
                                 "d'une photo soignée ; même scène, mêmes visages. Prix demandé avant l'envoi ; un second clic "
                                 "revient à l'image du film"))
        self.b_fond.clicked.connect(self.fond_ia)
        f5.addRow(self.b_fond)
        vg.addWidget(g5)
        vg.addStretch(1)
        # ---- centre : l'image, puis les variantes
        vc = QVBoxLayout()
        self.toile = Toile(self.recette)
        self.toile.zones_changees.connect(self.recomposer)
        self.toile.zones_changees.connect(self._liste_zones)
        vc.addWidget(self.toile, 1)
        hv = QHBoxLayout()
        bv = QPushButton(_("Proposer 3 variantes"))
        bv.setToolTip(_("Autre couleur d'accent et côté de la flèche, puis deux autres kits : cliquez celle qui vous plaît"))
        bv.clicked.connect(self.variantes)
        hv.addWidget(bv)
        self.vues_var = []
        for i in range(3):
            lb = QPushButton()
            lb.setFixedSize(192, 108)
            lb.setIconSize(lb.size())
            lb.setFlat(True)
            lb.setToolTip(_("Choisir cette variante"))
            lb.clicked.connect(lambda _c=False, i=i: self._prendre_variante(i))
            lb.hide()
            self.vues_var.append(lb)
            hv.addWidget(lb)
        hv.addStretch(1)
        vc.addLayout(hv)
        corps.addLayout(vc, 1)
        # ---- droite : taille téléphone et lisibilité
        vd = QVBoxLayout()
        vd.addWidget(QLabel(_("En taille téléphone")))
        self.petite = QLabel()
        self.petite.setFixedSize(176, 176)
        self.petite.setAlignment(Qt.AlignCenter)
        self.petite.setStyleSheet("background:#0f0f0f;border-radius:6px")
        vd.addWidget(self.petite)
        self.lisib = QLabel("")
        self.lisib.setWordWrap(True)
        self.lisib.setFixedWidth(176)
        vd.addWidget(self.lisib)
        vd.addStretch(1)
        corps.addLayout(vd)
        # ---- bas : ce qui se passe, et les actions
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        self.etat.setStyleSheet("color:#9aa4b2")
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.setMaximumHeight(14)
        self.barre.setTextVisible(False)
        self.barre.hide()
        racine.addWidget(self.barre)
        racine.addWidget(self.etat)
        hb = QHBoxLayout()
        b1 = QPushButton(_("Enregistrer l'image…"))
        b1.clicked.connect(self.enregistrer_sous)
        hb.addWidget(b1)
        # 1.4.127 (Philippe, 14/12) : une vignette faite de MES images (têtes, avion, nom), pas d'une image du film
        b_mes = QPushButton(_("Avec mes propres images…"))
        b_mes.setToolTip(_("Composer la vignette avec vos images (logos, personnages, objets détourés) et un titre, placés où vous "
                           "voulez, dans l'atelier de logo au format 1280 × 720"))
        b_mes.clicked.connect(self.avec_mes_images)
        self._b_mes = b_mes                              # posé sur sa propre ligne, sous les boutons (G7 : largeur)
        b2 = QPushButton(_("Utiliser comme vignette de la vidéo"))
        b2.setToolTip(_("A l'export, cette image est jointe au MP4 et enregistrée à côté en JPG ; la publication sur YouTube l'envoie "
                        "comme vignette."))
        b2.clicked.connect(self.miniature)
        hb.addWidget(b2)
        b3 = QPushButton(_("Animer en intro…"))                    # 1.4.87
        b3.setToolTip(_("La vignette devient une courte intro : l'image arrive, puis le titre avec un rebond, la liste ligne après "
                        "ligne, le médaillon, les flèches qui se tracent. Vous la regardez avant de la poser"))
        b3.clicked.connect(self.animer)
        hb.addWidget(b3)
        # 1.4.124 (Philippe, 13/12 21h34 : 3e étape des zones de couleur) : animée par-dessus le film, sur la partie jaune
        self.b_sur_film = QPushButton(_("Animer sur le film (partie jaune)…"))
        self.b_sur_film.setToolTip(_("Sur la partie jaune de la timeline, le film continue et les éléments arrivent par-dessus ; la "
                                     "flèche suit la zone jaune, le cerne suit la zone rouge (suivi gratuit, sur ce poste) ; le "
                                     "titre, la liste et le logo restent fixes. Posé au-dessus du film, rien n'est coupé."))
        self.b_sur_film.clicked.connect(self.animer_sur_film)
        hb.addWidget(self.b_sur_film)
        hb.addStretch(1)
        lb_duree = QLabel(_("Durée dans le film"))
        hb.addWidget(lb_duree)
        self.duree_pose = QDoubleSpinBox()
        self.duree_pose.setRange(0.5, 60)
        self.duree_pose.setValue(float(self.recette.get("duree_pose", 6.0)))
        self.duree_pose.setSuffix(" s")
        hb.addWidget(self.duree_pose)
        self.b_poser = QPushButton(_("Poser dans le film (au-dessus, à la ligne rouge)"))
        self.b_poser.setStyleSheet("font-weight:600;padding:6px 14px")
        self.b_poser.clicked.connect(self.poser)
        hb.addWidget(self.b_poser)
        bf = QPushButton(_("Fermer"))
        bf.clicked.connect(self.reject)
        hb.addWidget(bf)
        hm = QHBoxLayout()
        hm.addWidget(QLabel(_("Une vignette faite de vos images plutôt que d'une image du film :")))
        hm.addWidget(self._b_mes)
        hm.addStretch(1)
        racine.addLayout(hm)
        racine.addLayout(hb)
        if vignette:                                  # la vignette sert à YouTube : c'est le bouton principal
            b2.setStyleSheet("font-weight:600;padding:6px 14px")
            for w in (lb_duree, self.duree_pose, self.b_poser):
                w.hide()
        else:
            b2.hide()
        self._delai = QTimer(self)
        self._delai.setSingleShot(True)
        self._delai.setInterval(250)
        self._delai.timeout.connect(self._lancer)
        self._t0 = 0.0
        self.recomposer()
        self._liste_zones()
        if not self.recette["zones"]:
            self.etat.setText(_("Entourez sur l'image : en rouge ce qu'il faut montrer, en bleu la place du titre, en jaune ce qu'il faut "
                                "désigner, en vert les éléments à lister. Clic droit sur une zone pour la supprimer."))

    # ---- petits constructeurs
    def _marquer_ligne(self, mot):
        """Ajoute OK / NON à la fin de la ligne où est le curseur (remplace un OK / NON déjà là)."""
        from PySide6.QtGui import QTextCursor
        c = self.elements.textCursor()
        c.movePosition(QTextCursor.StartOfBlock)
        c.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
        ligne = re.sub(r"\s+(ok|non|oui|fait|pas fait|✓|✗)\s*$", "", c.selectedText(), flags=re.I).rstrip()
        c.insertText((ligne or _("Élément")) + mot)
        self.elements.setTextCursor(c)
        self.elements.setFocus()

    def _lire_elements(self):
        """Ce que PhilCut comprend de la liste : l'utilisateur voit tout de suite chaque pastille."""
        els = V._elements(self.elements.toPlainText())
        if not els:
            self.lu_elements.setText(_("Pastilles : aucune pour l'instant."))
            return
        signe = {"ok": "✓", "non": "✗", "": "•"}
        self.lu_elements.setText(_("Pastilles : ") + "   ".join(f"{signe[e]} {lib}" for lib, e in els))

    def _curseur_temps(self, duree, valeur, cle):
        s = QSlider(Qt.Horizontal)
        s.setRange(0, int(duree * 10))
        s.setValue(int(round(valeur * 10)))
        lb = QLabel(f"{valeur:.1f} s")
        lb.setMinimumWidth(54)

        def change(v):
            lb.setText(f"{v / 10:.1f} s")
            self._regle(cle, v / 10)
        s.valueChanged.connect(change)
        return s, lb

    def _combo(self, dico, cle, libelle=lambda v: v):
        c = QComboBox()
        for k, v in dico.items():
            c.addItem(libelle(v), k)
        c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)     # un nom long n'élargit pas le volet
        c.setMinimumContentsLength(22)
        c.view().setMinimumWidth(c.view().sizeHintForColumn(0) + 28)               # la liste ouverte montre les noms entiers
        c.setCurrentIndex(max(0, c.findData(self.recette.get(cle))))
        c.currentIndexChanged.connect(lambda: self._regle(cle, c.currentData()))
        return c

    def _combo_polices(self):
        """Police du titre : « celle du kit » d'abord, puis les polices livrées avec PhilCut, puis celles du système ;
        chaque nom est écrit dans sa propre police (on voit ce qu'on choisit)."""
        from PySide6.QtGui import QFont
        c = QComboBox()
        c.setMaxVisibleItems(18)
        livrees, systeme = V.polices_proposees()
        c.addItem("", "")                                   # « celle du kit (…) », texte posé par _maj_police_kit
        for nom in livrees + systeme:
            c.addItem(nom, nom)
            f = QFont(nom)
            f.setPointSize(11)
            c.setItemData(c.count() - 1, f, Qt.FontRole)
        if livrees and systeme:
            c.insertSeparator(1 + len(livrees))
        c.setCurrentIndex(max(0, c.findData(self.recette.get("police") or "")))
        c.setToolTip(_("La police du titre ; « celle du kit » suit le kit choisi au-dessus"))
        c.currentIndexChanged.connect(lambda *_a: self._regle("police", c.currentData() or None))
        self._combo_police = c
        self._maj_police_kit()
        return c

    def _maj_police_kit(self):
        c = getattr(self, "_combo_police", None)
        if c is None:
            return
        k = V.KITS.get(self.recette.get("kit") or "punchy", V.KITS["punchy"])
        c.setItemText(0, _("Celle du kit ({p})", p=k["police"]))
        from PySide6.QtGui import QFont
        f = QFont(k["police"])
        f.setPointSize(11)
        c.setItemData(0, f, Qt.FontRole)

    def _regle(self, cle, valeur):
        self.recette[cle] = valeur
        self.recomposer()

    def _autre_image(self, rec=None):
        """Faut-il une seconde image du film : avant / après, ou un médaillon (zone violette) ?"""
        rec = rec or self.recette
        return bool(rec.get("avant_apres")) or any(z.get("couleur") == "violet" for z in rec.get("zones") or [])

    def _avant_apres(self, on):
        self._f1.setRowVisible(self.lig_apres, on)
        self._regle("avant_apres", on)

    def _prompt_choisi(self):
        k = self.prompt_id.currentData()
        self.recette["prompt_id"] = k
        self.prompt.setPlainText(V.PROMPTS[k][1])
        if k == "avant_apres" and not self.avant_apres.isChecked():
            self.avant_apres.setChecked(True)

    def _effacer_zones(self):
        self.recette["zones"].clear()
        self.toile.update()
        self._liste_zones()
        self.recomposer()

    def _liste_zones(self):
        """Une ligne par zone tracée : pastille de couleur, rôle, champ « Qu'y a-t-il ici ? », ✕ pour la supprimer."""
        avant = len(self.champs_zones)
        while self.boite_zones.count():
            it = self.boite_zones.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.deleteLater()
        self.champs_zones = []
        zs = self.recette.get("zones") or []
        self.titre_liste.setVisible(bool(zs))
        for i, z in enumerate(zs):
            hexa, lib, _aide = V.COULEURS_ZONES.get(z["couleur"], ("#ffffff", z["couleur"], ""))
            ligne = QWidget()
            h = QHBoxLayout(ligne)
            h.setContentsMargins(0, 0, 0, 0)
            pastille = QLabel(lib.split(" : ")[0])
            pastille.setToolTip(lib)
            pastille.setStyleSheet(f"background:{hexa};color:{'#111' if z['couleur'] in ('jaune', 'blanc', 'vert') else '#fff'};"
                                   "border-radius:4px;padding:2px 6px;font-weight:600")
            h.addWidget(pastille)
            champ = QLineEdit(z.get("texte") or "")
            champ.setPlaceholderText(V.EXEMPLES_ZONES.get(z["couleur"], _("Qu'y a-t-il ici ?")))
            champ.setToolTip(_("Qu'y a-t-il ici ? {r}", r=lib))
            champ.textChanged.connect(lambda t, z=z: (z.__setitem__("texte", t), self.recomposer()))
            h.addWidget(champ, 1)
            bx = QToolButton()
            bx.setText("✕")
            bx.setToolTip(_("Supprimer cette zone"))
            bx.clicked.connect(lambda _c=False, i=i: self.toile._supprimer(i))
            h.addWidget(bx)
            self.boite_zones.addWidget(ligne)
            self.champs_zones.append(champ)
        if len(zs) > avant and self.champs_zones:          # zone qu'on vient de tracer : on écrit tout de suite ce qu'il y a dedans
            self.champs_zones[-1].setFocus()

    # ---- composition en tâche de fond
    def recomposer(self):
        if hasattr(self, "_f1"):
            self._f1.setRowVisible(self.lig_apres, self._autre_image())
        self._delai.start()

    def _image(self, t):
        cle = round(float(t or 0), 1)
        if cle not in self._images:
            img = V.image_du_film(self.ed.projet, cle, 1920)
            if img is None:
                raise RuntimeError(_("Pas d'image du film à {t} s : placez l'instant sur un plan vidéo.", t=cle))
            self._images[cle] = img
        return self._images[cle]

    def _lancer(self):
        if self.tache is not None and self.tache.isRunning():
            self._delai.start()                   # on recompose dès que le calcul en cours est fini
            return
        self._gen += 1
        gen = self._gen
        rec = copy.deepcopy(self.recette)
        L, H = V.taille_sortie(rec, getattr(self.ed, "projet", None))

        def travail(t):
            t.avancer(0.0, _("Image du film à {s} s…", s=round(rec.get("source_t") or 0, 1)))
            img = self._image(rec.get("source_t"))
            img2 = self._image(rec.get("source2_t") or 0) if self._autre_image(rec) else None
            return V.composer(rec, img, img2, L, H, progression=t.avancer)
        self.tache = Tache(travail, _("Vignette"))
        self.tache.progression.connect(self._progression, Qt.QueuedConnection)
        self.tache.fini.connect(lambda r, e, gen=gen: self._compose(gen, r, e), Qt.QueuedConnection)
        self._t0 = time.monotonic()
        self.tache.start()

    def _progression(self, f, texte):
        if time.monotonic() - self._t0 > 0.4:          # rien ne clignote pour un calcul instantané
            self.barre.show()
        self.barre.setValue(int(f * 1000))
        if texte:
            self.etat.setText(texte)

    def _compose(self, gen, r, err):
        self.barre.hide()
        if err:
            self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:300]))
            return
        if gen != self._gen:
            return
        self.resultat, self.infos = r
        self.toile.image = self.resultat
        self.toile.update()
        pm = QPixmap.fromImage(self.resultat).scaled(168, 168, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.petite.setPixmap(pm)
        av = self.infos.get("avertissements") or []
        self.lisib.setText("<br>".join("⚠ " + a for a in av) if av else _("✓ Lisible en petit."))
        self.lisib.setStyleSheet("color:#e0a040" if av else "color:#30d158")
        if self.recette["zones"]:
            self.etat.setText(_("Vignette à jour ({s:.1f} s de calcul). Tout reste modifiable : zones, texte, style.", s=time.monotonic() - self._t0))

    # ---- IA
    def proposer_ia(self):
        if self.resultat is None:
            return
        from PySide6.QtCore import QBuffer, QIODevice
        img = self._images.get(round(float(self.recette.get("source_t") or 0), 1))
        if img is None:
            return
        import cv2
        ok, png = cv2.imencode(".png", cv2.resize(img, (768, int(768 * img.shape[0] / img.shape[1]))))
        rec = copy.deepcopy(self.recette)
        niveau = self.niveau.currentData()
        params = self.params
        t = Tache(lambda tache: V.proposer_ia(rec, png.tobytes(), params, niveau, rapporter=lambda x: tache.avancer(0.5, x)), _("Vignette : IA"))
        self.tache_ia = t
        if hasattr(self.ed, "taches"):
            self.ed.taches.append(t)
        if hasattr(self.ed, "encart"):
            self.ed.encart.suivre(t, _("Vignette : propositions de l'IA"))
        self.b_ia.setEnabled(False)
        self.barre.show()
        self.barre.setRange(0, 0)                      # durée inconnue : barre animée, et le temps écoulé
        t0 = time.monotonic()
        horloge = QTimer(self)
        horloge.setInterval(1000)
        texte = {"v": _("Envoi à l'IA…")}

        def tic():
            e = int(time.monotonic() - t0)
            self.etat.setText(f"{texte['v']}  ({e // 60}:{e % 60:02d})")
        horloge.timeout.connect(tic)
        horloge.start()
        t.progression.connect(lambda f, x: (texte.__setitem__("v", x or texte["v"]), tic()), Qt.QueuedConnection)

        def fin(r, err):
            horloge.stop()
            self.barre.setRange(0, 1000)
            self.barre.hide()
            self.b_ia.setEnabled(True)
            if err:
                self.etat.setText(_("✕ L'IA n'a pas répondu : {e}", e=texte_erreur(err)[:300]))
                return
            for cle, champ in (("titre", self.titre), ("accent_mots", self.accent)):
                if r.get(cle):
                    champ.setText(r[cle])
            if r.get("elements"):
                self.elements.setPlainText(r["elements"])
            for cle, combo in (("kit", self.kit), ("effet_rouge", self.effet), ("fleche", self.fleche)):
                if r.get(cle):
                    combo.setCurrentIndex(max(0, combo.findData(r[cle])))
            self.etat.setText(_("Proposition de l'IA appliquée : {p}", p=r.get("pourquoi") or _("modifiez ce que vous voulez.")))
        t.fini.connect(fin, Qt.QueuedConnection)
        t.start()

    # ---- variantes
    def variantes(self):
        if self.resultat is None:
            return
        self._vars = V.variantes(self.recette)
        L, H = V.taille_sortie(self.recette, getattr(self.ed, "projet", None))
        rec = copy.deepcopy(self._vars)
        img = self._image(self.recette.get("source_t"))
        img2 = self._image(self.recette.get("source2_t") or 0) if self._autre_image() else None
        k = 640 / max(L, H)

        def travail(t):
            out = []
            for i, r in enumerate(rec):
                t.avancer(i / len(rec), _("Variante {i}/{n} : kit « {k} »…", i=i + 1, n=len(rec), k=V.KITS[r["kit"]]["nom"]))
                out.append(V.composer(r, img, img2, int(L * k), int(H * k))[0])
            return out
        t = Tache(travail, _("Variantes"))
        t.progression.connect(self._progression, Qt.QueuedConnection)
        t.fini.connect(self._variantes_pretes, Qt.QueuedConnection)
        self.tache_var = t
        self._t0 = time.monotonic()
        t.start()

    def _variantes_pretes(self, images, err):
        self.barre.hide()
        if err:
            self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:300]))
            return
        for lb, q in zip(self.vues_var, images):
            pm = QPixmap.fromImage(q).scaled(lb.width(), lb.height(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            from PySide6.QtGui import QIcon
            lb.setIcon(QIcon(pm))
            lb.show()
        self.etat.setText(_("Trois variantes : cliquez celle qui vous plaît, elle devient la vignette (toujours modifiable)."))

    def _prendre_variante(self, i):
        r = self._vars[i]
        self.recette["graine"] = r["graine"]
        self.kit.setCurrentIndex(max(0, self.kit.findData(r["kit"])))
        self.recomposer()

    # ---- résultats
    def _remplir_logos(self):
        from . import logo as LG
        actuel = self.recette.get("logo") or ""
        self.logo.blockSignals(True)
        self.logo.clear()
        self.logo.addItem(_("Sans logo"), "")
        for lg in LG.liste():
            png = LG._fichier(lg.get("nom") or "logo") + ".png"
            if os.path.exists(png):
                from PySide6.QtGui import QIcon
                self.logo.addItem(QIcon(png), lg.get("nom") or os.path.basename(png), png)
        if actuel and self.logo.findData(actuel) < 0 and os.path.exists(actuel):
            self.logo.addItem(os.path.basename(actuel), actuel)
        self.logo.setCurrentIndex(max(0, self.logo.findData(actuel)))
        self.logo.blockSignals(False)

    def avec_mes_images(self):
        from .dialogues_logo import DialogueLogo
        d = DialogueLogo(self, self.params, nom=self.recette.get("titre") or "", projet=getattr(self.ed, "projet", None),
                         vignette=True)
        if getattr(self, "_test_logo", False):
            return d
        d.exec()
        return d

    def _atelier_logo(self):
        from .dialogues_logo import DialogueLogo
        d = DialogueLogo(self, self.params)
        d.exec()
        png = getattr(d, "png", None)
        if png:
            self.recette["logo"] = png
        self._remplir_logos()
        self.recomposer()

    def _garder_recette(self):
        """La recette est gardée dans le projet : la vignette se rouvre et se modifie."""
        p = getattr(self.ed, "projet", None)
        if p is None:
            return
        self.recette["duree_pose"] = self.duree_pose.value()
        liste = p.d.setdefault("vignettes", [])
        for i, r in enumerate(liste):
            if r.get("id") == self.recette["id"]:
                liste[i] = copy.deepcopy(self.recette)
                break
        else:
            liste.append(copy.deepcopy(self.recette))
        p.modifie = True

    def _fichier(self, ext="png"):
        return os.path.join(_dossier(), f"{self.recette['id']}_{time.strftime('%Y%m%d_%H%M%S')}.{ext}")

    def enregistrer_sous(self):
        if self.resultat is None:
            return
        from .session import dossier_systeme
        d = self.params.get("dossier_images") or dossier_systeme("images")
        chemin, _f = QFileDialog.getSaveFileName(self, _("Enregistrer l'image"), os.path.join(d, "vignette.jpg"), "JPEG (*.jpg);;PNG (*.png)")
        if not chemin:
            return
        if hasattr(self.params, "enregistrer"):
            self.params["dossier_images"] = os.path.dirname(chemin)
            self.params.enregistrer()
        V.enregistrer(self.resultat, chemin)
        self._garder_recette()
        self.etat.setText(_("Image enregistrée : {c}", c=chemin))

    def miniature(self):
        if self.resultat is None:
            return
        chemin = self._fichier("jpg")
        V.enregistrer(self.resultat, chemin)
        self.ed.projet.marquer()
        self.ed.projet.d["vignette_image"] = chemin
        self._garder_recette()
        self.etat.setText(_("✓ C'est la vignette de la vidéo : à l'export, elle est jointe au MP4 et enregistrée à côté en JPG ; la "
                            "publication sur YouTube l'envoie."))

    # ---- 1.4.87 : tous les styles, image par l'IA, vignette animée
    def galerie_styles(self):
        if self.resultat is None:
            self.etat.setText(_("Tracez d'abord une zone ou écrivez un titre : les styles se montrent sur votre vignette."))
            return
        kits = [k for k, v in V.KITS.items() if not v.get("_derive")]
        L, H = V.taille_sortie(self.recette, getattr(self.ed, "projet", None))
        img = self._image(self.recette.get("source_t"))
        img2 = self._image(self.recette.get("source2_t") or 0) if self._autre_image() else None
        ech = 480 / max(L, H)
        base = copy.deepcopy(self.recette)
        base.pop("police", None)

        def travail(t):
            out = []
            for i, k in enumerate(kits):
                t.avancer(i / len(kits), _("Style « {k} »…", k=V.KITS[k]["nom"]))
                out.append(V.composer(dict(base, kit=k), img, img2, int(L * ech), int(H * ech))[0])
            return out

        def fin(images, err):
            self.barre.hide()
            if err:
                self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:300]))
                return
            d = DialogueStyles(self, kits, images)
            if d.exec() == QDialog.Accepted and d.choix:
                self.kit.setCurrentIndex(max(0, self.kit.findData(d.choix)))
                self.recomposer()
        t = Tache(travail, _("Styles"))
        t.progression.connect(self._progression, Qt.QueuedConnection)
        t.fini.connect(fin, Qt.QueuedConnection)
        self.tache_styles = t
        self._t0 = time.monotonic()
        t.start()

    def fond_ia(self):
        cle = round(float(self.recette.get("source_t") or 0), 1)
        origines = self.__dict__.setdefault("_origines", {})
        if cle in origines:                                  # second clic : on revient à l'image du film
            self._images[cle] = origines.pop(cle)
            self.b_fond.setText(_("Embellir par l'IA (0,04 $)"))
            self.recomposer()
            return
        from . import generateurs_video as GV
        from PySide6.QtWidgets import QMessageBox
        if (self.params.get("clef_gemini") or "").strip():
            moteur, nom = "gemini", "Gemini"
        elif GV.clef(self.params, "xai"):
            moteur, nom = "grok", "Grok"
        else:
            self.etat.setText(_("✕ Il faut une clef Gemini ou xAI (Grok) : Préférences › IA › Connecter une IA."))
            return
        if self.params.get("ia_confirmer_cout", True) is not False and QMessageBox.question(
                self, _("Envoi à l'IA cloud"), _("L'image du film part chez {m}, qui la refait plus belle (même scène, mêmes visages), "
                                                 "environ 0,04 $ (facturé sur votre clef). Envoyer ?", m=nom)) != QMessageBox.Yes:
            return
        try:
            img = self._image(cle)
        except RuntimeError as e:
            self.etat.setText(_("✕ {e}", e=texte_erreur(e)[:300]))
            return
        params = self.params

        def fin(r, err):
            self.barre.hide()
            if err:
                self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:300]))
                return
            origines[cle] = img
            self._images[cle] = r
            self.b_fond.setText(_("Revenir à l'image du film"))
            self.etat.setText(_("Image refaite par {m}. Comparez : « Revenir à l'image du film » remet l'originale.", m=nom))
            self.recomposer()
        t = Tache(lambda t_: (t_.avancer(0.3, _("Image refaite par {m}…", m=nom)), V.fond_ia(params, img, moteur))[1], _("Image par l'IA"))
        t.progression.connect(self._progression, Qt.QueuedConnection)
        t.fini.connect(fin, Qt.QueuedConnection)
        self.tache_fond = t
        self._t0 = time.monotonic()
        t.start()

    def animer(self):
        if self.resultat is None:
            return
        from . import vignette_animee as VA
        rec = copy.deepcopy(self.recette)
        L, H = V.taille_sortie(rec, getattr(self.ed, "projet", None))
        try:
            img = self._image(rec.get("source_t"))
            img2 = self._image(rec.get("source2_t") or 0) if self._autre_image(rec) else None
        except RuntimeError as e:
            self.etat.setText(_("✕ {e}", e=texte_erreur(e)[:300]))
            return
        d = DialogueVignetteAnimee(self, lambda duree, t: VA.fabriquer(rec, img, img2, self._fichier("mp4"), duree, L, H,
                                                                      progression=t.avancer, arret=lambda: t.arret))
        if d.exec() == QDialog.Accepted and d.fichier:
            self._garder_recette()
            ed = self.ed
            if d.ou == "debut":
                ed.window()._logo_pret(ed, d.fichier, "debut", None)
                self.etat.setText(_("✓ Intro posée au début du film ; Ctrl+Z pour revenir."))
            else:
                from . import prolonger
                ed.projet.marquer()
                prolonger.inserer(ed.projet, d.fichier, ed.timeline.position, nom=self.recette.get("nom") or _("Intro"))
                ed.biblio.remplir(ed.projet)
                ed.rafraichir()
                self.etat.setText(_("✓ Intro insérée à la ligne rouge ; Ctrl+Z pour revenir."))

    def animer_sur_film(self):
        """1.4.124 : les éléments animés par-dessus le film sur la partie jaune (vidéo transparente posée au-dessus)."""
        if self.resultat is None:
            return None
        ed = self.ed
        a, b = (ed.timeline.zone + [None, None])[:2] if hasattr(ed, "timeline") else (None, None)
        if a is None or b is None or b - a < 0.5:
            self.etat.setText(_("Choisissez d'abord la partie du film en jaune dans la timeline (début et fin par double-clic), "
                                "puis « Animer sur le film »."))
            return None
        from . import vignette_film as VF
        rec = copy.deepcopy(self.recette)
        if rec.get("source_t") is not None and not (a <= float(rec["source_t"]) <= b):
            self.etat.setText(_("Attention : l'image de la vignette est prise hors de la partie jaune ; prenez-la dedans pour que "
                                "les zones tombent juste."))
        sortie = self._fichier("mov")
        projet = ed.projet
        t = Tache(lambda tache: VF.fabriquer(projet, rec, a, b, sortie, progression=tache.avancer, arret=tache.arret_demande),
                  _("Animation sur le film"))
        self._tache_film = t
        self.b_sur_film.setEnabled(False)
        t.progression.connect(lambda f, tx="": self.etat.setText(f"{tx or ''} {int(f * 100)} %"), Qt.QueuedConnection)

        def fini(r, err):
            try:
                self.b_sur_film.setEnabled(True)
                if err or not r:
                    self.etat.setText("✕ " + (texte_erreur(err)[:300] if err else _("rien n'a été fabriqué")))
                    return
                self._garder_recette()
                c = ed.poser_au_dessus(r, a, self.recette.get("nom") or _("Animation sur le film"), b - a)
                if c:
                    c["vignette"] = self.recette["id"]
                ed.rafraichir()
                self.etat.setText(_("✓ Animée sur le film de {a} s à {b} s, au-dessus du film ; Ctrl+Z pour revenir.",
                                    a=round(a, 1), b=round(b, 1)))
            except RuntimeError:
                pass
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()
        return t

    def poser(self):
        if self.resultat is None:
            return
        chemin = self._fichier("png")
        V.enregistrer(self.resultat, chemin)
        self._garder_recette()
        ed = self.ed
        ancien = getattr(self, "clip_a_remplacer", None)
        if ancien is not None and ed.projet.clip(ancien):
            c0 = ed.projet.clip(ancien)
            t, duree = c0["debut"], self.duree_pose.value()
            ed.projet.marquer()
            ed.projet.retirer_clip(ancien, refermer=False)
        else:
            t, duree = ed.timeline.position, self.duree_pose.value()
        c = ed.poser_au_dessus(chemin, t, self.recette.get("nom") or _("Image composée"), duree)
        if c:
            c["vignette"] = self.recette["id"]
            self.clip_a_remplacer = c["id"]
        ed.rafraichir()
        self.etat.setText(_("Image posée dans le film à {t} s pour {d} s, au-dessus du film (piste Vidéo 2). Clic droit sur le plan › « Modifier "
                            "l'image composée… » pour la retoucher.", t=round(t, 1), d=duree))

    def done(self, r):
        if self.recette.get("zones") or self.recette.get("titre"):
            self._garder_recette()
        super().done(r)


class DialogueStyles(QDialog):
    """1.4.87 : la vignette en cours dans chaque style ; un clic choisit."""

    def __init__(self, parent, kits, images):
        super().__init__(parent)
        from PySide6.QtGui import QIcon
        from PySide6.QtWidgets import QGridLayout
        self.setWindowTitle(_("Choisir un style"))
        self.choix = None
        v = QVBoxLayout(self)
        l = QLabel(_("Votre vignette dans chaque style. Cliquez celui qui vous plaît : tout reste modifiable ensuite."))
        l.setWordWrap(True)
        v.addWidget(l)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        w = QWidget()
        g = QGridLayout(w)
        self.boutons = []
        for i, (k, q) in enumerate(zip(kits, images)):
            b = QToolButton()
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            pm = QPixmap.fromImage(q).scaled(300, 300, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            b.setIcon(QIcon(pm))
            b.setIconSize(pm.size())
            b.setText(V.KITS[k]["nom"])
            b.setMinimumWidth(max(pm.width() + 16, b.fontMetrics().horizontalAdvance(b.text()) + 24))
            b.clicked.connect(lambda _c=False, k=k: self._prendre(k))
            g.addWidget(b, i // 3, i % 3)
            self.boutons.append(b)
        zone.setWidget(w)
        v.addWidget(zone, 1)
        bf = QPushButton(_("Fermer"))
        bf.clicked.connect(self.reject)
        v.addWidget(bf, 0, Qt.AlignRight)
        self.resize(min(1100, w.sizeHint().width() + 60), 640)

    def _prendre(self, k):
        self.choix = k
        self.accept()


class DialogueVignetteAnimee(QDialog):
    """1.4.87 : fabriquer l'intro, la regarder, puis la poser (au début du film ou à la ligne rouge) ou la jeter."""

    def __init__(self, parent, fabriquer):
        super().__init__(parent)
        self.setWindowTitle(_("Vignette animée (intro)"))
        self._fabriquer, self.fichier, self.ou, self.tache = fabriquer, "", "debut", None
        v = QVBoxLayout(self)
        l = QLabel(_("L'image arrive, puis chaque partie de la vignette à son tour. Choisissez la durée, « Fabriquer », regardez, "
                     "puis posez l'intro ou refaites-la."))
        l.setWordWrap(True)
        v.addWidget(l)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Durée")))
        self.duree = QDoubleSpinBox()
        self.duree.setRange(2.0, 6.0)
        self.duree.setSingleStep(0.5)
        self.duree.setValue(3.0)
        self.duree.setSuffix(" s")
        h.addWidget(self.duree)
        self.b_fab = QPushButton(_("Fabriquer (gratuit)"))
        self.b_fab.clicked.connect(self.fabriquer)
        h.addWidget(self.b_fab)
        h.addStretch(1)
        v.addLayout(h)
        from .dialogues_creatif import ApercuCreation
        self.apercu = ApercuCreation(self)
        v.addWidget(self.apercu, 1)
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.setTextVisible(False)
        self.barre.hide()
        v.addWidget(self.barre)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        hb = QHBoxLayout()
        self.b_debut = QPushButton(_("Poser au début du film"))
        self.b_ligne = QPushButton(_("Insérer à la ligne rouge"))
        for b, ou in ((self.b_debut, "debut"), (self.b_ligne, "ligne")):
            b.setEnabled(False)
            b.clicked.connect(lambda _c=False, ou=ou: self._poser(ou))
            hb.addWidget(b)
        hb.addStretch(1)
        bf = QPushButton(_("Fermer"))
        bf.clicked.connect(self.reject)
        hb.addWidget(bf)
        v.addLayout(hb)
        self.resize(760, 620)

    def fabriquer(self):
        if self.tache is not None and self.tache.isRunning():
            return
        duree = self.duree.value()
        self.b_fab.setEnabled(False)
        self.barre.show()
        t = Tache(lambda t_: self._fabriquer(duree, t_), _("Vignette animée"))
        t.progression.connect(lambda f, txt: (self.barre.setValue(int(f * 1000)), self.etat.setText(txt or "")), Qt.QueuedConnection)
        t.fini.connect(self._pret, Qt.QueuedConnection)
        self.tache = t
        t.start()

    def _pret(self, r, err):
        self.barre.hide()
        self.b_fab.setEnabled(True)
        if err:
            self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:300]))
            return
        self.fichier = r
        try:
            self.apercu.charger(r, video=True)
        except Exception as e:      # noqa: BLE001 : l'aperçu ne doit jamais empêcher de poser
            self.etat.setText(_("✕ {e}", e=texte_erreur(e)[:200]))
        self.b_debut.setEnabled(True)
        self.b_ligne.setEnabled(True)
        self.etat.setText(_("Intro prête : regardez-la, puis posez-la, ou changez la durée et refaites-la."))

    def _poser(self, ou):
        self.ou = ou
        self.accept()

    def done(self, r):
        try:
            self.apercu.arreter()
        except (RuntimeError, AttributeError):
            pass
        super().done(r)
