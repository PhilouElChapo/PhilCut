"""1.4.245 : la fenêtre « Images du film » (voir images_film.py) : ajouter, créer, corriger, ranger d'après le texte, voir ce qui manque."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QImage
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit,
                               QPushButton, QVBoxLayout, QWidget)

from . import assistant_creation as A, images_film as IF, sequence_ia as Q
from .cartes_assistant import aide, vider
from .langue import _
from .taches import Tache, texte_erreur
from .widgets import choisir_clair, choisir_element, ouvrir_fichiers, suivre_en_fond

FILTRE = " (*.png *.jpg *.jpeg *.webp)"


class Phrase(QPlainTextEdit):
    """La phrase ; une photo collée ou glissée dessus se joint, comme dans Gemini ou ChatGPT sur le web."""

    def __init__(self, texte, joindre):
        super().__init__(texte)
        self.joindre = joindre

    @staticmethod
    def _photos(m):
        return [u.toLocalFile() for u in m.urls() if u.isLocalFile() and u.toLocalFile().lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]

    def canInsertFromMimeData(self, m):
        return m.hasImage() or bool(self._photos(m)) or super().canInsertFromMimeData(m)

    def insertFromMimeData(self, m):
        if self._photos(m):
            self.joindre(self._photos(m))
        elif m.hasImage() and not m.hasText():
            import os
            import tempfile
            f = os.path.join(tempfile.mkdtemp(prefix="philcut-colle-"), "image.png")
            if QImage(m.imageData()).save(f):
                self.joindre([f])
        else:
            super().insertFromMimeData(m)


class DialogueCreerImage(QDialog):
    """Une phrase, des images jointes si l'on veut, le moteur au choix. Sans film (seq=None) : une image seule, voir par_phrase."""

    def __init__(self, parent, params, seq, nom="", phrase="", role="lieu", seul=False, format_="16:9"):
        super().__init__(parent)
        self.params, self.jointes, self.libre, self.choisie = params, [], seq is None, ""
        self.setWindowTitle(_("Créer une image par une phrase") if self.libre else _("Créer une image pour le film"))
        v = QVBoxLayout(self)
        h = QHBoxLayout()
        self.nom = QLineEdit(nom)
        self.nom.setPlaceholderText(_("Nom (facultatif)") if self.libre else _("Nom : l'entrée du restaurant"))
        self.nom.setAccessibleName(_("Nom de l'image"))
        h.addWidget(self.nom, 1)
        self.role = QComboBox()
        self.role.setAccessibleName(_("Ce que c'est"))
        for k, lib, _en in IF.ROLES:
            self.role.addItem(lib, k)
        self.role.setCurrentIndex(max(0, self.role.findData(role)))
        h.addWidget(self.role)
        self.role.setVisible(not self.libre)
        self.format = QComboBox()
        self.format.setAccessibleName(_("Format"))
        self.format.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        for k, lib in (("1:1", _("Carré")), ("9:16", _("Vertical 9:16")), ("16:9", _("Horizontal 16:9"))):
            self.format.addItem(lib, k)
        self.format.setCurrentIndex(max(0, self.format.findData(format_)))
        self.format.setVisible(self.libre)
        h.addWidget(self.format)
        v.addLayout(h)
        self.t = Phrase(phrase, self.joindre)
        self.t.setAccessibleName(_("Ce qu'on voit"))
        self.t.setPlaceholderText(_("ex. : un hamburger sur fond noir… Avec des photos : « remplace la salade de la photo 1 par du bacon », « dans le style de "
                                    "la photo 2 »") if self.libre else _("Ce qu'on voit : un chemin de gravier bordé de cyprès, qui monte vers deux garages, fin d'après-midi"))
        self.t.setMinimumHeight(80)
        v.addWidget(self.t, 1)
        v.addWidget(aide(_("Joignez au besoin une à cinq photos (bouton, glisser ou Ctrl+V) : à modifier, pour s'en inspirer ou à reprendre telles "
                           "quelles. Votre phrase peut dire « la photo 1 », « la photo 2 ».")))
        self.l_jointes = QListWidget()
        self.l_jointes.setViewMode(QListWidget.IconMode)
        self.l_jointes.setIconSize(QSize(84, 60))
        self.l_jointes.setFixedHeight(112)
        self.l_jointes.itemDoubleClicked.connect(lambda it: self.retirer(self.l_jointes.row(it)))
        v.addWidget(self.l_jointes)
        h = QHBoxLayout()
        self.l_usage = QLabel(_("Ces photos"))
        h.addWidget(self.l_usage)
        self.usage = QComboBox()
        self.usage.setAccessibleName(_("Ces photos"))
        for k, lib in IF.USAGES:
            self.usage.addItem(lib, k)
        self.usage.setCurrentIndex(self.usage.findData("phrase" if self.libre else "telles"))
        h.addWidget(self.usage, 1)
        v.addLayout(h)
        h = QHBoxLayout()
        b = QPushButton(_("Joindre des images…"))
        b.clicked.connect(lambda: self.joindre(ouvrir_fichiers(self, _("Joindre des images"), _("Images") + FILTRE, "images", self.params)))
        h.addWidget(b)
        deja = IF.liste(seq)
        if self.libre and IF.creees():
            b = QPushButton(_("Reprendre une image déjà créée…"))
            b.setToolTip(_("Gratuit : les images créées par une phrase sont gardées sur ce poste"))
            b.clicked.connect(lambda: self.reprendre())
            h.addWidget(b)
        if deja:
            b = QPushButton(_("Une image du film…"))
            b.clicked.connect(lambda: self._du_film(deja))
            h.addWidget(b)
        h.addStretch(1)
        h.addWidget(QLabel(_("Créée par")))
        self.moteur = QComboBox()
        self.moteur.setAccessibleName(_("Créée par"))
        for k, lib in IF.moteurs(params):
            self.moteur.addItem(lib, k)
        self.moteur.setCurrentIndex(max(0, self.moteur.findData(A.compositeur(seq, params))))
        h.addWidget(self.moteur)
        v.addLayout(h)
        self.seul = QCheckBox(_("L'objet seul, sans décor (fond retiré sur ce poste, gratuit)"))
        self.seul.setChecked(seul)
        self.seul.setVisible(self.libre)
        v.addWidget(self.seul)
        self.accord = QCheckBox(_("Les personnes visibles sur les images jointes sont d'accord (ou il n'y en a pas)"))
        self.accord.toggled.connect(lambda _c: self._maj())
        v.addWidget(self.accord)
        h = QHBoxLayout()
        h.addStretch(1)
        b = QPushButton(_("Annuler"))
        b.clicked.connect(self.reject)
        h.addWidget(b)
        self.b_ok = QPushButton(_("Créer ({p})", p=A.argent(IF.PRIX)) if self.moteur.count() else _("Il faut une clef Gemini ou xAI"))
        self.b_ok.setStyleSheet("font-weight:600")
        self.b_ok.clicked.connect(self.accept)
        h.addWidget(self.b_ok)
        v.addLayout(h)
        self.t.textChanged.connect(self._maj)
        self.resize(620, 430)
        self._maj()

    def _maj(self):
        demander = self.libre and bool(self.jointes)
        for w in (self.l_jointes, self.l_usage, self.usage):
            w.setVisible(bool(self.jointes))
        self.accord.setVisible(demander)
        self.b_ok.setEnabled(bool(self.moteur.count() and self.t.toPlainText().strip()) and (not demander or self.accord.isChecked()))

    def joindre(self, chemins):
        if self.libre and chemins and not self.jointes:            # la première photo : l'image garde sa forme et son décor, sauf avis contraire
            if self.format.findData("") < 0:
                self.format.addItem(_("Comme la photo"), "")
            self.format.setCurrentIndex(self.format.findData(""))
            self.seul.setChecked(False)
        for c in chemins or []:
            if len(self.jointes) < 5 and c not in self.jointes:       # Grok en prend cinq
                self.jointes.append(c)
                it = QListWidgetItem(QIcon(c), _("photo {n}", n=len(self.jointes)))
                it.setToolTip(_("Double-clic : la retirer"))
                self.l_jointes.addItem(it)
        self._maj()

    def retirer(self, k):
        self.l_jointes.takeItem(k)
        self.jointes.pop(k)
        for i in range(self.l_jointes.count()):
            self.l_jointes.item(i).setText(_("photo {n}", n=i + 1))
        if not self.jointes and self.format.findData("") >= 0:
            self.format.removeItem(self.format.findData(""))
        self._maj()

    def reprendre(self):
        import os
        L = IF.creees()
        noms = [os.path.splitext(os.path.basename(f))[0] for f in L]
        n, ok = choisir_element(self, _("Images déjà créées"), _("Laquelle ?"), noms)
        if not ok:
            return
        k = getattr(self, "_test_reprise", None)
        if k is None:
            k = choisir_clair(self, _("Images déjà créées"), _("Que faire de « {n} » ?", n=n),
                              [_("La prendre telle quelle (gratuit)"), _("La modifier par une phrase")])
        if k == 0:
            self.choisie = L[noms.index(n)]
            self.accept()
        elif k == 1:
            self.joindre([L[noms.index(n)]])

    def _du_film(self, deja):
        n, ok = choisir_element(self, _("Une image du film"), _("Laquelle ?"), [e["nom"] for e in deja])
        if ok:
            self.joindre([next(e["image"] for e in deja if e["nom"] == n)])

    def demande(self):
        return {"texte": self.t.toPlainText().strip(), "images": list(self.jointes), "moteur": self.moteur.currentData(), "nom": self.nom.text().strip(),
                "role": self.role.currentData(), "usage": self.usage.currentData(), "seul": self.seul.isChecked(),
                "format": self.format.currentData()}


