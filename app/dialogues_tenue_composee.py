"""1.4.210 : voir la tenue, la corriger, la valider, avant de la mettre sur quelqu'un (Philippe, 26/12).
DialogueComposer : des listes (pièce, coupe, longueur, matière, couleur, motif, détails) qu'une phrase ou une photo peut remplir ; pour
WearAct, et pour les autres moteurs. DialogueLibre : une phrase ou une photo telle quelle, corrigée par des phrases ; pour Muse et Grok."""
import os

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
                               QMessageBox, QPushButton, QToolButton, QVBoxLayout, QWidget)

from . import tenue_composee as TC, tenue_video as TV
from .grand_apercu import avec_image
from .langue import _
from .taches import Tache, texte_erreur

IMAGES = " (*.png *.jpg *.jpeg *.webp)"


def _prix():
    from .dialogues_tenues import PRIX_IMAGE
    return f"{PRIX_IMAGE:.2f}".replace(".", ",")


class Dessins(QWidget):
    """Le dessin en grand, et les précédents : redessiner ne fait jamais perdre celui qui plaisait."""

    def __init__(self, change, texte):
        super().__init__()
        self.liste, self.rang, self.change = [], -1, change       # [(image, ce qui a servi à la faire)]
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.vue = QLabel(texte)
        self.vue.setAlignment(Qt.AlignCenter)
        self.vue.setWordWrap(True)
        self.vue.setMinimumSize(330, 400)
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
        for w in (self.avant, self.nb, self.apres):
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

    def donnees(self):
        return self.liste[self.rang][1] if self.liste else None

    def _maj(self):
        n = len(self.liste)
        for w in (self.avant, self.apres, self.nb):
            w.setVisible(n > 1)
        self.avant.setEnabled(self.rang > 0)
        self.apres.setEnabled(self.rang < n - 1)
        self.nb.setText(f"{self.rang + 1} / {n}")
        if n:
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
        self.ed, self.params, self.tache, self.resultat, self._test_oui = parent.ed, parent.params, None, None, False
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

    def __init__(self, parent, compo=None):
        super().__init__(parent)
        self._debut(parent, _("Composer une tenue"))
        self.resize(860, 600)
        self.compo = TC.nettoyer(compo or {"pour": "f"})
        self._muet = False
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
        corps = QHBoxLayout()
        g = QVBoxLayout()
        h = QHBoxLayout()
        self.pour = QComboBox()
        self.pour.setAccessibleName(_("Pour"))
        for k, lib, _en in TC.POUR:
            self.pour.addItem(lib, k)
        self.pour.currentIndexChanged.connect(lambda _i: self._change_pour())
        h.addWidget(self.pour)
        self.b_plus = QPushButton(_("+ Ajouter une pièce"))
        self.menu = QMenu(self)
        self.menu.aboutToShow.connect(self._menu)
        self.b_plus.setMenu(self.menu)
        h.addWidget(self.b_plus, 1)
        self.b_moins = QPushButton(_("Retirer"))
        self.b_moins.clicked.connect(lambda: self.retirer())
        h.addWidget(self.b_moins)
        g.addLayout(h)
        self.liste = QListWidget()
        self.liste.setAccessibleName(_("Pièces de la tenue"))
        self.liste.setFixedHeight(112)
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
        corps.addLayout(g, 1)
        d = QVBoxLayout()
        self.dessins = Dessins(self._revenir, _("La tenue dessinée apparaîtra ici, en grand."))
        d.addWidget(self.dessins, 1)
        self.b_dessin = QPushButton("")
        self.b_dessin.clicked.connect(lambda: self.dessiner())
        d.addWidget(self.b_dessin)
        corps.addLayout(d, 1)
        lay.addLayout(corps, 1)
        lay.addWidget(self._etat())
        self._boutons(lay)
        self._tout()

    # ---- les listes
    def _tout(self, rang=0):
        self._muet = True
        self.pour.setCurrentIndex(self.pour.findData(self.compo["pour"]))
        self.liste.clear()
        for p in self.compo["pieces"]:
            self.liste.addItem(TC.nom_piece(p))
        self.liste.setCurrentRow(min(rang, self.liste.count() - 1))
        self._muet = False
        self._montrer()

    def piece(self):
        r = self.liste.currentRow()
        return self.compo["pieces"][r] if 0 <= r < len(self.compo["pieces"]) else None

    def _montrer(self):
        if self._muet:
            return
        self._muet = True
        p = self.piece()
        fam = TC.PIECES[p["piece"]][2] if p else ""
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
        self.liste.currentItem().setText(TC.nom_piece(p))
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
        self._maj()

    def _change_pour(self):
        if self._muet:
            return
        avant = len(self.compo["pieces"])
        self.compo = TC.nettoyer(dict(self.compo, pour=self.pour.currentData()))
        self._tout()
        if len(self.compo["pieces"]) < avant:
            self.etat.setText(_("Les pièces qui n'existent pas dans cette liste ont été retirées."))

    def _menu(self):
        self.menu.clear()
        for fam, lib in TC.FAMILLES:
            choix = TC.pieces(self.compo["pour"], fam)
            if choix:
                m = self.menu.addMenu(lib)
                for i, n in choix:
                    m.addAction(n, lambda k=i: self.ajouter(k))

    def ajouter(self, ident):
        if len(self.compo["pieces"]) >= TC.MAX_PIECES:
            self.etat.setText(_("Dix pièces au plus, bijoux compris."))
            return
        self.compo = TC.nettoyer({"pour": self.compo["pour"], "pieces": self.compo["pieces"] + [{"piece": ident}]})
        self._tout(len(self.compo["pieces"]) - 1)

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
        if self.en_calcul() or not self.compo["pieces"]:
            return None
        params, compo = self.params, TC.nettoyer(self.compo)
        return self._lancer(lambda: TC.dessiner(params, compo), _("Dessin de la tenue"), _("Gemini dessine la tenue (dix à trente secondes)…"),
                            lambda png: self.dessins.ajouter(png, compo))

    def _revenir(self):
        """Un dessin précédent remet ses choix."""
        self.compo = TC.nettoyer(self.dessins.donnees())
        self._tout()

    def _maj(self):
        libre, a = not self.en_calcul(), bool(self.compo["pieces"])
        image = self.dessins.image()
        a_jour = bool(image) and self.dessins.donnees() == TC.nettoyer(self.compo)
        self.b_phrase.setEnabled(libre and bool(self.phrase.text().strip()))
        self.b_photo.setEnabled(libre)
        self.b_moins.setEnabled(libre and a)
        self.b_plus.setEnabled(libre)
        self.pour.setEnabled(libre)
        self.b_dessin.setEnabled(libre and a)
        self.b_dessin.setText(_("Redessiner ({p} $)", p=_prix()) if image else _("Dessiner la tenue ({p} $)", p=_prix()))
        self.b_valider.setEnabled(libre and a_jour)
        if libre and not self.etat.text().startswith("✕"):
            note, self._note = getattr(self, "_note", ""), ""
            self.etat.setText(note or (_("Ajoutez une pièce, écrivez une phrase ou donnez une photo.") if not a else
                                       "" if not image else _("Elle vous plaît ? Validez. Sinon, changez un choix et redessinez.") if a_jour else
                                       _("Vos choix ont changé depuis ce dessin : redessinez, ou revenez au dessin avec ◀ ▶.")))

    def valider(self):
        if not self.b_valider.isEnabled():
            return
        self.resultat = TC.en_tenue(self.dessins.donnees(), self.dessins.image())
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
