"""1.4.234 : la fenêtre « Semi pro » d'un plan de l'assistant vidéo (voir semi_pro.py). Un outil en plus : le plan ne change que par
« Elle me va, je la garde » ou par le rendu final."""
import copy
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QPushButton, QRadioButton,
                               QScrollArea, QVBoxLayout, QWidget)

from . import assistant_creation as A, semi_pro as SP, sequence_ia as Q
from .cartes_assistant import aide, vider
from .langue import _
from .taches import Tache, texte_erreur
from .widgets import suivre_en_fond


class DialogueSemiPro(QDialog):
    def __init__(self, assistant, i, depart):
        super().__init__(assistant)
        from PySide6.QtGui import QPixmap
        self.ass, self.seq, self.params, self.depart = assistant, assistant.seq, assistant.params, depart
        self.pl = self.seq["plans"][i]
        self.sp = SP.donnees(self.pl)
        px = QPixmap(depart)
        self.taille = (max(1, px.width()), max(1, px.height()))
        self.trace, self.devine = SP.trace_de_base(self.seq, i, depart, self.taille, assistant._image_cartes() or "")
        self.mises, self.tache, self.taches = [], None, []
        retrouves = SP.retrouver(self.seq, i, self.trace)
        self.setWindowTitle(_("Semi pro : plan {n}", n=i + 1))
        self.resize(820, 690)
        racine = QVBoxLayout(self)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        w = QWidget()
        v = QVBoxLayout(w)
        zone.setWidget(w)
        racine.addWidget(zone, 1)
        v.addWidget(aide(_("On règle d'abord le mouvement et la caméra en gris, gratuitement. Puis un essai rapide, et le rendu final par le même modèle. "
                           "Votre plan actuel ne change pas tant que vous ne gardez pas une vidéo.")))
        self.t = QPlainTextEdit(SP.phrase(self.pl))
        self.t.setAccessibleName(_("Ce qu'on voit"))
        self.t.setFixedHeight(58)
        self.t.textChanged.connect(self._phrase)
        v.addWidget(self.t)

        v.addWidget(self._titre(_("1. La mise en scène")))
        h = QHBoxLayout()
        self.b_mises = QPushButton(_("Voir trois mises en scène (gratuit)"))
        self.b_mises.setToolTip(_("Blender, sur ce poste : le même jeu, filmé de trois façons"))
        self.b_mises.clicked.connect(lambda: self.trois())
        h.addWidget(self.b_mises)
        self.b_regler = QPushButton(_("Régler le trajet et la caméra…"))
        self.b_regler.clicked.connect(lambda: self.regler())
        h.addWidget(self.b_regler)
        self.b_placer = QPushButton(_("✨ Lire l'image : meubles et trajet ({p})", p=A.argent(A.PRIX_LECTURE)))
        self.b_placer.setToolTip(_("L'IA regarde l'image de départ : elle pose les meubles en gris, le mur du fond, la vraie place de chacun et un trajet qui contourne les meubles ; "
                                   "vous corrigez ensuite"))
        self.b_placer.clicked.connect(lambda: self.placer())
        h.addWidget(self.b_placer)
        h.addStretch(1)
        v.addLayout(h)
        self.l_mise = aide("")
        v.addWidget(self.l_mise)
        self.w_mises = QWidget()
        self.v_mises = QVBoxLayout(self.w_mises)
        self.v_mises.setContentsMargins(0, 0, 0, 0)
        self.w_mises.hide()
        v.addWidget(self.w_mises)

        v.addWidget(self._titre(_("2. Les images qui partent")))
        self.l_controle = QLabel("")
        self.l_controle.setWordWrap(True)
        v.addWidget(self.l_controle)
        h = QHBoxLayout()
        b = QPushButton(_("Continuité…"))
        b.setToolTip(_("Les objets, leur état et leur place, écrits pour tous les plans"))
        b.clicked.connect(lambda: self.continuite())
        h.addWidget(b)
        # 1.4.246 (Philippe, 01/01 : saut de plan après 6 s) : l'image du lieu se regarde, et peut rester ici
        self.a_lieu = QCheckBox(_("Envoyer l'image du lieu"))
        self.a_lieu.setToolTip(_("Elle garde la pièce pareille hors du cadre de départ. Si la vidéo saute vers une autre vue de la pièce, décochez-la et refaites un essai."))
        self.a_lieu.setChecked(not self.sp.get("sans_lieu"))
        self.a_lieu.toggled.connect(self._lieu)
        h.addWidget(self.a_lieu)
        self.b_lieu = QPushButton(_("La voir…"))
        self.b_lieu.clicked.connect(lambda: self.voir_lieu())
        h.addWidget(self.b_lieu)
        h.addStretch(1)
        v.addLayout(h)

        v.addWidget(self._titre(_("3. Le modèle : il fait l'essai, puis le final")))
        self.modele = QComboBox()
        self.modele.setAccessibleName(_("Modèle vidéo"))
        v.addWidget(self.modele)
        self.l_avis = aide("")
        v.addWidget(self.l_avis)
        v.addStretch(1)

        from .dialogues_creatif import ApercuCreation
        self.apercu = ApercuCreation(self, compact=True)
        self.apercu.b_passage.hide()
        self.apercu.zone_video.setFixedHeight(200)
        self.apercu.hide()
        racine.addWidget(self.apercu)
        self.l_change = QLabel(_("⚠ Réglages changés depuis le dernier essai : le final peut surprendre, un nouvel essai est conseillé."))
        self.l_change.setWordWrap(True)
        self.l_change.setStyleSheet("color:#e0a030")
        racine.addWidget(self.l_change)
        h = QHBoxLayout()                                    # toujours sous les yeux, même quand on fait défiler les réglages
        self.b_essai = QPushButton("")
        self.b_essai.clicked.connect(lambda: self.fabriquer(False))
        h.addWidget(self.b_essai)
        self.b_final = QPushButton("")
        self.b_final.clicked.connect(lambda: self.fabriquer(True))
        h.addWidget(self.b_final)
        h.addStretch(1)
        racine.addLayout(h)
        h = QHBoxLayout()
        self.essais = QComboBox()
        self.essais.setAccessibleName(_("Vidéos déjà faites"))
        self.essais.activated.connect(lambda _i: self._voir_essai())
        h.addWidget(self.essais)
        self.b_garder = QPushButton(_("Elle me va, je la garde"))
        self.b_garder.setToolTip(_("Cette vidéo devient la prise du plan ; l'ancienne reste dans « Prise »"))
        self.b_garder.clicked.connect(lambda: self.garder())
        h.addWidget(self.b_garder)
        self.b_comparer = QPushButton(_("Comparer au gris"))
        self.b_comparer.setToolTip(_("Le gris envoyé et la vidéo reçue, côte à côte (gratuit)"))
        self.b_comparer.clicked.connect(lambda: self.comparer())
        h.addWidget(self.b_comparer)
        h.addStretch(1)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.close)
        h.addWidget(b)
        racine.addLayout(h)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        racine.addWidget(self.etat)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        self._remplir_modeles()
        self._remplir_essais()
        self._maj()
        if retrouves:
            self.etat.setText(_("✓ {n} vidéo(s) de ce plan retrouvée(s) dans son dossier : elles sont de nouveau dans la liste.", n=retrouves))

    @staticmethod
    def _titre(t):
        lb = QLabel(t)
        lb.setStyleSheet("font-weight:600")
        return lb

    @property
    def i(self):
        """Le rang du plan, ou -1 s'il n'est plus dans la création ouverte."""
        return next((k for k, x in enumerate(self.seq["plans"]) if x is self.pl), -1) if self.ass.seq is self.seq else -1

    # ---- ce qui est affiché
    def _phrase(self):
        t = self.t.toPlainText().strip()
        self.sp["phrase"] = "" if t == (self.pl.get("action") or "").strip() else t
        self._maj()

    def _lieu(self, oui):
        self.sp["sans_lieu"] = not oui
        Q.enregistrer(self.seq)
        self._maj()

    def voir_lieu(self):
        from . import trace_plan as TP
        from .dialogues_assistant_creation import agrandir
        for c in TP.decors(self.seq, self.i, self.depart):
            agrandir(self, c)

    def _remplir_modeles(self):
        ident, self.raison = SP.conseille(self.params, self.seq, max(0, self.i), self.trace)
        for k, _f, nom in SP.modeles(self.params):
            self.modele.addItem(("★ " if k == ident else "") + nom, k)
        self.modele.setCurrentIndex(max(0, self.modele.findData(self.sp.get("modele") or ident)))
        self.modele.currentIndexChanged.connect(lambda _i: (self.sp.__setitem__("modele", self.modele.currentData()), self._maj()))
        self.conseil = ident

    def _camera(self):
        from . import trace_plan as TP
        c = str(self.trace.get("camera") or "fixe")
        qui = next((s["nom"] for s in self.trace["sujets"] if c == "suit:" + s["id"]), "")
        return _("Suit {n}", n=qui) if qui else dict(TP.CAMERAS).get(c, c)

    def _maj(self):
        if not hasattr(self, "etat") or self.i < 0:
            return
        from . import choix_moteur as CM
        ident, libre = self.modele.currentData() or "", self.tache is None
        self.l_mise.setText(_("Choisi : caméra « {c} », {d} s.", c=self._camera(), d=f"{self.trace['duree']:g}".replace(".", ",")) +
                            (" " + _("Le trajet est deviné d'après la phrase : vérifiez-le.") if self.devine else "") +
                            ("" if self.trace.get("decor") else " " + _("Les meubles ne sont pas encore en gris : « Lire l'image » les pose.")))
        self.l_controle.setText("\n".join(("✓ " if ok else "⚠ ") + t for ok, t in SP.controle(self.seq, self.i, self.depart, self.trace, self.taille, self.modele.currentData() or "")))
        from . import trace_plan as TP
        for w in (self.a_lieu, self.b_lieu):
            w.setVisible(bool(TP.decors(self.seq, self.i, self.depart)))
        petit = SP.petite_definition(ident)
        dit = [_("★ Conseillé : {r}.", r=self.raison)] if ident and ident == self.conseil else []
        dit += [CM.avis(ident)] if ident else [_("Il faut une clef fal.ai (Muse, Seedance, Kling) ou xAI (Grok) : Préférences › IA.")]
        if ident == "grok-15-ref":
            dit.append(_("Grok ne reçoit pas la vidéo grise : il passe par deux images tirées d'elle, rendues réelles par Gemini.") if
                       self.params.get("clef_gemini") else _("Sans clef Gemini, Grok n'aura que le trajet écrit, sans image imposée."))
        if ident and not petit:
            dit.append(_("Ce modèle n'a pas de petite définition : chaque essai est déjà en 720p, gardez le bon."))
        self.l_avis.setText(" ".join(dit))
        if ident:
            p = lambda final: A.argent(SP.prix(self.params, self.seq, self.i, ident, self.trace, self.depart, final))      # noqa: E731
            self.b_essai.setText(_("Essai rapide en 480p ({p})", p=p(False)) if petit else _("Fabriquer un essai en 720p ({p})", p=p(False)))
            self.b_final.setText(_("Rendu final en 720p ({p})", p=p(True)))
        else:
            self.b_essai.setText(_("Essai rapide"))
        self.b_final.setVisible(bool(petit))
        for b in (self.b_mises, self.b_regler, self.b_placer, self.b_essai, self.b_final, self.b_garder, self.b_comparer, self.a_lieu, self.t):
            b.setEnabled(libre)
        self.b_placer.setVisible(any(s["genre"] != "objet" for s in self.trace["sujets"]) and self.ass._cloud())
        self.b_essai.setEnabled(libre and bool(ident))
        self.b_final.setEnabled(libre and bool(ident))
        self.b_final.setStyleSheet("font-weight:600" if SP.essais(self.pl) else "")
        self.l_change.setVisible(SP.change_depuis(self.pl, self.trace, ident))
        faites = self.essais.count() > 0
        self.essais.setVisible(faites)
        self.b_garder.setVisible(faites)
        self.b_comparer.setVisible(os.path.isfile((self._essai() or {}).get("gris") or ""))

    def _remplir_essais(self):
        self.essais.clear()
        for n, e in enumerate(SP.essais(self.pl)):
            self.essais.addItem(_("Vidéo retrouvée {n}", n=n + 1) if e.get("retrouve") else (_("Final {n} : {m}") if e["final"] else _("Essai {n} : {m}")).format(
                n=n + 1, m=f"{e['modele'].split('-')[0].capitalize()}, {e['definition']}"), e["fichier"])
        self.essais.setCurrentIndex(self.essais.count() - 1)

    def _voir(self, video):
        if not getattr(self, "_test_sans_lecteur", False):
            self.apercu.charger(video, video=True)
        self.apercu.show()

    def _voir_essai(self):
        if self.essais.currentData():
            self._voir(self.essais.currentData())
        self._maj()

    def _essai(self):
        return next((x for x in SP.essais(self.pl) if x["fichier"] == self.essais.currentData()), None)

    def comparer(self):
        e, seq, i = copy.deepcopy(self._essai()), copy.deepcopy(self.seq), self.i
        if self.tache is None and e and os.path.isfile(e.get("gris") or ""):
            self._lancer(lambda _t: SP.comparer(seq, i, e), _("Le gris et la vidéo, côte à côte"), lambda v: (self._voir(v), self.etat.setText(
                _("Le gris envoyé est à gauche, la vidéo reçue à droite."))))

    # ---- 1. la mise en scène
    def _poser_trace(self, trace):
        self.trace, self.devine = trace, False
        if getattr(self, "g_mises", None) is not None:          # réglée à la main : aucune des trois n'est plus « la » choisie
            self.g_mises.setExclusive(False)
            for n, m in enumerate(self.mises):
                self.g_mises.button(n).setChecked(m[3] == trace)
            self.g_mises.setExclusive(True)
        self.sp["trace"] = copy.deepcopy(trace)
        Q.enregistrer(self.seq)
        self._maj()

    def _blender(self):
        """Blender est là, ou son téléchargement est accepté."""
        from . import blender
        return bool(blender.trouver(self.params)) or getattr(self, "_test_oui", None) is not None or QMessageBox.question(
            self, _("Semi pro"), _("Blender sera téléchargé une fois depuis blender.org (environ {t} Mo). Continuer ?", t=blender.TAILLE_MO)) == QMessageBox.Yes

    def trois(self):
        if self.tache is not None or not self._blender():
            return
        # 1.4.246 (Philippe, 01/01 : « on n'a plus le bureau dans ce que tu génères en automatique ») : sans lecture, pas de meubles : on le dit avant
        if not self.trace.get("decor") and self.ass._cloud() and not self.sp.get("sans_meubles") and getattr(self, "_test_oui", None) is None:
            r = self._demander_meubles()
            if r is None:
                return
            if r:
                self.placer(puis=self.trois)
                return
            self.sp["sans_meubles"] = True
        params, seq, i, trace = self.params, copy.deepcopy(self.seq), self.i, copy.deepcopy(self.trace)

        def fin(r):
            self.mises = r["mises"]
            vider(self.v_mises)
            self.g_mises = QButtonGroup(self)
            for n, (_k, titre, pourquoi, t) in enumerate(self.mises):
                b = QRadioButton(f"{n + 1}. {titre} : {pourquoi}")
                b.setChecked(t["camera"] == self.sp.get("trace", {}).get("camera") if self.sp.get("trace") else False)
                b.clicked.connect(lambda _c=False, n=n: self.choisir(n))
                self.g_mises.addButton(b, n)
                self.v_mises.addWidget(b)
            self.w_mises.show()
            self._voir(r["video"])
            self.etat.setText(_("Les trois côte à côte, de gauche à droite. Choisissez-en une ; « Régler le trajet et la caméra… » la corrige."))
        self._lancer(lambda t: SP.trois_mises(params, seq, i, trace, self.taille, self.depart, t.avancer, t.arret_demande),
                     _("Trois mises en scène en gris (gratuit)"), fin)

    def _demander_meubles(self):
        """True : lire l'image d'abord ; False : sans les meubles ; None : rien."""
        b = QMessageBox(QMessageBox.Question, _("Semi pro"), _("Les meubles de l'image ne sont pas encore dans le gris : le bureau, le fauteuil… manqueraient, et le "
                                                               "trajet pourrait les traverser. Lire l'image d'abord ?"), parent=self)
        lire = b.addButton(_("Lire l'image ({p})", p=A.argent(A.PRIX_LECTURE)), QMessageBox.AcceptRole)
        sans = b.addButton(_("Sans les meubles"), QMessageBox.DestructiveRole)
        b.addButton(QMessageBox.Cancel)
        b.exec()
        return True if b.clickedButton() is lire else False if b.clickedButton() is sans else None

    def choisir(self, n):
        self.sp["mise"] = self.mises[n][0]
        self._poser_trace(copy.deepcopy(self.mises[n][3]))

    def regler(self):
        from . import trace_plan as TP
        from .dialogues_trace_plan import DialogueTracePlan
        sujets, _a = TP.sujets_du_plan(self.seq, self.i, self.depart, self.ass._image_cartes() or "")
        d = DialogueTracePlan(self, _("Plan {n} : régler les déplacements", n=self.i + 1), self.depart, sujets, self.trace["duree"], self.trace,
                              SP.phrase(self.pl))
        d.partir(SP.phrase(self.pl))
        ok = self._test_trace(d) if hasattr(self, "_test_trace") else d.exec() == QDialog.Accepted
        self._poser_trace(d.trace)
        if ok:
            self.gris()

    def gris(self):
        """La mise en scène choisie, revue en gris."""
        if self.tache is not None or not self._blender():
            return
        params, seq, i, trace = self.params, copy.deepcopy(self.seq), self.i, copy.deepcopy(self.trace)
        self._lancer(lambda t: SP.rendre_a_voir(params, seq, i, trace, self.taille, self.depart, t.avancer, t.arret_demande),
                     _("La mise en scène en gris (gratuit)"), lambda b: (self._voir(b["video"]), self.etat.setText(_("Voici votre réglage en gris."))))

    def placer(self, puis=None):
        params, trace, texte, i = self.params, copy.deepcopy(self.trace), SP.phrase(self.pl), self.i
        if self.tache is not None or i < 0:
            return

        def fin(t):
            A.depenser(self.seq, _("Plan {n}, semi pro : trajet lu sur l'image", n=i + 1), A.PRIX_LECTURE)
            self._poser_trace(t)
            self.etat.setText(_("✓ {n} meuble(s) posé(s) en gris, trajet tracé autour : regardez les trois mises en scène, ou corrigez-le.",
                                n=len(t.get("decor") or [])))
            if puis and t.get("decor"):
                from PySide6.QtCore import QTimer
                QTimer.singleShot(0, self, puis)
        self._lancer(lambda _t: SP.lire_image(params, trace, self.taille, self.depart, texte), _("L'IA lit l'image : meubles et trajet"), fin)

    def continuite(self):
        self.ass.l_plans.setCurrentRow(self.i)
        self.ass.feuille_continuite()
        self._maj()

    # ---- 3. l'essai, le final
    def fabriquer(self, final):
        ident = self.modele.currentData()
        if self.tache is not None or not ident or self.i < 0 or not self._blender():
            return
        prix = SP.prix(self.params, self.seq, self.i, ident, self.trace, self.depart, final)
        manque = [t for ok, t in SP.controle(self.seq, self.i, self.depart, self.trace, self.taille, ident) if not ok]
        if getattr(self, "_test_oui", None) is None and QMessageBox.question(self, _("Semi pro"), (
                _("Rendu final en 720p par {m}, environ {p}.") if final else _("Essai par {m}, environ {p}.")).format(
                    m=self.modele.currentText().replace("★ ", ""), p=A.argent(prix)) + ("\n\n" + _("A savoir :") + "\n• " + "\n• ".join(manque) if manque else "") +
                "\n\n" + _("Continuer ?")) != QMessageBox.Yes:
            return
        self.sp["modele"] = ident
        params, seq, i, trace = self.params, copy.deepcopy(self.seq), self.i, copy.deepcopy(self.trace)

        def fin(e):
            e["prix"] = prix
            if e.get("cles"):
                self.sp["cles"] = e.pop("cles")
            self.sp["essais"].append(e)
            A.depenser(self.seq, (_("Plan {n}, semi pro : final") if final else _("Plan {n}, semi pro : essai")).format(n=i + 1), prix)
            Q.enregistrer(self.seq)
            self._remplir_essais()
            self._voir_essai()
            self.etat.setText(_("✓ Voici le final. « Elle me va, je la garde » le pose sur le plan.") if final else _(
                "✓ Essai prêt. Il vous va ? Gardez-le, ou lancez le final. Sinon corrigez la phrase, le trajet ou la caméra."))
        self._lancer(lambda t: SP.fabriquer(params, seq, i, ident, trace, self.taille, self.depart, final, None, t.avancer, t.arret_demande),
                     _("Semi pro, plan {n} : le final", n=i + 1) if final else _("Semi pro, plan {n} : l'essai", n=i + 1), fin)

    def garder(self):
        e, i = self._essai(), self.i
        if e is None or i < 0:
            self.etat.setText(_("Ce plan n'est plus dans la création ouverte : la vidéo est gardée dans son dossier."))
            return
        if not self.ass._defaire_d_accord(i, _("Plan {n}, semi pro", n=i + 1)):
            return
        self._arreter()
        self.pl["action"] = e["phrase"] or self.pl.get("action", "")          # le plan dit ce que montre la vidéo gardée
        self.sp["phrase"] = ""
        self.ass._poser_prise_tracee(i, e["fichier"], e["duree"], copy.deepcopy(e["trace"]), 0,
                                     _("✓ Plan {n} : la vidéo du semi pro est posée. L'ancienne prise reste dans « Prise ».", n=i + 1), e.get("dit"))
        self.close()

    # ---- calculs
    def _lancer(self, travail, texte, fin):
        t = self.tache = Tache(travail, _("Semi pro"))
        self.taches.append(t)
        suivre_en_fond(self, t, texte)
        self.etat.setText(texte + "…")
        t.progression.connect(lambda f, tx="": self.etat.setText(f"{texte} : {tx or ''} {int(f * 100)} %"), Qt.QueuedConnection)

        def fini(r, err):
            try:
                self.tache = None
                if err or r is None:
                    self.etat.setText("✕ " + texte_erreur(err)[:400] if err else _("Arrêté."))
                else:
                    fin(r)
                self._maj()
            except RuntimeError:
                pass
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()
        self._maj()

    def _arreter(self):
        try:
            self.apercu.arreter()
        except (AttributeError, RuntimeError):
            pass

    def closeEvent(self, ev):
        self._arreter()
        Q.enregistrer(self.seq)
        super().closeEvent(ev)