def par_phrase(parent, params, fin, phrase="", seul=False, format_="16:9"):
    """« Créer par une phrase (Gemini ou Grok)… » : la même fenêtre partout où l'on ajoute une image. fin(fichier) à l'arrivée.
    L'état du calcul s'affiche dans la fenêtre qui appelle et dans la barre du bas. `_test_creer` (essais) : remplace la fenêtre."""
    d = DialogueCreerImage(parent, params, None, phrase=phrase, seul=seul, format_=format_)
    if not (parent._test_creer(d) if hasattr(parent, "_test_creer") else d.exec() == QDialog.Accepted):
        return None
    if d.choisie:
        fin(d.choisie)
        return None
    q, titre = d.demande(), _("L'IA crée l'image")
    t = Tache(lambda t: IF.creer_seule(params, q, t.avancer), titre)
    if not hasattr(parent, "taches"):
        parent.taches = []
    parent.taches.append(t)
    suivre_en_fond(parent, t, titre)

    def dire(x):
        if getattr(parent, "etat", None) is not None:
            parent.etat.setText(x)

    def fini(r, e):
        try:
            if e or not r:
                dire("✕ " + texte_erreur(e))
                return
            dire(_("✓ L'image est prête."))
            fin(r)
        except RuntimeError:                                  # la fenêtre n'existe plus : l'image reste dans « déjà créées »
            pass
    dire(titre + "…")
    t.fini.connect(fini, Qt.QueuedConnection)
    t.start()
    return t


