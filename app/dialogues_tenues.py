"""1.4.195 (Philippe, 24/12 22h27 : « il faut que l'on voie en étiquette les tenues pour savoir ce que l'on met, ou possibilité d'en créer
une à ce stade ») : les tenues en images, et une tenue neuve sans quitter le personnage."""
import os
import tempfile

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPushButton, QSplitter, QVBoxLayout, QWidget)

from . import bibliotheque_creations as B, tenues as T
from .grand_apercu import avec_image, donnee_image
from .langue import _
from .taches import Tache, texte_erreur

PRIX_IMAGE = 0.04


def etiquette(t, l=120, h=150):
    """L'étiquette d'une tenue : son image, ou un carton avec sa description quand elle n'en a pas."""
    px = QPixmap(l, h)
    px.fill(QColor("#e9e9ee"))
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    vue = t.get("vue") or ""
    im = QPixmap(vue) if vue and os.path.isfile(vue) else QPixmap()
    if not im.isNull():
        im = im.scaled(l, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p.drawPixmap((l - im.width()) // 2, (h - im.height()) // 2, im)
    elif l >= 80:
        f = QFont()
        f.setPixelSize(12)
        p.setFont(f)
        p.setPen(QColor("#33333c"))
        p.drawText(px.rect().adjusted(8, 8, -8, -8), int(Qt.AlignCenter | Qt.TextWordWrap), (t.get("description") or t["nom"])[:110])
    else:                                        # petite : une silhouette de vêtement
        p.setBrush(QColor("#8b7cff"))
        p.setPen(Qt.NoPen)
        x, y = l / 2, h * 0.22
        p.drawRoundedRect(int(x - l * 0.16), int(y), int(l * 0.32), int(h * 0.6), 3, 3)
        p.drawRoundedRect(int(x - l * 0.34), int(y), int(l * 0.68), int(h * 0.2), 3, 3)
    p.end()
    return px


def remplir_combo(combo, params, choisi, vide):
    """La liste déroulante des tenues, avec leur image ; en grand au survol."""
    combo.blockSignals(True)
    combo.clear()
    combo.setIconSize(QSize(30, 38))
    combo.addItem(vide, "")
    for x in T.toutes(params):
        combo.addItem(QIcon(etiquette(x, 30, 38)), ("★ " if x["source"] == "biblio" else "") + x["nom"], x["id"])
        combo.setItemData(combo.count() - 1, x["description"], Qt.ToolTipRole)
        donnee_image(combo, combo.count() - 1, x.get("vue"))
    if str(choisi or "").startswith("moment:"):                 # 1.4.223 : pour cette fois, hors bibliothèque
        x = T.trouver(params, choisi)
        if x:
            combo.insertItem(1, QIcon(etiquette(x, 30, 38)), _("{n} (cette fois)", n=x["nom"]), x["id"])
            combo.setItemData(1, x["description"], Qt.ToolTipRole)
            donnee_image(combo, 1, x.get("vue"))
    combo.setCurrentIndex(max(0, combo.findData(choisi or "")))
    combo.blockSignals(False)


class ChoixTenue(QWidget):
    """L'étiquette de la tenue mise, la liste, « Voir les tenues… » et « Nouvelle tenue… » : pour la fiche d'un personnage et l'assistant."""

    def __init__(self, params, choisi="", vide="", aide="", au_changement=None):
        super().__init__()
        self.params, self.vide = params, vide
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.image = QLabel()
        self.image.setCursor(Qt.PointingHandCursor)
        self.image.mousePressEvent = lambda _ev: self.voir()
        h.addWidget(self.image, 0, Qt.AlignTop)
        v = QVBoxLayout()
        self.combo = QComboBox()
        self.combo.setAccessibleName(_("Tenue"))
        self.combo.setToolTip(aide)
        self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo.setMinimumContentsLength(14)
        v.addWidget(self.combo)
        self.dit = QLabel("")
        self.dit.setWordWrap(True)
        self.dit.setStyleSheet("color:#9aa0b4")
        v.addWidget(self.dit)
        hb = QHBoxLayout()
        self.b_voir = QPushButton(_("Voir les tenues…"))
        self.b_voir.setToolTip(_("Toutes les tenues en images ; vous en prenez une, ou vous en créez une"))
        self.b_voir.clicked.connect(lambda: self.voir())
        hb.addWidget(self.b_voir)
        self.b_neuve = QPushButton(_("Nouvelle tenue…"))
        self.b_neuve.clicked.connect(lambda: self.neuve())
        hb.addWidget(self.b_neuve)
        self.b_retoucher = QPushButton(_("Retoucher…"))
        self.b_retoucher.setToolTip(_("Changer ses pièces, bijoux et lunettes pour cette fois ; celle de la bibliothèque ne bouge pas"))
        self.b_retoucher.clicked.connect(lambda: self.retoucher())
        hb.addWidget(self.b_retoucher)
        hb.addStretch(1)
        v.addLayout(hb)
        h.addLayout(v, 1)
        remplir_combo(self.combo, params, choisi, vide)
        self._maj()
        self.combo.currentIndexChanged.connect(lambda _i: self._maj())
        if au_changement:
            self.combo.currentIndexChanged.connect(lambda _i: au_changement(self.currentData()))

    def currentData(self):
        return self.combo.currentData()

    def findData(self, ident):                                  # mêmes appels qu'une liste déroulante
        return self.combo.findData(ident)

    def setCurrentIndex(self, i):
        self.combo.setCurrentIndex(i)

    def _maj(self):
        t = T.trouver(self.params, self.currentData())
        self.image.setVisible(t is not None)
        self.dit.setVisible(t is not None)
        self.b_retoucher.setVisible(t is not None)            # 1.4.232 : une tenue toute faite se complète aussi (bracelet, bottes…)
        self.b_retoucher.setText(_("Retoucher…") if t and t.get("composition") else _("Composer…"))
        if t:
            self.image.setPixmap(etiquette(t, 84, 105))
            self.image.setToolTip(_("Clic : voir toutes les tenues"))
            avec_image(self.image, t.get("vue"))
            self.dit.setText(t["description"])

    def mettre(self, ident):
        """Choisit cette tenue, même tout juste créée."""
        avant = self.currentData()
        remplir_combo(self.combo, self.params, ident, self.vide)
        if self.currentData() != avant:
            self.combo.currentIndexChanged.emit(self.combo.currentIndex())
        else:
            self._maj()

    def voir(self):
        d = DialogueTenues(self, self.params, self.currentData())
        if d.exec() == QDialog.Accepted and d.choisie:
            self.mettre(d.choisie)
        else:
            self.mettre(self.currentData())                      # une image a pu être dessinée

    def retoucher(self):
        """1.4.227 (Philippe, 28/12 : « on a un personnage et on compose son aspect », « temporaire ») : une tenue composée, changée pour cette fois."""
        from .dialogues_tenue_composee import DialogueComposer
        t = T.trouver(self.params, self.currentData()) or {}
        from . import tenue_composee as TC
        d = DialogueComposer(self, TC.depuis(t), True)
        ok = self._test_composer(d) if hasattr(self, "_test_composer") else d.exec() == QDialog.Accepted
        if ok and d.resultat:
            r = d.resultat
            self.mettre(T.du_moment(t.get("nom") or r["nom"], r["description"], r["en"], r["image"], r["composition"], r["empreinte"]))

    def neuve(self):
        d = DialogueNouvelleTenue(self, self.params)
        if d.exec() == QDialog.Accepted and d.tenue:
            self.mettre(d.tenue)


class DialogueTenues(QDialog):
    def __init__(self, parent, params, choisi=""):
        super().__init__(parent)
        self.params, self.choisie = params, ""
        self.setWindowTitle(_("Choisir une tenue"))
        v = QVBoxLayout(self)
        self.cherche = QLineEdit()
        self.cherche.setPlaceholderText(_("Chercher…"))
        self.cherche.textChanged.connect(lambda _t: self._remplir())
        v.addWidget(self.cherche)
        sp = QSplitter()
        self.liste = QListWidget()
        self.liste.setAccessibleName(_("Les tenues"))
        self.liste.setViewMode(QListWidget.IconMode)
        self.liste.setResizeMode(QListWidget.Adjust)
        self.liste.setMovement(QListWidget.Static)
        self.liste.setIconSize(QSize(120, 150))
        self.liste.setGridSize(QSize(140, 200))
        self.liste.setWordWrap(True)
        self.liste.setSpacing(4)
        self.liste.setMinimumWidth(310)
        self.liste.currentItemChanged.connect(lambda *_a: self._montrer())
        self.liste.itemDoubleClicked.connect(lambda _i: self.prendre())
        sp.addWidget(self.liste)
        d = QWidget()
        vd = QVBoxLayout(d)
        self.grande = QLabel()
        self.grande.setAlignment(Qt.AlignCenter)
        self.grande.setMinimumSize(240, 300)
        vd.addWidget(self.grande)
        self.dit = QLabel("")
        self.dit.setWordWrap(True)
        vd.addWidget(self.dit)
        self.b_image = QPushButton(_("Dessiner son image (Gemini, environ {p} $)", p=f"{PRIX_IMAGE:.2f}".replace(".", ",")))
        self.b_image.setToolTip(_("La tenue seule, sur fond neutre, d'après sa description ; elle est gardée dans votre bibliothèque"))
        self.b_image.clicked.connect(lambda: self.dessiner())
        vd.addWidget(self.b_image)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        vd.addWidget(self.etat)
        vd.addStretch(1)
        sp.addWidget(d)
        sp.setStretchFactor(0, 1)
        sp.setCollapsible(0, False)
        sp.setCollapsible(1, False)
        v.addWidget(sp, 1)
        h = QHBoxLayout()
        b = QPushButton(_("Nouvelle tenue…"))
        b.clicked.connect(lambda: self.neuve())
        h.addWidget(b)
        h.addStretch(1)
        b = QPushButton(_("Annuler"))
        b.clicked.connect(self.reject)
        h.addWidget(b)
        self.b_prendre = QPushButton(_("Mettre cette tenue"))
        self.b_prendre.setStyleSheet("font-weight:600")
        self.b_prendre.clicked.connect(lambda: self.prendre())
        h.addWidget(self.b_prendre)
        v.addLayout(h)
        self.tache = None
        self._remplir(choisi)
        ecr = self.screen().availableGeometry() if self.screen() else None
        self.resize(min(980, int(ecr.width() * 0.9)) if ecr else 900, min(700, int(ecr.height() * 0.85)) if ecr else 600)

    def courante(self):
        it = self.liste.currentItem()
        return T.trouver(self.params, it.data(Qt.UserRole)) if it is not None else None

    def _remplir(self, choisi=None):
        it = self.liste.currentItem()
        choisi = choisi or (it.data(Qt.UserRole) if it is not None else "")
        mots = T._net(self.cherche.text()).split()
        self.liste.blockSignals(True)
        self.liste.clear()
        for t in T.toutes(self.params):
            if not all(m in T._net(t["nom"] + " " + t["description"]) for m in mots):
                continue
            it = QListWidgetItem(QIcon(etiquette(t)), ("★ " if t["source"] == "biblio" else "") + t["nom"])
            it.setData(Qt.UserRole, t["id"])
            it.setToolTip(t["description"] + "\n" + _("Double-clic : mettre cette tenue"))
            it.setTextAlignment(Qt.AlignHCenter | Qt.AlignTop)
            avec_image(it, t.get("vue"))
            self.liste.addItem(it)
            if t["id"] == choisi:
                self.liste.setCurrentItem(it)
        if self.liste.currentItem() is None and self.liste.count():
            self.liste.setCurrentRow(0)
        self.liste.blockSignals(False)
        self._montrer()

    def _montrer(self):
        t = self.courante()
        self.b_prendre.setEnabled(t is not None)
        self.b_image.setVisible(bool(t) and not t.get("vue"))
        self.grande.setPixmap(etiquette(t, 240, 300) if t else QPixmap())
        self.dit.setText(f"{t['nom']}\n{t['description']}" if t else _("Aucune tenue ne correspond : « Nouvelle tenue… »."))

    def prendre(self):
        t = self.courante()
        if t:
            self.choisie = t["id"]
            self.accept()

    def neuve(self):
        d = DialogueNouvelleTenue(self, self.params)
        if d.exec() == QDialog.Accepted and d.tenue:
            if d.tenue.startswith("moment:"):                     # pour cette fois : mise tout de suite, absente de la liste
                self.choisie = d.tenue
                self.accept()
                return
            self.cherche.clear()
            self._remplir(d.tenue)

    def dessiner(self):
        """Le prix est sur le bouton. Une tenue toute faite entre dans la bibliothèque avec son image."""
        t = self.courante()
        if t is None or self.tache is not None:
            return

        def fini(png):
            if t["source"] == "biblio":
                e = B.lire(self.params, "tenue", t["id"][7:])
                e = B.garder(self.params, "tenue", e["nom"], e.get("description", ""), {"image_tenue": png}, None, e["id"])
            else:
                e = B.garder(self.params, "tenue", t["nom"], t["description"], {"image_tenue": png}, {"en": t.get("en", "")})
            self._remplir("biblio:" + e["id"])
        lancer_dessin(self, T.texte_anglais(t) if t.get("en") else "", t["description"], (self.b_image, self.b_prendre), self.etat, fini)

    def done(self, r):
        if self.tache is not None:                               # l'image est payée : on l'attend
            self.etat.setText(_("Un instant : le calcul se termine…"))
            return
        super().done(r)


def lancer_dessin(d, en, fr, boutons, etat, fini):
    """L'image d'une tenue par Gemini, en tâche ; fini(chemin png) à l'arrivée."""
    from . import ia, sequence_ia as Q
    from .tenue_composee import SI_BIJOUX
    params = d.params

    def travail(t):
        t.avancer(0.1, _("dessin de la tenue"))
        png = ia.generer_image(params, CONSIGNE + (en or Q._anglais(fr, True)) + SI_BIJOUX)
        f = os.path.join(tempfile.mkdtemp(prefix="philcut-tenue-"), "tenue.png")
        with open(f, "wb") as fh:
            fh.write(png)
        return f
    d.tache = Tache(travail, _("Image de la tenue"))
    for b in boutons:
        b.setEnabled(False)
    etat.setText(_("Gemini dessine la tenue (dix à trente secondes)…"))

    def fin(r, e):
        d.tache = None
        try:
            for b in boutons:
                b.setEnabled(True)
            if e or not r:
                etat.setText("✕ " + (texte_erreur(e)[:300] if e else _("Pas d'image reçue.")))
                return
            etat.setText("")
            fini(r)
        except RuntimeError:
            pass
    d.tache.fini.connect(fin, Qt.QueuedConnection)
    d.tache.start()


def ameliorer(d, champ, boutons, etat, contexte=""):
    """« ✨ Améliorer » d'une description de tenue : comme dans la bibliothèque, les deux textes côte à côte, vous choisissez."""
    from . import assistant_idee as I
    from .cartes_assistant import choisir_proposition
    texte, params = champ.texte(), d.params
    if d.tache is not None:
        return
    if not texte:
        etat.setText(_("Ecrivez d'abord quelques mots."))
        return
    d.tache = Tache(lambda t: I.ameliorer_texte(params, texte, "tenue", contexte, params.get("musique_ia_ecrire") or "claude"), _("L'IA améliore le texte"))
    for b in boutons:
        b.setEnabled(False)
    etat.setText(_("L'IA améliore le texte") + "…")

    def fin(r, e):
        d.tache = None
        try:
            for b in boutons:
                b.setEnabled(True)
            etat.setText("✕ " + texte_erreur(e)[:300] if e else "")
            if r:
                neuf = getattr(d, "_test_proposition", choisir_proposition)(d, texte, r[0], r[1])
                if neuf is not None:
                    champ.mettre(neuf)
            d._maj()
        except RuntimeError:                           # fenêtre fermée pendant le calcul
            pass
    d.tache.fini.connect(fin, Qt.QueuedConnection)
    d.tache.start()


CONSIGNE = ("Fashion reference image of ONE outfit, on an invisible mannequin, plain light grey background, front view, even studio light, "
            "photorealistic, no person, no face, no text, no logo: ")


class DialogueNouvelleTenue(QDialog):
    """Un nom, une description (écrite ou composée pièce par pièce), une image si l'on veut ; rangée dans la bibliothèque."""

    def __init__(self, parent, params):
        super().__init__(parent)
        self.params, self.tenue, self.tache = params, "", None
        self._en, self._fr, self._image, self._compo = "", "", "", None
        self.setWindowTitle(_("Nouvelle tenue"))
        v = QVBoxLayout(self)
        h = QHBoxLayout()
        self.vue = QLabel()
        self.vue.setFixedSize(180, 225)
        self.vue.setAlignment(Qt.AlignCenter)
        h.addWidget(self.vue, 0, Qt.AlignTop)
        f = QFormLayout()
        self.nom = QLineEdit()
        self.nom.setPlaceholderText(_("ex. : Uniforme d'accueil"))
        f.addRow(_("Nom"), self.nom)
        from .cartes_assistant import ChampAmeliorable          # 1.4.226 (Philippe, 28/12 : « je pouvais améliorer par IA »)
        self.champ = ChampAmeliorable("", "tenue", 0, lambda c: ameliorer(self, c, (self.b_dessin, self.b_garder, c.b), self.etat))
        self.desc = self.champ.t
        self.desc.setAccessibleName(_("Description de la tenue"))
        self.desc.setPlaceholderText(_("ex. : veste cintrée verte, pantalon crème, foulard à pois, ballerines"))
        self.desc.setMinimumHeight(90)
        self.desc.textChanged.connect(self._maj)
        f.addRow(_("Description"), self.champ)
        h.addLayout(f, 1)
        v.addLayout(h, 1)
        hb = QHBoxLayout()
        b = QPushButton(_("Composer…"))
        b.setToolTip(_("Pièce par pièce : haut, bas ou robe, veste, chaussures, chapeau, accessoire, bijoux, lunettes, matière"))
        b.clicked.connect(lambda: self.composer())
        hb.addWidget(b)
        b = QPushButton(_("Une image à moi…"))
        b.setToolTip(_("Une photo du vêtement seul, de préférence sans visage"))
        b.clicked.connect(lambda: self.choisir_image())
        hb.addWidget(b)
        self.b_dessin = QPushButton(_("Dessiner son image (Gemini, environ {p} $)", p=f"{PRIX_IMAGE:.2f}".replace(".", ",")))
        self.b_dessin.clicked.connect(lambda: self.dessiner())
        hb.addWidget(self.b_dessin)
        hb.addStretch(1)
        v.addLayout(hb)
        self.ranger = QCheckBox(_("La ranger dans ma bibliothèque"))
        self.ranger.setToolTip(_("Décochée : cette tenue sert seulement ici, pour cette fois"))
        self.ranger.setChecked(True)
        self.ranger.toggled.connect(lambda on: self.b_garder.setText(_("Garder et mettre") if on else _("Mettre pour cette fois")))
        v.addWidget(self.ranger)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        h = QHBoxLayout()
        h.addStretch(1)
        b = QPushButton(_("Annuler"))
        b.clicked.connect(self.reject)
        h.addWidget(b)
        self.b_garder = QPushButton(_("Garder et mettre"))
        self.b_garder.setStyleSheet("font-weight:600")
        self.b_garder.clicked.connect(lambda: self.garder())
        h.addWidget(self.b_garder)
        v.addLayout(h)
        self.resize(680, 380)
        self._maj()

    def _maj(self):
        ok = bool(self.desc.toPlainText().strip())
        self.b_dessin.setEnabled(ok and self.tache is None)
        self.b_garder.setEnabled(ok and self.tache is None)
        self.vue.setPixmap(etiquette({"nom": "", "vue": self._image, "description": self.desc.toPlainText() or _("Votre tenue")}, 180, 225))
        avec_image(self.vue, self._image)

    def _anglais(self):
        return self._en if self._en and self.desc.toPlainText().strip() == self._fr else ""

    def composer(self):
        from .dialogues_tenue_composee import DialogueComposer
        texte = self.desc.toPlainText().strip()
        # 1.4.236 (Philippe, 30/12 : « seuls les accessoires sont pris, le descriptif de la tenue a sauté ») : ce qui est déjà écrit est la base
        from . import tenue_composee as TC
        base = self._compo if self._compo and texte == self._fr else TC.depuis(
            {"nom": self.nom.text().strip() or texte.split(",")[0][:40], "description": texte, "en": self._anglais(), "image": self._image}) if texte else None
        d = DialogueComposer(self, base, True, "" if base else texte)
        ok = self._test_composer(d) if hasattr(self, "_test_composer") else d.exec() == QDialog.Accepted
        if ok and d.resultat:
            r = d.resultat
            self._fr, self._en, self._compo = r["description"], r["en"], r["composition"]
            self._image = r["image"] or (self._image if (r["composition"] or {}).get("base") and not (r["composition"] or {}).get("pieces") else "")
            self.desc.setPlainText(self._fr)

    def _composition(self):
        """La composition, tant que la description et l'image sont les siennes : la tenue se rouvre avec ses choix."""
        from . import tenue_composee as TC
        if not self._compo or self.desc.toPlainText().strip() != self._fr:
            return {}
        return {"composition": self._compo, "empreinte": TC.empreinte(self._image) if self._image else ""}

    def choisir_image(self, ch=None):
        from .widgets import ouvrir_fichier
        ch = ch or ouvrir_fichier(self, _("Image de la tenue"), _("Images") + " (*.png *.jpg *.jpeg *.webp)", "image", self.params)
        if ch:
            self._image = ch
            self._maj()

    def dessiner(self):
        def fini(png):
            self._image = png
            self._maj()
        lancer_dessin(self, self._anglais(), self.desc.toPlainText().strip(), (self.b_dessin, self.b_garder), self.etat, fini)

    def garder(self):
        texte = " ".join(self.desc.toPlainText().split())
        nom = self.nom.text().strip() or texte.split(",")[0][:40]
        en = self._anglais()
        try:
            if not self.ranger.isChecked():
                self.tenue = T.du_moment(nom, texte, en, self._image, **self._composition())
                self.accept()
                return
            e = B.garder(self.params, "tenue", nom, texte, {"image_tenue": self._image} if self._image else None,
                         dict({"en": en, "fr_origine": texte}, **self._composition()) if en or self._composition() else None)
        except (OSError, ValueError) as x:
            self.etat.setText("✕ " + str(x)[:300])
            return
        self.tenue = "biblio:" + e["id"]
        self.accept()

    def done(self, r):
        if self.tache is not None:
            self.etat.setText(_("Un instant : le calcul se termine…"))
            return
        super().done(r)
