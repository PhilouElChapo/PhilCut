"""1.4.78 : « Chercher dans les rushes » : un mot, et les instants où il est dit ou visible, avec leur image."""
import time

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QProgressBar,
                               QPushButton, QVBoxLayout)

from . import recherche_rushes as R
from .langue import _
from .taches import Tache, texte_erreur


def _tc(t):
    t = max(0.0, float(t))
    return f"{int(t // 60)}:{t % 60:04.1f}"


class DialogueRechercheRushes(QDialog):
    def __init__(self, ed):
        super().__init__(ed)
        self.ed, self.params = ed, ed.params
        self.taches, self.tache = [], None
        self.setWindowTitle(_("Chercher dans les rushes"))
        self.resize(720, 640)
        v = QVBoxLayout(self)
        h = QHBoxLayout()
        self.champ = QLineEdit()
        self.champ.setPlaceholderText(_("Un mot dit ou une chose vue (exemple : décollage, rire, coucher de soleil)"))
        self.champ.returnPressed.connect(self.chercher)
        self.champ.textChanged.connect(lambda _t: self._minuterie.start(350))
        h.addWidget(self.champ, 1)
        b = QPushButton(_("Chercher"))
        b.clicked.connect(self.chercher)
        h.addWidget(b)
        v.addLayout(h)
        self._minuterie = QTimer(self)
        self._minuterie.setSingleShot(True)
        self._minuterie.timeout.connect(self.chercher)
        self.index = QLabel()
        self.index.setWordWrap(True)
        self.index.setStyleSheet("color:#9ab")
        v.addWidget(self.index)
        h = QHBoxLayout()
        self.b_transcrire = QPushButton()
        self.b_transcrire.setToolTip(_("Les paroles de chaque rush, écrites par Whisper sur ce poste (gratuit, rien n'est envoyé)"))
        self.b_transcrire.clicked.connect(self.transcrire)
        h.addWidget(self.b_transcrire)
        self.b_decrire = QPushButton()
        self.b_decrire.setToolTip(_("Quelques images de chaque rush décrites par l'IA cloud (votre clef, coût affiché avant)"))
        self.b_decrire.clicked.connect(self.decrire)
        h.addWidget(self.b_decrire)
        h.addStretch(1)
        v.addLayout(h)
        self.liste = QListWidget()
        self.liste.setIconSize(QSize(160, 90))
        self.liste.itemDoubleClicked.connect(lambda _i: self.aller())
        self.liste.currentItemChanged.connect(lambda *_a: self._maj())
        v.addWidget(self.liste, 1)
        h = QHBoxLayout()
        self.b_aller = QPushButton(_("Aller à cet instant"))
        self.b_aller.clicked.connect(self.aller)
        h.addWidget(self.b_aller)
        self.b_poser = QPushButton(_("Ajouter ce passage à la fin du montage"))
        self.b_poser.setToolTip(_("Le passage du rush, de 1 s avant à 5 s après l'instant trouvé"))
        self.b_poser.clicked.connect(self.poser)
        h.addWidget(self.b_poser)
        h.addStretch(1)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.close)
        h.addWidget(b)
        v.addLayout(h)
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.hide()
        v.addWidget(self.barre)
        self.etat = QLabel()
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        self._vignettes = []
        self._maj()

    # ------------------------------------------------------------------ index
    def _maj(self):
        p = self.ed.projet
        a_t, a_d = R.a_transcrire(p), R.a_decrire(p)
        n = len([m for m in p.medias if m.get("genre") in ("video", "audio", "image")])
        dits = len([m for m in p.medias if m.get("mots")])
        vus = len([m for m in p.medias if m.get("vu")])
        self.index.setText(_("{n} rush(es) : paroles lues pour {d}, images décrites pour {v}.", n=n, d=dits, v=vus))
        occupe = self.tache is not None and self.tache.isRunning()
        self.b_transcrire.setText(_("Lire les paroles ({n})", n=len(a_t)))
        self.b_transcrire.setEnabled(bool(a_t) and not occupe)
        self.b_decrire.setText(_("Décrire les images ({n})", n=len(a_d)))
        self.b_decrire.setEnabled(bool(a_d) and not occupe)
        sel = self.liste.currentItem() is not None
        self.b_aller.setEnabled(sel)
        self.b_poser.setEnabled(sel)

    def _lancer(self, f, titre, fin):
        self.tache = Tache(f, titre)
        self.taches.append(self.tache)
        self.tache.lier(self)
        self.tache.progression.connect(lambda x, t="": (self.barre.setValue(int(x * 1000)), self.etat.setText(f"{titre} {t}")))

        def fini(r, e):
            self.barre.hide()
            if e:
                self.etat.setText(_("Calcul arrêté.") if isinstance(e, InterruptedError) else _("✕ {e}", e=texte_erreur(e)[:400]))
            else:
                fin(r)
            self.ed.projet.modifie = True
            self._maj()
            self.chercher()
        self.tache.fini.connect(fini)
        self.barre.show()
        self.tache.start()
        self._maj()

    def transcrire(self):
        from . import montage_texte as MT, sous_titres as ST
        if not ST.disponible():
            QMessageBox.information(self, _("Paroles"), _("La transcription demande Whisper : Préférences › IA locale."))
            return
        p, params, ids = self.ed.projet, self.params, R.a_transcrire(self.ed.projet)
        self._lancer(lambda t: MT.transcrire(p, params, progression=t.avancer, arret=t.arret_demande, ids=ids),
                     _("Lecture des paroles…"), lambda n: self.etat.setText(_("✓ Paroles lues pour {n} rush(es).", n=n)))

    def decrire(self):
        from . import ia
        p, params = self.ed.projet, self.params
        ms = R.a_decrire(p)
        if not ia.disponible(params):
            QMessageBox.information(self, _("Images"), _("Il faut une clef d'IA cloud (Gemini ou Claude) : Préférences › IA."))
            return
        n_img = sum(1 if m.get("genre") == "image" else len(R.instants((m.get("fiche") or {}).get("duree"))) for m in ms)
        if not ia.confirmer_cout(self, params, 600 * len(ms), n_img, _("Décrire les images de {n} rush(es) pour la recherche.", n=len(ms))):
            return

        def travail(t):
            for k, m in enumerate(ms):
                if t.arret:
                    raise InterruptedError()
                t.avancer(k / len(ms), m.get("nom", ""))
                R.decrire_media(params, m)
                time.sleep(0.2)
            return len(ms)
        self._lancer(travail, _("Description des images…"), lambda n: self.etat.setText(_("✓ Images décrites pour {n} rush(es).", n=n)))

    # ------------------------------------------------------------------ recherche
    def chercher(self):
        self.liste.clear()
        self._vignettes = []
        q = self.champ.text().strip()
        if not q:
            self._maj()
            return
        p = self.ed.projet
        res = R.chercher(p, q)
        for r in res:
            m = p.media(r["media"]) or {}
            dans = R.instant_dans_montage(p, r["media"], r["t"])
            txt = (f"[{R.libelle_genre(r['genre'])}] {m.get('nom', '')} · {_tc(r['t'])}"
                   + ("  ✓ " + _("dans le montage") if dans is not None else "") + f"\n{r['extrait']}")
            it = QListWidgetItem(txt)
            it.setData(Qt.UserRole, r)
            self.liste.addItem(it)
            if m.get("genre") in ("video", "image"):
                self._vignettes.append((it, m.get("chemin"), r["t"]))
        self.etat.setText(_("{n} instant(s) trouvé(s).", n=len(res)) if res else
                          _("Rien trouvé. Les paroles et les images sont-elles lues ? (boutons ci-dessus)"))
        QTimer.singleShot(10, self._vignette_suivante)
        self._maj()

    def _vignette_suivante(self):
        """Les images des résultats, une à une, sans bloquer la fenêtre."""
        from . import moteur
        if not self._vignettes:
            return
        it, chemin, t = self._vignettes.pop(0)
        try:
            png = moteur.image(chemin, t, 160)
            px = QPixmap()
            if px.loadFromData(png):
                it.setIcon(QIcon(px))
        except Exception:      # noqa: BLE001 : résultat effacé entre-temps, ou image illisible
            pass
        QTimer.singleShot(5, self._vignette_suivante)

    def _choisi(self):
        it = self.liste.currentItem()
        return it.data(Qt.UserRole) if it else None

    def aller(self):
        r = self._choisi()
        if not r:
            return
        t = R.instant_dans_montage(self.ed.projet, r["media"], r["t"])
        if t is None:
            self.etat.setText(_("Ce passage n'est pas dans le montage : « Ajouter ce passage » le pose à la fin."))
            return
        self.ed.aller_a(t)
        self.etat.setText(_("Tête de lecture placée à {t}.", t=_tc(t)))

    def poser(self):
        r = self._choisi()
        if not r:
            return
        p = self.ed.projet
        m = p.media(r["media"]) or {}
        d = float((m.get("fiche") or {}).get("duree") or 5)
        a = max(0.0, r["t"] - 1.0)
        b = min(d, r["t"] + 5.0) if m.get("genre") != "image" else 4.0
        p.marquer()
        c = p.ajouter_clip(m["id"], None, None, a, b)
        self.ed.rafraichir()
        if c:
            self.ed.timeline.selectionner(c["id"])
            self.ed.aller_a(c["debut"])
        self.etat.setText(_("✓ Passage ajouté à la fin du montage (Annuler pour le retirer)."))

    def closeEvent(self, e):
        for t in self.taches:
            t.stopper()
        super().closeEvent(e)