def menu_image(bouton, du_poste, par_la_phrase):
    """Un bouton « image » : de ce poste, ou créée par une phrase."""
    m = QMenu(bouton)
    m.addAction(_("Une image de ce poste…"), du_poste)
    m.addAction(_("Créer par une phrase (Gemini ou Grok)…"), par_la_phrase)
    bouton.setMenu(m)
    return m


class DialogueImagesFilm(QDialog):
    def __init__(self, parent, seq, params, niveau="claude", ed=None):
        super().__init__(parent)
        self.seq, self.params, self.niveau, self.ed, self.tache, self.taches = seq, params, niveau, ed, None, []
        self.setWindowTitle(_("Images du film (temporaires)"))
        v = QVBoxLayout(self)
        v.addWidget(aide(_("Les images qui aident l'IA vidéo : un lieu, un véhicule, un chemin… Elles servent à cette vidéo seulement et partent au ménage avec elle ; "
                           "« Garder » les met dans votre bibliothèque. Dites en deux mots ce qu'est chacune, puis « Ranger d'après le texte ».")))
        h = QHBoxLayout()
        self.b_poste = QPushButton(_("Depuis ce poste…"))
        self.b_poste.clicked.connect(lambda: self.importer(ouvrir_fichiers(self, _("Images du film"), _("Images") + FILTRE, "images", self.params)))
        self.b_creer = QPushButton(_("Créer par l'IA…"))
        self.b_creer.clicked.connect(lambda: self.creer())
        self.b_biblio = QPushButton(_("Ma bibliothèque…"))
        self.b_biblio.clicked.connect(lambda: self.de_la_bibliotheque())
        self.b_rouge = QPushButton(_("Image de la ligne rouge"))
        self.b_rouge.setToolTip(_("L'image du film sous la ligne rouge"))
        self.b_rouge.clicked.connect(lambda: self.ligne_rouge())
        self.b_rouge.setVisible(ed is not None)
        for b in (self.b_poste, self.b_creer, self.b_biblio, self.b_rouge):
            h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        self.liste = QListWidget()
        self.liste.setIconSize(QSize(112, 76))
        self.liste.setSpacing(2)
        self.liste.setWordWrap(True)
        self.liste.currentRowChanged.connect(lambda _r: self._montrer())
        self.liste.itemDoubleClicked.connect(lambda _i: self._agrandir())
        v.addWidget(self.liste, 1)
        self.w_une = QWidget()
        hu = QHBoxLayout(self.w_une)
        hu.setContentsMargins(0, 0, 0, 0)
        self.nom = QLineEdit()
        self.nom.setAccessibleName(_("Nom de l'image"))
        self.nom.setMaximumWidth(170)
        self.dit = QLineEdit()
        self.dit.setAccessibleName(_("Ce que c'est, en deux mots"))
        self.dit.setPlaceholderText(_("Ce que c'est : l'entrée où elle arrive à la fin"))
        self.role = QComboBox()
        self.role.setAccessibleName(_("Ce que c'est"))
        for k, lib, _en in IF.ROLES:
            self.role.addItem(lib, k)
        for w in (self.nom, self.dit):
            w.editingFinished.connect(self._lire)
        self.role.activated.connect(lambda _i: self._lire())
        hu.addWidget(self.nom)
        hu.addWidget(self.dit, 1)
        hu.addWidget(self.role)
        v.addWidget(self.w_une)
        h = QHBoxLayout()
        self.b_corriger = QPushButton(_("Corriger…"))
        self.b_corriger.setToolTip(_("L'atelier image : une phrase pour toute l'image, ou une zone tracée puis une phrase"))
        self.b_corriger.clicked.connect(lambda: self.corriger())
        self.b_avant = QPushButton(_("Revenir à celle d'avant"))
        self.b_avant.clicked.connect(lambda: (IF.revenir(self.seq, self._e()["id"]), self._remplir()))
        self.b_plans = QPushButton(_("Plans…"))
        self.b_plans.setToolTip(_("Dans quels plans elle part"))
        self.m_plans = QMenu(self.b_plans)
        self.m_plans.aboutToShow.connect(self._menu_plans)
        self.b_plans.setMenu(self.m_plans)
        self.b_garder = QPushButton(_("☆ Garder"))
        self.b_garder.setToolTip(_("La ranger dans ma bibliothèque, à l'abri du ménage"))
        self.b_garder.clicked.connect(lambda: self.garder())
        self.b_retirer = QPushButton(_("Retirer"))
        self.b_retirer.clicked.connect(lambda: (IF.retirer(self.seq, self._e()["id"]), self._remplir()))
        for b in (self.b_corriger, self.b_avant, self.b_plans, self.b_garder, self.b_retirer):
            h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        self.accord = QCheckBox(_("Les vraies personnes montrées, c'est moi, ou elles sont d'accord"))
        self.accord.setChecked(bool(seq.get("accord_images_film")))
        self.accord.toggled.connect(lambda on: (self.seq.__setitem__("accord_images_film", bool(on)), self._maj()))
        v.addWidget(self.accord)
        self.w_manque = QWidget()
        self.v_manque = QVBoxLayout(self.w_manque)
        self.v_manque.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.w_manque)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        h = QHBoxLayout()
        self.b_ranger = QPushButton(_("✨ Ranger d'après le texte ({p})", p=A.argent(A.PRIX_LECTURE)) if niveau != "locale" else _("✨ Ranger d'après le texte"))
        self.b_ranger.setToolTip(_("L'IA regarde chaque image, la relie à votre histoire et à ses plans, et dit ce qui manque"))
        self.b_ranger.clicked.connect(lambda: self.ranger())
        h.addWidget(self.b_ranger)
        h.addStretch(1)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.accept)
        h.addWidget(b)
        v.addLayout(h)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        self.resize(760, 620)
        self._remplir()

    # ---- la liste
    def _e(self):
        it = self.liste.currentItem()
        return next((e for e in IF.liste(self.seq) if it is not None and e["id"] == it.data(Qt.UserRole)), None)

    def _remplir(self, ident=None):
        ident = ident or (self._e() or {}).get("id")
        self.liste.blockSignals(True)
        self.liste.clear()
        roles = {k: lib for k, lib, _en in IF.ROLES}
        for e in IF.liste(self.seq):
            ou = _("tous les plans") if e.get("plans") is None else _("plan(s) {l}", l=", ".join(str(p + 1) for p in e["plans"]))
            bas = _("c'est la carte « {n} »", n=e["carte"]) if e.get("carte") else f"{roles.get(e['role'], '')} · {ou}"
            it = QListWidgetItem(QIcon(e["image"]), f"{e['nom']}\n{bas} · " + (_("dans ma bibliothèque") if e.get("biblio") else _("temporaire")))
            it.setData(Qt.UserRole, e["id"])
            it.setToolTip(e.get("dit") or e.get("en") or "")
            self.liste.addItem(it)
            if e["id"] == ident:
                self.liste.setCurrentItem(it)
        self.liste.blockSignals(False)
        if self.liste.currentRow() < 0 and self.liste.count():
            self.liste.setCurrentRow(self.liste.count() - 1)
        self._montrer()
        vider(self.v_manque)
        for m in self.seq.get("images_manquent") or []:
            if any(_plat(m["nom"]) == _plat(e["nom"]) for e in IF.liste(self.seq)):
                continue
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(0, 0, 0, 0)
            lb = QLabel(_("Il manque : <b>{n}</b>", n=m["nom"]) + (f" ({m['pourquoi']})" if m.get("pourquoi") else ""))
            lb.setWordWrap(True)
            h.addWidget(lb, 1)
            b = QPushButton(_("La créer…"))
            b.setAutoDefault(False)
            b.clicked.connect(lambda _c=False, m=m: self.creer(m))
            h.addWidget(b)
            b = QPushButton(_("Laisser l'IA inventer"))
            b.setAutoDefault(False)
            b.clicked.connect(lambda _c=False, m=m: (self.seq["images_manquent"].remove(m), self._remplir()))
            h.addWidget(b)
            self.v_manque.addWidget(w)
        Q.enregistrer(self.seq)

    def _montrer(self):
        e = self._e()
        self.w_une.setVisible(bool(e))
        if e:
            self.nom.setText(e["nom"])
            self.dit.setText(e.get("dit") or "")
            self.role.setCurrentIndex(max(0, self.role.findData(e["role"])))
        self._maj()

    def _maj(self):
        e, libre, L = self._e(), self.tache is None, IF.liste(self.seq)
        for b in (self.b_corriger, self.b_plans, self.b_garder, self.b_retirer):
            b.setEnabled(bool(e) and libre)
        self.b_avant.setVisible(bool(e and e.get("avant")))
        self.b_plans.setVisible(len(self.seq.get("plans") or []) > 1)
        for b in (self.b_poste, self.b_creer, self.b_biblio, self.b_rouge, self.b_ranger):
            b.setEnabled(libre)
        self.b_ranger.setEnabled(libre and bool(self.seq.get("histoire")))
        gens = any(x["role"] == "personne" and x.get("origine") != "ia" for x in L)
        self.accord.setVisible(gens)
        if gens and not self.accord.isChecked():
            self.etat.setText(_("Sans cette case, les photos de personnes ne partent pas."))

    def _lire(self):
        e = self._e()
        if not e:
            return
        neuf = {"nom": self.nom.text().strip() or e["nom"], "dit": self.dit.text().strip(), "role": self.role.currentData()}
        if any(e.get(k, "") != v for k, v in neuf.items()):
            if neuf["dit"] != e.get("dit") or neuf["nom"] != e["nom"]:
                e["en"] = ""                              # traduit de nouveau
            e.update(neuf)
            self._remplir(e["id"])

    def _menu_plans(self):
        e = self._e()
        self.m_plans.clear()
        n = len(self.seq.get("plans") or [])
        for k in range(n):
            a = self.m_plans.addAction(_("Plan {n}", n=k + 1))
            a.setCheckable(True)
            a.setChecked(e.get("plans") is None or k in e["plans"])
            a.triggered.connect(lambda on, k=k: self._plan(k, on))

    def _plan(self, k, on):
        e, n = self._e(), len(self.seq["plans"])
        ps = set(range(n) if e.get("plans") is None else e["plans"])
        (ps.add if on else ps.discard)(k)
        e["plans"] = None if len(ps) == n else sorted(ps)
        self._remplir(e["id"])

    def _agrandir(self):
        from .dialogues_assistant_creation import agrandir
        if self._e():
            agrandir(self, self._e()["image"])

    # ---- d'où elles viennent
    def importer(self, chemins):
        e = None
        for c in chemins or []:
            e = IF.ajouter(self.seq, c)
        if e:
            self._remplir(e["id"])
            self.etat.setText(_("Dites en deux mots ce qu'est chaque image, puis « Ranger d'après le texte »."))

    def ligne_rouge(self):
        from .cartes_assistant import image_ligne_rouge
        f = image_ligne_rouge(self.ed)
        if f:
            self._remplir(IF.ajouter(self.seq, f, _("Image du film"), origine="film")["id"])
        else:
            self.etat.setText(_("Placez la ligne rouge sur une image d'un rush ou d'une photo, puis recommencez."))

    def de_la_bibliotheque(self):
        from . import bibliotheque_creations as B
        L = sorted(((e["nom"], e) for e in B.lister(self.params, ("lieu", "objet", "personnage")) if B.apercu(e)), key=lambda x: x[0].lower())
        if not L:
            self.etat.setText(_("Votre bibliothèque n'a encore ni lieu, ni objet, ni personnage avec une image."))
            return
        noms = [f"{n} ({B.GENRES[e['genre']][0]})" for n, e in L]
        n, ok = (self._test_biblio, True) if hasattr(self, "_test_biblio") else choisir_element(self, _("Ma bibliothèque"), _("Laquelle ?"), noms)
        if ok:
            e = L[noms.index(n)][1]
            x = IF.ajouter(self.seq, (e.get("fichiers") or {}).get("image1") or B.apercu(e), e["nom"],
                           {"lieu": "lieu", "personnage": "personne"}.get(e["genre"], "objet"), (e.get("description") or "")[:200], "bibliotheque")
            x["biblio"] = e["id"]
            self._remplir(x["id"])

    def creer(self, manque=None):
        d = DialogueCreerImage(self, self.params, self.seq, *((manque["nom"], manque["phrase"], manque["role"]) if manque else ()))
        if (self._test_creer(d) if hasattr(self, "_test_creer") else d.exec() == QDialog.Accepted):
            q, seq, params = d.demande(), self.seq, self.params

            def fin(e):
                A.depenser(self.seq, _("Image du film : {n}", n=e["nom"]), IF.PRIX)
                self._remplir(e["id"])
                self.etat.setText(_("✓ « {n} » est prête. « Corriger… » la retouche, par une phrase ou par zone.", n=e["nom"]))
            self._lancer(lambda _t: IF.creer(params, seq, q["texte"], q["images"], q["moteur"], q["nom"], q["role"], q["usage"]), _("L'IA crée l'image"), fin)

    def corriger(self):
        from .dialogues_atelier_image import DialogueAtelierImage, Hote
        e = self._e()
        h = Hote()
        h.titre = e["nom"]
        h.garder = lambda f: (IF.remplacer(self.seq, e["id"], f), self._remplir(e["id"]))
        d = DialogueAtelierImage(self, e["image"], h, self.params)
        self._test_atelier(d) if hasattr(self, "_test_atelier") else d.exec()

    def garder(self):
        r = IF.garder(self.params, self._e())
        self._remplir()
        self.etat.setText(_("✓ « {n} » est dans votre bibliothèque.", n=r["nom"]))

    def ranger(self):
        self._lire()
        seq, params, niveau = self.seq, self.params, self.niveau
        gens = [e for e in IF.liste(seq) if e["role"] == "personne" and e.get("origine") != "ia"]
        if gens and not self.accord.isChecked():
            self.etat.setText(_("Cochez d'abord la case : les vraies personnes montrées sont d'accord."))
            return

        def fin(r):
            if niveau != "locale":
                A.depenser(self.seq, _("Images du film rangées"), A.PRIX_LECTURE)
            self._remplir()
            self.etat.setText(_("✓ {n} image(s) rangée(s).", n=len(r[0])) + " " + (_("Il en manque {k} : créez-les, ou laissez l'IA inventer.", k=len(r[1])) if r[1] else
                              _("Rien d'important ne manque.")))
        self._lancer(lambda _t: IF.ranger(params, seq, niveau), _("L'IA range les images d'après le texte"), fin)

    def _lancer(self, travail, texte, fin):
        t = self.tache = Tache(travail, _("Images du film"))
        self.taches.append(t)
        suivre_en_fond(self, t, texte)
        self.etat.setText(texte + "…")

        def fini(r, err):
            try:
                self.tache = None
                if err or r is None:
                    self.etat.setText("✕ " + texte_erreur(err)[:400] if err else _("Arrêté."))
                else:
                    fin(r)
                self._maj()
            except RuntimeError:
                pass
        t.progression.connect(lambda f, _t="": self.etat.setText(f"{texte} : {int(f * 100)} %") if self.tache is not None else None, Qt.QueuedConnection)
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()
        self._maj()

    def reject(self):
        self.accept()

    def accept(self):
        if self.tache is not None and getattr(self, "_test_oui", None) is None:
            QMessageBox.information(self, _("Images du film"), _("Un calcul est en cours : attendez qu'il finisse."))
            return
        self._lire()
        super().accept()


def _plat(t):
    return "".join(x for x in A._sans_accent(t or "").lower() if x.isalnum())
