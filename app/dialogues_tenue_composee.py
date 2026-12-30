"""1.4.210 : voir la tenue, la corriger, la valider, avant de la mettre sur quelqu'un (Philippe, 26/12).
DialogueComposer : des listes (pièce, coupe, longueur, matière, couleur, motif, détails) qu'une phrase ou une photo peut remplir ; pour
WearAct, et pour les autres moteurs. DialogueLibre : une phrase ou une photo telle quelle, corrigée par des phrases ; pour Muse et Grok."""
import os

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPushButton, QScrollArea, QTabWidget, QToolButton, QVBoxLayout, QWidget)

from . import pieces_a_moi as PM, tenue_composee as TC, tenue_video as TV
from .dialogues_pieces import ChoisirPiece, MaPiece, _alpha, en_images
from .grand_apercu import avec_image, donnee_image
from .langue import _
from .taches import Tache, texte_erreur
from .vignettes_tenue import photo, vignette

IMAGES = " (*.png *.jpg *.jpeg *.webp)"


def _prix():
    from .dialogues_tenues import PRIX_IMAGE
    return f"{PRIX_IMAGE:.2f}".replace(".", ",")


class Dessins(QWidget):
    """Le dessin en grand, et les précédents : redessiner ne fait jamais perdre celui qui plaisait."""

    def __init__(self, change, texte):
        super().__init__()
        self.liste, self.rang, self.change = [], -1, change       # [(image, ce qui a servi à la faire)]
        self.texte, self.piece_vue = texte, None
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.vue = QLabel(texte)
        self.vue.setAlignment(Qt.AlignCenter)
        self.vue.setWordWrap(True)
        self.vue.setMinimumSize(330, 330)
        self.vue.setStyleSheet("border:1px solid palette(mid);border-radius:6px;padding:4px")
        v.addWidget(self.vue, 1)
        h = QHBoxLayout()
        self.avant, self.apres, self.nb = QToolButton(), QToolButton(), QLabel("")
        for b, t, nom, pas in ((self.avant, "◀", _("Dessin précédent"), -1), (self.apres, "▶", _("Dessin suivant"), 1)):
            b.setText(t)
            b.setToolTip(nom)
            b.setAccessibleName(nom)
            b.clicked.connect(lambda _c=False, p=pas: self.aller(self.rang + p))
        h.addStretch(1)
        self.b_dessin = QPushButton(_("Revenir au dessin"))
        self.b_dessin.setToolTip(_("Le dernier dessin de la tenue, avec ses choix"))
        self.b_dessin.clicked.connect(lambda: self.aller(self.rang))
        self.b_dessin.hide()
        for w in (self.avant, self.nb, self.apres, self.b_dessin):
            h.addWidget(w)
        h.addStretch(1)
        v.addLayout(h)
        self._maj()

    def ajouter(self, image, donnees=None):
        self.liste.append((image, donnees))
        self.aller(len(self.liste) - 1)

    def aller(self, rang):
        if 0 <= rang < len(self.liste):
            self.rang = rang
            self._maj()
            self.change()

    def image(self):
        return self.liste[self.rang][0] if self.liste else ""

    def montrer_piece(self, px):
        """La pièce choisie en grand, tant que la tenue n'est pas dessinée à ses réglages ; None : revenir au dessin."""
        self.piece_vue = px
        if px is not None:
            self.vue.setPixmap(px)
        elif self.liste:
            self._maj()
        else:
            self.vue.setText(self.texte)
        self.b_dessin.setVisible(px is not None and bool(self.liste))

    def donnees(self):
        return self.liste[self.rang][1] if self.liste else None

    def _maj(self):
        n = len(self.liste)
        for w in (self.avant, self.apres, self.nb):
            w.setVisible(n > 1)
        self.avant.setEnabled(self.rang > 0)
        self.apres.setEnabled(self.rang < n - 1)
        self.nb.setText(f"{self.rang + 1} / {n}")
        if n and self.piece_vue is None:
            px = QPixmap(self.image())
            if not px.isNull():
                self.vue.setPixmap(px.scaled(self.vue.size() - QSize(12, 12), Qt.KeepAspectRatio, Qt.SmoothTransformation))
            avec_image(self.vue, self.image())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if self.liste:
            self._maj()


