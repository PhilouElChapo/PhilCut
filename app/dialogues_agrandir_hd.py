"""« Agrandir en haute définition (Modal, SeedVR2) » (1.4.99) : la fenêtre."""
import os

from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from .langue import _
from .taches import Tache, texte_erreur


class DialogueAgrandirHD(QDialog):
    def __init__(self, ed, clip, debut, fin):
        super().__init__(ed)
        from . import agrandir_hd as AH, moteur
        self.ed, self.params, self.clip = ed, ed.params, clip
        med = ed.projet.media(clip["media"])
        self.chemin = med["chemin"]
        v = float(clip.get("vitesse", 1.0) or 1.0)
        self.debut_film = debut
        self.debut = float(clip["src_debut"]) + (debut - clip["debut"]) * v
        self.duree = max(0.2, min((fin - debut) * v, AH.MAX_DUREE))
        f = (moteur.sonder(self.chemin) or {}).get("video") or {}
        self.L, self.H = int(f.get("largeur") or 1280), int(f.get("hauteur") or 720)
        cibles = AH.cibles_utiles(self.L, self.H)
        if not cibles:
            raise ValueError(_("Ce plan est déjà en 4K ou plus : rien à agrandir."))
        self.setWindowTitle(_("Agrandir en haute définition (Modal)"))
        lay = QVBoxLayout(self)
        aide = QLabel(_("SeedVR2, chez Modal, agrandit le passage ({d} s, aujourd'hui {l}×{h}) et retrouve les détails, image "
                        "par image, sans scintillement. Le plan agrandi se pose au-dessus du film ; pour en profiter, exportez "
                        "en « YouTube 4K ». La première fois, Modal installe le modèle (environ 10 minutes).",
                        d=f"{self.duree:.1f}".replace(".", ","), l=self.L, h=self.H))
        aide.setWordWrap(True)
        lay.addWidget(aide)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Taille voulue")))
        self.cible = QComboBox()
        self.cible.setAccessibleName(_("Taille voulue"))
        for k, haut, lib in cibles:
            self.cible.addItem(lib, haut)
        self.cible.setCurrentIndex(self.cible.count() - 1)
        self.cible.currentIndexChanged.connect(self._maj_prix)
        h.addWidget(self.cible, 1)
        lay.addLayout(h)
        self.l_prix = QLabel("")
        lay.addWidget(self.l_prix)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        lay.addWidget(self.etat)
        hb = QHBoxLayout()
        hb.addStretch(1)
        self.b_go = QPushButton("")
        self.b_go.setStyleSheet("font-weight:600")
        self.b_go.clicked.connect(self.lancer)
        hb.addWidget(self.b_go)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.close)
        hb.addWidget(b)
        lay.addLayout(hb)
        self.tache, self.resultat, self._test_oui, self._test_calcul = None, None, False, None
        self._maj_prix()
        if not (self.params.get("clef_modal") or "").strip():
            self.b_go.setEnabled(False)
            self.etat.setText(_("Mettez votre jeton Modal dans Préférences › IA (identifiant:secret)."))

    def _prix(self):
        from . import calcul_modal as CM
        return CM.prix_agrandir(self.duree, self.cible.currentData())

    def _maj_prix(self):
        p = f"{self._prix():.2f}".replace(".", ",")
        self.l_prix.setText(_("Prix : environ {p} $ de calcul chez Modal (pris sur vos 30 $ offerts chaque mois).", p=p))
        self.b_go.setText(_("Agrandir (environ {p} $)", p=p))

    def lancer(self):
        from . import agrandir_hd as AH
        p = f"{self._prix():.2f}".replace(".", ",")
        if not self._test_oui and QMessageBox.question(self, _("Envoi payant"), _(
                "Le passage ({d} s) part chez Modal, qui l'agrandit en {c}. Environ {p} $ (votre jeton). Envoyer ?",
                d=f"{self.duree:.1f}".replace(".", ","), c=self.cible.currentText(), p=p)) != QMessageBox.Yes:
            return None
        from .dialogues_creatif import _dossier_sorties
        import time
        sortie = os.path.join(_dossier_sorties(), f"agrandi_{self.cible.currentData()}p_{int(time.time())}.mp4")
        params, chemin, debut, duree, haut = self.params, self.chemin, self.debut, self.duree, self.cible.currentData()
        calcul = self._test_calcul
        self.b_go.setEnabled(False)
        self.tache = Tache(lambda t: AH.agrandir(params, chemin, debut, duree, haut, sortie, t.avancer, t.arret_demande, calcul),
                           _("Agrandir en haute définition"))
        self.ed.taches.append(self.tache)
        self.ed.encart.suivre(self.tache, _("Agrandir en haute définition (Modal)"))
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
        self.ed.poser_au_dessus(r, self.debut_film, _("Plan agrandi ({c})", c=self.cible.currentText()))
        self.etat.setText(_("✓ Plan agrandi, posé au-dessus du film à la même place ; l'original reste dessous. Exportez en "
                            "« YouTube 4K » pour en profiter."))
