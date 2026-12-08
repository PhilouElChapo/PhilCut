"""Table de mixage (1.4.63) : le volet sous l'aperçu, qu'on peut détacher en fenêtre (un deuxième écran).

Une tranche par piste qui a du son, de gauche à droite comme dans la timeline, puis la tranche générale. Chaque tranche :
son nom, son vu-mètre (pendant la lecture), son volume (curseur vertical, en dB), gauche / droite, muet (M), solo (S),
et « Effets… » (égaliseur, compresseur, bruit de toute la piste, comme l'Atelier son)."""
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout,
                               QLabel, QProgressBar, QPushButton, QScrollArea, QSlider, QToolButton, QVBoxLayout, QWidget)

from . import mixage as MX
from .langue import _


class Tranche(QFrame):
    change = Signal()

    def __init__(self, table, piste, nom, general=False):
        super().__init__()
        self.table, self.piste, self.general = table, piste, general
        self.setFrameShape(QFrame.StyledPanel)
        self.setFixedWidth(96)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        v.setSpacing(3)
        t = QLabel(nom)
        t.setAlignment(Qt.AlignCenter)
        t.setWordWrap(True)
        t.setStyleSheet("font-weight:600")
        v.addWidget(t)
        h = QHBoxLayout()
        self.vu = QProgressBar()
        self.vu.setOrientation(Qt.Vertical)
        self.vu.setRange(-60, 0)
        self.vu.setValue(-60)
        self.vu.setTextVisible(False)
        self.vu.setFixedWidth(10)
        self.vu.setToolTip(_("Niveau pendant la lecture"))
        self.vol = QSlider(Qt.Vertical)
        self.vol.setRange(-300, 120)                     # dixièmes de dB : -30 à +12
        self.vol.setMinimumHeight(110)
        self.vol.setToolTip(_("Volume de la piste (clic sur la valeur dessous : 0 dB)"))
        h.addWidget(self.vu)
        h.addWidget(self.vol, 1)
        v.addLayout(h, 1)
        self.l_vol = QPushButton("0,0 dB")
        self.l_vol.setFlat(True)
        self.l_vol.setToolTip(_("Remettre à 0 dB"))
        self.l_vol.clicked.connect(lambda: self.vol.setValue(0))
        v.addWidget(self.l_vol)
        if general:
            r = MX.general(table.projet)
            self.vol.setValue(int(round(float(r["volume_db"]) * 10)))
            self.lim = QCheckBox(_("Limiteur"))
            self.lim.setToolTip(_("Empêche le son de saturer (crêtes coupées en douceur)"))
            self.lim.setChecked(bool(r["limiteur"]))
            self.lim.toggled.connect(lambda on: self._regler_general(limiteur=on))
            self.yt = QCheckBox(_("Norme YouTube"))
            self.yt.setToolTip(_("Volume ramené à -14 LUFS à l'export, comme YouTube le demande"))
            self.yt.setChecked(bool(r["norme_youtube"]))
            self.yt.toggled.connect(lambda on: self._regler_general(norme_youtube=on))
            v.addWidget(self.lim)
            v.addWidget(self.yt)
        else:
            r = MX.reglages(table.projet, piste)
            self.vol.setValue(int(round(float(r["volume_db"]) * 10)))
            self.pan = QSlider(Qt.Horizontal)
            self.pan.setRange(-100, 100)
            self.pan.setValue(int(round(float(r["pan"]) * 100)))
            self.pan.setToolTip(_("Gauche / droite"))
            self.pan.sliderReleased.connect(lambda: self._regler(pan=self.pan.value() / 100))
            hp = QHBoxLayout()
            hp.addWidget(QLabel(_("G")))
            hp.addWidget(self.pan, 1)
            hp.addWidget(QLabel(_("D")))
            v.addLayout(hp)
            hb = QHBoxLayout()
            self.b_m = QToolButton()
            self.b_m.setText("M")
            self.b_m.setCheckable(True)
            self.b_m.setToolTip(_("Son coupé"))
            self.b_m.setChecked(piste in (table.projet.d.get("pistes_muettes") or []))
            self.b_m.toggled.connect(lambda _on: table.basculer(piste, "muette"))
            self.b_s = QToolButton()
            self.b_s.setText("S")
            self.b_s.setCheckable(True)
            self.b_s.setToolTip(_("Solo : on n'entend que les pistes en solo"))
            self.b_s.setChecked(table.projet.piste_solo(piste))
            self.b_s.toggled.connect(lambda _on: table.basculer(piste, "solo"))
            hb.addWidget(self.b_m)
            hb.addWidget(self.b_s)
            v.addLayout(hb)
            self.b_fx = QPushButton(_("Effets…"))
            self.b_fx.setToolTip(_("Egaliseur, compresseur, bruit : sur tous les sons de la piste"))
            self.b_fx.clicked.connect(self.effets)
            v.addWidget(self.b_fx)
            self._maj_fx()
        self.vol.valueChanged.connect(lambda x: self.l_vol.setText(f"{x / 10:+.1f} dB".replace(".", ",")))
        self.vol.sliderReleased.connect(self._volume)
        self.vol.valueChanged.connect(lambda _x: None if self.vol.isSliderDown() else self._volume())
        self.l_vol.setText(f"{self.vol.value() / 10:+.1f} dB".replace(".", ","))

    def _volume(self):
        if self.general:
            self._regler_general(volume_db=self.vol.value() / 10)
        else:
            self._regler(volume_db=self.vol.value() / 10)

    def _regler(self, **v):
        if MX.reglages(self.table.projet, self.piste) == dict(MX.reglages(self.table.projet, self.piste), **v):
            return
        self.table.projet.marquer()
        MX.regler(self.table.projet, self.piste, **v)
        from . import enchainements as EN
        EN.Enregistreur.noter([dict(v, action="mixer_piste", piste=self.piste)])
        self._maj_fx()
        self.change.emit()

    def _regler_general(self, **v):
        self.table.projet.marquer()
        MX.regler(self.table.projet, "general", **v)
        from . import enchainements as EN
        EN.Enregistreur.noter([dict(v, action="mixage_general")])
        self.change.emit()

    def _maj_fx(self):
        r = MX.reglages(self.table.projet, self.piste)
        n = sum([any(abs(float(g)) >= 0.1 for g in r.get("egaliseur") or []), bool(r.get("compresseur")), int(r.get("debruiter") or 0) > 0])
        self.b_fx.setText(_("Effets…") + (f" ({n})" if n else ""))

    def effets(self):
        d = DialogueEffetsPiste(self, MX.reglages(self.table.projet, self.piste), self.table.nom(self.piste))
        if d.exec() == QDialog.Accepted:
            self._regler(**d.resultat())


