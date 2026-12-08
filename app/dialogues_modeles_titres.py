"""Modèles de titres (1.4.61) : la galerie animée, puis le titre choisi en grand avec votre texte, sur l'image du film.

Tout se voit avant de poser (règle de tous les logiciels PhilFactory). Les vignettes bougent avec un texte d'exemple ;
l'aperçu en grand se refait à chaque changement (texte, largeur, alignement, débord, hauteur, taille).
"""
import os
import tempfile

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListView,
                               QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QSlider, QSplitter, QVBoxLayout, QWidget)

from . import modeles_titres as MT
from .langue import _

CACHE = os.path.join(tempfile.gettempdir(), "philcut-modeles-titres-v2")


class DialogueModelesTitres(QDialog):
    def __init__(self, parent, titre=None, position=0.0, fond=None):
        """`titre` : un titre déjà posé d'après un modèle (modification) ; sinon un nouveau titre à `position`."""
        super().__init__(parent)
        self.setWindowTitle(_("Titres : modèles prêts") if titre is None else _("Modifier le titre"))
        from PySide6.QtGui import QGuiApplication
        ecran = QGuiApplication.primaryScreen().availableGeometry() if QGuiApplication.primaryScreen() else None
        self.resize(min(1180, ecran.width() - 40) if ecran else 1180, min(760, ecran.height() - 60) if ecran else 760)
        self.existant = titre
        self.position = float(titre["debut"]) if titre else float(position)
        self.fond = fond
        self.taches = []
        self.images = {}                 # modèle → images de la vignette
        self.grand = []                  # images de l'aperçu en grand
        self.k_vignette, self.k_grand = 0, 0
        self._en_cours = False
        self._a_refaire = False
        self.classique = False           # « Texte classique… » demandé
        v = QVBoxLayout(self)
        sp = QSplitter(Qt.Horizontal)
        # la galerie
        self.liste = QListWidget()
        self.liste.setViewMode(QListView.IconMode)
        self.liste.setIconSize(QSize(192, 108))
        self.liste.setGridSize(QSize(212, 150))
        self.liste.setResizeMode(QListView.Adjust)
        self.liste.setMovement(QListView.Static)
        self.liste.setWordWrap(True)
        self.liste.setMinimumWidth(230)
        for k in MT.tries():
            it = QListWidgetItem(MT.MODELES[k]["nom"])
            it.setData(Qt.UserRole, k)
            it.setToolTip(MT.MODELES[k]["aide"])
            it.setSizeHint(QSize(204, 146))
            self.liste.addItem(it)
        self.liste.currentItemChanged.connect(self._modele_choisi)
        sp.addWidget(self.liste)
        # le titre choisi
        droite = QWidget()
        vd = QVBoxLayout(droite)
        vd.setContentsMargins(0, 0, 0, 0)
        self.l_aide = QLabel("")
        self.l_aide.setWordWrap(True)
        vd.addWidget(self.l_aide)
        self.ecran = QLabel(_("Préparation de l'aperçu…"))
        self.ecran.setAlignment(Qt.AlignCenter)
        self.ecran.setMinimumSize(480, 270)
        self.ecran.setStyleSheet("background:#111;color:#bbb")
        vd.addWidget(self.ecran, 1)
        f = QFormLayout()
        self.texte = QPlainTextEdit()
        self.texte.setMaximumHeight(80)
        f.addRow(_("Texte"), self.texte)
        self.l_texte2 = QLabel(_("Deuxième ligne"))
        self.texte2 = QLineEdit()
        f.addRow(self.l_texte2, self.texte2)
        hb = QHBoxLayout()
        self.largeur = QComboBox()
        for k, lib in MT.LARGEURS:
            self.largeur.addItem(lib, k)
        self.aligne = QComboBox()
        for k, lib in MT.ALIGNEMENTS:
            self.aligne.addItem(lib, k)
        hb.addWidget(self.largeur, 1)
        hb.addWidget(self.aligne, 1)
        f.addRow(_("Place du texte"), hb)
        self.debord = QComboBox()
        for k, lib in MT.DEBORDS:
            self.debord.addItem(lib, k)
        f.addRow(_("Texte trop long"), self.debord)
        hh = QHBoxLayout()
        self.y = QSlider(Qt.Horizontal)
        self.y.setRange(3, 97)
        self.taille = QDoubleSpinBox()
        self.taille.setRange(0.3, 3.0)
        self.taille.setSingleStep(0.1)
        self.taille.setSuffix(" ×")
        hh.addWidget(QLabel(_("Haut")))
        hh.addWidget(self.y, 1)
        hh.addWidget(QLabel(_("Bas")))
        hh.addWidget(QLabel(_("Taille")))
        hh.addWidget(self.taille)
        f.addRow(_("Hauteur"), hh)
        self.duree = QDoubleSpinBox()
        self.duree.setRange(0.5, 120)
        self.duree.setSingleStep(0.5)
        self.duree.setSuffix(" s")
        f.addRow(_("Durée"), self.duree)
        vd.addLayout(f)
        sp.addWidget(droite)
        sp.setStretchFactor(0, 2)
        sp.setStretchFactor(1, 3)
        v.addWidget(sp, 1)
        bas = QHBoxLayout()
        self.l_etat = QLabel("")                 # ce qui se prépare (vignettes, aperçu)
        bas.addWidget(self.l_etat, 1)
        if titre is None:
            b_cl = QPushButton(_("Texte classique…"))
            b_cl.setToolTip(_("L'ancienne fenêtre : texte libre, étiquette qui suit une personne, style moderne animé"))
            b_cl.clicked.connect(self._classique)
            bas.addWidget(b_cl)
        bas.addStretch(1)
        b_ann = QPushButton(_("Annuler"))
        b_ann.clicked.connect(self.reject)
        self.b_ok = QPushButton(_("Poser le titre") if titre is None else _("Appliquer"))
        self.b_ok.setDefault(True)
        self.b_ok.clicked.connect(self.accept)
        bas.addWidget(b_ann)
        bas.addWidget(self.b_ok)
        v.addLayout(bas)
        # minuteries : vignettes animées, aperçu en grand, aperçu refait après la frappe
        self.t_anim = QTimer(self)
        self.t_anim.setInterval(100)
        self.t_anim.timeout.connect(self._animer)
        self.t_anim.start()
        self.t_refaire = QTimer(self)
        self.t_refaire.setSingleShot(True)
        self.t_refaire.setInterval(450)
        self.t_refaire.timeout.connect(self._refaire_grand)
        for w in (self.texte,):
            w.textChanged.connect(self._change)
        self.texte2.textChanged.connect(self._change)
        for w in (self.largeur, self.aligne, self.debord):
            w.currentIndexChanged.connect(self._change)
        self.y.valueChanged.connect(self._change)
        self.taille.valueChanged.connect(self._change)
        # remplir
        k0 = (titre or {}).get("modele") or "grand_titre"
        for i in range(self.liste.count()):
            if self.liste.item(i).data(Qt.UserRole) == k0:
                self.liste.setCurrentRow(i)
        if titre:
            self._remplir(titre)
        self._vignettes()

    # ---------------------------------------------------------------- choix et champs
    def modele(self):
        it = self.liste.currentItem()
        return it.data(Qt.UserRole) if it else "grand_titre"

    def _remplir(self, t):
        self._bloque = True
        self.texte.setPlainText(t.get("texte", ""))
        self.texte2.setText(t.get("texte2", ""))
        b = t.get("boite") or {}
        self.largeur.setCurrentIndex(max(0, self.largeur.findData(b.get("largeur", 1.0))))
        self.aligne.setCurrentIndex(max(0, self.aligne.findData(b.get("aligne", "centre"))))
        self.debord.setCurrentIndex(max(0, self.debord.findData(t.get("debord", "ligne"))))
        self.y.setValue(int(round(float(t.get("y", 0.5)) * 100)))
        self.taille.setValue(float(t.get("taille") or 1.0))
        self.duree.setValue(max(0.5, float(t.get("fin", 3)) - float(t.get("debut", 0))))
        self._bloque = False
        self._change()

    def _modele_choisi(self, it, ancien):
        if it is None:
            return
        k = it.data(Qt.UserRole)
        m = MT.MODELES[k]
        self.l_aide.setText(f"<b>{m['nom']}</b> — {m['aide']}")
        a_texte = self.texte.toPlainText().strip()
        ancien_k = ancien.data(Qt.UserRole) if ancien else None
        ancien_ex = MT.MODELES[ancien_k]["exemple"] if ancien_k else None
        n = MT.nouveau(k)
        # on garde le texte tapé ; le texte d'exemple suit le modèle
        if a_texte and a_texte != ancien_ex:
            n["texte"] = self.texte.toPlainText()
            if self.texte2.text().strip() and self.texte2.text() != (MT.MODELES[ancien_k].get("exemple2") if ancien_k else None):
                n["texte2"] = self.texte2.text()
        n["fin"] = 6.0 if k in ("generique",) else 3.0 if k == "rebours" else 4.0
        if self.existant and not getattr(self, "_premier_fait", False):
            self._premier_fait = True
            return self._maj_champs2(k)
        self._premier_fait = True
        self._remplir(dict(n, debut=0.0))
        self._maj_champs2(k)

    def _maj_champs2(self, k):
        m = MT.MODELES[k]
        a = bool(m.get("texte2"))
        self.l_texte2.setVisible(a)
        self.texte2.setVisible(a)
        if a:
            self.l_texte2.setText(m["texte2"])
        self._change()

    def titre(self):
        """Le titre tel qu'il sera posé (sans debut / fin)."""
        k = self.modele()
        base = dict(self.existant) if self.existant and self.existant.get("modele") == k else MT.nouveau(k)
        base.update(modele=k, texte=self.texte.toPlainText().strip(), texte2=self.texte2.text().strip(),
                    boite={"largeur": self.largeur.currentData(), "aligne": self.aligne.currentData()},
                    debord=self.debord.currentData(), y=self.y.value() / 100.0, taille=self.taille.value(),
                    animation=MT.MODELES[k]["animation"], police=MT.MODELES[k]["police"])
        if not (self.existant and self.existant.get("modele") == k):
            base.update(couleur=MT.MODELES[k]["couleur"], effet_texte=MT.MODELES[k].get("effet_texte", "aucun"),
                        couleur2=MT.MODELES[k].get("couleur2", ""))
        return base

    def resultat(self):
        t = self.titre()
        t["debut"] = self.position
        t["fin"] = self.position + self.duree.value()
        return t

    def _change(self, *_a):
        if getattr(self, "_bloque", False):
            return
        self.t_refaire.start()

    def _classique(self):
        self.classique = True
        self.reject()

    # ---------------------------------------------------------------- aperçus
    def _tache(self, f, fin):
        from .taches import Tache
        t = Tache(f, _("Aperçu du titre"))
        self.taches.append(t)
        t.progression.connect(lambda fr, txt: self.l_etat.setText(txt))
        t.fini.connect(lambda r, e: (self.l_etat.setText(_("L'aperçu n'a pas pu se faire : {e}", e=str(e)[-200:]) if e else ""),
                                     fin(r) if not e else None))
        t.start()

    def _vignettes(self):
        """Les vignettes animées, faites une fois (gardées entre deux ouvertures)."""
        def faire(t):
            out = {}
            ks = MT.tries()
            for i, k in enumerate(ks):
                t.avancer(i / len(ks), _("Préparation des vignettes animées ({n} sur {m})…", n=i + 1, m=len(ks)))
                d = os.path.join(CACHE, k)
                imgs = sorted(os.path.join(d, x) for x in os.listdir(d) if x.startswith("i")) if os.path.isdir(d) else []
                if len(imgs) < 5:
                    imgs = MT.rendre_apercu(dict(MT.nouveau(k)), d, 192, 108, 3.0, 8)
                out[k] = imgs
            return out
        self._tache(faire, self._vignettes_pretes)

    def _vignettes_pretes(self, imgs):
        self.images = {k: [QPixmap(p) for p in v] for k, v in imgs.items()}

    def _refaire_grand(self):
        if self._en_cours:
            self._a_refaire = True
            return
        self._en_cours = True
        t = self.titre()
        fond = self.fond
        d = os.path.join(tempfile.gettempdir(), "philcut-titre-apercu")

        def faire(tache):
            tache.avancer(0.1, _("Aperçu de votre titre…"))
            return MT.rendre_apercu(t, d, 640, 360, max(2.0, min(6.0, self.duree.value())), 12, fond)

        def fin(imgs):
            self.grand = [QPixmap(p) for p in imgs]
            self.k_grand = 0
            self._en_cours = False
            if self._a_refaire:
                self._a_refaire = False
                self._refaire_grand()
        self._tache(faire, fin)

    def _animer(self):
        self.k_vignette += 1
        for i in range(self.liste.count()):
            it = self.liste.item(i)
            imgs = self.images.get(it.data(Qt.UserRole))
            if imgs:
                it.setIcon(QIcon(imgs[self.k_vignette % len(imgs)]))
        if self.grand:
            self.k_grand = (self.k_grand + 1) % len(self.grand)
            p = self.grand[self.k_grand]
            self.ecran.setPixmap(p.scaled(self.ecran.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def done(self, r):
        self.t_anim.stop()
        for t in self.taches:
            if t.isRunning():
                t.wait(15000)
        super().done(r)


def image_de_fond(projet, t, dossier=None):
    """L'image du film à l'instant `t` (PNG), pour voir le titre sur sa vraie image ; None si rien à cet instant."""
    try:
        import cv2
        from . import generateurs as G
        c = projet.clip_a(t, "video")
        m = projet.media(c["media"]) if c else None
        if not m or m.get("genre") not in ("video", "image"):
            return None
        src = c["src_debut"] + (t - c["debut"]) * c.get("vitesse", 1.0)
        img = G.image_fixe(m["chemin"], src, 640, 360)
        if img is None:
            return None
        f = os.path.join(dossier or tempfile.gettempdir(), "philcut-titre-fond.png")
        cv2.imwrite(f, img)
        return f
    except Exception:      # noqa: BLE001 : sans image du film, le fond neutre suffit
        return None
