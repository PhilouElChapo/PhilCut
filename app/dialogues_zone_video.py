"""« Changer un objet dans ce plan (le reste intact) » (1.4.97) : la fenêtre.

L'image du début du passage s'affiche : glisser un rectangle autour de l'objet, ou cliquer dessus. Une phrase dit ce qu'il doit
devenir (« une canette de Pepsi bleue »). Le détourage du plan : ce PC (gratuit, plus lent) ou Modal (précis, quelques
centimes). Le prix total est montré avant ; le plan refait se pose au-dessus du film, l'original reste dessous.
"""
import os

from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout)

from .langue import _
from .taches import Tache, texte_erreur


class DialogueZoneVideo(QDialog):
    def __init__(self, ed, clip, debut, fin):
        super().__init__(ed)
        from . import moteur, zone_video as ZV
        from .dialogues_zone_style import ImageZone
        self.ed, self.params, self.clip = ed, ed.params, clip
        med = ed.projet.media(clip["media"])
        self.chemin = med["chemin"]
        v = float(clip.get("vitesse", 1.0) or 1.0)
        self.debut_film = debut
        self.debut = float(clip["src_debut"]) + (debut - clip["debut"]) * v
        self.duree = max(0.4, min((fin - debut) * v, ZV.MAX_IMAGES / ZV.IPS))
        f = (moteur.sonder(self.chemin) or {}).get("video") or {}
        self.L, self.H = int(f.get("largeur") or 1280), int(f.get("hauteur") or 720)
        self.setWindowTitle(_("Changer un objet dans ce plan (le reste intact)"))
        lay = QVBoxLayout(self)
        aide = QLabel(_("Glissez un rectangle autour de l'objet, ou cliquez dessus. Ecrivez ce qu'il doit devenir. Seul l'objet "
                        "change, sur tout le passage ({d} s) ; PhilCut recolle l'image d'origine autour.",
                        d=f"{self.duree:.1f}".replace(".", ",")))
        aide.setWordWrap(True)
        lay.addWidget(aide)
        import cv2
        cap = cv2.VideoCapture(self.chemin)
        cap.set(cv2.CAP_PROP_POS_MSEC, self.debut * 1000)
        ok, img = cap.read()
        cap.release()
        if not ok:
            raise ValueError(_("Image illisible au début du passage."))
        self.img = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
        self.zone = ImageZone(self, self.img, 560)
        lay.addWidget(self.zone)
        self.phrase = QLineEdit()
        self.phrase.setAccessibleName(_("Ce que l'objet devient"))
        self.phrase.setPlaceholderText(_("ex. : une canette de Pepsi bleue, même taille, même éclairage"))
        lay.addWidget(self.phrase)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Détourage du plan")))
        self.methode = QComboBox()
        self.methode.setAccessibleName(_("Détourage du plan"))
        self.methode.addItem(_("Sur ce PC (gratuit, plus lent)"), "local")
        if (self.params.get("clef_modal") or "").strip():
            self.methode.addItem(_("Modal (précis sur tout le plan, environ {p} $)", p=f"{ZV.PRIX_MODAL_ESTIME:.2f}".replace(".", ",")),
                                 "modal")
            self.methode.setCurrentIndex(1)
        self.methode.currentIndexChanged.connect(self._maj_prix)
        h.addWidget(self.methode, 1)
        lay.addLayout(h)
        self.l_prix = QLabel("")
        lay.addWidget(self.l_prix)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        lay.addWidget(self.etat)
        hb = QHBoxLayout()
        b = QPushButton(_("Effacer la zone"))
        b.clicked.connect(lambda: (self.zone.masque.fill(0), self.zone._dessiner()))
        hb.addWidget(b)
        hb.addStretch(1)
        self.b_go = QPushButton("")
        self.b_go.setStyleSheet("font-weight:600")
        self.b_go.clicked.connect(self.lancer)
        hb.addWidget(self.b_go)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.close)
        hb.addWidget(b)
        lay.addLayout(hb)
        self.tache, self.resultat, self._test_oui = None, None, False
        self._maj_prix()
        if not (self.params.get("clef_fal") or "").strip():
            self.b_go.setEnabled(False)
            self.etat.setText(_("Il faut une clef fal.ai (Préférences › IA) : c'est fal qui refait l'objet."))

    def _prix(self):
        from . import zone_video as ZV
        return ZV.prix(self.L, self.H, self.duree, self.methode.currentData() == "modal")

    def _maj_prix(self):
        p = f"{self._prix():.2f}".replace(".", ",")
        self.l_prix.setText(_("Prix total : environ {p} $ (fal{m}).", p=p,
                              m=_(" et Modal") if self.methode.currentData() == "modal" else ""))
        self.b_go.setText(_("Changer l'objet (environ {p} $)", p=p))

    def lancer(self):
        from . import zone_video as ZV
        phrase = self.phrase.text().strip()
        if not self.zone.masque.any():
            self.etat.setText(_("Choisissez d'abord l'objet : un clic dessus, ou un rectangle autour."))
            return None
        if not phrase:
            self.etat.setText(_("Ecrivez ce que l'objet doit devenir."))
            return None
        if not self._test_oui and QMessageBox.question(self, _("Envoi payant"), _(
                "Le passage ({d} s) et le masque de l'objet partent chez fal{m}, qui refait seulement l'objet. Environ {p} $ "
                "(vos clefs). Envoyer ?", d=f"{self.duree:.1f}".replace(".", ","),
                m=_(" (et chez Modal pour le détourage)") if self.methode.currentData() == "modal" else "",
                p=f"{self._prix():.2f}".replace(".", ","))) != QMessageBox.Yes:
            return None
        from . import traduction_recherche as TR
        try:
            en = TR.phrase_en_anglais(phrase)[0] or phrase
        except Exception:      # noqa: BLE001 : sans réseau de traduction, la phrase part telle quelle
            en = phrase
        m0 = self.zone.masque.copy()
        params, chemin, debut, duree, L, H = self.params, self.chemin, self.debut, self.duree, self.L, self.H
        methode = self.methode.currentData()
        from .dialogues_creatif import _dossier_sorties
        import time
        sortie = os.path.join(_dossier_sorties(), f"objet_change_{int(time.time())}.mp4")
        self.b_go.setEnabled(False)
        self.tache = Tache(lambda t: ZV.changer(params, chemin, debut, duree, L, H, m0, en, sortie, methode, t.avancer,
                                                t.arret_demande), _("Changer un objet"))
        self.ed.taches.append(self.tache)
        self.ed.encart.suivre(self.tache, _("Changer un objet dans le plan"))
        self.tache.progression.connect(lambda f, t: self.etat.setText(t) if t else None)
        self.tache.fini.connect(self._fin)
        self.tache.start()
        return self.tache

    def _fin(self, r, err):
        self.b_go.setEnabled(True)
        if err is not None or not r:
            self.etat.setText("✕ " + (texte_erreur(err) if err else _("rien n'a été fait")))
            return
        self.resultat = r
        self.ed.poser_au_dessus(r, self.debut_film, _("Objet changé"))
        self.etat.setText(_("✓ Plan refait, posé au-dessus du film à la même place ; l'original reste dessous (supprimez le plan "
                            "du dessus pour revenir)."))
