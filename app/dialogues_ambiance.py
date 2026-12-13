"""Ambiance sonore d'après l'image (1.4.65) : une ligne par scène, fond et bruitages cochables, écoute avant / après."""
import os
import tempfile

from PySide6.QtCore import Qt, QUrl
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QSlider, QVBoxLayout, QWidget)

from . import ambiance as A, bruitages as B
from .langue import _
from .taches import Tache, texte_erreur


def _tc(t):
    m, s = divmod(max(0.0, t), 60)
    return f"{int(m)}:{int(s):02d}"


class LigneScene(QFrame):
    def __init__(self, dlg, k, s):
        super().__init__()
        self.dlg, self.k, self.s = dlg, k, s
        self.setFrameShape(QFrame.StyledPanel)
        g = QGridLayout(self)
        self.oui = QCheckBox(_("Scène {k} : {a} → {b} ({n} plan(s))", k=k + 1, a=_tc(s["debut"]), b=_tc(s["fin"]), n=len(s["plans"])))
        self.oui.setChecked(True)
        self.oui.setStyleSheet("font-weight:600")
        g.addWidget(self.oui, 0, 0, 1, 3)
        self.fond = QComboBox()
        self.fond.addItem(_("Aucun fond"), "")
        for f, (nom, *_r) in sorted(A.FONDS.items(), key=lambda x: A._norm(x[1][0])):
            self.fond.addItem(nom, f)
        self.fond.setCurrentIndex(max(0, self.fond.findData(s.get("fond") or "")))
        g.addWidget(QLabel(_("Fond")), 1, 0)
        g.addWidget(self.fond, 1, 1)
        self.vol = QSlider(Qt.Horizontal)
        self.vol.setRange(5, 100)
        self.vol.setValue(35)
        self.vol.setToolTip(_("Volume du fond (il baisse encore sous la voix)"))
        g.addWidget(self.vol, 1, 2)
        self.b_ecoute = QPushButton(_("▶ Avant / après"))
        self.b_ecoute.setToolTip(_("Ecouter le début de la scène sans, puis avec l'ambiance"))
        self.b_ecoute.clicked.connect(lambda: dlg.ecouter(self))
        g.addWidget(self.b_ecoute, 1, 3)
        self.cases = []
        props = A.ponctuels(dlg.ed.projet, s) + list(s.get("ponctuels_ia") or [])
        for i, p in enumerate(props):
            cb = QCheckBox(_("Bruitage « {s} » à {t} ({p})", s=B.SONS[p["son"]][0], t=_tc(p["t"]), p=p["pourquoi"]))
            cb.setChecked(True)
            cb.setStyleSheet("margin-left:16px")
            g.addWidget(cb, 2 + i, 0, 1, 4)
            self.cases.append((cb, p))
        if not s.get("fond") and not props:
            n = QLabel(_("Rien de reconnu à l'image : choisissez un fond, ou « Décrire les scènes avec l'IA »."))
            n.setStyleSheet("color:#999;margin-left:16px")
            n.setWordWrap(True)
            g.addWidget(n, 2, 0, 1, 4)

    def choix(self):
        if not self.oui.isChecked():
            return None
        return {"debut": self.s["debut"], "fin": self.s["fin"], "fond": self.fond.currentData() or None,
                "volume": self.vol.value() / 100.0, "ponctuels": [p for cb, p in self.cases if cb.isChecked()]}


