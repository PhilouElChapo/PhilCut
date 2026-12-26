"""« Changer la tenue dans ce plan » (1.4.207) : la fenêtre. Une tenue en images, un moteur, le prix avant ; on regarde, on pose,
et l'on agrandit seulement si le résultat plaît."""
import os
import time

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QProgressBar, QPushButton, QVBoxLayout)

from . import tenue_video as TV
from .grand_apercu import avec_image
from .langue import _
from .taches import Tache, texte_erreur


def _dollars(p):
    return f"{p:.2f}".replace(".", ",")


class DialogueTenueVideo(QDialog):
    def __init__(self, ed, clip, debut, fin):
        super().__init__(ed)
        self.ed, self.params = ed, ed.params
        med = ed.projet.media(clip["media"])
        self.chemin = med["chemin"]
        v = float(clip.get("vitesse", 1.0) or 1.0)
        self.debut_film = debut
        self.debut = float(clip["src_debut"]) + (debut - clip["debut"]) * v
        self.duree = max(0.5, min((fin - debut) * v, TV.MAX_DUREE))
        self.tache, self.resultat, self._test_oui = None, None, False
        self.setWindowTitle(_("Changer la tenue dans ce plan"))
        self.resize(660, 620)
        lay = QVBoxLayout(self)
        aide = QLabel(_("La personne du passage ({d} s) garde son visage et ses gestes, et porte la tenue choisie. Une seule personne "
                        "bien visible donne le meilleur résultat ; un chapeau peut disparaître quand les bras passent devant.", d=f"{self.duree:.1f}".replace(".", ",")))
        aide.setWordWrap(True)
        lay.addWidget(aide)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Fait par")))
        self.moteur = QComboBox()
        self.moteur.setAccessibleName(_("Fait par"))
        for k in ("wearact", "grok", "muse"):
            self.moteur.addItem(TV.MOTEURS[k], k)
        self.moteur.setToolTip(_("WearAct : clips personnels oui, publicité ou vidéo d'une entreprise non ; seulement les tenues livrées "
                                 "avec PhilCut. Grok : une tenue ou une pièce décrite par une phrase. Muse : aussi d'après une image."))
        h.addWidget(self.moteur, 1)
        lay.addLayout(h)
        self.liste = QListWidget()
        self.liste.setViewMode(QListWidget.IconMode)
        self.liste.setIconSize(QSize(96, 120))
        self.liste.setGridSize(QSize(118, 158))
        self.liste.setMovement(QListWidget.Static)
        self.liste.setResizeMode(QListWidget.Adjust)
        self.liste.setWordWrap(True)
        self.liste.setMinimumHeight(140)
        self.liste.setAccessibleName(_("Tenue"))
        lay.addWidget(self.liste, 1)
        # 1.4.209 : une tenue pour essayer, qui n'entre pas dans la bibliothèque
        self.essais = []
        h = QHBoxLayout()
        self.phrase = QLineEdit()
        self.phrase.setAccessibleName(_("Une tenue ou une pièce à essayer"))
        self.phrase.setPlaceholderText(_("Essayer, sans rien garder : pantalon en tweed brun, jupe en cachemire beige…"))
        self.phrase.returnPressed.connect(lambda: self.essayer())
        h.addWidget(self.phrase, 1)
        self.quoi = QComboBox()
        self.quoi.setAccessibleName(_("Ce qui change"))
        self.quoi.addItem(_("Cette pièce seulement"), True)
        self.quoi.addItem(_("Toute la tenue"), False)
        h.addWidget(self.quoi)
        lay.addLayout(h)
        h = QHBoxLayout()
        self.b_essai = QPushButton(_("Essayer cette phrase"))
        self.b_essai.clicked.connect(lambda: self.essayer())
        h.addWidget(self.b_essai)
        self.b_image = QPushButton(_("Essayer une image…"))
        self.b_image.setToolTip(_("Une photo du vêtement seul, de préférence sans visage"))
        self.b_image.clicked.connect(lambda: self.essayer_image())
        h.addWidget(self.b_image)
        from .dialogues_tenues import PRIX_IMAGE
        self.b_dessin = QPushButton(_("La dessiner d'abord ({p} $)", p=_dollars(PRIX_IMAGE)))
        self.b_dessin.setToolTip(_("Gemini dessine le vêtement d'après la phrase ; Muse le met ensuite sur la personne, pareil à l'image"))
        self.b_dessin.clicked.connect(lambda: self.dessiner())
        h.addWidget(self.b_dessin)
        h.addStretch(1)
        lay.addLayout(h)
        self.b_garder = QPushButton(_("★ Garder dans ma bibliothèque"))
        self.b_garder.setToolTip(_("Seulement si vous voulez la réutiliser : sans ce clic, l'essai disparaît avec la fenêtre"))
        self.b_garder.clicked.connect(lambda: self.garder())
        self.accord = QCheckBox(_("Personnage inventé, ou adulte qui est d'accord"))
        self.accord.setToolTip(_("Changer les vêtements d'une vraie personne sans son accord n'est pas permis, ni ceux d'un mineur."))
        h = QHBoxLayout()
        h.addWidget(self.accord, 1)
        h.addWidget(self.b_garder)
        lay.addLayout(h)
        from .dialogues_creatif import ApercuCreation
        self.apercu = ApercuCreation(self, compact=True)
        lay.addWidget(self.apercu)
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.hide()
        lay.addWidget(self.barre)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        lay.addWidget(self.etat)
        h = QHBoxLayout()
        self.l_plus = QLabel(_("Plus grand"))
        h.addWidget(self.l_plus)
        self.plus = QComboBox()
        self.plus.setAccessibleName(_("Plus grand"))
        h.addWidget(self.plus, 1)
        self.b_plus = QPushButton(_("Agrandir"))
        self.b_plus.clicked.connect(lambda: self.agrandir())
        h.addWidget(self.b_plus)
        lay.addLayout(h)
        h = QHBoxLayout()
        h.addStretch(1)
        self.b_go = QPushButton("")
        self.b_go.setStyleSheet("font-weight:600")
        self.b_go.clicked.connect(lambda: self.fabriquer())
        h.addWidget(self.b_go)
        self.b_poser = QPushButton(_("Poser au-dessus du film"))
        self.b_poser.clicked.connect(lambda: self.poser())
        h.addWidget(self.b_poser)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.close)
        h.addWidget(b)
        lay.addLayout(h)
        self.moteur.currentIndexChanged.connect(lambda _i: self._remplir())
        self.accord.toggled.connect(lambda _b: self._maj())
        self.liste.currentItemChanged.connect(lambda *_a: self._choisie())
        self.phrase.textChanged.connect(lambda _t: self._maj())
        libre = next((i for i in range(3) if not TV.manque(self.params, self.moteur.itemData(i))), 0)
        self.moteur.setCurrentIndex(libre)
        self._remplir()

    # ---- choix
    def _remplir(self, choisie=None):
        from .dialogues_tenues import etiquette
        k = self.moteur.currentData()
        avant = choisie or (self.tenue() or {}).get("id")
        self.liste.blockSignals(True)
        self.liste.clear()
        for t in list(reversed(self.essais)) + TV.tenues(self.params, k):
            vue = t.get("vue") or t.get("image")
            it = QListWidgetItem(QIcon(vue) if vue and os.path.exists(vue) else QIcon(etiquette(t, 96, 120)),
                                 (_("Essai : {n}", n=t["nom"]) if t.get("source") == "essai" else t["nom"]))
            it.setData(Qt.UserRole, t)
            it.setToolTip(t["description"])
            avec_image(it, vue)
            self.liste.addItem(it)
            if t["id"] == avant:
                self.liste.setCurrentItem(it)
        if self.liste.currentItem() is None and self.liste.count():
            self.liste.setCurrentRow(0)
        self.liste.blockSignals(False)
        self._choisie()

    def tenue(self):
        it = self.liste.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _choisie(self):
        """Une tenue d'essai prend le moteur qui sait la faire."""
        t, k = self.tenue(), self.moteur.currentData()
        if t and t.get("source") == "essai":
            m = TV.moteur_pour(self.params, t, k)
            if m != k:
                self.moteur.setCurrentIndex(self.moteur.findData(m))          # la liste est refaite, le choix gardé
                return
        self._maj()

    def _ajouter(self, texte="", image=""):
        try:
            t = TV.essai(texte, image, bool(self.quoi.currentData()))
        except ValueError as e:
            self.etat.setText("⚠ " + str(e))
            return None
        self.essais.append(t)
        self._remplir(t["id"])
        self.liste.scrollToTop()
        return t

    def essayer(self):
        return self._ajouter(self.phrase.text())

    def essayer_image(self, chemin=None):
        from .widgets import ouvrir_fichier
        chemin = chemin or ouvrir_fichier(self, _("Image de la tenue"), _("Images") + " (*.png *.jpg *.jpeg *.webp)", "image", self.params)
        return self._ajouter(self.phrase.text(), chemin) if chemin else None

    def dessiner(self):
        from .dialogues_tenues import lancer_dessin
        texte = self.phrase.text().strip()
        if texte and not self._en_calcul():
            lancer_dessin(self, "", texte, (self.b_dessin, self.b_go), self.etat, lambda png: (self._ajouter(texte, png), self._maj()))

    def garder(self):
        from . import bibliotheque_creations as B
        t = self.tenue()
        if not t or t.get("source") != "essai":
            return
        try:
            B.garder(self.params, "tenue", t["nom"], t["description"], {"image_tenue": t["image"]} if t.get("image") else None, None)
        except (OSError, ValueError) as e:
            self.etat.setText("✕ " + texte_erreur(e)[:300])
            return
        self.essais.remove(t)
        self._remplir()
        self.etat.setText(_("✓ « {n} » est dans votre bibliothèque, rubrique Tenue.", n=t["nom"]))

    def _en_calcul(self):
        return self.tache is not None and self.tache.isRunning()

    def _maj(self):
        k = self.moteur.currentData()
        self.b_go.setText(_("Changer la tenue (environ {p} $)", p=_dollars(TV.prix(k, self.duree))))
        manque = TV.manque(self.params, k)
        if not manque and not self.accord.isChecked():
            manque = _("Pour lancer : cochez la case ci-dessus (personnage inventé, ou adulte qui est d'accord).")
        libre = not self._en_calcul()
        t = self.tenue()
        self.b_go.setEnabled(not manque and libre and t is not None)
        self.b_garder.setVisible(bool(t) and t.get("source") == "essai")
        ecrit = bool(self.phrase.text().strip())
        self.b_essai.setEnabled(ecrit)
        self.b_dessin.setEnabled(ecrit and libre)
        if libre and not self.resultat:
            self.etat.setText(manque)
        self.b_poser.setVisible(bool(self.resultat))
        self.b_poser.setEnabled(libre)
        possibles = TV.agrandissements(self.params, self.resultat) if self.resultat and libre else []
        self.plus.clear()
        for clef, lib, p in possibles:
            self.plus.addItem(lib + (" · " + _("environ {p} $", p=_dollars(p)) if p else ""), (clef, p))
        for w in (self.l_plus, self.plus, self.b_plus):
            w.setVisible(bool(possibles))

    # ---- calculs
    def _lancer(self, fonction, titre):
        self.apercu.arreter()
        self.tache = Tache(fonction, titre)
        self.ed.taches.append(self.tache)
        self.ed.encart.suivre(self.tache, titre)
        self.barre.setValue(0)
        self.barre.show()
        self.tache.progression.connect(self._avance)
        self.tache.fini.connect(self._fin, Qt.QueuedConnection)
        self.tache.start()
        self.b_go.setEnabled(False)
        self.b_poser.setEnabled(False)
        self.b_plus.setEnabled(False)
        return self.tache

    def _avance(self, f, texte):
        self.barre.setValue(int(1000 * f))
        if texte:
            self.etat.setText(texte)

    def _sortie(self, quoi):
        from .dialogues_creatif import _dossier_sorties
        return os.path.join(_dossier_sorties(), f"tenue_{quoi}_{int(time.time())}.mp4")

    def _demander(self, texte):
        return self._test_oui or QMessageBox.question(self, _("Envoi payant"), texte) == QMessageBox.Yes

    def fabriquer(self):
        k, t = self.moteur.currentData(), self.tenue()
        if not t or not self.accord.isChecked():
            return None
        chez = {"wearact": "Modal", "grok": "xAI", "muse": "fal.ai"}[k]
        if not self._demander(_("Le passage ({d} s) part chez {c} pour porter la tenue « {t} ». Environ {p} $ (votre compte). Envoyer ?",
                                d=f"{self.duree:.1f}".replace(".", ","), c=chez, t=t["nom"], p=_dollars(TV.prix(k, self.duree)))):
            return None
        params, chemin, debut, duree, sortie = self.params, self.chemin, self.debut, self.duree, self._sortie(k)
        return self._lancer(lambda j: TV.fabriquer(params, k, chemin, debut, duree, t, sortie, j.avancer, j.arret_demande),
                            _("Changer la tenue"))

    def agrandir(self):
        quoi, p = self.plus.currentData() or ("", 0)
        if not quoi or not self.resultat:
            return None
        if p and not self._demander(_("Le plan part chez Modal pour être agrandi ({c}). Envoyer ?", c=self.plus.currentText())):
            return None
        params, source, sortie = self.params, self.resultat, self._sortie("grand")
        return self._lancer(lambda j: TV.agrandir(params, source, quoi, sortie, j.avancer, j.arret_demande), _("Agrandir le plan"))

    def _fin(self, r, err):
        try:
            self.barre.hide()
            self.b_plus.setEnabled(True)
            self.tache = None
            if err is not None or not r:
                self._maj()
                self.etat.setText("✕ " + (_("Arrêté.") if isinstance(err, InterruptedError) else texte_erreur(err)[:500] if err
                                          else _("rien n'a été fait")))
                return
            self.resultat = r
            self.apercu.charger(r, video=True)
            self._maj()
            from . import moteur as M
            v = (M.sonder(r) or {}).get("video") or {}
            self.etat.setText(_("✓ Regardez ({l}×{h}) : si la tenue vous plaît, posez le plan, ou agrandissez-le d'abord.",
                                l=v.get("largeur") or "?", h=v.get("hauteur") or "?"))
        except RuntimeError:       # la fenêtre a été fermée pendant le calcul
            pass

    def poser(self):
        r = self.apercu.reglages()                    # le passage gardé reste en face de son moment dans le film
        self.apercu.arreter()
        t = self.tenue() or {}
        ci = self.ed.poser_au_dessus(self.resultat, self.debut_film + r["src_debut"], _("Tenue : {t}", t=t.get("nom", "")),
                                     r["src_fin"] - r["src_debut"])
        if ci is not None:
            ci["src_debut"], ci["src_fin"] = r["src_debut"], r["src_fin"]
            self.ed.rafraichir()
        self.etat.setText(_("✓ Posé au-dessus du film, à la même place ; l'original reste dessous."))

    def closeEvent(self, ev):
        self.apercu.arreter()
        super().closeEvent(ev)