class _Fenetre(QDialog):
    """Ce que les deux fenêtres partagent : une tâche à la fois, la ligne d'état, la fermeture."""

    def _debut(self, parent, titre):
        self.ed, self.params, self.tache, self.resultat, self._test_oui = getattr(parent, "ed", None), parent.params, None, None, False
        self._gardees = []
        self.setWindowTitle(titre)

    def _etat(self):
        from .widgets import marquer_etat
        self.etat = marquer_etat(QLabel(""), 0)
        self.etat.setWordWrap(True)
        self.etat.setMinimumHeight(38)
        return self.etat

    def en_calcul(self):
        return self.tache is not None

    def _lancer(self, fonction, titre, attente, fini):
        self.tache = Tache(lambda t: fonction(), titre)
        self._gardees.append(self.tache)
        if getattr(self.ed, "encart", None) is not None and hasattr(self.ed, "taches"):       # depuis la bibliothèque, il n'y a pas toujours de timeline
            self.ed.taches.append(self.tache)
            self.ed.encart.suivre(self.tache, titre)
        self.etat.setText(attente)

        def fin(r, e):
            try:
                self.tache = None
                self.etat.setText("✕ " + texte_erreur(e)[:300] if e else "")
                if not e:
                    fini(r)
                self._maj()
            except RuntimeError:                       # la fenêtre a été fermée pendant le calcul
                pass
        self.tache.fini.connect(fin, Qt.QueuedConnection)
        self.tache.start()
        self._maj()
        return self.tache

    def _choisir_photo(self):
        """1.4.211 : une ou plusieurs photos (la veste, le pantalon…), réunies en une seule image sur ce poste."""
        from .widgets import ouvrir_fichiers
        ch = ouvrir_fichiers(self, _("Photos des vêtements"), _("Images") + IMAGES, "image", self.params)
        if not ch:
            return ""
        try:
            return ch[0] if len(ch) == 1 else TV.assembler(ch)
        except ValueError as e:
            self.etat.setText("✕ " + texte_erreur(e))
            return ""

    def _boutons(self, lay):
        h = QHBoxLayout()
        h.addStretch(1)
        self.b_valider = QPushButton(_("Valider cette tenue"))
        self.b_valider.setStyleSheet("font-weight:600")
        self.b_valider.clicked.connect(lambda: self.valider())
        h.addWidget(self.b_valider)
        b = QPushButton(_("Annuler"))
        b.clicked.connect(self.reject)
        h.addWidget(b)
        lay.addLayout(h)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)


