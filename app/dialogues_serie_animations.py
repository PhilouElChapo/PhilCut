"""1.4.156 — fenêtre « Animations explicatives d'après ce qui est dit (série) » (voir serie_animations.py) : la série est
proposée, la première est fabriquée et posée pour accord, puis les autres dans le même style. Ctrl+Z annule chaque pose."""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)

from . import finesse as F
from . import motion as M
from . import serie_animations as S
from .langue import _
from .taches import Tache, texte_erreur

COLONNES = ("garder", "temps", "genre", "titre", "contenu", "pourquoi")


def _temps(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


class DialogueSerieAnimations(QDialog):
    def __init__(self, ed):
        super().__init__(ed)
        self.setWindowTitle(_("Animations explicatives (série)"))
        self.setWindowModality(Qt.NonModal)
        self.ed = ed
        self.items = []
        self.mots = []
        self.tache = None
        self.premiere_faite = False
        lay = QVBoxLayout(self)
        lb = QLabel(_("PhilCut lit ce qui est dit dans le film et propose une série d'animations plein écran qui aident à "
                      "comprendre : carte de chapitre à chaque point annoncé, chiffres dits, comparaisons, listes, citation, dans "
                      "le même style (« Ma charte »). La première est fabriquée et posée pour que vous la regardiez dans le film ; "
                      "une fois le style accepté, les autres suivent. Fabrication sur ce poste, gratuite ; seule la proposition "
                      "passe par l'IA en ligne (prix demandé), sinon par des règles simples."))
        lb.setWordWrap(True)
        lay.addWidget(lb)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Rythme")))
        self.c_densite = QComboBox()
        self.c_densite.addItem(_("Peu (une toutes les 45 s environ)"), "legere")
        self.c_densite.addItem(_("Normal (une toutes les 25 s environ)"), "normale")
        self.c_densite.addItem(_("Beaucoup (une toutes les 15 s environ)"), "dense")
        self.c_densite.setCurrentIndex(1)
        h.addWidget(self.c_densite)
        h.addWidget(QLabel(_("Style")))
        self.c_style = QComboBox()
        for k, n in M.VARIANTES.items():
            self.c_style.addItem(n, k)
        self.c_style.currentIndexChanged.connect(lambda i: self._style_change())
        h.addWidget(self.c_style)
        h.addWidget(QLabel(_("Moteur")))
        self.c_moteur = QComboBox()
        for k, n in S.moteurs_possibles(ed.params):
            self.c_moteur.addItem(n, k)
        self.c_moteur.currentIndexChanged.connect(lambda i: self._style_change())
        h.addWidget(self.c_moteur)
        self.x_sons = QCheckBox(_("Bruitage discret à l'entrée"))
        self.x_sons.setChecked(True)
        h.addWidget(self.x_sons)
        h.addStretch(1)
        lay.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Souhait")))
        self.e_souhait = QLineEdit()
        self.e_souhait.setPlaceholderText(_("facultatif, ex. : surtout les chiffres, une liste à la fin"))
        h.addWidget(self.e_souhait, 1)
        lay.addLayout(h)
        h = QHBoxLayout()
        self.b_proposer = QPushButton(_("1. Proposer la série"))
        self.b_proposer.clicked.connect(lambda: self.proposer())
        self.b_premiere = QPushButton(_("2. Fabriquer la première et la poser"))
        self.b_premiere.clicked.connect(lambda: self.fabriquer_premiere())
        self.b_autres = QPushButton(_("3. Style accepté : fabriquer les autres"))
        self.b_autres.clicked.connect(lambda: self.fabriquer_autres())
        self.b_arreter = QPushButton(_("■ Arrêter"))
        self.b_arreter.clicked.connect(lambda: self.arreter())
        self.b_arreter.hide()
        for b in (self.b_proposer, self.b_premiere, self.b_autres, self.b_arreter):
            h.addWidget(b)
        lay.addLayout(h)
        self.table = QTableWidget(0, len(COLONNES))
        self.table.setHorizontalHeaderLabels([_("Garder"), _("Temps"), _("Animation"), _("Titre"), _("Contenu"), _("Pourquoi")])
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.table.setMinimumHeight(240)
        self.table.itemChanged.connect(self._modifie)
        self.table.cellDoubleClicked.connect(lambda r, c: c in (1, 2, 5) and self.aller(r))
        lay.addWidget(self.table, 1)
        h = QHBoxLayout()
        self.e_remarque = QLineEdit()
        self.e_remarque.setPlaceholderText(_("Remarque sur le style de la première : « plus sobre », « textes plus gros », « plus lent »…"))
        h.addWidget(self.e_remarque, 1)
        self.b_refaire = QPushButton(_("Refaire la première ainsi"))
        self.b_refaire.clicked.connect(lambda: self.refaire_premiere())
        h.addWidget(self.b_refaire)
        self.b_retirer = QPushButton(_("Retirer la série du film"))
        self.b_retirer.clicked.connect(lambda: self.retirer())
        h.addWidget(self.b_retirer)
        lay.addLayout(h)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        lay.addWidget(self.etat)
        self.style = S.style_defaut(ed.params)
        self._style_change()
        self.resize(980, 640)
        self._maj()

    # ---------------------------------------------------------------- outils
    def _style_change(self):
        self.style["variante"] = int(self.c_style.currentData() or 0)
        self.style["moteur"] = self.c_moteur.currentData() or "maison"
        for x in self.items:
            x.pop("fichier", None)

    def _gardes(self):
        return [x for r, x in enumerate(self.items) if self.table.item(r, 0) and self.table.item(r, 0).checkState() == Qt.Checked]

    def _maj(self):
        libre = self.tache is None
        self.b_arreter.setVisible(not libre)
        self.b_proposer.setEnabled(libre)
        self.b_premiere.setEnabled(libre and bool(self.items))
        self.b_autres.setEnabled(libre and self.premiere_faite)
        self.b_refaire.setEnabled(libre and self.premiere_faite)
        self.b_retirer.setEnabled(libre)

    def _dossier(self):
        nom = "".join(ch if ch.isalnum() else "_" for ch in (getattr(self.ed.projet, "nom", "") or "film"))[:40]
        return os.path.join(M.dossier(), "serie_" + nom)

    def _duree(self):
        from .projet import fin_clip
        return max((fin_clip(c) for c in self.ed.projet.clips_piste("video")), default=0.0)

    def _lancer(self, fonction, titre, fin):
        self._gen = getattr(self, "_gen", 0) + 1
        n = self._gen
        self.tache = Tache(fonction, titre)
        self.etat.setText(f"{titre}…")
        self.tache.progression.connect(
            lambda f, t: n == self._gen and self.etat.setText(f"{titre} — {int(f * 100)} % {t or ''}"), Qt.QueuedConnection)

        def fini(res, e):
            if n != self._gen:
                return
            self.tache = None
            self._maj()
            if e is not None:
                if not isinstance(e, InterruptedError):
                    self.etat.setText(_("✕ {e}", e=texte_erreur(e)))
                return
            fin(res)
        self.tache.fini.connect(fini, Qt.QueuedConnection)
        self.tache.start()
        self._maj()
        return self.tache

    def arreter(self):
        if self.tache is not None:
            self.tache.arret = True
        self._gen = getattr(self, "_gen", 0) + 1
        self.tache = None
        self._maj()
        self.etat.setText(_("■ Arrêté. Vous pouvez recommencer."))

    def remplir(self):
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.items))
        for r, x in enumerate(self.items):
            it = QTableWidgetItem("")
            it.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            it.setCheckState(Qt.Checked)
            self.table.setItem(r, 0, it)
            for c, (v, modifiable) in enumerate(((f"{_temps(x['a'])} – {_temps(x['b'])}", False),
                                                 (M.GENRES[x["genre"]]["nom"], False), (x.get("titre", ""), True),
                                                 (S.contenu(x), True), (x.get("pourquoi", ""), False)), 1):
                y = QTableWidgetItem(v)
                if not modifiable:
                    y.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                self.table.setItem(r, c, y)
        self.table.blockSignals(False)

    def _modifie(self, it):
        col = COLONNES[it.column()]
        if col in ("titre", "contenu") and 0 <= it.row() < len(self.items):
            S.modifier(self.items[it.row()], col, it.text())

    def aller(self, r):
        if 0 <= r < len(self.items):
            self.ed.aller_a(max(0.0, self.items[r]["a"] - 1.0))

    # ---------------------------------------------------------------- étapes
    def proposer(self, demander=None, transcrire=None):
        from . import ia
        projet, params = self.ed.projet, self.ed.params
        duree = self._duree()
        if duree < 5:
            self.etat.setText(_("Il faut d'abord un film avec une voix sur la ligne de temps."))
            return None
        densite, souhait = self.c_densite.currentData(), self.e_souhait.text().strip()
        cuts = F.coupes_base(projet)
        if demander is None and ia.disponible(params) and not getattr(self, "_test_oui", False):
            deja = M.mots_montage(projet)
            if not ia.confirmer_cout(self, params, max(400, len(S.texte_mots(deja)) // 3 + 700), 0, _("la série d'animations")):
                return None

        def travail(t):
            if M.a_transcrire(projet):
                (transcrire or M.transcrire)(projet, params, lambda f, x="": t.avancer(0.7 * f, _("Transcription (sur ce poste)…")),
                                             lambda: t.arret)
            mots = M.mots_montage(projet)
            if not mots:
                raise ValueError(_("Aucune parole entendue dans le film : la série s'appuie sur ce qui est dit."))
            t.avancer(0.75, _("Proposition de la série…"))
            items, comment = S.planifier(mots, duree, params, densite, souhait, cuts, demander)
            return mots, items, comment

        def fin(res):
            self.mots, self.items, comment = res
            self.premiere_faite = False
            self.remplir()
            self._maj()
            if not self.items:
                self.etat.setText(_("Rien ne s'y prête dans ce film ({c}) : pas de point annoncé ni de chiffre dit. Essayez un "
                                    "rythme plus dense ou un souhait.", c=_("par l'IA") if comment == "ia" else _("par des règles simples")))
                return
            self.etat.setText(_("{n} animation(s) proposée(s) ({c}). Décochez celles dont vous ne voulez pas, corrigez titres et "
                                "contenus, puis étape 2.", n=len(self.items),
                                c=_("par l'IA") if comment == "ia" else _("par des règles simples")))
        return self._lancer(travail, _("Série d'animations"), fin)

    def _fabriquer(self, items, titre, fin, fabriquer_=None):
        params, style, taille, dossier, mots = self.ed.params, dict(self.style), tuple(self.ed.projet.taille), self._dossier(), self.mots

        def travail(t):
            for k, x in enumerate(items):
                if t.arret:
                    raise InterruptedError()
                S.fabriquer(params, x, style, taille, dossier, mots,
                            lambda f, tx="": t.avancer((k + f) / len(items), _("animation {i}/{n}", i=k + 1, n=len(items))),
                            lambda: t.arret, fabriquer_)
            return items
        return self._lancer(travail, titre, fin)

    def _poser(self, items):
        projet = self.ed.projet
        projet.marquer()
        n = S.poser(projet, items, self.x_sons.isChecked())
        self.ed.rafraichir()
        return n

    def fabriquer_premiere(self, fabriquer_=None):
        gardes = self._gardes()
        if not gardes:
            self.etat.setText(_("Gardez au moins une animation (case cochée)."))
            return None
        premiere = gardes[0]

        def fin(_r):
            self._poser([premiere])
            self.premiere_faite = True
            self._maj()
            self.ed.aller_a(max(0.0, premiere["a"] - 1.5))
            self.etat.setText(_("La première animation est posée à {t} : lisez le film à cet endroit. Elle vous va : étape 3. "
                                "Sinon, changez le Style ou écrivez une remarque, puis « Refaire la première ainsi ».",
                                t=_temps(premiere["a"])))
        return self._fabriquer([premiere], _("Première animation"), fin, fabriquer_)

    def refaire_premiere(self, demander=None, fabriquer_=None):
        remarque = self.e_remarque.text().strip()
        gardes = self._gardes()
        if not gardes:
            return None
        if remarque:
            from . import ia
            if demander is None and not ia.disponible(self.ed.params):
                self.etat.setText(_("La remarque écrite demande une IA en ligne (« Mes clefs IA ») ; sinon, changez « Style » "
                                    "puis « Refaire la première ainsi »."))
                return None
            try:
                a = S.fiche(gardes[0], self.style, tuple(self.ed.projet.taille))
                if demander is not None:
                    a2 = M.appliquer_ia(a, demander(remarque))
                else:
                    a2, _msg = M.corriger_ia(self.ed.params, a, _("(style seulement, ne change ni les textes ni les chiffres) {r}",
                                                                  r=remarque))
                self.style["reglages"] = dict(a2.get("reglages") or {})        # le style vaut pour toute la série
            except Exception as e:      # noqa: BLE001
                self.etat.setText(_("✕ {e}", e=texte_erreur(e)))
                return None
            self.e_remarque.clear()
        for x in self.items:
            x.pop("fichier", None)
        return self.fabriquer_premiere(fabriquer_)

    def fabriquer_autres(self, fabriquer_=None):
        gardes = self._gardes()
        if not gardes:
            return None

        def fin(_r):
            n = self._poser(gardes)
            self.etat.setText(_("✓ {n} animation(s) posée(s) sur la piste du haut, dans le même style. Chacune se déplace, se "
                                "raccourcit ou se retire comme un plan ; Ctrl+Z annule.", n=n))
        return self._fabriquer(gardes, _("Animations de la série"), fin, fabriquer_)

    def retirer(self):
        projet = self.ed.projet
        if not any(c.get("serie_anim") is not None for c in projet.clips):
            self.etat.setText(_("Aucune animation de la série n'est posée."))
            return
        projet.marquer()
        S.retirer(projet)
        self.ed.rafraichir()
        self.premiere_faite = False
        self._maj()
        self.etat.setText(_("Série retirée du film (Ctrl+Z la remet)."))
