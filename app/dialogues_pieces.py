"""1.4.227 : choisir une pièce en images, et ajouter les siennes (voir pieces_a_moi, vignettes_tenue)."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListView, QListWidget, QListWidgetItem,
                               QPushButton, QVBoxLayout)

from . import pieces_a_moi as PM, tenue_composee as TC
from .grand_apercu import avec_image
from .langue import _
from .taches import texte_erreur
from .vignettes_tenue import photo, vignette


def en_images(liste, cote=96, largeur=122, hauteur=140):
    """Une liste de pièces montrée en images."""
    liste.setViewMode(QListWidget.IconMode)
    liste.setIconSize(QSize(cote, cote))
    liste.setGridSize(QSize(largeur, hauteur))
    liste.setMovement(QListView.Static)
    liste.setResizeMode(QListView.Adjust)
    liste.setWordWrap(True)


class ChoisirPiece(QDialog):
    """Une famille à gauche, ses pièces en images à droite : les miennes d'abord, puis celles à régler, puis les modèles."""

    def __init__(self, parent, params, pour, ajouter, familles=None):
        """`familles` : seulement ces rubriques (les accessoires)."""
        super().__init__(parent)
        self.params, self.pour, self._ajouter = params, pour, ajouter
        self.les_familles = [f for f in TC.FAMILLES if not familles or f[0] in familles]
        self.setWindowTitle(_("Ajouter une pièce"))
        self.resize(860, 600)
        v = QVBoxLayout(self)
        self.cherche = QLineEdit()
        self.cherche.setPlaceholderText(_("Chercher…"))
        self.cherche.setAccessibleName(_("Chercher…"))
        self.cherche.setClearButtonEnabled(True)
        self.cherche.textChanged.connect(lambda _t: self.remplir())
        v.addWidget(self.cherche)
        h = QHBoxLayout()
        self.familles = QListWidget()
        self.familles.setAccessibleName(_("Rubriques"))
        self.familles.setFixedWidth(190)
        for k, lib in sorted(self.les_familles, key=lambda x: _alpha(x[1])):
            it = QListWidgetItem(lib)
            it.setData(Qt.UserRole, k)
            self.familles.addItem(it)
        h.addWidget(self.familles)
        self.liste = QListWidget()
        self.liste.setAccessibleName(_("Pièces"))
        en_images(self.liste)
        self.liste.itemDoubleClicked.connect(lambda _i: self.prendre())
        self.liste.currentRowChanged.connect(lambda _r: self._maj())
        h.addWidget(self.liste, 1)
        v.addLayout(h, 1)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        self.etat.setMinimumHeight(34)
        v.addWidget(self.etat)
        h = QHBoxLayout()
        self.b_prendre = QPushButton(_("Ajouter à la tenue"))
        self.b_prendre.setStyleSheet("font-weight:600")
        self.b_prendre.clicked.connect(lambda: self.prendre())
        h.addWidget(self.b_prendre)
        self.b_neuve = QPushButton(_("+ Ma pièce…"))
        self.b_neuve.setToolTip(_("Votre collier, votre sac, vos collants : une photo, une phrase, ou les deux"))
        self.b_neuve.clicked.connect(lambda: self.neuve())
        h.addWidget(self.b_neuve)
        h.addStretch(1)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.accept)
        h.addWidget(b)
        v.addLayout(h)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        self.familles.currentRowChanged.connect(lambda _r: self.remplir())
        self.familles.setCurrentRow(0)

    def famille(self):
        return self.familles.currentItem().data(Qt.UserRole)

    def aller(self, fam):
        for i in range(self.familles.count()):
            if self.familles.item(i).data(Qt.UserRole) == fam:
                self.familles.setCurrentRow(i)

    def remplir(self, choisie=None):
        """Une recherche regarde dans toutes les rubriques."""
        mots = _alpha(self.cherche.text())
        self.liste.clear()
        for fam in [k for k, _n in self.les_familles] if mots else [self.famille()]:
            try:
                siennes = PM.toutes(self.params, fam)
            except OSError:
                siennes = []
            base = [(n, TC.nettoyer({"pour": self.pour, "pieces": [{"piece": k}]})["pieces"][0]) for k, n in TC.pieces(self.pour, fam)]
            for nom, p, note in ([("★ " + p["nom"], p, _("Ma pièce")) for p in siennes] + [(n, p, _("A régler : matière, couleur, détails")) for n, p in base]
                                 + [(n, p, _("Modèle prêt, que vous pouvez régler ensuite")) for n, p in TC.modeles(self.pour, fam)]):
                if mots and mots not in _alpha(nom + " " + TC.nom_piece(p)):
                    continue
                it = QListWidgetItem(QIcon(vignette(p)), nom)
                it.setData(Qt.UserRole, p)
                it.setToolTip(f"{nom}\n{note}")
                avec_image(it, photo(p))
                self.liste.addItem(it)
                if choisie and p.get("entree") == choisie:
                    self.liste.setCurrentItem(it)
        self._maj()

    def _maj(self):
        self.b_prendre.setEnabled(self.liste.currentItem() is not None)

    def prendre(self):
        """La fenêtre reste ouverte : un collier, puis une bague, puis des collants."""
        it = self.liste.currentItem()
        if it is not None:
            self.etat.setText(self._ajouter(it.data(Qt.UserRole)))

    def neuve(self):
        d = MaPiece(self, self.params, self.famille())
        ok = self._test_piece(d) if hasattr(self, "_test_piece") else d.exec() == QDialog.Accepted
        if ok and d.piece:
            self.etat.setText(self._ajouter(d.piece))
            self.aller(d.piece["fam"])
            self.remplir(d.piece.get("entree"))