class DialogueAmbiance(QDialog):
    def __init__(self, ed, sonoriser=False):
        super().__init__(ed)
        self.ed = ed
        self.setWindowTitle(_("Sonoriser le film d'après les images") if sonoriser else _("Ambiance sonore d'après l'image"))
        self.resize(860, 620)
        self.lecteur = None
        self.taches = []
        v = QVBoxLayout(self)
        aide = QLabel(_("PhilCut a groupé les plans en scènes et propose, d'après ce qu'il voit, un fond sonore et des bruitages. Les fonds "
                        "sont fabriqués sur ce poste, libres de droits. Ecoutez, décochez, puis « Poser » : piste « Ambiance », fondus aux "
                        "raccords, baissée sous la voix. Tout se défait d'un coup (Edition › Annuler)."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        hb = QHBoxLayout()
        self.b_ia = QPushButton(_("Décrire les scènes avec l'IA (vignettes, payant)…"))
        self.b_ia.setToolTip(_("L'IA qui pilote PhilCut regarde une image par plan et choisit fond et bruitages ; coût montré avant"))
        self.b_ia.clicked.connect(self.par_ia)
        hb.addWidget(self.b_ia)
        b_mus = QPushButton(_("Fond musical par l'IA musique…"))
        b_mus.setToolTip(_("Une nappe musicale d'ambiance créée par la Fabrique musique (sur ce poste ou en cloud)"))
        b_mus.clicked.connect(lambda: (self.reject(), ed.fabrique_musique()))
        hb.addWidget(b_mus)
        hb.addStretch(1)
        v.addLayout(hb)
        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        self.zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        v.addWidget(self.zone, 1)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        hp = QHBoxLayout()
        hp.addStretch(1)
        b_ann = QPushButton(_("Annuler"))
        b_ann.clicked.connect(self.reject)
        self.b_poser = QPushButton(_("Poser"))
        self.b_poser.setDefault(True)
        self.b_poser.clicked.connect(self.poser)
        hp.addWidget(b_ann)
        hp.addWidget(self.b_poser)
        v.addLayout(hp)
        self.sc = A.scenes(ed.projet)
        # 1.4.114 : la musique de fond aussi, d'après les images (mes dossiers, sinon IA musique sur ce poste, sinon libre)
        from . import musiques as MU
        hm = QHBoxLayout()
        self.avec_musique = QCheckBox(_("Ajouter une musique de fond, ambiance :"))
        self.avec_musique.setChecked(bool(sonoriser))
        hm.addWidget(self.avec_musique)
        self.ambiance_musique = QComboBox()
        for k, lib, _m in MU.AMBIANCES:
            self.ambiance_musique.addItem(lib, k)
        self.ambiance_musique.setCurrentIndex(max(0, self.ambiance_musique.findData(A.musique_pour(self.sc))))
        self.ambiance_musique.setToolTip(_("Proposée d'après les fonds des scènes ; prise dans vos dossiers de musiques, sinon créée "
                                           "par l'IA musique sur ce poste, sinon une musique libre téléchargée"))
        hm.addWidget(self.ambiance_musique)
        hm.addStretch(1)
        v.insertLayout(2, hm)
        self.remplir()

    def remplir(self):
        w = QWidget()
        vl = QVBoxLayout(w)
        self.lignes = [LigneScene(self, k, s) for k, s in enumerate(self.sc)]
        for l in self.lignes:
            vl.addWidget(l)
        if not self.lignes:
            vl.addWidget(QLabel(_("Aucun plan sur la piste vidéo.")))
        vl.addStretch(1)
        self.zone.setWidget(w)
        self.b_poser.setEnabled(bool(self.lignes))

    def _tache(self, f, titre, fin):
        t = Tache(f, titre)
        self.taches.append(t)
        t.progression.connect(lambda fr, txt: self.etat.setText(txt or titre))
        t.fini.connect(lambda r, e: self.etat.setText(_("✕ {e}", e=texte_erreur(e))) if e else fin(r))
        t.start()

    def par_ia(self):
        from . import ia
        ms = ia.moteurs_pilote(self.ed.params)
        if not ms:
            self.etat.setText(_("✕ Aucune clef d'IA cloud : Edition › Préférences › IA."))
            return
        n = sum(min(4, len(s["plans"])) for s in self.sc)
        if not ia.confirmer_cout(self, self.ed.params, 1500, n, _("Décrire {k} scène(s) pour l'ambiance sonore", k=len(self.sc)),
                                 moteurs_choisis=ms):
            return
        projet, params, sc = self.ed.projet, self.ed.params, self.sc

        def faire(t):
            t.avancer(0.1, _("L'IA regarde les scènes…"))
            return A.decrire_par_ia(projet, params, sc)

        def fin(r):
            self.etat.setText(_("Fonds et bruitages proposés par l'IA : vérifiez-les, puis « Poser »."))
            self.remplir()
        self._tache(faire, _("Ambiance sonore"), fin)

    def ecouter(self, ligne):
        """Le début de la scène (10 s au plus) : d'abord tel quel, puis avec l'ambiance, l'un après l'autre."""
        import copy
        from .export import Exportateur, extrait
        ch = ligne.choix() or {}
        s = ligne.s
        a, b = s["debut"], min(s["fin"], s["debut"] + 10.0)
        projet = self.ed.projet
        d = tempfile.mkdtemp(prefix="ambiance-")

        def faire(t):
            t.avancer(0.1, _("Préparation de l'écoute…"))
            p1 = extrait(projet, a, b)
            avant = os.path.join(d, "avant.mp4")
            Exportateur(p1, avant, "whatsapp", qualite="allegee", params={}).lancer()
            p2 = copy.deepcopy(projet)
            A.poser(p2, [dict(ch, ponctuels=[x for x in ch.get("ponctuels") or [] if a <= x["t"] < b])])
            p2 = extrait(p2, a, b)
            apres = os.path.join(d, "apres.mp4")
            t.avancer(0.5, _("Préparation de l'écoute (avec l'ambiance)…"))
            Exportateur(p2, apres, "whatsapp", qualite="allegee", params={}).lancer()
            return avant, apres
        self._tache(faire, _("Ecoute avant / après"), self._jouer_deux)

    def _jouer_deux(self, fichiers):
        try:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        except ImportError:
            self.etat.setText(_("La lecture du son n'est pas disponible sur ce poste."))
            return
        if self.lecteur is None:
            self.lecteur, self._sortie = QMediaPlayer(self), QAudioOutput(self)
            self.lecteur.setAudioOutput(self._sortie)
            self.lecteur.mediaStatusChanged.connect(self._suite)
        self._file = list(fichiers)
        self._suite(None)

    def _suite(self, statut):
        from PySide6.QtMultimedia import QMediaPlayer
        if statut is not None and statut != QMediaPlayer.EndOfMedia:
            return
        if not getattr(self, "_file", None):
            self.etat.setText("")
            return
        f = self._file.pop(0)
        self.etat.setText(_("▶ Sans l'ambiance…") if f.endswith("avant.mp4") else _("▶ Avec l'ambiance…"))
        self.lecteur.setSource(QUrl.fromLocalFile(f))
        self.lecteur.play()

    def poser(self):
        choix = [c for c in (l.choix() for l in self.lignes) if c and (c.get("fond") or c.get("ponctuels"))]
        musique = self.ambiance_musique.currentData() if self.avec_musique.isChecked() else None
        if not choix:
            if musique:
                self.ed.musique_auto(musique)
                self.accept()
                return
            self.reject()
            return
        projet = self.ed.projet
        self.b_poser.setEnabled(False)

        def faire(t):
            for i, c in enumerate(choix):                      # les fonds se fabriquent ici (sans toucher au projet)
                t.avancer(i / len(choix), _("Fabrication des fonds ({n} sur {m})…", n=i + 1, m=len(choix)))
                if c.get("fond"):
                    c["fichier"] = A.fabriquer(c["fond"], c["fin"] - c["debut"])
            return choix

        def fin(ch):
            projet.marquer()
            n = A.poser(projet, ch)
            self.ed.biblio.remplir(projet)
            self.ed.rafraichir()
            self.ed.encart.message(_("Ambiance posée : {n} son(s) sur la piste « Ambiance ». Edition › Annuler défait tout.", n=n), 8000)
            if musique:
                self.ed.musique_auto(musique)
            self.accept()
        self._tache(faire, _("Ambiance sonore"), fin)

    def done(self, r):
        if self.lecteur is not None:
            self.lecteur.stop()
        for t in self.taches:
            if t.isRunning():
                t.wait(20000)
        super().done(r)