class DialogueEffetsPiste(QDialog):
    def __init__(self, parent, r, nom):
        super().__init__(parent)
        self.setWindowTitle(_("Effets de son de la piste « {p} »", p=nom))
        f = QFormLayout(self)
        g = QGridLayout()
        self.eq = []
        for i, (fr, lib) in enumerate(zip((60, 250, 1000, 4000, 12000), (_("Graves"), _("Bas médiums"), _("Médiums"), _("Présence"), _("Aigus")))):
            s = QSlider(Qt.Vertical)
            s.setRange(-12, 12)
            s.setValue(int(round(float((r.get("egaliseur") or [0] * 5)[i]))))
            s.setMinimumHeight(90)
            s.setToolTip(f"{lib} ({fr} Hz)")
            self.eq.append(s)
            g.addWidget(s, 0, i, Qt.AlignHCenter)
            lb = QLabel(lib)
            lb.setWordWrap(True)
            lb.setAlignment(Qt.AlignCenter)
            g.addWidget(lb, 1, i)
        f.addRow(_("Egaliseur"), g)
        comp = r.get("compresseur") or {}
        self.comp = QCheckBox(_("Compresseur : égalise les forts et les faibles"))
        self.comp.setChecked(bool(r.get("compresseur")))
        self.seuil = QDoubleSpinBox()
        self.seuil.setRange(-60, 0)
        self.seuil.setValue(float(comp.get("seuil", -20)))
        self.seuil.setSuffix(" dB")
        self.ratio = QDoubleSpinBox()
        self.ratio.setRange(1, 20)
        self.ratio.setValue(float(comp.get("ratio", 3)))
        self.ratio.setSuffix(":1")
        hc = QHBoxLayout()
        hc.addWidget(self.seuil)
        hc.addWidget(self.ratio)
        f.addRow(self.comp)
        f.addRow(_("Seuil et rapport"), hc)
        self.bruit = QSlider(Qt.Horizontal)
        self.bruit.setRange(0, 40)
        self.bruit.setValue(int(r.get("debruiter") or 0))
        f.addRow(_("Réduire le bruit"), self.bruit)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(_("Appliquer"))
        bb.button(QDialogButtonBox.Cancel).setText(_("Annuler"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def resultat(self):
        return {"egaliseur": [s.value() for s in self.eq],
                "compresseur": {"seuil": self.seuil.value(), "ratio": self.ratio.value()} if self.comp.isChecked() else None,
                "debruiter": self.bruit.value()}


class TableMixage(QWidget):
    """Les tranches ; `ed` : l'éditeur (projet, timeline, aperçu)."""
    change = Signal()

    def __init__(self, ed):
        super().__init__()
        self.ed = ed
        self.projet = ed.projet
        self.tranches = []
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        haut = QHBoxLayout()
        self.titre = QLabel("<b>" + _("Table de mixage") + "</b>")
        haut.addWidget(self.titre)
        haut.addStretch(1)
        self.b_detacher = QPushButton(_("Détacher en fenêtre"))
        self.b_detacher.setToolTip(_("La table dans sa propre fenêtre (un deuxième écran par exemple) ; la fermer la remet ici"))
        self.b_detacher.clicked.connect(self.detacher)
        self.b_fermer = QPushButton(_("Replier"))
        self.b_fermer.clicked.connect(lambda: ed.montrer_mixage(False))
        haut.addWidget(self.b_detacher)
        haut.addWidget(self.b_fermer)
        v.addLayout(haut)
        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        self.zone.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.zone.setMinimumHeight(250)
        v.addWidget(self.zone, 1)
        self.minuteur = QTimer(self)
        self.minuteur.setInterval(60)
        self.minuteur.timeout.connect(self._vu)
        self.remplir()

    def nom(self, piste):
        try:
            return self.ed.timeline.libelle_piste(piste)
        except Exception:      # noqa: BLE001
            return piste

    def pistes(self):
        return self.projet.toutes_pistes()

    def remplir(self):
        self.projet = self.ed.projet
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(2, 2, 2, 2)
        self.tranches = []
        for p in self.pistes():
            t = Tranche(self, p, self.nom(p))
            t.change.connect(self._change)
            h.addWidget(t)
            self.tranches.append(t)
        sep = QFrame()
        sep.setFrameShape(QFrame.VLine)
        h.addWidget(sep)
        self.t_gen = Tranche(self, "general", _("Général"), general=True)
        self.t_gen.change.connect(self._change)
        h.addWidget(self.t_gen)
        h.addStretch(1)
        self.zone.setWidget(w)
        self._prechargement()

    def _prechargement(self):
        """Les niveaux des fichiers (pour les vu-mètres) se calculent dans une tâche de fond."""
        from .taches import Tache
        chemins = sorted({(self.projet.media(c["media"]) or {}).get("chemin") for c in self.projet.clips
                          if (self.projet.media(c["media"]) or {}).get("genre") in ("video", "audio")} - {None})
        manque = [c for c in chemins if c not in MX._NIVEAUX]
        if not manque:
            return

        def faire(t):
            for i, ch in enumerate(manque):
                t.avancer(i / len(manque), _("Vu-mètres : lecture des niveaux ({n} sur {m})…", n=i + 1, m=len(manque)))
                MX.niveaux_media(ch)
        self._tache = Tache(faire, _("Table de mixage"))
        self._tache.progression.connect(lambda fr, txt: self.titre.setText("<b>" + _("Table de mixage") + "</b>  " + txt))
        self._tache.fini.connect(lambda r, e: self.titre.setText("<b>" + _("Table de mixage") + "</b>"))
        self._tache.start()

    def basculer(self, piste, quoi):
        self.projet.marquer()
        self.projet.basculer_piste(piste, quoi)
        self._change()

    def _change(self):
        self.ed._modifie()
        try:
            self.ed.timeline.reconstruire()
        except Exception:      # noqa: BLE001
            pass
        self.change.emit()

    def suivre(self, en_lecture):
        if en_lecture:
            self.minuteur.start()
        else:
            self.minuteur.stop()
            for t in self.tranches + [self.t_gen]:
                t.vu.setValue(-60)

    def _vu(self):
        t = self.ed.apercu.t if hasattr(self.ed.apercu, "t") else self.ed.timeline.position
        nivs = []
        for tr in self.tranches:
            n = MX.niveau_piste(self.projet, tr.piste, t)
            tr.vu.setValue(int(n))
            nivs.append(n)
        self.t_gen.vu.setValue(int(MX.niveau_general(nivs, float(MX.general(self.projet)["volume_db"]))))

    def detacher(self):
        """Dans sa propre fenêtre ; fermer la fenêtre la remet sous l'aperçu."""
        if self.parent() is not None and not self.isWindow():
            self._place = (self.parentWidget(), self.parentWidget().layout().indexOf(self) if self.parentWidget().layout() else -1)
            self.setParent(None)
            self.setWindowFlags(Qt.Window)
            self.setWindowTitle(_("Table de mixage"))
            self.resize(900, 360)
            self.b_detacher.setText(_("Remettre sous l'aperçu"))
            self.show()
        else:
            self.rattacher()

    def rattacher(self):
        place = getattr(self, "_place", None)
        if not place:
            return
        parent, i = place
        self.setWindowFlags(Qt.Widget)
        if parent.layout():
            parent.layout().insertWidget(max(0, i), self)
        self.b_detacher.setText(_("Détacher en fenêtre"))
        self._place = None
        self.show()

    def closeEvent(self, e):
        if self.isWindow() and getattr(self, "_place", None):
            e.ignore()
            self.rattacher()
            return
        super().closeEvent(e)
