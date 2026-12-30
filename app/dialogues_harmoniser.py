"""1.4.224 : la fenêtre « Harmoniser pour la vidéo » (voir harmoniser) : ouverte depuis la fiche, ou depuis le film qui en a besoin."""
import os

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QProgressBar,
                               QPushButton, QVBoxLayout)

from . import harmoniser as H
from .grand_apercu import avec_image
from .images_fiche import partants
from .langue import _
from .taches import Tache, texte_erreur


def prix(n):
    return f"{H.PRIX * n:.2f}".replace(".", ",")


class DialogueHarmoniser(QDialog):
    def __init__(self, parent, params, e):
        super().__init__(parent)
        self.params, self.e, self.tache, self.taches, self.entree = params, e, None, [], None
        self.vues = H.VUES[H.sorte(e["genre"])]
        self.images = [None, None, None]
        self.setWindowTitle(_("Harmoniser « {n} » pour la vidéo", n=e["nom"]))
        self.resize(720, 660)
        v = QVBoxLayout(self)
        personne = H.sorte(e["genre"]) == "personne"
        t = QLabel(_("La première image est la principale : elle donne les cheveux, le maquillage et l'allure. Les autres précisent les traits. "
                     "La tenue et les bijoux sont ceux de sa fiche.") if personne else
                   _("La première image est la principale : elle donne les couleurs, les matières et l'allure. Les autres précisent la forme et "
                     "les détails."))
        t.setWordWrap(True)
        v.addWidget(t)
        self.liste = QListWidget()
        self.liste.setAccessibleName(_("Images à harmoniser"))
        self.liste.setIconSize(QSize(84, 64))
        self.liste.setDragDropMode(QAbstractItemView.InternalMove)
        self.liste.setMinimumHeight(190)
        coches = H.coches(e)
        for nom, role, p in H.sources(e):
            it = QListWidgetItem(QIcon(p), nom)
            it.setFlags((it.flags() | Qt.ItemIsUserCheckable) & ~Qt.ItemIsDropEnabled)
            it.setCheckState(Qt.Checked if role in coches else Qt.Unchecked)
            it.setData(Qt.UserRole, p)
            it.setData(Qt.UserRole + 1, role)
            it.setData(Qt.UserRole + 2, nom)
            avec_image(it, p)
            self.liste.addItem(it)
        if not self.choix() and self.liste.count():
            self.liste.item(0).setCheckState(Qt.Checked)
        v.addWidget(self.liste, 1)
        h = QHBoxLayout()
        self.b_haut = QPushButton(_("En faire la principale"))
        self.b_haut.clicked.connect(self.principale)
        h.addWidget(self.b_haut)
        for s, pas, dit in (("↑", -1, _("Monter")), ("↓", 1, _("Descendre"))):
            b = QPushButton(s)
            b.setToolTip(dit)
            b.setAccessibleName(dit)
            b.clicked.connect(lambda _c=False, n=pas: self.bouger(n))
            h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        self.phrase = QLineEdit((e.get("donnees") or {}).get("video_peaufinage", ""))
        self.phrase.setAccessibleName(_("Peaufiner"))
        self.phrase.setPlaceholderText(_("Peaufiner, si besoin : cheveux châtains ondulés, léger sourire…"))
        v.addWidget(self.phrase)
        h = QHBoxLayout()
        self.l_vues, self.b_vues = [], []
        for k, (_code, nom) in enumerate(self.vues):
            c = QVBoxLayout()
            im = QLabel(nom)
            im.setAlignment(Qt.AlignCenter)
            im.setWordWrap(True)
            im.setFixedSize(150, 150)
            im.setStyleSheet("border:1px solid palette(mid);border-radius:6px")
            c.addWidget(im, 0, Qt.AlignHCenter)
            b = QPushButton(_("Refaire ({p} $)", p=prix(1)))
            b.setToolTip(nom)
            b.clicked.connect(lambda _c=False, n=k: self.dessiner(n))
            c.addWidget(b)
            h.addLayout(c)
            self.l_vues.append(im)
            self.b_vues.append(b)
        v.addLayout(h)
        for k, p in enumerate(H.harmonisees(partants(e))[:3]):
            self._poser(k, p)
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.hide()
        v.addWidget(self.barre)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        h = QHBoxLayout()
        self.b_tout = QPushButton("")
        self.b_tout.clicked.connect(lambda: self.dessiner())
        h.addWidget(self.b_tout)
        self.b_telles = QPushButton(_("Prendre les images cochées telles quelles (gratuit)"))
        self.b_telles.setToolTip(_("Elles vont déjà ensemble (face, trois quarts, profil déjà dessinés) : trois au plus, dans cet ordre"))
        self.b_telles.clicked.connect(self.telles_quelles)
        h.addWidget(self.b_telles)
        self.b_garder = QPushButton(_("Garder pour la vidéo"))
        self.b_garder.clicked.connect(self.garder)
        h.addWidget(self.b_garder)
        h.addStretch(1)
        b = QPushButton(_("Annuler"))
        b.clicked.connect(self.reject)
        h.addWidget(b)
        v.addLayout(h)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        self.neuf = False
        self.liste.itemChanged.connect(self._maj)
        self.liste.currentRowChanged.connect(self._maj)
        self.liste.model().rowsMoved.connect(self._maj)
        self._maj()

    # ---- l'ordre
    def _items(self):
        return [self.liste.item(k) for k in range(self.liste.count())]

    def choix(self):
        return [it.data(Qt.UserRole) for it in self._items() if it.checkState() == Qt.Checked]

    def bouger(self, pas, vers=None):
        r = self.liste.currentRow()
        n = vers if vers is not None else r + pas
        if r >= 0 and 0 <= n < self.liste.count() and n != r:
            it = self.liste.takeItem(r)
            self.liste.insertItem(n, it)
            self.liste.setCurrentRow(n)
            self._maj()

    def principale(self):
        it = self.liste.currentItem()
        if it is not None:
            it.setCheckState(Qt.Checked)
            self.bouger(0, 0)

    def _maj(self, *_a):
        self.liste.blockSignals(True)
        rang = 0
        for it in self._items():
            nom = it.data(Qt.UserRole + 2)
            if it.checkState() == Qt.Checked:
                it.setText(("★ " + _("{n} : principale", n=nom)) if rang == 0 else _("{n} : secondaire", n=nom))
                rang += 1
            else:
                it.setText(nom)
        self.liste.blockSignals(False)
        libre, clef, pret = self.tache is None, bool(self.params.get("clef_gemini")), all(self.images)
        accord = not H.accord_manque(self.e)
        ok = libre and clef and accord and 0 < rang <= H.MAXI
        self.b_haut.setEnabled(libre and self.liste.currentRow() >= 0)
        self.b_tout.setText(_("Refaire les trois ({p} $)", p=prix(3)) if pret else _("Dessiner les trois vues (environ {p} $)", p=prix(3)))
        self.b_tout.setEnabled(ok)
        for k, b in enumerate(self.b_vues):
            b.setVisible(bool(self.images[k]))
            b.setEnabled(ok and (k == 0 or bool(self.images[0])))
        self.b_telles.setEnabled(libre and accord and 0 < rang <= H.TELLES)
        self.b_garder.setEnabled(libre and self.neuf and bool(self.images[0]))
        self.b_tout.setStyleSheet("" if self.neuf else "font-weight:600")
        self.b_garder.setStyleSheet("font-weight:600" if self.neuf else "")
        if libre and not self.etat.text().startswith("✕"):
            self.etat.setText(_("Il faut votre clef Gemini : Préférences › Assistant et IA") if not clef else
                              _("Cochez d'abord, dans sa fiche, l'accord de la personne des photos (ou que c'est vous).") if not accord else
                              _("Quatre images au plus : décochez-en.") if rang > H.MAXI else _("Cochez au moins une image.") if not rang else
                              _("Elles vous plaisent ? Gardez-les. Sinon, refaites celle qui ne va pas.") if self.neuf else "")

    # ---- les vues
    def telles_quelles(self):
        """1.4.225 (Philippe, 28/12 : « tu avais déjà généré les plans, c'est gros plan 3 et 4 ») : rien à redessiner, rien à payer."""
        choix = self.choix()[:H.TELLES]
        self.images = [None, None, None]
        for k, im in enumerate(self.l_vues):
            im.clear()
            im.setText("" if k >= len(choix) else self.vues[k][1])
        for k, p in enumerate(choix):
            self._poser(k, p)
        self.neuf = True
        self._maj()

    def _poser(self, k, p):
        self.images[k] = p
        self.l_vues[k].setPixmap(QPixmap(p).scaled(146, 146, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        avec_image(self.l_vues[k], p)

    def dessiner(self, k=None):
        """Le prix est sur le bouton : le clic vaut accord."""
        choix = self.choix()
        if self.tache is not None or not choix:
            return None
        params, e, phrase, face = self.params, self.e, self.phrase.text(), self.images[0] or ""
        vue = None if k is None else self.vues[k][0]
        t = Tache(lambda t: H.dessiner(params, e, choix, phrase, vue, face if vue != "front" else "", t.avancer, t.arret_demande),
                  _("Harmoniser pour la vidéo"))
        self.tache = t
        self.taches.append(t)
        self.etat.setText("")
        self.barre.setValue(0)
        self.barre.show()
        t.progression.connect(lambda f, x: (self.barre.setValue(int(f * 1000)), x and self.etat.setText(x)), Qt.QueuedConnection)

        def fini(r, err):
            try:
                self.tache = None
                self.barre.hide()
                self.etat.setText("")
                if err or not r:
                    self.etat.setText("✕ " + (texte_erreur(err)[:400] if err else _("Arrêté.")))
                else:
                    for n, p in enumerate(r):
                        self._poser(n if k is None else k, p)
                    self.neuf = True
                self._maj()
                if k == 0 and r:
                    self.etat.setText(_("La vue de face a changé : refaites aussi les deux autres pour qu'elles aillent ensemble."))
            except RuntimeError:                       # fenêtre fermée pendant le calcul
                pass
        t.fini.connect(fini, Qt.QueuedConnection)
        self._maj()
        t.start()
        return t

    def garder(self):
        roles = [it.data(Qt.UserRole + 1) for it in self._items()]
        images = [p for p in self.images if p and os.path.isfile(p)]
        try:
            # une vue gardée d'avant est déjà dans la fiche : elle est relue avant que l'ancienne parte à la corbeille
            import shutil
            import tempfile
            d = tempfile.mkdtemp(prefix="philcut-harmonie-")
            images = [shutil.copyfile(p, os.path.join(d, f"{H.ROLE}{k + 1}{os.path.splitext(p)[1].lower()}")) for k, p in enumerate(images)]
            self.entree = H.garder(self.params, self.e, images, roles, " ".join(self.phrase.text().split()))
        except (OSError, ValueError) as x:
            self.etat.setText("✕ " + texte_erreur(x))
            return
        self.accept()

    def done(self, r):
        if self.tache is not None:
            self.tache.stopper()
        super().done(r)
