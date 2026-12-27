"""1.4.221 : la fenêtre « Images envoyées », proposée seulement après un refus du contrôle de contenu (voir refus_images)."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from . import film_motion as F, refus_images as R
from .grand_apercu import avec_image
from .langue import _
from .taches import Tache, texte_erreur
from .widgets import FluxLayout


def _texte(t, couleur=""):
    lb = QLabel(t)
    lb.setWordWrap(True)
    if couleur:
        lb.setStyleSheet(f"color:{couleur}")
    return lb


class DialogueRefus(QDialog):
    def __init__(self, parent, params, film, k):
        super().__init__(parent)
        self.params, self.film, self.k, self.tache, self.taches = params, film, k, None, []
        self.neufs, self.change = {}, False
        p = film["plans"][k]
        self.gens = [b for b in F.qui(params, p) if b["genre"] in ("personnage", "musicien")]
        self.setWindowTitle(_("Plan {n} refusé : images envoyées", n=k + 1))
        self.resize(720, 640)
        v = QVBoxLayout(self)
        v.addWidget(_texte(_("Le service ne dit pas quelle image l'a gêné. Souvent, c'est un visage qui ressemble à celui d'une vraie personne. "
                             "Cochez les images des personnes à changer ; le lieu et les tenues ne bougent pas.")))
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.NoFrame)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        d = QWidget()
        self.v = QVBoxLayout(d)
        zone.setWidget(d)
        v.addWidget(zone, 1)
        self.cases, self.descriptions, self.apercus, self.garder_ = {}, {}, {}, {}
        a_un_gros_plan = any(b.get("gros_plans") for b in self.gens)
        for b in self.gens:
            self._personne(b)
        if not self.gens:
            self.v.addWidget(_texte(_("Aucune personne de votre bibliothèque dans ce plan : c'est le texte ou le lieu qu'il faut changer.")))
        self.v.addStretch(1)
        self.partout = QCheckBox(_("Visage inventé : le même dans tous les plans de ce film"))
        self.partout.setToolTip(_("Décochée : ce plan seulement ; la personne changerait de visage d'un plan à l'autre"))
        self.partout.setChecked(True)
        self.partout.setVisible(bool(self.gens))
        v.addWidget(self.partout)
        v.addWidget(_texte(_("Votre bibliothèque n'est pas touchée : les changements restent dans ce film."), "#7fd18b"))
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.hide()
        v.addWidget(self.barre)
        self.etat = _texte("")
        v.addWidget(self.etat)
        h = QHBoxLayout()
        self.b_fiche = QPushButton(_("1. Sans les gros plans cochés (gratuit)"))
        self.b_fiche.setToolTip(_("Pour ce plan seulement : le visage vient de la fiche, et vos gros plans ne partent plus"))
        self.b_fiche.clicked.connect(self.sans_gros_plans)
        self.b_fiche.setVisible(a_un_gros_plan)
        h.addWidget(self.b_fiche)
        self.b_invente = QPushButton("")
        self.b_invente.setToolTip(_("Fiche et gros plan refaits d'après la description et la tenue ; aucune photo ne part. Vous les voyez avant de "
                                    "les garder"))
        self.b_invente.clicked.connect(self.inventer)
        h.addWidget(self.b_invente)
        self.b_revenir = QPushButton(_("Reprendre ma bibliothèque"))
        self.b_revenir.setToolTip(_("Ce plan enverra de nouveau vos images d'origine"))
        self.b_revenir.clicked.connect(self.revenir)
        self.b_revenir.setVisible(R.changees(p))
        h.addWidget(self.b_revenir)
        h.addStretch(1)
        self.b_fermer = QPushButton(_("Fermer"))
        self.b_fermer.clicked.connect(self.reject)
        h.addWidget(self.b_fermer)
        v.addLayout(h)
        fort = self.b_fiche if a_un_gros_plan and int(p.get("refus") or 0) < 2 else self.b_invente      # d'abord la fiche, l'inventé ensuite
        fort.setStyleSheet("font-weight:600")
        self._maj()

    def _personne(self, b):
        i = b["entree"]
        self.v.addWidget(_texte(f"<b>{b['nom']}</b>"))
        w = QWidget()
        flux = FluxLayout(w, marge=0, espace=10)
        for quoi, ch in [(_("sa fiche"), b["fiche"])] + [(_("gros plan"), g) for g in b.get("gros_plans") or []]:
            c = QWidget()
            vc = QVBoxLayout(c)
            vc.setContentsMargins(0, 0, 0, 0)
            im = QLabel()
            im.setPixmap(QPixmap(ch).scaled(150, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            avec_image(im, ch)
            vc.addWidget(im, 0, Qt.AlignHCenter)
            case = QCheckBox(quoi)
            case.toggled.connect(self._maj)
            self.cases[(i, ch)] = case
            vc.addWidget(case, 0, Qt.AlignHCenter)
            flux.addWidget(c)
        self.v.addWidget(w)
        self.v.addWidget(_texte(_("Sa description, pour un visage inventé (sans nom de vraie personne) :")))
        t = QPlainTextEdit(self._description(b))
        t.setAccessibleName(_("Description de « {n} »", n=b["nom"]))
        t.setFixedHeight(74)
        self.descriptions[i] = t
        self.v.addWidget(t)
        faits = R.deja_filmes(self.params, self.film, b)
        if faits:
            self.v.addWidget(_texte(_("Plan(s) {l} déjà filmé(s) avec elle ou lui : avec un visage inventé, ils seraient à refaire.",
                                      l=", ".join(map(str, faits))), "#e0a030"))
        a = QWidget()
        FluxLayout(a, marge=0, espace=10)
        a.hide()
        self.apercus[i] = a
        self.v.addWidget(a)

    def _description(self, b):
        if b.get("invente"):
            return b.get("description") or ""
        from . import bibliotheque_creations as B
        e = B.lire(self.params, b["genre"], b["entree"]) or {}
        return e.get("description") or b.get("description") or ""

    def coches(self):
        return {ch for (_i, ch), c in self.cases.items() if c.isChecked()}

    def a_inventer(self):
        return [b for b in self.gens if any(c.isChecked() for (i, _ch), c in self.cases.items() if i == b["entree"])]

    def _maj(self, *_a):
        libre, n = self.tache is None, len(self.a_inventer())
        gros = {g for b in self.gens for g in b.get("gros_plans") or []}
        self.b_fiche.setEnabled(libre and bool(self.coches() & gros))
        self.b_invente.setText(_("2. Visage inventé (environ {p} $)", p=f"{R.PRIX * max(1, n):.2f}".replace(".", ",")))
        self.b_invente.setEnabled(libre and n > 0 and bool(self.params.get("clef_gemini")))
        if not self.params.get("clef_gemini"):
            self.b_invente.setToolTip(_("Il faut votre clef Gemini : Préférences › Assistant et IA"))

    def sans_gros_plans(self):
        R.sans_gros_plans(self.film, self.k, self.gens, self.coches())
        self.change = True
        self.accept()

    def revenir(self):
        R.revenir(self.film, self.k)
        self.change = True
        self.accept()

    def inventer(self):
        """Le prix est sur le bouton : le clic vaut accord."""
        gens = self.a_inventer()
        textes = {b["entree"]: self.descriptions[b["entree"]].toPlainText().strip() for b in gens}
        vide = next((b for b in gens if not textes[b["entree"]]), None)
        if self.tache is not None or not gens or vide:
            if vide:
                self.etat.setText(_("Ecrivez d'abord une description de « {n} ».", n=vide["nom"]))
            return
        params = self.params

        def travail(t):
            out = {}
            for n, b in enumerate(gens):
                out[b["entree"]] = R.inventer(params, b, textes[b["entree"]], lambda f, x="": t.avancer((n + f) / len(gens), x), t.arret_demande)
            return out
        self.tache = t = Tache(travail, _("Visage inventé"))
        self.taches.append(t)
        self.barre.show()
        t.progression.connect(lambda f, x: (self.barre.setValue(int(f * 1000)), x and self.etat.setText(x)), Qt.QueuedConnection)

        def fini(r, err):
            try:
                self.tache = None
                self.barre.hide()
                if err or not r:
                    self.etat.setText("✕ " + (texte_erreur(err)[:400] if err else _("Arrêté.")))
                else:
                    for b in gens:
                        self._montrer(b, textes[b["entree"]], *r[b["entree"]])
                    self.etat.setText(_("✓ Regardez, puis « Garder ce visage ». Rien n'est changé avant."))
                self._maj()
            except RuntimeError:
                pass
        t.fini.connect(fini, Qt.QueuedConnection)
        self._maj()
        t.start()

    def _montrer(self, b, texte, fiche, gros):
        i = b["entree"]
        self.neufs[i] = (b, texte, fiche, gros)
        a, flux = self.apercus[i], self.apercus[i].layout()
        while flux.count():
            w = flux.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        for ch in (fiche, gros):
            im = QLabel()
            im.setPixmap(QPixmap(ch).scaled(190, 110, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            avec_image(im, ch)
            flux.addWidget(im)
        g = QPushButton(_("Garder ce visage"))
        g.setStyleSheet("font-weight:600")
        g.clicked.connect(lambda: self.garder(i))
        self.garder_[i] = g
        flux.addWidget(g)
        a.show()

    def garder(self, i):
        if i not in self.neufs:
            return
        b, texte, fiche, gros = self.neufs.pop(i)
        try:
            R.garder(self.film, self.k, b, texte, fiche, gros, self.partout.isChecked())
        except OSError as e:
            self.neufs[i] = (b, texte, fiche, gros)
            self.etat.setText("✕ " + texte_erreur(e))
            return
        self.change = True
        self.garder_[i].setEnabled(False)
        self.garder_[i].setText(_("✓ Gardé"))
        for (j, ch), c in self.cases.items():
            if j == i:
                c.setChecked(False)
                c.setEnabled(False)
        if not self.neufs:
            self.accept()

    def done(self, r):
        if self.tache is not None:
            self.tache.stopper()
        super().done(r)
