"""1.4.156 — « Relire le montage » : la 2e transcription du son monté, les bafouillages restés et les éclairs d'image à côté
des plans posés au-dessus (voir finesse.py). Rien n'est changé sans « Corriger les lignes cochées » ; Ctrl+Z annule."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

from . import finesse as F
from .dialogues_reel_face import LANGUES
from .langue import _
from .taches import Tache, texte_erreur

GENRES = {"redite": _("Redite"), "hesitation": _("Hésitation"), "blanc": _("Long blanc"), "flash": _("Eclair d'image")}


def _temps(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


class DialogueRelecture(QDialog):
    def __init__(self, ed):
        super().__init__(ed)
        self.setWindowTitle(_("Relire le montage"))
        self.setWindowModality(Qt.NonModal)
        self.ed = ed
        self.trouve = []
        self.tache = None
        lay = QVBoxLayout(self)
        lb = QLabel(_("PhilCut réécoute le film tel qu'il est monté (sur ce poste, gratuit) : il transcrit de nouveau la voix et "
                      "cherche les redites, les « euh » et les longs blancs restés, puis les plans posés au-dessus de la vidéo qui "
                      "laissent voir un éclair d'image de moins d'une demi-seconde. Vous cochez ce qu'il faut corriger."))
        lb.setWordWrap(True)
        lay.addWidget(lb)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Langue")))
        self.c_langue = QComboBox()
        for k, n in LANGUES:
            self.c_langue.addItem(n, k)
        h.addWidget(self.c_langue)
        self.x_musique = QCheckBox(_("La musique continue (elle n'est pas coupée)"))
        self.x_musique.setChecked(True)
        h.addWidget(self.x_musique)
        h.addStretch(1)
        self.b_relire = QPushButton(_("Relire le film"))
        self.b_relire.clicked.connect(lambda: self.relire())
        h.addWidget(self.b_relire)
        self.b_arreter = QPushButton(_("■ Arrêter"))
        self.b_arreter.clicked.connect(lambda: self.arreter())
        self.b_arreter.hide()
        h.addWidget(self.b_arreter)
        lay.addLayout(h)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([_("Corriger"), _("Temps"), _("Quoi"), _("Ce qui est entendu ou vu")])
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setMinimumHeight(240)
        self.table.cellDoubleClicked.connect(lambda r, c: self.aller(r))
        lay.addWidget(self.table, 1)
        h = QHBoxLayout()
        b = QPushButton(_("Aller à la ligne choisie"))
        b.clicked.connect(lambda: self.aller(self.table.currentRow()))
        h.addWidget(b)
        h.addStretch(1)
        self.b_corriger = QPushButton(_("Corriger les lignes cochées"))
        self.b_corriger.setStyleSheet("font-weight:600")
        self.b_corriger.setEnabled(False)
        self.b_corriger.clicked.connect(lambda: self.corriger())
        h.addWidget(self.b_corriger)
        lay.addLayout(h)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        lay.addWidget(self.etat)
        self.resize(860, 560)

    def relire(self, transcrire=None):
        projet, params, langue = self.ed.projet, self.ed.params, self.c_langue.currentData() or None
        self._gen = getattr(self, "_gen", 0) + 1
        n = self._gen
        t = Tache(lambda tache: (F.relire(projet, params, langue, tache.avancer, lambda: tache.arret, transcrire),
                                 F.flashs(projet)), _("Relecture du montage"))
        self.tache = t
        self.b_relire.setEnabled(False)
        self.b_arreter.show()
        self.etat.setText(_("Relecture du montage…"))
        t.progression.connect(lambda f, x: n == self._gen and self.etat.setText(
            _("Relecture du montage — {p} % {x}", p=int(f * 100), x=x or "")), Qt.QueuedConnection)

        def fini(r, e):
            if n != self._gen:
                return
            self.tache = None
            self.b_relire.setEnabled(True)
            self.b_arreter.hide()
            if e is not None:
                if not isinstance(e, InterruptedError):
                    self.etat.setText(_("✕ {e}", e=texte_erreur(e)))
                return
            (trouve, texte), flashs = r
            self.trouve = sorted(trouve + flashs, key=lambda f: f["t0"])
            self.remplir()
            if self.trouve:
                self.etat.setText(_("{n} point(s) à voir : {r} redite(s), {h} hésitation(s), {b} long(s) blanc(s), {f} éclair(s) "
                                    "d'image. Double-clic : aller à l'endroit.", n=len(self.trouve),
                                    r=sum(1 for x in self.trouve if x["genre"] == "redite"),
                                    h=sum(1 for x in self.trouve if x["genre"] == "hesitation"),
                                    b=sum(1 for x in self.trouve if x["genre"] == "blanc"),
                                    f=sum(1 for x in self.trouve if x["genre"] == "flash")))
            else:
                self.etat.setText(_("✓ Rien à reprendre : pas de redite, d'hésitation, de long blanc ni d'éclair d'image."))
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()
        return t

    def arreter(self):
        if self.tache is not None:
            self.tache.arret = True
        self._gen = getattr(self, "_gen", 0) + 1
        self.tache = None
        self.b_relire.setEnabled(True)
        self.b_arreter.hide()
        self.etat.setText(_("■ Arrêté. Vous pouvez recommencer."))

    def remplir(self):
        self.table.setRowCount(len(self.trouve))
        for r, f in enumerate(self.trouve):
            it = QTableWidgetItem("")
            it.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            it.setCheckState(Qt.Unchecked if f["genre"] == "blanc" else Qt.Checked)     # un blanc peut être voulu
            self.table.setItem(r, 0, it)
            for c, v in enumerate((_temps(f["t0"]), GENRES[f["genre"]], f["texte"]), 1):
                x = QTableWidgetItem(v)
                x.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                self.table.setItem(r, c, x)
        self.b_corriger.setEnabled(bool(self.trouve))

    def aller(self, r):
        if 0 <= r < len(self.trouve):
            self.ed.aller_a(max(0.0, self.trouve[r]["t0"] - 1.0))

    def corriger(self):
        choisis = [f for r, f in enumerate(self.trouve) if self.table.item(r, 0).checkState() == Qt.Checked]
        if not choisis:
            self.etat.setText(_("Cochez d'abord les lignes à corriger."))
            return None
        projet = self.ed.projet
        projet.marquer()
        sauf = tuple(p for p in projet.pistes_audio() if p != F.piste_parlee(projet)) if self.x_musique.isChecked() else ()
        enleve, n = F.corriger(projet, choisis, sauf)
        self.ed.rafraichir()
        self.trouve = []
        self.remplir()
        self.etat.setText(_("✓ {s} s en moins, {n} éclair(s) d'image corrigé(s). Ctrl+Z annule ; « Relire le film » pour "
                            "vérifier.", s=f"{enleve:.1f}", n=n))
        return enleve, n