class MaPiece(QDialog):
    """Ma pièce : rubrique, nom, phrase, photo ; gardée dans la bibliothèque, ou pour cette tenue seulement."""

    def __init__(self, parent, params, fam="bijou", avant=None):
        super().__init__(parent)
        from .cartes_assistant import ChampAmeliorable
        from .dialogues_tenues import ameliorer
        self.params, self.avant, self.piece, self.tache = params, avant, None, None
        a = avant or {}
        self.image = a.get("image", "")
        self.setWindowTitle(_("Modifier ma pièce") if avant else _("Ma pièce"))
        self.resize(640, 330)
        v = QVBoxLayout(self)
        h = QHBoxLayout()
        self.vue = QLabel()
        self.vue.setFixedSize(180, 180)
        self.vue.setAlignment(Qt.AlignCenter)
        h.addWidget(self.vue, 0, Qt.AlignTop)
        f = QFormLayout()
        self.fam = QComboBox()
        for k, lib in sorted(TC.FAMILLES, key=lambda x: _alpha(x[1])):
            self.fam.addItem(lib, k)
        self.fam.setCurrentIndex(self.fam.findData(a.get("fam") or fam))
        self.fam.currentIndexChanged.connect(lambda _i: self._maj())
        f.addRow(_("Rubrique"), self.fam)
        self.nom = QLineEdit(a.get("nom", ""))
        self.nom.setPlaceholderText(_("ex. : Collier de ma grand-mère"))
        self.nom.textChanged.connect(lambda _t: self._maj())
        f.addRow(_("Nom"), self.nom)
        self.champ = ChampAmeliorable(a.get("fr", ""), "tenue", 3, lambda c: ameliorer(self, c, (self.b_ok, c.b), self.etat),
                                      _("ex. : chaîne fine en or rose, pendentif avion"))
        self.champ.change.connect(self._maj)
        f.addRow(_("Description"), self.champ)
        hp = QHBoxLayout()
        b = QPushButton(_("Une photo à moi…"))
        b.setToolTip(_("La pièce seule, bien visible : la photo part à Gemini quand vous dessinez la tenue"))
        b.clicked.connect(lambda: self.choisir())
        hp.addWidget(b)
        self.b_sans = QPushButton(_("Retirer la photo"))
        self.b_sans.clicked.connect(self.sans_photo)
        hp.addWidget(self.b_sans)
        hp.addStretch(1)
        f.addRow("", hp)
        h.addLayout(f, 1)
        v.addLayout(h, 1)
        self.ranger = QCheckBox(_("La garder dans ma bibliothèque, pour d'autres tenues"))
        self.ranger.setToolTip(_("Décochée : elle sert seulement dans cette tenue"))
        self.ranger.setChecked(not avant or bool(a.get("entree")))
        v.addWidget(self.ranger)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        h = QHBoxLayout()
        h.addStretch(1)
        b = QPushButton(_("Annuler"))
        b.clicked.connect(self.reject)
        h.addWidget(b)
        self.b_ok = QPushButton(_("Enregistrer") if avant else _("Ajouter à la tenue"))
        self.b_ok.setStyleSheet("font-weight:600")
        self.b_ok.clicked.connect(lambda: self.valider())
        h.addWidget(self.b_ok)
        v.addLayout(h)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        self._maj()

    def _maj(self):
        if not hasattr(self, "b_ok"):
            return
        nom = self.nom.text().strip() or self.champ.texte()[:40]
        self.b_ok.setEnabled(bool(nom) and self.tache is None)
        self.b_sans.setVisible(bool(self.image))
        p = TC.nettoyer({"pour": "f", "pieces": [dict(self.avant or {}, piece=TC.PERSO, fam=self.fam.currentData(), nom=nom or "…", fr=self.champ.texte(), en="",
                                                      cat="", image=self.image)]})["pieces"][0]
        self.vue.setPixmap(vignette(p, 180, 180))
        avec_image(self.vue, self.image)

    def choisir(self, ch=None):
        from .widgets import ouvrir_fichier
        ch = ch or ouvrir_fichier(self, _("Photo de la pièce"), _("Images") + " (*.png *.jpg *.jpeg *.webp)", "image", self.params)
        if ch:
            self.image = ch
            self._maj()

    def sans_photo(self):
        self.image = ""
        self._maj()

    def valider(self):
        fr = self.champ.texte()
        try:
            self.piece = PM.faire(self.params, self.fam.currentData(), self.nom.text().strip() or fr[:40], fr, self.image, self.ranger.isChecked(), self.avant)
        except (OSError, ValueError) as e:
            self.etat.setText("✕ " + texte_erreur(e)[:300])
            return
        self.accept()

    def done(self, r):
        if self.tache is not None:
            self.etat.setText(_("Un instant : le calcul se termine…"))
            return
        super().done(r)


def _alpha(t):
    from .tenues import _net
    return _net(t)