class DialogueComposer(_Fenetre):
    """La tenue dans les listes : on choisit, on dessine, on voit, on change, on valide."""

    def __init__(self, parent, compo=None, sans_dessin=False, phrase=""):
        """`sans_dessin` : la tenue peut être validée sans image (fiche de tenue, personnage). `phrase` : un texte déjà écrit, à lire si l'on veut."""
        super().__init__(parent)
        self._debut(parent, _("Composer une tenue"))
        self.sans_dessin = sans_dessin
        self.resize(900, 660)
        self.compo = TC.nettoyer(compo or {"pour": "f"})
        self._muet, self._note = False, ""
        lay = QVBoxLayout(self)
        h = QHBoxLayout()
        self.phrase = QLineEdit()
        self.phrase.setAccessibleName(_("Décrire la tenue"))
        self.phrase.setPlaceholderText(_("Décrivez : jupe mi-longue en tweed noir… ou corrigez : manches plus courtes…"))
        self.phrase.textChanged.connect(lambda _t: self._maj())
        self.phrase.returnPressed.connect(lambda: self.remplir())
        h.addWidget(self.phrase, 1)
        self.b_phrase = QPushButton(_("Remplir les choix"))
        self.b_phrase.setToolTip(_("Votre IA lit la phrase et règle les listes ; vous corrigez ensuite ce que vous voulez"))
        self.b_phrase.clicked.connect(lambda: self.remplir())
        h.addWidget(self.b_phrase)
        self.b_photo = QPushButton(_("D'après des photos…"))
        self.b_photo.setToolTip(_("Un vêtement seul, ou une personne habillée : votre IA lit seulement les vêtements et règle les listes"))
        self.b_photo.clicked.connect(lambda: self.remplir_photo())
        h.addWidget(self.b_photo)
        lay.addLayout(h)
        self.w_base = QWidget()                                # 1.4.232 : partie d'une tenue toute faite
        h = QHBoxLayout(self.w_base)
        h.setContentsMargins(0, 0, 0, 0)
        self.i_base, self.l_base = QLabel(), QLabel("")
        self.l_base.setWordWrap(True)
        h.addWidget(self.i_base)
        h.addWidget(self.l_base, 1)
        self.b_base = QPushButton(_("Repartir de zéro"))
        self.b_base.setToolTip(_("Oublie la tenue de départ ; vos pièces restent"))
        self.b_base.clicked.connect(lambda: self.sans_base())
        h.addWidget(self.b_base)
        lay.addWidget(self.w_base)
        corps = QHBoxLayout()
        g = QVBoxLayout()
        corps.addLayout(g, 1)
        h = QHBoxLayout()
        self.pour = QComboBox()
        self.pour.setAccessibleName(_("Pour"))
        for k, lib, _en in TC.POUR:
            self.pour.addItem(lib, k)
        self.pour.currentIndexChanged.connect(lambda _i: self._change_pour())
        h.addWidget(self.pour)
        self.b_plus = QPushButton(_("+ Ajouter une pièce"))
        self.b_plus.setToolTip(_("Vêtements, chaussures, collants, bijoux, lunettes, en images ; et les vôtres"))
        self.b_plus.setStyleSheet("font-weight:600")
        self.b_plus.clicked.connect(lambda: self.choisir_piece())
        h.addWidget(self.b_plus, 1)
        g.addLayout(h)
        self.onglets = QTabWidget()
        g.addWidget(self.onglets, 1)
        self.onglets.addTab(self._ensemble(), _("Vue d'ensemble"))
        page = QWidget()
        g = QVBoxLayout(page)
        g.setContentsMargins(4, 4, 4, 4)
        self.onglets.addTab(page, _("Régler une pièce"))
        h = QHBoxLayout()
        self.b_mienne = QPushButton(_("Modifier…"))
        self.b_mienne.setToolTip(_("Son nom, sa description, sa photo"))
        self.b_mienne.clicked.connect(lambda: self.modifier_piece())
        h.addWidget(self.b_mienne)
        self.b_moins = QPushButton(_("Retirer"))
        self.b_moins.clicked.connect(lambda: self.retirer())
        h.addWidget(self.b_moins)
        self.b_vraie = QPushButton(_("Sa vraie image ({p} $)", p=_prix()))      # 1.4.236 (Philippe, 30/12 : « on n'a pas le dessin réel »)
        self.b_vraie.setToolTip(_("Gemini dessine cette pièce seule, avec vos réglages ; elle est gardée dans votre bibliothèque et remplace le petit dessin"))
        self.b_vraie.clicked.connect(lambda: self.dessiner_piece())
        h.addWidget(self.b_vraie)
        h.addStretch(1)
        g.addLayout(h)
        self.liste = QListWidget()
        self.liste.setAccessibleName(_("Pièces de la tenue"))
        en_images(self.liste, 64, 92, 104)
        self.liste.setFixedHeight(116)
        self.liste.currentRowChanged.connect(lambda _r: self._montrer())
        g.addWidget(self.liste)
        f = QFormLayout()
        self.combos = {}
        for k, lib in (("coupe", _("Coupe")), ("longueur", _("Longueur")), ("matiere", _("Matière")), ("couleur", _("Couleur")),
                       ("motif", _("Motif")), ("couleur2", _("Couleur du motif"))):
            c = QComboBox()
            c.setAccessibleName(lib)
            c.currentIndexChanged.connect(lambda _i, q=k: self._regler(q))
            self.combos[k] = c
            f.addRow(lib, c)
        g.addLayout(f)
        self.details = QListWidget()
        self.details.setAccessibleName(_("Détails"))
        self.details.setToolTip(_("Quatre détails au plus par pièce"))
        self.details.itemChanged.connect(lambda _i: self._regler_details())
        g.addWidget(QLabel(_("Détails (quatre au plus)")))
        g.addWidget(self.details, 1)
        d = QVBoxLayout()
        self.dessins = Dessins(self._revenir, _("La tenue dessinée apparaîtra ici, en grand."))
        d.addWidget(self.dessins, 1)
        self.b_dessin = QPushButton("")
        self.b_dessin.clicked.connect(lambda: self.dessiner())
        d.addWidget(self.b_dessin)
        corps.addLayout(d, 1)
        lay.addLayout(corps, 1)
        from .cartes_assistant import ChampAmeliorable
        self.champ = ChampAmeliorable("", "tenue", 3, lambda _c: self.ameliorer(), _("La description de la tenue s'écrit ici au fil de vos choix ; vous pouvez la corriger."))
        self.champ.t.setAccessibleName(_("Description de la tenue"))
        self.champ.change.connect(self._ecrit)
        lay.addWidget(self.champ)
        self.b_listes = QPushButton(_("Reprendre le texte de mes choix"))
        self.b_listes.setToolTip(_("Abandonne le texte corrigé ; les pièces ne changent pas"))
        self.b_listes.clicked.connect(lambda: self.reprendre_choix())
        lay.addWidget(self._etat())
        self._boutons(lay)
        lay.itemAt(lay.count() - 1).layout().insertWidget(0, self.b_listes)
        self._tout()
        if phrase and TC.vide(self.compo):
            self.phrase.setText(phrase)

    # ---- les listes
    def _tout(self, rang=0):
        self._muet = True
        self.pour.setCurrentIndex(self.pour.findData(self.compo["pour"]))
        self.liste.clear()
        for p in self.compo["pieces"]:
            self.liste.addItem(QListWidgetItem(QIcon(vignette(p, 64, 64)), TC.nom_piece(p)))
        self.liste.setCurrentRow(min(rang, self.liste.count() - 1))
        for k in self.rangs:
            self._remplir_rang(k)
        self._remplir_plus()
        b = self.compo.get("base")
        self.w_base.setVisible(bool(b))
        if b:
            self.l_base.setText(_("Tenue de départ : {n}. Une pièce choisie dessous prend la place de la sienne (chaussures, collier…) ; le reste "
                                  "ne change pas.", n=b["nom"]))
            px = QPixmap(b["image"]) if b["image"] and os.path.isfile(b["image"]) else QPixmap()
            self.i_base.setVisible(not px.isNull())
            if not px.isNull():
                self.i_base.setPixmap(px.scaled(44, 56, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                avec_image(self.i_base, b["image"])
        self._muet = False
        self._montrer()

    # ---- la vue d'ensemble : une liste par rubrique (Philippe, 28/12 22h42 : « ça c'est super, mais non modifiable ni améliorable »)
    def _ensemble(self):
        from . import catalogue_prompts as CP
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QScrollArea.NoFrame)
        w = QWidget()
        f = QFormLayout(w)
        f.setContentsMargins(4, 4, 4, 4)
        self.rangs, self.reglages = {}, {}
        rubriques = [(k, n) for k, n, _g in CP.rubriques("piece")]
        ou = next((i for i, (k, _n) in enumerate(rubriques) if k == "chaussures"), 0)
        rubriques.insert(ou, ("collants", dict(TC.FAMILLES)["collants"]))
        rubriques.insert(next((i for i, (k, _n) in enumerate(rubriques) if k == "collier"), 0), ("gants", _("Gants")))
        for k, nom in rubriques:
            c = QComboBox()
            c.setAccessibleName(nom)
            c.setIconSize(QSize(26, 26))
            c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            c.setMinimumContentsLength(12)
            c.activated.connect(lambda i, r=k: self._choisi(r, i))
            self.rangs[k] = c
            h = QHBoxLayout()
            h.addWidget(c, 1)
            if k != "matiere":
                b = QToolButton()
                b.setText(_("Régler…"))
                b.setToolTip(_("Matière, couleur, coupe, détails de cette pièce"))
                b.clicked.connect(lambda _c=False, r=k: self.regler_rang(r))
                self.reglages[k] = b
                h.addWidget(b)
            f.addRow(nom, h)
        # 1.4.232 (Philippe, 30/12 : « une rubrique Accessoires en plus, présentée comme les autres, développable, avec tous ceux que j'ai créés »)
        self.b_plus_acc = QToolButton()
        self.b_plus_acc.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.b_plus_acc.setCheckable(True)
        self.b_plus_acc.setChecked(True)
        self.b_plus_acc.setStyleSheet("font-weight:600;border:none;text-align:left")
        self.b_plus_acc.toggled.connect(lambda on: (self.w_plus.setVisible(on), self._titre_plus()))
        f.addRow(self.b_plus_acc)
        self.w_plus = QWidget()
        vp = QVBoxLayout(self.w_plus)
        vp.setContentsMargins(0, 0, 0, 0)
        self.v_plus = QVBoxLayout()
        vp.addLayout(self.v_plus)
        b = QPushButton(_("+ Un accessoire…"))
        b.setToolTip(_("Bijoux, sac, ceinture, lunettes, gants, collants : les vôtres (★) et les modèles ; autant que vous voulez"))
        b.clicked.connect(lambda: self.choisir_piece(self.ACCESSOIRES))
        vp.addWidget(b)
        b.resize(b.sizeHint())
        f.addRow(self.w_plus)
        self.lignes_plus = []
        self._titre_plus()
        zone.setWidget(w)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        zone.setMinimumWidth(w.minimumSizeHint().width() + zone.verticalScrollBar().sizeHint().width() + 4)
        return zone

    ACCESSOIRES = ("accessoire", "bijou", "lunettes", "collants")

    def _en_plus(self):
        """Où sont les pièces en plus : la deuxième bague, le sac après l'écharpe… ; la première de chaque rubrique est dans sa ligne."""
        vus, out = set(), []
        for i, p in enumerate(self.compo["pieces"]):
            k = TC.rang(p)
            if k in vus or k not in self.rangs:
                out.append(i)
            vus.add(k)
        return out

    def _titre_plus(self):
        self.b_plus_acc.setText(("▾ " if self.b_plus_acc.isChecked() else "▸ ") + _("Accessoires et pièces en plus ({n})", n=len(self.lignes_plus)))

    def _remplir_plus(self):
        """Une ligne par pièce en plus : la liste de sa rubrique (les miennes d'abord), « Régler… », « ✕ » ; et la ligne pour en ajouter une."""
        from .cartes_assistant import vider
        vider(self.v_plus)
        self.lignes_plus = []
        for i in self._en_plus():
            p = self.compo["pieces"][i]
            c = QComboBox()
            c.setAccessibleName(TC.nom_piece(p))
            c.setIconSize(QSize(26, 26))
            c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            c.setMinimumContentsLength(12)
            choix = self._choix(TC.rang(p))
            rang = next((n for n, (_x, y) in enumerate(choix) if y == p), None)
            if rang is None:
                choix, rang = [(TC.nom_piece(p), p)] + choix, 0
            for nom, y in choix:
                c.addItem(QIcon(vignette(y, 30, 30)), nom, y)
                donnee_image(c, c.count() - 1, photo(y))
            c.setCurrentIndex(rang)
            c.activated.connect(lambda n, r=i, cb=c: self._changer_plus(r, cb.itemData(n)))
            h = QHBoxLayout()
            h.addWidget(c, 1)
            b = QToolButton()
            b.setText(_("Régler…"))
            b.setToolTip(_("Matière, couleur, coupe, détails de cette pièce"))
            b.clicked.connect(lambda _c=False, r=i: self.regler_piece(r))
            h.addWidget(b)
            b = QToolButton()
            b.setText("✕")
            b.setToolTip(_("Retirer"))
            b.setAccessibleName(_("Retirer"))
            b.clicked.connect(lambda _c=False, r=i: self.retirer_plus(r))
            h.addWidget(b)
            self.v_plus.addLayout(h)
            self.lignes_plus.append(c)
        self._titre_plus()

    def _changer_plus(self, i, piece):
        from PySide6.QtCore import QTimer
        pieces = list(self.compo["pieces"])
        pieces[i] = piece
        self.compo = TC.nettoyer(dict(self.compo, pieces=pieces))
        QTimer.singleShot(0, lambda: self._change(i))              # la ligne cliquée va être refaite : après son clic

    def regler_piece(self, i):
        self.liste.setCurrentRow(i)
        self.onglets.setCurrentIndex(1)

    def retirer_plus(self, i):
        from PySide6.QtCore import QTimer
        del self.compo["pieces"][i]
        QTimer.singleShot(0, lambda: self._change(0))

    def sans_base(self):
        self.compo = TC.nettoyer({k: v for k, v in self.compo.items() if k not in ("base", "texte", "texte_en")})
        self._change(0)

    def _du_rang(self, k):
        """Où sont les pièces de cette rubrique dans la tenue."""
        return [i for i, p in enumerate(self.compo["pieces"]) if TC.rang(p) == k]

    def _remplir_rang(self, k):
        from . import catalogue_prompts as CP
        c = self.rangs[k]
        c.clear()
        c.addItem("—", None)
        if k == "matiere":
            for e in CP.entrees("matiere"):
                c.addItem(e["nom_affiche"], e["id"])
            c.setCurrentIndex(max(0, c.findData(self.compo.get("finition") or "")))
            return
        ici = self._du_rang(k)
        p = self.compo["pieces"][ici[0]] if ici else None
        choix = self._choix(k)
        rang = next((i for i, (_n, x) in enumerate(choix) if x == p), None) if p else None
        if p and rang is None:                             # réglée : elle a son nom et son image à elle
            choix, rang = [(TC.nom_piece(p), p)] + choix, 0
        for i, (n, x) in enumerate(choix):
            c.addItem(QIcon(vignette(x, 30, 30)), n + (f" (+{len(ici) - 1})" if i == rang and len(ici) > 1 else ""), x)
            donnee_image(c, c.count() - 1, photo(x))
        c.addItem(_("+ Ma pièce…"), "neuve")
        c.setCurrentIndex(0 if rang is None else rang + 1)
        self.reglages[k].setEnabled(bool(p))

    def _choix(self, k):
        """Les miennes, puis les modèles, puis les pièces de base qui n'ont pas de modèle : [(nom, pièce)]. Gardé : seize listes à remplir."""
        pour = self.compo["pour"]
        if getattr(self, "_menus", ("",))[0] != pour:
            self._menus = (pour, {})
            for fam, _n in TC.FAMILLES:
                prets = TC.modeles(pour, fam)
                faites = {p["piece"] for _x, p in prets}
                base = [(n, TC.nettoyer({"pour": pour, "pieces": [{"piece": i}]})["pieces"][0]) for i, n in TC.pieces(pour, fam) if i not in faites or fam == "collants"]
                for n, p in prets + base:
                    self._menus[1].setdefault(TC.rang(p), []).append((n, p))
            for r in self._menus[1].values():
                r.sort(key=lambda x: _alpha(x[0]))
            try:
                siennes = PM.toutes(self.params)
            except OSError:
                siennes = []
            for p in reversed(siennes):
                self._menus[1].setdefault(TC.rang(p), []).insert(0, ("★ " + p["nom"], p))
        return self._menus[1].get(k, [])

    def _choisi(self, k, i):
        x = self.rangs[k].itemData(i)
        if k == "matiere":
            self.compo = TC.nettoyer(dict(self.compo, finition=x or ""))
            self._change()
            return
        ici = self._du_rang(k)
        if x == "neuve":
            fam = {"gants": "accessoire", "chapeau": "accessoire", "collier": "bijou", "pendentif": "bijou", "boucles": "bijou", "bracelet": "bijou", "bague": "bijou"}.get(k, k)
            d = MaPiece(self, self.params, fam)
            ok = self._test_piece(d) if hasattr(self, "_test_piece") else d.exec() == QDialog.Accepted
            x = d.piece if ok else None
            self._menus = ("",)
            if x is None:
                self._remplir_rang(k)
                return
        pieces = list(self.compo["pieces"])
        if x is None:
            if ici:
                del pieces[ici[0]]
        elif ici:
            pieces[ici[0]] = x
        else:
            pieces.append(x)
        self.compo = TC.nettoyer(dict(self.compo, pieces=pieces))
        n = next((j for j, p in enumerate(self.compo["pieces"]) if x and p == x), 0)
        self._change(n)

    def _change(self, rang=None):
        """Un choix a changé : les listes suivent, et un texte écrit à la main est gardé, en le disant."""
        self._tout(max(0, self.liste.currentRow()) if rang is None else rang)

    def regler_rang(self, k):
        ici = self._du_rang(k)
        if ici:
            self.liste.setCurrentRow(ici[0])
            self.onglets.setCurrentIndex(1)

    # ---- le texte : il suit les choix, se corrige, s'améliore
    def _ecrit(self):
        if self._muet or getattr(self, "_texte_muet", False):
            return
        t = " ".join(self.champ.texte().split())
        c = {k: v for k, v in self.compo.items() if k not in ("texte", "texte_en")}
        if t and t != TC.description(c, True):
            c["texte"] = t
        self.compo = TC.nettoyer(c)
        self._maj()

    def _montrer_texte(self):
        t = TC.description(self.compo)
        if " ".join(self.champ.texte().split()) != t:
            self._texte_muet = True
            self.champ.mettre(t)
            self._texte_muet = False

    def ameliorer(self):
        from .dialogues_tenues import ameliorer
        choix = TC.description(self.compo, True)
        ameliorer(self, self.champ, (self.b_valider, self.b_dessin), self.etat,
                  _("les pièces choisies, à garder toutes et à décrire dans le texte : {t}", t=choix) if self.compo.get("texte") and choix else "")

    def reprendre_choix(self):
        self.compo = TC.nettoyer({k: v for k, v in self.compo.items() if k not in ("texte", "texte_en")})
        self._maj()

    def piece(self):
        r = self.liste.currentRow()
        return self.compo["pieces"][r] if 0 <= r < len(self.compo["pieces"]) else None

    def _montrer(self):
        if self._muet:
            return
        self._muet = True
        p = self.piece()
        fam = TC.famille(p) if p else ""
        for k, c in self.combos.items():
            c.clear()
            if k != "motif":
                c.addItem("—", "")
            if k in ("couleur", "couleur2"):
                for i in TC._tri(TC.COULEURS):
                    px = QPixmap(16, 16)
                    px.fill(QColor(TC.COULEURS[i][2]))
                    c.addItem(QIcon(px), TC.COULEURS[i][0], i)
            elif k == "motif":
                for i in ["uni"] + [x for x in TC._tri(TC.MOTIFS) if x != "uni"]:
                    c.addItem(TC.MOTIFS[i][0], i)
            elif fam:
                for i, n in TC.possibles(k, fam):
                    c.addItem(n, i)
            c.setCurrentIndex(max(0, c.findData(p[k] if p else "")))
            c.setEnabled(bool(p) and c.count() > 1 and not (k == "motif" and fam in TC.SANS_MOTIF))
        self.combos["couleur2"].setEnabled(bool(p) and p["motif"] != "uni")
        self.details.clear()
        for i, n in TC.possibles("details", fam) if fam else []:
            it = QListWidgetItem(n)
            it.setData(Qt.UserRole, i)
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
            it.setCheckState(Qt.Checked if i in p["details"] else Qt.Unchecked)
            self.details.addItem(it)
        self._muet = False
        self._maj()

    def _regler(self, quoi):
        p = self.piece()
        if self._muet or p is None:
            return
        p[quoi] = self.combos[quoi].currentData() or ""
        if quoi == "motif":
            if p["motif"] == "uni":
                p["couleur2"] = ""
            self._muet = True
            self.combos["couleur2"].setEnabled(p["motif"] != "uni")
            self.combos["couleur2"].setCurrentIndex(max(0, self.combos["couleur2"].findData(p["couleur2"])))
            self._muet = False
        self._repeindre()
        self._maj()

    def _regler_details(self):
        p = self.piece()
        if self._muet or p is None:
            return
        its = [self.details.item(i) for i in range(self.details.count())]
        coches = [it.data(Qt.UserRole) for it in its if it.checkState() == Qt.Checked]
        if len(coches) > TC.MAX_DETAILS:
            self._muet = True
            for it in its:
                it.setCheckState(Qt.Checked if it.data(Qt.UserRole) in p["details"] else Qt.Unchecked)
            self._muet = False
            self._maj()
            self.etat.setText(_("Quatre détails au plus par pièce : décochez-en un d'abord."))
            return
        p["details"] = coches
        self._repeindre()
        self._maj()

    def _repeindre(self):
        """L'image de la pièce suit ses réglages."""
        it, p = self.liste.currentItem(), self.piece()
        if it is not None and p is not None:
            it.setText(TC.nom_piece(p))
            it.setIcon(QIcon(vignette(p, 64, 64)))
            self._remplir_rang(TC.rang(p))
            if self.liste.currentRow() in self._en_plus():
                self._remplir_plus()

    def _change_pour(self):
        if self._muet:
            return
        avant = len(self.compo["pieces"])
        self.compo = TC.nettoyer(dict(self.compo, pour=self.pour.currentData()))
        self._tout()
        if len(self.compo["pieces"]) < avant:
            self.etat.setText(_("Les pièces qui n'existent pas dans cette liste ont été retirées."))

    def choisir_piece(self, familles=None):
        d = ChoisirPiece(self, self.params, self.compo["pour"], self.ajouter, familles)
        self._test_choisir(d) if hasattr(self, "_test_choisir") else d.exec()
        self._menus = ("",)                                # une pièce à moi a pu être ajoutée
        self._change()

    def ajouter(self, piece):
        """Un identifiant des listes, ou une pièce déjà réglée. Renvoie ce qui s'est passé, en une phrase."""
        if len(self.compo["pieces"]) >= TC.MAX_PIECES:
            t = _("{n} pièces au plus, bijoux compris.", n=TC.MAX_PIECES)
            self.etat.setText(t)
            return t
        self.compo = TC.nettoyer({**self.compo, "pieces": self.compo["pieces"] + [piece if isinstance(piece, dict) else {"piece": piece}]})
        self._tout(len(self.compo["pieces"]) - 1)
        return _("✓ {p} : dans la tenue ({n} sur {m}).", p=TC.nom_piece(self.compo["pieces"][-1]), n=len(self.compo["pieces"]), m=TC.MAX_PIECES)

    def modifier_piece(self):
        p, r = self.piece(), self.liste.currentRow()
        if p is None or p["piece"] != TC.PERSO:
            return
        d = MaPiece(self, self.params, p["fam"], p)
        ok = self._test_piece(d) if hasattr(self, "_test_piece") else d.exec() == QDialog.Accepted
        if ok and d.piece:
            self.compo["pieces"][r] = d.piece
            self._menus = ("",)
            self._tout(r)

    def retirer(self):
        r = self.liste.currentRow()
        if r >= 0:
            del self.compo["pieces"][r]
            self._tout(max(0, r - 1))

    # ---- une phrase ou une photo règle les listes
    def remplir(self, image=""):
        from . import ia
        texte = self.phrase.text().strip()
        if self.en_calcul() or not (texte or image):
            return None
        if not self._test_oui and not ia.confirmer_cout(self, self.params, 2500, 1 if image else 0, _("Lire les vêtements")):
            return None
        params, actuelle = self.params, None if image else TC.nettoyer(self.compo)
        return self._lancer(lambda: TC.lire(params, texte, image, actuelle), _("Lire les vêtements"), _("Votre IA lit les vêtements…"), self._lu)

    def remplir_photo(self, chemin=None):
        chemin = chemin or self._choisir_photo()
        return self.remplir(chemin) if chemin else None

    def _lu(self, r):
        compo, hors = r
        if not compo["pieces"]:
            self._note = _("Aucun vêtement des listes reconnu.") + (" " + ", ".join(hors) if hors else "")
            return
        self.compo = compo
        self._tout()
        self.phrase.clear()
        self._note = (_("Choix remplis. Pas dans les listes : {h}. Pour cela, prenez « Tenue libre… ».", h=", ".join(hors)) if hors
                      else _("Choix remplis : vérifiez, puis dessinez."))

    # ---- le dessin
    def dessiner(self):
        if self.en_calcul() or TC.vide(self.compo):
            return None
        params, compo = self.params, TC.nettoyer(self.compo)

        def travail():
            c = TC.traduire(compo)
            return TC.dessiner(params, c), c
        return self._lancer(travail, _("Dessin de la tenue"), _("Gemini dessine la tenue (dix à trente secondes)…"), lambda r: self.dessins.ajouter(*r))

    def dessiner_piece(self):
        """La pièce choisie, seule, dessinée par Gemini : elle devient une pièce à moi, avec son image."""
        from . import pieces_a_moi as PM
        p, r = self.piece(), self.liste.currentRow()
        if p is None or self.en_calcul():
            return None
        params, seule = self.params, TC.nettoyer({"pour": self.compo["pour"], "pieces": [p]})

        def fini(png):
            dit = TC.description(seule)
            neuve = PM.faire(params, TC.famille(p), TC.nom_piece(p), dit, png, True, p if p["piece"] == TC.PERSO else None)
            if r < len(self.compo["pieces"]):
                self.compo["pieces"][r] = neuve
                self._menus = ("",)
                self._tout(r)
                self.onglets.setCurrentIndex(1)
            self._note = _("✓ « {n} » : sa vraie image est gardée dans votre bibliothèque.", n=TC.nom_piece(neuve))
        return self._lancer(lambda: TC.dessiner(params, TC.traduire(seule)), _("Dessin d'une pièce"), _("Gemini dessine cette pièce (dix à trente secondes)…"), fini)

    def _revenir(self):
        """Un dessin précédent remet ses choix."""
        self.compo = TC.nettoyer(self.dessins.donnees())
        self._tout(max(0, self.liste.currentRow()))

    def _maj(self):
        libre, a = not self.en_calcul(), not TC.vide(self.compo)
        image = self.dessins.image()
        a_jour = bool(image) and self.dessins.donnees() == TC.nettoyer(self.compo)
        self.b_phrase.setEnabled(libre and bool(self.phrase.text().strip()))
        self.b_photo.setEnabled(libre)
        self.b_moins.setEnabled(libre and bool(self.compo["pieces"]))
        self._montrer_texte()
        a_la_main = bool(self.compo.get("texte"))
        self.b_listes.setVisible(a_la_main)
        self.champ.b.setEnabled(libre and bool(self.champ.texte()))
        p = self.piece()
        self.b_mienne.setVisible(bool(p) and p["piece"] == TC.PERSO)
        self.b_mienne.setEnabled(libre)
        self.b_vraie.setEnabled(libre and bool(p))
        self.dessins.montrer_piece(vignette(p, 300, 300) if p and not a_jour else None)
        self.b_plus.setEnabled(libre)
        self.pour.setEnabled(libre)
        self.b_dessin.setEnabled(libre and a)
        self.b_dessin.setText(_("Redessiner ({p} $)", p=_prix()) if image else _("Dessiner la tenue ({p} $)", p=_prix()))
        self.b_valider.setEnabled(libre and (a_jour or (self.sans_dessin and a)))
        if libre and not self.etat.text().startswith("✕"):
            note, self._note = self._note, ""
            if not note and a_la_main and not a_jour:
                note = _("Votre texte part à la place des choix. Une pièce changée depuis ? « ✨ Améliorer » la remet dans le texte.")
            self.etat.setText(note or (_("Ajoutez une pièce, écrivez une phrase ou donnez une photo.") if not a else
                                       "" if not image else _("Elle vous plaît ? Validez. Sinon, changez un choix et redessinez.") if a_jour else
                                       _("Vos choix ont changé depuis ce dessin : redessinez, ou revenez au dessin.")))

    def valider(self):
        if not self.b_valider.isEnabled():
            return
        c = TC.nettoyer(self.compo)
        self.resultat = TC.en_tenue(c, self.dessins.image() if self.dessins.donnees() == c else "")
        self.accept()


class DialogueLibre(_Fenetre):
    """Une phrase ou une photo telle quelle : voir, corriger par des phrases, valider. Pour Muse et Grok, qui ont leurs propres règles."""

    def __init__(self, parent):
        super().__init__(parent)
        self._debut(parent, _("Tenue libre (Muse ou Grok)"))
        self.resize(620, 620)
        self.photo, self.texte = "", ""
        lay = QVBoxLayout(self)
        a = QLabel(_("Décrivez ce que vous voulez, ou donnez une photo : un vêtement seul, ou une personne habillée. Muse et Grok "
                     "appliquent leurs propres règles et peuvent refuser."))
        a.setWordWrap(True)
        lay.addWidget(a)
        h = QHBoxLayout()
        from .cartes_assistant import ChampAmeliorable          # 1.4.226 : le même bouton « ✨ Améliorer » que dans la bibliothèque
        from .dialogues_tenues import ameliorer
        self.champ = ChampAmeliorable("", "tenue", 1, lambda c: ameliorer(self, c, (), self.etat))
        self.phrase = self.champ.t
        self.phrase.setAccessibleName(_("Décrire la tenue"))
        self.phrase.textChanged.connect(lambda _t: self._maj())
        self.phrase.returnPressed.connect(lambda: self.dessiner())
        h.addWidget(self.champ, 1)
        self.b_dessin = QPushButton("")
        self.b_dessin.clicked.connect(lambda: self.dessiner())
        h.addWidget(self.b_dessin)
        lay.addLayout(h)
        h = QHBoxLayout()
        self.b_photo = QPushButton(_("Photos…"))
        self.b_photo.clicked.connect(lambda: self.prendre_photo())
        h.addWidget(self.b_photo)
        self.b_sortir = QPushButton(_("Sortir la tenue de la photo ({p} $)", p=_prix()))
        self.b_sortir.setToolTip(_("Gemini redessine les vêtements seuls, sans la personne ; inutile si la photo montre déjà un vêtement seul"))
        self.b_sortir.clicked.connect(lambda: self.sortir())
        h.addWidget(self.b_sortir)
        h.addStretch(1)
        lay.addLayout(h)
        self.dessins = Dessins(self._maj_si_prete, _("La tenue apparaîtra ici, en grand."))
        lay.addWidget(self.dessins, 1)
        lay.addWidget(self._etat())
        self._boutons(lay)
        self._maj()

    def _maj_si_prete(self):
        if hasattr(self, "b_valider"):
            self._maj()

    def prendre_photo(self, chemin=None):
        chemin = chemin or self._choisir_photo()
        if chemin:
            self.photo = chemin
            self.dessins.ajouter(chemin, "")

    def _ajoute(self, png, texte):
        self.phrase.clear()
        self.dessins.ajouter(png, texte)

    def sortir(self):
        if self.en_calcul() or not self.photo:
            return None
        params, photo, texte = self.params, self.photo, self.phrase.text().strip()
        return self._lancer(lambda: TV.sortir(params, photo, texte), _("Sortir la tenue de la photo"),
                            _("Gemini dessine la tenue (dix à trente secondes)…"), lambda png: self._ajoute(png, texte))

    def dessiner(self):
        """Le premier dessin, ou une correction du dessin montré."""
        texte = self.phrase.text().strip()
        if self.en_calcul() or not texte:
            return None
        params, image, avant = self.params, self.dessins.image(), self.dessins.donnees() or ""
        if image:
            return self._lancer(lambda: TV.corriger(params, image, texte), _("Corriger la tenue"),
                                _("Gemini dessine la tenue (dix à trente secondes)…"),
                                lambda png: self._ajoute(png, f"{avant}, {texte}" if avant else ""))
        return self._lancer(lambda: TV.dessiner_libre(params, texte), _("Dessin de la tenue"),
                            _("Gemini dessine la tenue (dix à trente secondes)…"), lambda png: self._ajoute(png, texte))

    def _maj(self):
        libre, image, ecrit = not self.en_calcul(), self.dessins.image(), bool(self.phrase.text().strip())
        self.phrase.setPlaceholderText(_("Corrigez par une phrase : une bande rouge de plus, col plus haut…") if image else
                                       _("Décrivez la tenue ou la pièce…"))
        self.b_dessin.setText(_("Corriger ({p} $)", p=_prix()) if image else _("Dessiner ({p} $)", p=_prix()))
        self.b_dessin.setEnabled(libre and ecrit)
        self.champ.b.setEnabled(libre)
        self.champ.b.setVisible(not image)                     # une correction (« col plus haut ») part telle quelle
        self.b_photo.setEnabled(libre)
        self.b_sortir.setEnabled(libre and bool(self.photo))
        self.b_valider.setEnabled(libre and bool(image))

    def valider(self):
        image = self.dessins.image()
        if not image or self.en_calcul():
            return
        if image == self.photo and not self._test_oui and QMessageBox.question(
                self, _("Tenue libre (Muse ou Grok)"), _("La photo partira telle quelle chez fal.ai, avec la personne si elle en montre une. "
                                                         "Continuer ?")) != QMessageBox.Yes:
            return
        t = TV.essai(self.dessins.donnees() or "", image, True)
        t["nom"] = t["nom"] if not t["sans_texte"] else os.path.splitext(os.path.basename(self.photo or image))[0][:40]
        self.resultat = t
        self.accept()
