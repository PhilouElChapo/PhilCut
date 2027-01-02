"""Préférences (jamais « Paramètres ») : Général, Apparence, Export, Assistant et IA, IA locale, Effets et Goodies (packs à
cocher), Comptes, Synchronisation, Mises à jour. Reglages communs a tous les postes ou propres a celui-ci."""
import os, subprocess, sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QTabWidget, QWidget, QFormLayout, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox,
                               QPushButton, QDialogButtonBox, QSpinBox, QFileDialog, QGroupBox, QPlainTextEdit, QMessageBox, QScrollArea, QProgressBar)

from . import blender, effets as E, goodies as GO, ia_locale, moteur, packs_ia, theme
from .config import VERSION, est_portable, dossier_donnees
from .langue import _, disponibles as langues_disponibles
from .widgets import CaseLongue as QCheckBox, a_gauche, page_a_largeur, boutons_fr, oeil
from .taches import texte_erreur



class ComboComptes(QComboBox):
    """Liste des comptes avec un premier choix « aucun » ; relue à chaque ouverture : un compte ajouté juste au-dessus
    (Comptes et synchro) y apparaît aussitôt."""

    def __init__(self, params, aucun, choisi=""):
        super().__init__()
        self.params, self.aucun = params, aucun
        self._remplir(choisi)

    def _remplir(self, choisi):
        from . import distant as D, avatars as AV
        self.blockSignals(True)
        self.clear()
        self.addItem(self.aucun, "")
        for c in self.params.get("comptes", []):
            if c.get("type") in D.TYPES:
                self.addItem(AV.icone_compte(c, self.params), D.libelle(c), c["id"])
        self.setCurrentIndex(max(0, self.findData(choisi or "")))
        self.blockSignals(False)

    def showPopup(self):
        avant = self.currentData()
        self._remplir(avant)
        if self.currentData() != avant:
            self.currentIndexChanged.emit(self.currentIndex())
        super().showPopup()

class DialoguePreferences(QDialog):
    def __init__(self, parent, params, onglet=None):
        super().__init__(parent)
        self.setWindowTitle(_("Préférences"))
        self.resize(760, 600)
        self.params = params
        self.fenetre = parent
        v = QVBoxLayout(self)
        self.onglets = QTabWidget()
        v.addWidget(self.onglets, 1)
        self._general()
        self._apparence()
        self._export()
        self._assistant()
        self._tampons()
        self._ia_locale()
        self._packs()
        self._comptes()
        self._maj()
        for i in range(self.onglets.count()):
            page_a_largeur(self.onglets.widget(i))
        self.onglets.setUsesScrollButtons(True)
        bb = boutons_fr(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
        bb.accepted.connect(self.valider)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        if onglet is not None:
            noms = [self.onglets.tabText(i) for i in range(self.onglets.count())]
            for i, n in enumerate(noms):
                if onglet.lower() in n.lower():
                    self.onglets.setCurrentIndex(i)

    def _page(self, titre):
        w = QWidget()
        f = QFormLayout(w)
        f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        z = QScrollArea()
        z.setWidgetResizable(True)
        z.setWidget(w)
        z.setFrameShape(QScrollArea.NoFrame)
        self.onglets.addTab(z, titre)
        return f

    # ---------------------------------------------------------------- Général
    def _general(self):
        f = self._page(_("Général"))
        self.auteur = QLineEdit(self.params.get("auteur", ""))
        f.addRow(_("Votre nom (crédits, écran de fin)"), self.auteur)
        self.chaine = QLineEdit(self.params.get("chaine_nom", ""))
        f.addRow(_("Nom de la chaîne / signature"), self.chaine)
        self.langue = QComboBox()
        self.langue.addItem(_("Langue du système"), "auto")
        for code, nom in langues_disponibles():
            self.langue.addItem(nom, code)
            if code == self.params.get("langue"):
                self.langue.setCurrentIndex(self.langue.count() - 1)
        f.addRow(_("Langue (relancer PhilCut)"), self.langue)
        self.machine = QLineEdit(self.params.get("machine", ""))
        f.addRow(_("Nom de ce poste"), self.machine)
        self.proxys = QCheckBox(_("Fabriquer des proxys (copies légères) à l'import — conseillé"))
        self.proxys.setChecked(self.params.get("proxys", True))
        f.addRow(self.proxys)
        h = QHBoxLayout()
        self.dossier_proxys = QLineEdit(self.params.get("dossier_proxys") or moteur.dossier_proxys(self.params))
        b = QPushButton(_("Dossier…"))
        b.clicked.connect(lambda: self._dossier(self.dossier_proxys))
        h.addWidget(self.dossier_proxys, 1)
        h.addWidget(b)
        b2 = QPushButton(_("Vider"))
        b2.clicked.connect(self._vider_proxys)
        h.addWidget(b2)
        f.addRow(_("Dossier des proxys (ce poste)"), h)
        self.ajout_auto = QCheckBox(_("Poser automatiquement le premier rush importé dans la timeline"))
        self.ajout_auto.setChecked(self.params.get("ajout_auto", True))
        f.addRow(self.ajout_auto)
        self.prevenir_modes = QCheckBox(_("Prévenir quand une vidéo importée est en HDR ou filmée en mode Log"))
        self.prevenir_modes.setChecked(self.params.get("prevenir_modes", True))
        f.addRow(self.prevenir_modes)
        self.barre_contexte = QCheckBox(_("Barre d'outils du bas selon le plan choisi"))
        self.barre_contexte.setChecked(self.params.get("barre_contexte", True) is not False)
        f.addRow(self.barre_contexte)
        self.tri_import = QComboBox()                  # 0.9.49 : tri des rushes à l'import
        for k, lib in (("proposer", _("Le proposer après chaque import")), ("toujours", _("Le faire tout seul après chaque import")),
                       ("jamais", _("Ne pas le proposer (clic droit sur les médias › Trier)"))):
            self.tri_import.addItem(lib, k)
        self.tri_import.setCurrentIndex(max(0, self.tri_import.findData(self.params.get("tri_import", "proposer"))))
        self.tri_import.setToolTip(_("Doublons, plans flous ou tremblés, son raté, silences : calculé sur ce poste, rien n'est envoyé ni retiré"))
        f.addRow(_("Tri des rushes"), self.tri_import)
        self.assoc = QCheckBox(_("Ouvrir les fichiers .philcut avec PhilCut (Windows) — les vidéos ne sont jamais associées"))
        self.assoc.setChecked(self.params.get("association_video", False))
        self.assoc.setEnabled(sys.platform == "win32")
        f.addRow(self.assoc)
        from . import secours as SC
        g = QGroupBox(_("Sauvegarde automatique"))
        fg = QFormLayout(g)
        l = QLabel(_("Une copie de chaque projet modifié est faite à intervalle régulier, sans toucher à votre fichier. Si PhilCut se "
                     "ferme mal (plantage, coupure de courant), il propose de tout récupérer au démarrage. Fichier › « Revenir à une "
                     "sauvegarde automatique » remonte aux versions précédentes."))
        l.setWordWrap(True)
        fg.addRow(l)
        self.secours_minutes = QComboBox()
        for k, lib in SC.INTERVALLES.items():
            self.secours_minutes.addItem(_(lib), k)
        self.secours_minutes.setCurrentIndex(max(0, self.secours_minutes.findData(int(self.params.get("secours_minutes", SC.INTERVALLE_DEFAUT)))))
        fg.addRow(_("Copie toutes les"), self.secours_minutes)
        self.secours_versions = QSpinBox()
        self.secours_versions.setRange(1, 30)
        self.secours_versions.setValue(int(self.params.get("secours_versions", SC.VERSIONS_DEFAUT) or 5))
        fg.addRow(_("Versions gardées par projet"), self.secours_versions)
        bs = QPushButton(_("Ouvrir le dossier des sauvegardes"))
        bs.clicked.connect(lambda: self._ouvrir(SC.dossier()))
        fg.addRow(a_gauche(bs))
        f.addRow(g)
        f.addRow(QLabel(_("<span style='color:#999'>Données de ce poste : {d}</span>", d=dossier_donnees())))

    # ---------------------------------------------------------------- Apparence
    def _apparence(self):
        f = self._page(_("Apparence"))
        self.theme = QComboBox()
        self.theme.addItem(_("Sombre (vidéo, conseillé)"), "sombre")
        self.theme.addItem(_("Clair (comme PhilPDF)"), "clair")
        self.theme.setCurrentIndex(0 if self.params.get("theme", "sombre") == "sombre" else 1)
        f.addRow(_("Thème (relancer PhilCut)"), self.theme)
        self.barre_style = QComboBox()
        for lib, st in ((_("Icône et nom"), "auto"), (_("Icône seule"), "icone"), (_("Nom seul"), "nom")):
            self.barre_style.addItem(lib, st)
            if st == self.params.get("barre_style", "auto"):
                self.barre_style.setCurrentIndex(self.barre_style.count() - 1)
        f.addRow(_("Boutons de la barre d'outils"), self.barre_style)
        self.barre_taille = QSpinBox()
        self.barre_taille.setRange(14, 40)
        self.barre_taille.setValue(int(self.params.get("barre_taille", 22)))
        f.addRow(_("Taille des icônes"), self.barre_taille)
        b = QPushButton(_("Personnaliser la barre d'outils…"))
        b.clicked.connect(lambda: self.fenetre.personnaliser_barre())
        f.addRow(a_gauche(b))
        self.volet = QComboBox()
        for lib, m in ((_("Complet"), "complet"), (_("Icônes seules"), "icones"), (_("Masqué"), "masque")):
            self.volet.addItem(lib, m)
            if m == self.params.get("volet", "complet"):
                self.volet.setCurrentIndex(self.volet.count() - 1)
        f.addRow(_("Volet de droite"), self.volet)
        self.apercu_images = QCheckBox(_("Aperçu par images (sans lecteur multimédia) — si la lecture plante ou reste noire sur ce poste"))
        self.apercu_images.setChecked(self.params.get("apercu_images", False))
        f.addRow(self.apercu_images)

    # ---------------------------------------------------------------- Export
    def _export(self):
        f = self._page(_("Export"))
        self.dest = QComboBox()
        for k, d in moteur.DESTINATIONS.items():
            self.dest.addItem(d[0], k)
            if k == self.params.get("export_destination", "youtube"):
                self.dest.setCurrentIndex(self.dest.count() - 1)
        f.addRow(_("Destination par défaut"), self.dest)
        from PySide6.QtWidgets import QDoubleSpinBox
        hf = QHBoxLayout()
        self.fondu_e, self.fondu_s = QDoubleSpinBox(), QDoubleSpinBox()
        for w, cle, defaut in ((self.fondu_e, "fondu_son_entree", 0.8), (self.fondu_s, "fondu_son_sortie", 1.2)):
            w.setRange(0.0, 10.0)
            w.setSingleStep(0.1)
            w.setSuffix(" s")
            w.setValue(float(self.params.get(cle, defaut)))
            w.setToolTip(_("Fondu donné d'office aux musiques et sons posés (0 = aucun) ; chaque plan se règle ensuite dans "
                           "l'Inspecteur. La voix n'en a jamais."))
        hf.addWidget(QLabel(_("entrée")))
        hf.addWidget(self.fondu_e)
        hf.addWidget(QLabel(_("sortie")))
        hf.addWidget(self.fondu_s)
        hf.addStretch(1)
        f.addRow(_("Fondus des sons"), hf)
        self.enc = QComboBox()
        self.enc.addItem(_("Automatique (le plus rapide disponible)"), "")
        for e in moteur.encodeurs():
            self.enc.addItem(moteur.nom_encodeur(e), e)
            if e == self.params.get("encodeur"):
                self.enc.setCurrentIndex(self.enc.count() - 1)
        f.addRow(_("Encodeur (ce poste)"), self.enc)
        f.addRow(QLabel(_("<span style='color:#999'>FFmpeg {v} · encodeurs trouvés : {e}</span>", v=moteur.version() or "?", e=", ".join(moteur.nom_encodeur(x) for x in moteur.encodeurs()))))
        # 1.4.1 : volume du film
        from . import niveau_sonore as NS
        self.son_cible = QComboBox()
        for k, lib in NS.choix_cibles():
            self.son_cible.addItem(lib, k)
        self.son_cible.setCurrentIndex(max(0, self.son_cible.findData(self.params.get("son_cible") or "auto")))
        self.son_cible.setToolTip(_("Le volume visé par défaut (EBU R128) ; chaque film peut avoir le sien (Inspecteur, barre du bas)"))
        f.addRow(_("Volume cible du film"), self.son_cible)
        self.son_normaliser = QCheckBox(_("Ramener le volume du film à la cible à l'export (conseillé)"))
        self.son_normaliser.setChecked(self.params.get("son_normaliser", True))
        self.son_normaliser.setToolTip(_("Décoché : le son est laissé tel quel ; PhilCut prévient avant l'export si le film mesuré est loin "
                                         "de la cible, avec « Corriger »"))
        f.addRow(self.son_normaliser)
        self.ducking = QCheckBox(_("Baisser automatiquement la musique sous la voix (ducking)"))
        self.ducking.setChecked(self.params.get("ducking", True))
        f.addRow(self.ducking)
        # 1.4.58 (Philippe, 07/12) : le bruitage qui va avec chaque transition, et où se place une transition
        self.son_transitions = QCheckBox(_("Poser le bruitage qui va avec chaque transition (page, whoosh, choc…)"))
        self.son_transitions.setChecked(self.params.get("son_transitions", True))
        self.son_transitions.setToolTip(_("Chaque transition reste réglable : clic droit › « Avec son bruitage »"))
        f.addRow(self.son_transitions)
        self.placement_transition = QComboBox()
        for k, lib in (("apres", _("Après la coupe")), ("avant", _("Avant la coupe")), ("centre", _("Centrée sur la coupe"))):
            self.placement_transition.addItem(lib, k)
        self.placement_transition.setCurrentIndex(max(0, self.placement_transition.findData(self.params.get("placement_transition") or "apres")))
        f.addRow(_("Une nouvelle transition se place"), self.placement_transition)
        h = QHBoxLayout()
        self.musiques = QLineEdit(self.params.get("musiques_dossier", ""))
        b = QPushButton(_("Dossier…"))
        b.clicked.connect(lambda: self._dossier(self.musiques))
        h.addWidget(self.musiques, 1)
        h.addWidget(b)
        f.addRow(_("Dossier de musiques personnel"), h)

    # ---------------------------------------------------------------- Assistant et IA
    def _assistant(self):
        f = self._page(_("Assistant et IA"))
        self.niveau = QComboBox()
        for k, lib in (("recettes", _("Recettes sans IA (gratuit, hors ligne)")), ("locale", _("IA locale (Ollama sur ce poste)")), ("cloud", _("IA cloud (Claude ou Gemini, clef API)"))):
            self.niveau.addItem(lib, k)
            if k == self.params.get("assistant_niveau", "recettes"):
                self.niveau.setCurrentIndex(self.niveau.count() - 1)
        f.addRow(_("Niveau de l'assistant"), self.niveau)
        self.consignes = QPlainTextEdit(self.params.get("ia_consignes_recette", ""))
        self.consignes.setPlaceholderText(_("Vos consignes permanentes : « toujours un plan large au début », « pas de glitch »…"))
        self.consignes.setMaximumHeight(70)
        f.addRow(_("Consignes personnelles"), self.consignes)
        g = QGroupBox(_("IA cloud"))
        fg = QFormLayout(g)
        self.moteur = QComboBox()
        for k, lib in (("claude", _("Claude d'abord, Gemini en secours")), ("gemini", _("Gemini d'abord, Claude en secours"))):
            self.moteur.addItem(lib, k)
            if k == self.params.get("ia_moteur", "claude"):
                self.moteur.setCurrentIndex(self.moteur.count() - 1)
        fg.addRow(_("Ordre"), self.moteur)
        self.pilote = QComboBox()                # 1.4.64 : l'IA qui pilote PhilCut (« Dites-le en clair », enchaînements)
        for k, lib in (("claude", "Claude"), ("gemini", "Gemini"), ("grok", "Grok (clef xAI)")):
            self.pilote.addItem(lib, k)
        self.pilote.setCurrentIndex(max(0, self.pilote.findData(self.params.get("ia_pilote") or "claude")))
        self.pilote.setToolTip(_("L'IA qui comprend vos demandes de montage et voit les vignettes des plans ; si elle ne répond pas, "
                                 "une autre qui a sa clef prend le relais"))
        fg.addRow(_("IA qui pilote PhilCut"), self.pilote)
        self.clef_claude = QLineEdit(self.params.get("clef_claude", ""))
        self.clef_claude.setEchoMode(QLineEdit.Password)
        oeil(self.clef_claude)
        fg.addRow(_("Clef Claude (sk-ant-…)"), self._avec_recharge(self.clef_claude, "anthropic"))
        self.clef_gemini = QLineEdit(self.params.get("clef_gemini", ""))
        self.clef_gemini.setEchoMode(QLineEdit.Password)
        oeil(self.clef_gemini)
        fg.addRow(_("Clef Gemini (Google AI Studio)"), self._avec_recharge(self.clef_gemini, "google"))
        self.clef_fal = QLineEdit(self.params.get("clef_fal", ""))
        self.clef_fal.setEchoMode(QLineEdit.Password)
        oeil(self.clef_fal)
        fg.addRow(_("Clef fal.ai (Kling, Seedance…)"), self._avec_recharge(self.clef_fal, "fal"))
        self.clef_higgsfield = QLineEdit(self.params.get("clef_higgsfield", ""))       # 0.9.99
        self.clef_higgsfield.setEchoMode(QLineEdit.Password)
        oeil(self.clef_higgsfield)
        fg.addRow(_("Clef Higgsfield (identifiant:secret)"), self._avec_recharge(self.clef_higgsfield, "higgsfield"))
        self.clef_xai = QLineEdit(self.params.get("clef_xai", ""))       # 1.4.38
        self.clef_xai.setEchoMode(QLineEdit.Password)
        oeil(self.clef_xai)
        fg.addRow(_("Clef xAI (Grok Imagine, vidéo)"), self._avec_recharge(self.clef_xai, "xai"))
        self.clef_heygen = QLineEdit(self.params.get("clef_heygen", ""))
        self.clef_heygen.setEchoMode(QLineEdit.Password)
        oeil(self.clef_heygen)
        fg.addRow(_("Clef HeyGen (animations dans le cloud)"), self._avec_recharge(self.clef_heygen, "heygen"))
        self.clef_modal = QLineEdit(self.params.get("clef_modal", ""))       # 1.4.96 : calcul GPU haut de gamme
        self.clef_modal.setEchoMode(QLineEdit.Password)
        oeil(self.clef_modal)
        self.clef_modal.setPlaceholderText(_("ak-…:as-… (identifiant:secret)"))
        self.clef_modal.setToolTip(_("Modal : des cartes graphiques puissantes, payées à la seconde (30 $ offerts chaque mois). "
                                     "PhilCut s'en sert seulement sur votre clic, pour un rendu haut de gamme. modal.com › Settings › "
                                     "API Tokens › New Token : recopiez l'identifiant (ak-…), deux-points, puis le secret (as-…)."))
        hmo = QHBoxLayout()
        hmo.addWidget(self.clef_modal, 1)
        b_mo = QPushButton(_("Vérifier"))
        b_mo.clicked.connect(self._verifier_modal)
        hmo.addWidget(b_mo)
        fg.addRow(_("Jeton Modal (calcul GPU haut de gamme)"), hmo)
        b_conn = QPushButton(_("Connecter une IA : obtenir et tester ma clef…"))
        b_conn.clicked.connect(self._connecter)
        b_cred = QPushButton(_("Crédits et recharges des IA…"))
        b_cred.setToolTip(_("Le crédit de chaque service, ce que PhilCut y a dépensé ce mois, et à quoi il sert"))
        b_cred.clicked.connect(self._credits)
        hc = QHBoxLayout()
        hc.addWidget(b_conn)
        hc.addWidget(b_cred)
        hc.addStretch(1)
        fg.addRow(hc)
        fg.addRow(QLabel(_("<span style='color:#999'>Rien n'est envoyé sans votre clic. Avant chaque envoi, PhilCut vérifie s'il y a des données sensibles et vous demande confirmation. "
                           "Les clefs vont dans le coffre du système, jamais dans un fichier en clair. Pour les retrouver sur vos autres postes : "
                           "Comptes et synchro › « Synchroniser aussi les mots de passe et clefs » (phrase secrète).</span>")))
        self.confirmer_cout = QCheckBox(_("Afficher le coût estimé et demander confirmation avant chaque envoi à l'IA cloud"))
        self.confirmer_cout.setChecked(self.params.get("ia_confirmer_cout", True))
        fg.addRow(self.confirmer_cout)
        self.veo = QCheckBox(_("Autoriser les plans vidéo générés par IA payante (Google, fal.ai… ; prix affiché et confirmation avant chaque plan)"))
        self.veo.setChecked(self.params.get("veo_actif", False))
        fg.addRow(self.veo)
        h = QHBoxLayout()
        self.flow = QLineEdit(self.params.get("dossier_flow", ""))
        self.flow.setPlaceholderText(_("Dossier où Flow / votre navigateur dépose les clips (Téléchargements)"))
        b = QPushButton(_("Dossier…"))
        b.clicked.connect(lambda: self._dossier(self.flow))
        h.addWidget(self.flow, 1)
        h.addWidget(b)
        fg.addRow(_("Dossier surveillé (Flow)"), h)
        f.addRow(g)
        f.addRow(QLabel(_("<span style='color:#999'>L'IA locale (modèles, test du poste, mode poste léger) se règle dans l'onglet « IA locale ».</span>")))
        f.addRow(self._groupe_creations())
        f.addRow(self._groupe_styles())

    def _groupe_creations(self):
        """Dossier des créations IA (0.9.20) : où elles sont, combien elles pèsent, nettoyage automatique."""
        from . import creations as CR
        g = QGroupBox(_("Créations de l'IA (musiques, images, clips, vidéos de l'assistant)"))
        fg = QFormLayout(g)
        n, o = CR.taille()
        intro = QLabel(_("Tout ce que l'IA crée est gardé dans ce dossier, même si le projet n'est pas enregistré : {n} fichier(s), {m} Mo. "
                         "Ce qu'un projet récent ou ouvert utilise n'est jamais supprimé.", n=n, m=round(o / 1e6, 1)))
        intro.setWordWrap(True)
        fg.addRow(intro)
        self.purge = QComboBox()
        for j, lib in CR.DUREES.items():
            self.purge.addItem(_("Ne jamais supprimer") if not j else _("Supprimer ce qui n'est utilisé par aucun projet depuis {d}", d=_(lib)), j)
        self.purge.setCurrentIndex(max(0, self.purge.findData(CR.duree(self.params))))
        fg.addRow(_("Nettoyage automatique"), self.purge)
        h = QHBoxLayout()
        bo = QPushButton(_("Ouvrir le dossier des créations"))
        bo.clicked.connect(lambda: self._ouvrir(CR.dossier()))
        bn = QPushButton(_("Nettoyer maintenant"))
        bn.clicked.connect(lambda: self._nettoyer_creations(intro))
        h.addWidget(bo)
        h.addWidget(bn)
        h.addStretch(1)
        fg.addRow(h)
        return g

    def _nettoyer_creations(self, intro):
        from . import creations as CR
        j = self.purge.currentData() or 0
        if not j:
            QMessageBox.information(self, _("Créations"), _("Choisissez d'abord une durée."))
            return
        projets = [ed.projet for ed in (self.fenetre.editeurs() if hasattr(self.fenetre, "editeurs") else [])]
        utilises = CR.en_usage(self.params, projets)
        n, o = CR.prevoir(j, utilises)
        if n and not hasattr(self, "_test_oui") and QMessageBox.question(self, _("Créations"), _(
                "{n} création(s) à supprimer : {m} Mo. Aucun projet récent ou ouvert ne les utilise. Continuer ?", n=n, m=round(o / 1e6))) != QMessageBox.Yes:
            return
        n, o = CR.nettoyer(j, utilises)
        t, ot = CR.taille()
        intro.setText(_("{n} fichier(s) supprimé(s), {m} Mo libérés. Il reste {r} création(s), {mr} Mo.", n=n, m=round(o / 1e6, 1), r=t,
                        mr=round(ot / 1e6, 1)))

    def _groupe_styles(self):
        """Mes styles (0.9.20) : les « à la manière de … » appris, modifiables."""
        from . import styles_ia as S
        g = QGroupBox(_("Styles « à la manière de »"))
        fg = QFormLayout(g)
        l = QLabel(_("Dans l'Atelier IA, écrivez « chanté à la manière de … », « un cow-boy à la … », « look de … » : PhilCut remplace le "
                     "nom par la description du style (voix, orchestre, époque, image, jeu d'acteur), car les moteurs ne connaissent pas les noms "
                     "et ne doivent pas copier une personne. {n} références connues ; celles que l'IA a transposées pour vous sont ici, "
                     "modifiables (une par ligne : nom = description en anglais).", n=len({v[0] for v in S._toutes().values()})))
        l.setWordWrap(True)
        fg.addRow(l)
        self.styles_perso = QPlainTextEdit("\n".join(f"{k} = {v}" for k, v in (self.params.get("styles_perso") or {}).items()))
        self.styles_perso.setPlaceholderText(_("ex. : mon groupe préféré = 1990s britpop, jangly guitars, nasal male vocals"))
        self.styles_perso.setMinimumHeight(80)
        fg.addRow(self.styles_perso)
        return g

    # ---------------------------------------------------------------- Tampons et extraits en ligne (0.9.9)
    def _tampons(self):
        f = self._page(_("Tampons et extraits"))
        from . import tampons as T0
        from .dialogues_tampons import AJUSTER, CADRAGES, COMMENT, QUAND, placement_defaut
        intro = QLabel(_("Les tampons vidéo sont de petites séquences toutes faites (rembobinage, « tadaa », bip…), vos propres clips et les "
                         "extraits pris en ligne. Montage › Tampons vidéo pour les poser. Ces réglages suivent sur vos autres postes "
                         "(Comptes et synchro), comme la bibliothèque, son ordre et ses favoris."))
        intro.setWordWrap(True)
        f.addRow(intro)
        g0 = QGroupBox(_("Bibliothèque des tampons"))
        f0 = QFormLayout(g0)
        dossier = T0.dossier_tampons(self.params)
        lbl = QLabel(dossier)
        lbl.setWordWrap(True)
        lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        f0.addRow(_("Dossier"), lbl)
        sync = "PhilCut" in dossier and dossier != os.path.join(dossier_donnees(), "tampons")
        n0 = QLabel(_("Sur le lieu de synchronisation : la bibliothèque, son ordre et ses favoris sont les mêmes sur tous vos postes.") if sync else
                    _("Sur ce poste seulement. Choisissez un lieu de synchronisation (Comptes et synchro) pour la retrouver sur vos autres postes."))
        n0.setWordWrap(True)
        n0.setStyleSheet("color:#9aa4b2")
        f0.addRow(n0)
        bo = QPushButton(_("Ouvrir le dossier"))
        bo.clicked.connect(lambda: self._ouvrir(dossier))
        f0.addRow(a_gauche(bo))
        self.classement_tampons = QComboBox()
        for k, lib in T0.CLASSEMENTS.items():
            self.classement_tampons.addItem(lib, k)
        self.classement_tampons.setCurrentIndex(max(0, self.classement_tampons.findData(self.params.get("tampons_classement", "perso"))))
        f0.addRow(_("Classer la bibliothèque"), self.classement_tampons)
        from . import tampons_ia as TI
        self.son_tampons = QComboBox()
        for k, lib in TI.NIVEAUX_SON.items():
            self.son_tampons.addItem(lib, k)
        self.son_tampons.setCurrentIndex(max(0, self.son_tampons.findData(self.params.get("tampons_son", "locale"))))
        f0.addRow(_("Son des tampons IA"), self.son_tampons)
        n1 = QLabel(_("« Mon ordre » : dans la fenêtre des tampons, glissez les vignettes pour les ranger, ou clic droit › Monter, Descendre, "
                      "★ Favori (toujours en tête)."))
        n1.setWordWrap(True)
        n1.setStyleSheet("color:#9aa4b2")
        f0.addRow(n1)
        f.addRow(g0)
        gp = QGroupBox(_("Poser un tampon dans le film"))
        fp = QFormLayout(gp)
        d = placement_defaut(self.params)
        self.pl_quand = QComboBox()
        for k, lib in QUAND.items():
            self.pl_quand.addItem(lib, k)
        self.pl_quand.setCurrentIndex(max(0, self.pl_quand.findData(d["quand"])))
        fp.addRow(_("Où, par défaut"), self.pl_quand)
        self.pl_comment = QComboBox()
        for k, lib in COMMENT.items():
            self.pl_comment.addItem(lib, k)
        self.pl_comment.setCurrentIndex(max(0, self.pl_comment.findData(d["comment"])))
        fp.addRow(_("Comment"), self.pl_comment)
        self.pl_ajuster = QComboBox()
        for k, lib in AJUSTER.items():
            self.pl_ajuster.addItem(lib, k)
        self.pl_ajuster.setCurrentIndex(max(0, self.pl_ajuster.findData(d["ajuster"])))
        fp.addRow(_("S'il n'a pas la durée de la partie en jaune"), self.pl_ajuster)
        self.pl_cadrage = QComboBox()
        for k, lib in CADRAGES.items():
            self.pl_cadrage.addItem(lib, k)
        self.pl_cadrage.setCurrentIndex(max(0, self.pl_cadrage.findData(d["cadrage"])))
        fp.addRow(_("S'il n'a pas le format du projet (16:9, 9:16…)"), self.pl_cadrage)
        self.pl_son = QCheckBox(_("Par-dessus : garder le son du tampon (sinon on entend le film)"))
        self.pl_son.setChecked(d["son"])
        fp.addRow(self.pl_son)
        self.pl_demander = QCheckBox(_("Toujours demander où et comment, avec ces choix proposés"))
        self.pl_demander.setChecked(d["demander"])
        fp.addRow(self.pl_demander)
        n2 = QLabel(_("La ligne rouge, c'est l'instant affiché dans l'aperçu, sur la ligne de temps. La partie en jaune se choisit par un "
                      "double-clic sur la règle des temps, au début puis à la fin."))
        n2.setWordWrap(True)
        n2.setStyleSheet("color:#9aa4b2")
        fp.addRow(n2)
        f.addRow(gp)
        # banques de vidéos et de sons libres (tampons vidéo, musiques) : clefs gratuites de l'utilisateur
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from . import coffre, tampons as T
        g2 = QGroupBox(_("Vidéos libres pour les tampons (Pixabay, Pexels)"))
        f2 = QFormLayout(g2)
        f2.addRow(QLabel(_("<span style='color:#999'>Clefs gratuites : créez un compte sur le site, copiez la clef de l'API et collez-la ici. "
                           "Elles vont dans le coffre du système et suivent sur vos autres postes si « Synchroniser aussi les mots de passe "
                           "et clefs » est coché (Comptes et synchro). Wikimedia Commons n'a pas besoin de clef.</span>")))
        self.clefs_banques = {}
        for k in ("pixabay", "pexels"):
            h = QHBoxLayout()
            champ = QLineEdit(coffre.lire(T.CLEFS[k]) or "")
            oeil(champ)
            champ.setPlaceholderText(_("Collez votre clef ici"))
            b = QPushButton(_("Créer ma clef…"))
            b.clicked.connect(lambda _c=False, k=k: QDesktopServices.openUrl(QUrl(T.PAGES_CLEF[k])))
            h.addWidget(champ, 1)
            h.addWidget(b)
            f2.addRow(_("Clef {s}", s=T.SOURCES[k]), h)
            self.clefs_banques[k] = champ
        f.addRow(g2)
        # extraits en ligne : guet des téléchargements, yt-dlp (installé au premier usage), accord sur ce qui est permis
        from . import videos_en_ligne as VL
        g3 = QGroupBox(_("Extraits en ligne (sons, films, YouTube)"))
        f3 = QFormLayout(g3)
        self.guetter_tel = QCheckBox(_("Ajouter tout seul à la bibliothèque des tampons ce que je télécharge depuis un site ouvert par PhilCut"))
        self.guetter_tel.setChecked(self.params.get("tampons_guetter", True) is not False)
        f3.addRow(self.guetter_tel)
        self.lbl_ytdlp = QLabel(_("yt-dlp installé sur ce poste.") if VL.ytdlp_installe() else
                                _("yt-dlp pas encore installé : il le sera au premier usage (Tampons vidéo › Vidéos en ligne)."))
        self.lbl_ytdlp.setWordWrap(True)
        hy = QHBoxLayout()
        hy.addWidget(self.lbl_ytdlp, 1)
        by = QPushButton(_("Mettre à jour yt-dlp") if VL.ytdlp_installe() else _("Installer yt-dlp"))
        by.clicked.connect(lambda: self._ytdlp(by))
        hy.addWidget(by)
        f3.addRow(hy)
        legal = QLabel(VL.LEGAL)
        legal.setWordWrap(True)
        legal.setTextFormat(Qt.RichText)
        legal.setStyleSheet("color:#999")
        f3.addRow(legal)
        self.accord_ytdlp = QCheckBox(VL.CONFIRMATION)
        self.accord_ytdlp.setChecked(bool(self.params.get("ytdlp_accord")))
        f3.addRow(self.accord_ytdlp)
        f.addRow(g3)
        gy = QGroupBox(_("Téléchargement des extraits YouTube"))
        fy = QFormLayout(gy)
        self.ytdlp_hauteur = QComboBox()
        for h_, lib in VL.HAUTEURS.items():
            self.ytdlp_hauteur.addItem(lib, h_)
        self.ytdlp_hauteur.setCurrentIndex(max(0, self.ytdlp_hauteur.findData(int(self.params.get("ytdlp_hauteur") or 1080))))
        fy.addRow(_("Qualité maximale"), self.ytdlp_hauteur)
        self.ytdlp_son_seul = QCheckBox(_("Cocher « Le son seulement » par défaut (répliques, musiques)"))
        self.ytdlp_son_seul.setChecked(bool(self.params.get("ytdlp_son_seul")))
        fy.addRow(self.ytdlp_son_seul)
        self.ytdlp_resultats = QSpinBox()
        self.ytdlp_resultats.setRange(10, 100)
        self.ytdlp_resultats.setValue(int(self.params.get("ytdlp_resultats") or 30))
        fy.addRow(_("Résultats par recherche"), self.ytdlp_resultats)
        f.addRow(gy)

    def _ytdlp(self, bouton):
        from . import videos_en_ligne as VL
        from .taches import Tache
        bouton.setEnabled(False)
        self.lbl_ytdlp.setText(_("Mise à jour de yt-dlp…") if VL.ytdlp_installe() else _("Installation de yt-dlp…"))
        def travail(tache):
            r = VL.mettre_a_jour_ytdlp() if VL.ytdlp_installe() else VL.installer_ytdlp(progression=lambda f: tache.avancer(f * 0.3),
                                                                                       arret=tache.arret_demande)
            if not VL.deno_installe():                  # YouTube : yt-dlp a besoin de Deno pour lire les vidéos
                VL.installer_deno(progression=lambda f: tache.avancer(0.3 + f * 0.7), arret=tache.arret_demande)
            return r
        t = Tache(travail, _("yt-dlp"))
        self._tache_ytdlp = t
        t.progression.connect(lambda f, x: self.lbl_ytdlp.setText(_("yt-dlp : {p} %", p=int(f * 100))), Qt.QueuedConnection)

        def fin(r, err):
            try:
                bouton.setEnabled(True)
                bouton.setText(_("Mettre à jour yt-dlp"))
                self.lbl_ytdlp.setText(("✕ " + texte_erreur(err)[:200]) if err else _("✓ yt-dlp installé et à jour."))
            except RuntimeError:
                pass
        t.fini.connect(fin, Qt.QueuedConnection)
        t.start()

    def _ia_commune(self):
        from .dialogues_ia_partagee import DialogueIACommune
        DialogueIACommune(self, self.params).exec()
        commun = packs_ia.dossier_commun()
        if commun:
            self.lbl_commun.setText(_("Modèles rangés dans le dossier commun des IA PhilFactory : {d}", d=commun))

    # ---------------------------------------------------------------- IA locale (portable)
    def _ia_locale(self):
        f = self._page(_("IA locale"))
        intro = QLabel(_("Tout se range dans le dossier de PhilCut : rien ne s'installe sur le poste, rien ne démarre avec le système. "
                         "Le moteur se lance seulement pendant une analyse, puis s'arrête. Rien ne quitte ce poste. "
                         "Cocher télécharge (taille indiquée), décocher libère la place ; supprimer le dossier de PhilCut efface tout."))
        intro.setWordWrap(True)
        f.addRow(intro)
        self.poste_leger = QCheckBox(_("Mode poste léger : moitié des cœurs, priorité basse (le poste reste utilisable, l'analyse est plus lente)"))
        self.poste_leger.setChecked(self.params.get("ia_poste_leger", True))
        f.addRow(self.poste_leger)
        carte = packs_ia.carte_graphique()
        self.ia_gpu = QCheckBox(_("Utiliser la carte graphique (Vulkan) : {c}", c=carte) if carte else
                                _("Utiliser la carte graphique (Vulkan) si ce poste en a une — aucune carte dédiée détectée ici"))
        self.ia_gpu.setChecked(self.params.get("ia_gpu", True))
        self.ia_gpu.setEnabled(bool(carte))
        self.ia_gpu.setToolTip(_("Bien plus rapide. Rien à installer : le moteur Vulkan est rangé dans le dossier de PhilCut ; "
                                 "si la carte ou son pilote pose problème, le processeur prend le relais."))
        f.addRow(self.ia_gpu)
        self.cases_ia = {}
        try:
            catalogue = packs_ia.modeles()
            erreur = None
        except packs_ia.ErreurIA as e:
            catalogue, erreur = {}, e
        if not catalogue:
            f.addRow(QLabel(_("Catalogue des modèles injoignable pour l'instant (hors ligne ?). Revenez ici une fois connecté. {e}", e=erreur or "")))
        etat = self.params.get("ia_locale") or {}
        conseil = etat.get("conseil") or ia_locale.modele_conseille(etat.get("materiel") or ia_locale.materiel())
        from . import essai_ia
        self.lbl_essais = {}
        # vérifier que les modèles installés marchent vraiment ici (progression visible, non bloquant)
        gv = QGroupBox(_("Vérifier les modèles installés"))
        fv = QVBoxLayout(gv)
        lv = QLabel(_("Chaque modèle fait un petit travail réel, chronométré : on sait qu'il marche sur ce poste, avec la carte graphique ou le "
                      "processeur, et en combien de temps. Vous pouvez continuer à travailler pendant le test."))
        lv.setWordWrap(True)
        fv.addWidget(lv)
        self.essai_etape = QLabel("")
        self.essai_etape.setWordWrap(True)
        self.essai_barre = QProgressBar()
        self.essai_barre.setRange(0, 1000)
        self.essai_etape.hide()
        self.essai_barre.hide()
        fv.addWidget(self.essai_etape)
        fv.addWidget(self.essai_barre)
        hv = QHBoxLayout()
        self.b_essais = QPushButton(_("Tester les modèles installés"))
        self.b_essais.clicked.connect(lambda: self._tester_modeles(None))
        self.b_essais_stop = QPushButton(_("Arrêter le test"))
        self.b_essais_stop.hide()
        hv.addWidget(self.b_essais)
        hv.addWidget(self.b_essais_stop)
        hv.addStretch(1)
        fv.addLayout(hv)
        f.addRow(gv)
        for genre, titre in packs_ia.GENRES.items():
            items = {k: m for k, m in catalogue.items() if m.get("genre") == genre}
            if not items:
                continue
            g = QGroupBox(titre)
            fg = QFormLayout(g)
            for k, m in items.items():
                deja = packs_ia.installe(k)
                taille = packs_ia.taille_texte(m.get("taille", 0))
                lib = f"{m['nom']}  —  {taille}"
                gestion = getattr(self.fenetre, "telechargements", None)
                if gestion is not None and gestion.en_file(k):
                    lib += "  ⬇ " + _("en cours de téléchargement")
                elif deja:
                    lib += "  ✓ " + _("sur ce poste")
                elif k == conseil:
                    lib += "  ★ " + _("conseillé ici")
                c = QCheckBox(lib)
                c.setChecked(deja)
                note = m.get("note") or ""
                if m.get("memoire_go"):
                    note += " " + _("Mémoire conseillée : {n} Go.", n=m["memoire_go"])
                c.setToolTip((note + "\n" + _("Source : {s}", s=m.get("source", ""))).strip())
                self.cases_ia[k] = c
                fg.addRow(c)
                if note:
                    ln = QLabel(f"<span style='color:#999'>{note.strip()}</span>")
                    ln.setWordWrap(True)
                    fg.addRow(ln)
            if genre in essai_ia.ESSAIS and any(packs_ia.installe(k) for k in items):
                if genre in ("image", "video"):
                    av = QLabel(_("Sans carte graphique dédiée, les images et vidéos IA sont lentes et le résultat reste faible."))
                    av.setWordWrap(True)
                    av.setStyleSheet("color:#e0a040")
                    fg.addRow(av)
                re_ = ResultatEssai(self.params, genre, lambda g=genre: self._tester_modeles([g]))
                re_.montrer((self.params.get("essais_ia") or {}).get(genre))
                self.lbl_essais[genre] = re_
                fg.addRow(re_)
            f.addRow(g)
        self._groupe_logiciels(f)                     # 1.4.90 : Blender, téléchargé comme les IA
        h = QHBoxLayout()
        self.lbl_place = QLabel(_("Place utilisée par l'IA locale : {t}", t=packs_ia.taille_texte(packs_ia.taille_dossier()) if packs_ia.installes() else "0"))
        bo = QPushButton(_("Ouvrir le dossier"))
        bo.clicked.connect(lambda: self._ouvrir(packs_ia.dossier()))
        bt = QPushButton(_("Voir les téléchargements…"))
        bt.setToolTip(_("Ce qui se télécharge : progression, vitesse, temps restant, file d'attente"))
        bt.clicked.connect(lambda: hasattr(self.fenetre, "voir_telechargements") and self.fenetre.voir_telechargements())
        h.addWidget(self.lbl_place, 1)
        h.addWidget(bt)
        h.addWidget(bo)
        f.addRow(h)
        self.assistant_images_par = QComboBox()        # 0.9.86 : images de contrôle de l'assistant de création
        for k, lib in (("gemini", _("Gemini : visages fidèles, environ 0,04 $ l'image")),
                       ("locale", _("IA de ce poste : gratuite, visages approximatifs")),
                       ("aucune", _("Aucune : la vidéo part directement"))):
            self.assistant_images_par.addItem(lib, k)
        self.assistant_images_par.setCurrentIndex(max(0, self.assistant_images_par.findData(
            self.params.get("assistant_images_par", "gemini"))))
        f.addRow(_("Images de contrôle de l'assistant"), self.assistant_images_par)
        # 1.4.51 (Philippe, 04/12 21h32 : « chaque fois il met Kling en conseillé alors que c'est Grok qui fonctionne le mieux ;
        # qui choisit, où puis-je le paramétrer ») : le moteur vidéo de départ de l'assistant se choisit ici
        from . import generateurs_video as GV
        self.assistant_moteur = QComboBox()
        self.assistant_moteur.addItem(_("Le dernier utilisé (sinon celui que conseille PhilCut)"), "")
        self.assistant_moteur.addItem(_("IA de ce poste (gratuite ; plans courts, personnages peu fidèles)"), "locale")
        for m in sorted(GV.disponibles(self.params), key=lambda m: m["nom"].lower()):
            self.assistant_moteur.addItem(m["nom"], m["id"])
        self.assistant_moteur.setCurrentIndex(max(0, self.assistant_moteur.findData(self.params.get("assistant_moteur", ""))))
        self.assistant_moteur.setToolTip(_("Le moteur choisi d'office à l'étape « 3. Les plans » d'une nouvelle création ; chaque "
                                           "création garde ensuite le sien, et la liste de l'étape le change"))
        f.addRow(_("Moteur vidéo de l'assistant"), self.assistant_moteur)
        self.assistant_compositeur = QComboBox()       # 1.4.52
        self.assistant_compositeur.addItem(_("Gemini : jusqu'à 8 images de référence, environ 0,04 $ l'image"), "gemini")
        self.assistant_compositeur.addItem(_("Grok Imagine Image : même famille que la vidéo Grok, 5 images de référence, environ 0,04 $"),
                                           "grok")
        self.assistant_compositeur.setCurrentIndex(max(0, self.assistant_compositeur.findData(
            self.params.get("assistant_compositeur", "gemini"))))
        f.addRow(_("Images de départ composées par"), self.assistant_compositeur)
        self.sequence_continue = QCheckBox(_("Faire d'un seul calcul les plans d'un même moment"))   # 0.9.90
        self.sequence_continue.setToolTip(_("Kling O3 : les plans entre deux images clefs (15 s au plus) sont fabriqués "
                                            "ensemble, les gestes s'enchaînent sans arrêt ; décoché : plan par plan."))
        self.sequence_continue.setChecked(bool(self.params.get("sequence_continue", True)))
        f.addRow("", self.sequence_continue)
        self.assistant_pas_a_pas = QCheckBox(_("Assistant vidéo : construire pas à pas (un plan à la fois)"))   # 1.4.26
        self.assistant_pas_a_pas.setToolTip(_("Chaque plan part de la dernière image du plan d'avant, que vous choisissez "
                                              "après l'avoir regardé ; décoché : toutes les images puis toutes les vidéos "
                                              "d'un coup. Se change aussi à l'étape « 3. Les plans » de chaque création."))
        self.assistant_pas_a_pas.setChecked(bool(self.params.get("assistant_pas_a_pas", True)))
        f.addRow("", self.assistant_pas_a_pas)
        self.assistant_realisateur = QCheckBox(_("Le Réalisateur enchaîne tout (arrêts : brouillon, prix)"))   # 0.9.98
        self.assistant_realisateur.setToolTip(_("Dans l'assistant de création : bibliothèque prise par les noms, plans, images "
                                                "clefs et brouillon enchaînés ; décoché : étape par étape."))
        from .assistant_creation import REALISATEUR_DEFAUT
        self.assistant_realisateur.setChecked(bool(self.params.get("assistant_realisateur", REALISATEUR_DEFAUT)))
        f.addRow("", self.assistant_realisateur)
        self.aide_ia_niveau = QComboBox()                # 1.1.12 : l'aide par discussion
        from . import assistant_creation as _AC
        for k, lib in _AC.niveaux(self.params):
            self.aide_ia_niveau.addItem(lib, k)
        self.aide_ia_niveau.setCurrentIndex(max(0, self.aide_ia_niveau.findData(self.params.get("aide_ia_niveau") or "")))
        f.addRow(_("Aide par discussion : répondre avec"), self.aide_ia_niveau)
        self.aide_ia_capture = QCheckBox(_("Joindre d'office la capture de PhilCut à chaque question"))
        self.aide_ia_capture.setChecked(bool(self.params.get("aide_ia_capture", True)))
        f.addRow("", self.aide_ia_capture)
        self.aide_ia_piloter = QCheckBox(_("Piloter avec moi, étape par étape"))   # 1.4.98
        self.aide_ia_piloter.setToolTip(_("L'aide agit dans PhilCut une étape à la fois : vous cliquez « Suivant » à chaque fois. "
                                          "Elle ne clique jamais un bouton payant : elle vous le montre."))
        self.aide_ia_piloter.setChecked(bool(self.params.get("aide_ia_piloter", False)))
        f.addRow("", self.aide_ia_piloter)
        hm = QHBoxLayout()                             # 0.9.99 : animations (motion design)
        self.motion_moteur = QComboBox()
        from . import motion as MO
        for k, d in MO.MOTEURS.items():
            self.motion_moteur.addItem(d["nom"], k)
        self.motion_moteur.setCurrentIndex(max(0, self.motion_moteur.findData(self.params.get("motion_moteur") or "maison")))
        hm.addWidget(self.motion_moteur, 1)
        bc = QPushButton(_("Ma charte…"))
        bc.clicked.connect(self._charte)
        hm.addWidget(bc)
        f.addRow(_("Animations : moteur"), hm)
        self.motion_libre_moteur = QComboBox()        # 1.1.2 : moteur des animations libres (écrites par l'IA), au choix
        from . import motion_libre as ML_
        for k in ML_.MOTEURS_LIBRES:
            self.motion_libre_moteur.addItem(ML_.NOMS_MOTEURS[k], k)
        self.motion_libre_moteur.setCurrentIndex(max(0, self.motion_libre_moteur.findData(
            self.params.get("motion_libre_moteur") or "hyperframes")))
        self.motion_libre_moteur.setToolTip(_("L'IA écrit l'animation pour ce moteur ; on peut en changer pour chaque animation"))
        f.addRow(_("Animations libres : écrites pour"), self.motion_libre_moteur)
        hl = QHBoxLayout()                              # 1.1.6 : bruitages et calage sur la musique (cochés d'office)
        self.motion_libre_bruitages = QCheckBox(_("Bruitages placés par l'IA"))
        self.motion_libre_bruitages.setChecked(bool(self.params.get("motion_libre_bruitages", True)))
        self.motion_libre_caler = QCheckBox(_("Calée sur la musique du film"))
        self.motion_libre_caler.setChecked(bool(self.params.get("motion_libre_caler", True)))
        hl.addWidget(self.motion_libre_bruitages)
        self.motion_sons_a_part = QCheckBox(_("Sons posés à part"))
        self.motion_sons_a_part.setToolTip(_("Poser séparément l'image, les bruitages et la musique (volumes réglables)"))
        self.motion_sons_a_part.setChecked(bool(self.params.get("motion_sons_a_part", True)))
        hl.addWidget(self.motion_sons_a_part)
        hl.addWidget(self.motion_libre_caler)
        hl.addStretch(1)
        f.addRow("", hl)
        self.motion_fond_images = QComboBox()          # 1.4.177 : retrait du fond des images ajoutées « telles quelles »
        for lib, val in ((_("Me demander"), "demander"), (_("Toujours retirer le fond"), "oui"), (_("Ne jamais retirer"), "non")):
            self.motion_fond_images.addItem(lib, val)
        self.motion_fond_images.setCurrentIndex(max(0, self.motion_fond_images.findData(
            self.params.get("motion_fond_images") or "demander")))
        f.addRow(_("Image avec un fond :"), self.motion_fond_images)
        hp = QHBoxLayout()                              # 1.1.16 : motion design IA, look pro
        self.motion_pro_dessins = QCheckBox(_("Vrais dessins (Gemini)"))
        self.motion_pro_dessins.setChecked(bool(self.params.get("motion_pro_dessins", True)))
        self.motion_pro_videos = QCheckBox(_("Effets réalistes en vidéo IA"))
        self.motion_pro_videos.setChecked(bool(self.params.get("motion_pro_videos", True)))
        self.motion_pro_blocs = QCheckBox(_("Blocs éprouvés (HyperFrames)"))
        self.motion_pro_blocs.setChecked(bool(self.params.get("motion_pro_blocs", True)))
        for w in (self.motion_pro_dessins, self.motion_pro_videos, self.motion_pro_blocs):
            hp.addWidget(w)
        hp.addStretch(1)
        f.addRow(_("Motion design IA : look pro"), hp)
        self.motion_pro_3d = QCheckBox(_("3D, physique et effets pixel"))        # 1.3.1
        self.motion_pro_3d.setChecked(bool(self.params.get("motion_pro_3d", True)))
        f.addRow("", self.motion_pro_3d)
        hp2 = QHBoxLayout()
        from PySide6.QtWidgets import QSpinBox
        self.motion_pro_tours = QSpinBox()
        self.motion_pro_tours.setRange(0, 3)
        self.motion_pro_tours.setValue(int(self.params.get("motion_pro_tours", 2)))
        hp2.addWidget(QLabel(_("Relectures")))
        hp2.addWidget(self.motion_pro_tours)
        self.motion_pro_modele = QComboBox()
        for k, lib in (("auto", _("Selon la complexité")), ("rapide", _("Rapide (moins cher)")), ("meilleur", _("Le meilleur"))):
            self.motion_pro_modele.addItem(lib, k)
        self.motion_pro_modele.setCurrentIndex(max(0, self.motion_pro_modele.findData(self.params.get("motion_pro_modele") or "auto")))
        hp2.addWidget(QLabel(_("Modèle qui écrit")))
        hp2.addWidget(self.motion_pro_modele, 1)
        f.addRow("", hp2)
        self.motion_pro_video = QComboBox()
        self.motion_pro_video.addItem(_("Le premier disponible"), "")
        from . import generateurs_video as _GV
        for m in _GV.modeles(self.params):
            if not m.get("references"):
                self.motion_pro_video.addItem(m["nom"], m["id"])
        self.motion_pro_video.setCurrentIndex(max(0, self.motion_pro_video.findData(self.params.get("motion_pro_video") or "")))
        f.addRow(_("Effets vidéo faits par"), self.motion_pro_video)
        self.motion_pro_guide = QComboBox()                  # 1.4.93 : qui suit le brouillon 3D
        self.motion_pro_guide.addItem(_("Le plus fidèle disponible"), "")
        for m in _GV.guides(self.params):
            self.motion_pro_guide.addItem(m["nom"], m["id"])
        self.motion_pro_guide.setCurrentIndex(max(0, self.motion_pro_guide.findData(self.params.get("motion_pro_guide") or "")))
        f.addRow(_("Plan 3D guidé fait par"), self.motion_pro_guide)
        from . import eclate_recette as _ER                  # 1.4.251 : l'éclaté du motion, même moteur que l'Atelier image
        self.motion_pro_eclate, self.motion_pro_details = QComboBox(), QComboBox()
        self.motion_pro_eclate.addItem(_("Pièces détaillées, inventées par l'IA (Blender)"), "blender")
        self.motion_pro_eclate.addItem(_("Comme le Piper du 23/12 (OmniPart ou volumes simples)"), "avant")
        for k, lib, _n in _ER.NIVEAUX:
            self.motion_pro_details.addItem(lib, k)
        self.motion_pro_eclate.setCurrentIndex(max(0, self.motion_pro_eclate.findData(self.params.get("motion_pro_eclate") or "blender")))
        self.motion_pro_details.setCurrentIndex(max(0, self.motion_pro_details.findData(self.params.get("motion_pro_details") or "riche")))
        f.addRow(_("Eclaté"), self.motion_pro_eclate)
        f.addRow(_("Nombre de détails"), self.motion_pro_details)
        self.remotion_licence = QCheckBox(_("J'ai droit à la licence gratuite de Remotion (ou j'ai une licence entreprise)"))
        self.remotion_licence.setToolTip(_("Gratuite pour un particulier, une structure de 3 personnes au plus ou une association ; "
                                           "au-delà, licence entreprise Remotion obligatoire"))
        self.remotion_licence.setChecked(bool(self.params.get("remotion_licence")))
        f.addRow("", self.remotion_licence)
        from . import pantin_ia as _PI                     # 1.3.0 : style proposé pour un nouveau personnage animé
        self.pantin_style = QComboBox()
        for k, n in _PI.liste_styles():
            self.pantin_style.addItem(n, k)
        self.pantin_style.setCurrentIndex(max(0, self.pantin_style.findData(self.params.get("pantin_style") or "plat")))
        self.pantin_style.setToolTip(_("Proposé quand vous créez un personnage animé ; vous pouvez le changer à chaque fois"))
        f.addRow(_("Personnage animé : style"), self.pantin_style)
        h = QHBoxLayout()                              # 0.9.85 : mises à jour des IA (locales et cloud)
        self.ia_maj_verifier = QCheckBox(_("Chercher les mises à jour des IA (une fois par semaine, jamais installées sans vous)"))
        self.ia_maj_verifier.setChecked(self.params.get("ia_maj_verifier", True))
        self.ia_maj_verifier.setToolTip(_("Moteurs et modèles de l'IA locale, adresses et prix des IA cloud. Quand il y a du nouveau, "
                                          "la barre du bas le dit ; vous cochez ce que vous voulez dans « Mises à jour des IA »."))
        bm = QPushButton(_("Mises à jour des IA…"))
        bm.clicked.connect(lambda: hasattr(self.fenetre, "maj_ia") and self.fenetre.maj_ia())
        h.addWidget(self.ia_maj_verifier, 1)
        h.addWidget(bm)
        f.addRow(h)
        hc = QHBoxLayout()                                # 0.9.46 : dossier commun à tous les logiciels PhilFactory
        commun = packs_ia.dossier_commun()
        self.lbl_commun = QLabel(_("Modèles rangés dans le dossier commun des IA PhilFactory : {d}", d=commun) if commun else
                                 _("Modèles rangés dans le dossier de PhilCut (pas encore de dossier commun PhilFactory)."))
        self.lbl_commun.setWordWrap(True)
        hc.addWidget(self.lbl_commun, 1)
        bc = QPushButton(_("Dossier commun des IA PhilFactory…"))
        bc.setToolTip(_("Un modèle n'est téléchargé qu'une fois pour PhilCut, PhilMusic, PhilPic… : vous choisissez où il est rangé."))
        bc.clicked.connect(self._ia_commune)
        hc.addWidget(bc)
        f.addRow(hc)
        g2 = QGroupBox(_("Test de ce poste"))
        fl = QFormLayout(g2)
        self.lbl_locale = QLabel(etat.get("avis") or _("Pas encore testé. Le test regarde le matériel, démarre le moteur, chronomètre une petite question, puis l'arrête."))
        self.lbl_locale.setWordWrap(True)
        fl.addRow(self.lbl_locale)
        mat = etat.get("materiel")
        if mat:
            fl.addRow(QLabel(_("<span style='color:#999'>{s} · {p} ({c} cœurs) · {m} Go · {g}{v}</span>", s=mat.get("systeme"), p=mat.get("processeur", "")[:40], c=mat.get("coeurs"),
                               m=mat.get("memoire_go"), g=mat.get("gpu") or _("carte inconnue"), v=f" {mat.get('vram_go')} Go" if mat.get("vram_go") else "")))
        self.b_test = QPushButton(_("Tester l'IA locale maintenant"))
        self.b_test.clicked.connect(self._tester_locale)
        fl.addRow(a_gauche(self.b_test))
        f.addRow(g2)

    def _ouvrir(self, chemin):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(chemin))

    def _charte(self):
        from .dialogues_motion import DialogueCharte
        DialogueCharte(self, self.params).exec()

    def _avec_recharge(self, champ, fournisseur):
        """1.0.1 : la clef et, à côté, « Recharger… » qui ouvre la page du compte chez le service."""
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(champ, 1)
        b = QPushButton(_("Recharger…"))
        b.setToolTip(_("Ouvre la page de votre compte pour ajouter du crédit"))
        b.clicked.connect(lambda _c=False, f=fournisseur: self._recharger(f))
        h.addWidget(b)
        self.__dict__.setdefault("boutons_recharge", {})[fournisseur] = b
        return w

    def _recharger(self, fournisseur):
        from . import generateurs_video as GV
        url = GV.PAGES_CREDIT.get(fournisseur)
        if getattr(self, "_test_ouvert", None) is not None:
            self._test_ouvert.append(url)
            return
        import webbrowser
        webbrowser.open(url)

    def _credits(self):
        par = self.parent()
        if par is not None and hasattr(par, "credits_ia"):
            return par.credits_ia()
        from .dialogues_credits import DialogueCredits
        d = DialogueCredits(self, self.params)
        d.show()
        return d

    def _verifier_modal(self):
        """Le jeton Modal est-il bon ? (une petite demande à Modal, gratuite)."""
        from . import calcul_modal as CM
        from PySide6.QtWidgets import QMessageBox
        ok, texte = CM.verifier(self.clef_modal.text().strip())
        (QMessageBox.information if ok else QMessageBox.warning)(self, _("Jeton Modal"), texte)
        return ok

    def _connecter(self):
        from .dialogues_connexion_ia import DialogueConnexionIA
        from .ia import nettoyer_clef
        for k, champ in (("clef_claude", self.clef_claude), ("clef_gemini", self.clef_gemini), ("clef_fal", self.clef_fal),
                         ("clef_higgsfield", self.clef_higgsfield), ("clef_heygen", self.clef_heygen), ("clef_xai", self.clef_xai),
                         ("clef_modal", self.clef_modal)):
            self.params[k] = nettoyer_clef(champ.text())
        d = DialogueConnexionIA(self, self.params)
        if d.exec() == QDialog.Accepted:
            self.clef_claude.setText(self.params.get("clef_claude", ""))
            self.clef_gemini.setText(self.params.get("clef_gemini", ""))
            self.clef_fal.setText(self.params.get("clef_fal", ""))
            self.clef_higgsfield.setText(self.params.get("clef_higgsfield", ""))
            self.clef_heygen.setText(self.params.get("clef_heygen", ""))
            self.clef_xai.setText(self.params.get("clef_xai", ""))

    def _tester_modeles(self, genres=None):
        from . import essai_ia
        from .taches import Tache
        import time as _t
        self.params["ia_gpu"] = self.ia_gpu.isChecked()
        genres = genres or essai_ia.genres_installes(self.params)
        if not genres:
            self.essai_etape.setText(_("Aucun modèle installé à tester : cochez-en un ci-dessous."))
            self.essai_etape.show()
            return
        t = Tache(lambda tache: essai_ia.tester_tout(self.params, genres, tache.avancer, tache.arret_demande), _("Test des modèles d'IA"))
        self._tache_essais = t
        from . import activite
        activite.centre().suivre(t, _("Test des modèles d'IA locale"))
        if hasattr(self.fenetre, "taches"):
            self.fenetre.taches.append(t)
        t0 = _t.monotonic()
        self.b_essais.setEnabled(False)
        self.b_essais_stop.show()
        try:
            self.b_essais_stop.clicked.disconnect()
        except (RuntimeError, TypeError):
            pass
        self.b_essais_stop.clicked.connect(t.stopper)
        self.essai_etape.setText(_("Préparation du test…"))
        self.essai_etape.show()
        for g in genres:
            if g in self.lbl_essais:
                self.lbl_essais[g].en_cours(_("En attente du test…") if len(genres) > 1 else "")
        rang = {g: i for i, g in enumerate(genres)}
        self.essai_barre.setValue(0)
        self.essai_barre.show()

        def prog(f, texte):
            try:
                e = int(_t.monotonic() - t0)
                self.essai_barre.setValue(int(f * 1000))
                self.essai_barre.setFormat(_("{p} % · temps écoulé {t}", p=int(f * 100), t=f"{e // 60}:{e % 60:02d}"))
                if texte:
                    self.essai_etape.setText(texte)
                i = min(len(genres) - 1, int(f * len(genres)))           # le modèle testé en ce moment montre son avancement
                g = genres[i]
                if g in self.lbl_essais:
                    sous = texte.split(" : ", 1)[-1] if texte else ""
                    self.lbl_essais[g].avancer(f * len(genres) - i, sous)
            except RuntimeError:
                pass

        def fin(res, err):
            self.params.enregistrer()
            try:
                self.b_essais.setEnabled(True)
                self.b_essais_stop.hide()
                self.essai_barre.hide()
                for g, r in (res or {}).items():
                    if g in self.lbl_essais:
                        self.lbl_essais[g].montrer(r)
                for g in genres:                                   # interrompu : on remet le résultat précédent
                    if g not in (res or {}) and g in self.lbl_essais:
                        self.lbl_essais[g].montrer((self.params.get("essais_ia") or {}).get(g))
                ok = sum(1 for r in (res or {}).values() if r.get("ok"))
                self.essai_etape.setText(_("Test interrompu : {e}", e=err) if err else
                                         _("Test terminé : {o} modèle(s) sur {n} fonctionnent.", o=ok, n=len(res or {})))
            except RuntimeError:
                pass
        t.progression.connect(prog, Qt.QueuedConnection)
        t.fini.connect(fin, Qt.QueuedConnection)
        t.start()

    def _tester_locale(self):
        from .taches import Tache
        self.params["ia_poste_leger"] = self.poste_leger.isChecked()
        self.params["ia_gpu"] = self.ia_gpu.isChecked()
        self.lbl_locale.setText(_("Test en cours : démarrage du moteur et chargement du modèle (jusqu'à quelques minutes)…"))
        self.b_test.setEnabled(False)
        t = Tache(lambda tache: ia_locale.tester(self.params), _("Test IA locale"))
        self._tache_test = t
        from . import activite
        activite.centre().suivre(t, _("Test de l'IA locale sur ce poste"))
        if hasattr(self.fenetre, "taches"):
            self.fenetre.taches.append(t)

        def fin(res, err):
            if not err:
                self.params["ia_locale"] = res
                self.params.enregistrer()
            try:                    # la fenêtre des préférences a pu être fermée entre-temps
                self.b_test.setEnabled(True)
                self.lbl_locale.setText(_("Test interrompu : {e}", e=err) if err else res.get("avis", ""))
            except RuntimeError:
                pass
        t.fini.connect(fin)
        t.start()

    # ---------------------------------------------------------------- Effets et Goodies (packs)
    def _packs(self):
        f = self._page(_("Effets et Goodies"))
        f.addRow(QLabel(_("Tous les effets sont listés dans PhilCut. Ceux qui demandent un téléchargement se cochent ici : cocher télécharge sur ce poste, décocher libère la place. "
                          "Le catalogue se met à jour en ligne.")))
        self.cases_packs = {}
        coches = set(self.params.get("effets_coches") or [])
        for k, p in E.PACKS.items():
            if p.get("ia"):
                pret = packs_ia.modele_actif(p["ia"]) is not None
                f.addRow(QLabel(f"{p['nom']}  —  " + (_("✓ sur ce poste") if pret else _("se règle dans l'onglet « IA locale »"))))
                continue
            c = QCheckBox(f"{p['nom']}  —  {p.get('taille', '')}")
            c.setToolTip(p.get("description", ""))
            c.setChecked(k in coches)
            self.cases_packs[k] = c
            f.addRow(c, QLabel(f"<span style='color:#999'>{p.get('description', '')}</span>"))
        f.addRow(QLabel(_("<b>Packs de Goodies</b>")))
        self.cases_goodies = {}
        gc = set(self.params.get("goodies_coches") or ["aviation", "maison"])
        for k, p in GO.PACKS.items():
            c = QCheckBox(p["nom"])
            c.setToolTip(p["description"])
            c.setChecked(k in gc)
            self.cases_goodies[k] = c
            f.addRow(c, QLabel(f"<span style='color:#999'>{p['description']}</span>"))
        b = QPushButton(_("Chercher de nouveaux effets en ligne"))
        b.clicked.connect(lambda: QMessageBox.information(self, _("Catalogue"), _("{n} effet(s) ajouté(s).", n=E.catalogue_en_ligne())))
        f.addRow(a_gauche(b))

    # ---------------------------------------------------------------- Comptes et synchro (repris de PhilPDF)
    def _comptes(self):
        f = self._page(_("Comptes et synchro"))
        try:
            from .dialogues_distant import PanneauComptes
            self.panneau_comptes = PanneauComptes(self, self.params)
            f.addRow(self.panneau_comptes)
        except Exception as e:      # noqa: BLE001
            self.panneau_comptes = None
            f.addRow(QLabel(_("Comptes indisponibles : {e}", e=e)))
        self.synchro = QCheckBox(_("Synchroniser les projets ouverts et les préférences entre mes postes"))
        self.synchro.setChecked(self.params.get("synchro", True))
        f.addRow(self.synchro)
        # 1.4.220 (Philippe, 27/12 : « oui, mais si case cochée, et case copie automatique quand PhilCut ne fait rien »)
        self.synchro_modeles = QCheckBox(_("Synchroniser aussi les modèles de voix appris (environ 400 Mo chacun)"))
        self.synchro_modeles.setToolTip(_("Décochée : ils restent sur ce poste. Rien n'est jamais supprimé, ni ici ni là-bas."))
        self.synchro_modeles.setChecked(bool(self.params.get("synchro_modeles", False)))
        f.addRow(self.synchro_modeles)
        self.synchro_modeles_repos = QCheckBox(_("Seulement quand PhilCut ne fait rien"))
        self.synchro_modeles_repos.setToolTip(_("Aucun calcul, aucune lecture, souris immobile depuis une minute. Vers Google Drive, la copie "
                                                "part par morceaux et reprend où elle s'était arrêtée ; vers les autres lieux, d'un seul tenant."))
        self.synchro_modeles_repos.setChecked(bool(self.params.get("synchro_modeles_repos", True)))
        self.synchro_modeles_repos.setEnabled(self.synchro_modeles.isChecked())
        self.synchro_modeles.toggled.connect(self.synchro_modeles_repos.setEnabled)
        hr = QHBoxLayout()
        hr.addSpacing(22)
        hr.addWidget(self.synchro_modeles_repos, 1)
        f.addRow(hr)
        self.synchro_secrets = QCheckBox(_("Synchroniser aussi les mots de passe et clefs (chiffrés par une phrase secrète)"))
        self.synchro_secrets.setChecked(self.params.get("synchro_secrets", False))
        f.addRow(self.synchro_secrets)
        # 0.9.62 (comme PhilPDF) : la phrase secrète se voit et se règle ici ; cocher la case la demande tout de suite
        self.etat_secrets = QLabel("")
        self.etat_secrets.setWordWrap(True)
        f.addRow(self.etat_secrets)
        hs = QHBoxLayout()
        self.b_phrase = QPushButton(_("Phrase secrète…"))
        self.b_phrase.clicked.connect(self._phrase)
        hs.addWidget(self.b_phrase)
        self.b_changer_phrase = QPushButton(_("Changer la phrase ou l'indice…"))
        self.b_changer_phrase.clicked.connect(self._changer_phrase)
        hs.addWidget(self.b_changer_phrase)
        hs.addStretch(1)
        f.addRow(hs)
        ns = QLabel(_("Les clefs des IA (Claude, Gemini, fal.ai), de Pixabay et Pexels, et les mots de passe et autorisations de vos "
                      "comptes passent à vos autres postes dans un fichier chiffré (AES) avec une phrase secrète que vous choisissez, "
                      "la même sur tous vos postes : sans elle, le fichier est illisible, même pour le Drive. Chaque poste la "
                      "demande une seule fois et la garde dans son coffre ; elle ne voyage jamais. L'indice, que vous écrivez, "
                      "vous aide à vous en souvenir."))
        ns.setWordWrap(True)
        ns.setStyleSheet("color:#9aa4b2")
        f.addRow(ns)
        self.synchro_secrets.toggled.connect(self._secrets_coche)
        self._maj_secrets()
        f.addRow(self._groupe_roles())
        h = QHBoxLayout()
        be = QPushButton(_("Exporter les préférences…"))
        be.clicked.connect(lambda: self.fenetre.exporter_reglages(self))
        bi = QPushButton(_("Importer des préférences…"))
        bi.clicked.connect(lambda: self.fenetre.importer_reglages())
        h.addWidget(be)
        h.addWidget(bi)
        h.addStretch(1)
        f.addRow(h)
        f.addRow(self._groupe_appareils())

    def _maj_secrets(self):
        from . import reglages
        e = reglages.etat_secrets(self.params)
        if not e["phrase_ici"]:
            if e["fichier"]:
                t = _("Vos autres postes partagent déjà des mots de passe et clefs : donnez la phrase secrète une fois pour les "
                      "reprendre ici.") + (" " + _("Indice : « {i} ».", i=e["indice"]) if e["indice"] else "")
            else:
                t = _("Pas encore de phrase secrète : elle vous sera demandée en cochant la case.")
            self.etat_secrets.setStyleSheet("color:#e3b341")
        else:
            t = _("✓ Phrase secrète gardée dans le coffre de ce poste.") + (" " + _("Indice : « {i} ».", i=e["indice"]) if e["indice"] else "")
            if e["lisible"]:
                t += " " + _("Partagés : {l}.", l=", ".join(e["noms"]) or _("rien pour l'instant"))
                if e["date"]:
                    import datetime as _dt
                    try:
                        q = _dt.datetime.fromisoformat(e["date"][:19]).strftime("%d/%m/%Y %H:%M")
                    except ValueError:
                        q = e["date"][:16]
                    t += " " + _("Dernier envoi : {d} ({m}).", d=q, m=e["machine"])
            elif e["fichier"]:
                t += " " + _("⚠ Le fichier partagé ne s'ouvre pas avec cette phrase (changée sur un autre poste ?) : « Phrase secrète… ».")
            self.etat_secrets.setStyleSheet("color:#7fd18b")
        self.etat_secrets.setText(t)
        self.b_changer_phrase.setEnabled(e["phrase_ici"])
        self.b_phrase.setText(_("Donner la phrase secrète…") if e["fichier"] and not e["lisible"] else _("Phrase secrète…"))

    def _phrase(self):
        """Choisir la phrase (premier poste) ou la redonner (fichier déjà partagé par un autre poste)."""
        from . import reglages
        from .dialogues_phrase import demander_phrase
        e = reglages.etat_secrets(self.params)
        if e["phrase_ici"] and (e["lisible"] or not e["fichier"]):
            return self._changer_phrase()
        ok = demander_phrase(self, self.params, nouvelle=not e["fichier"])
        if ok:
            self.params["synchro_secrets"] = True
            self.synchro_secrets.blockSignals(True)
            self.synchro_secrets.setChecked(True)
            self.synchro_secrets.blockSignals(False)
        self._maj_secrets()
        return ok

    def _changer_phrase(self):
        from .dialogues_phrase import changer_phrase
        ok = changer_phrase(self, self.params)
        self._maj_secrets()
        return ok

    def _secrets_coche(self, on):
        """Cocher demande la phrase tout de suite (comme PhilPDF) ; annuler décoche."""
        from . import coffre, reglages
        if not on or coffre.lire(reglages.PHRASE):
            self._maj_secrets()
            return
        self.params["synchro_secrets"] = True
        if not self._phrase():
            self.params["synchro_secrets"] = False
            self.synchro_secrets.blockSignals(True)
            self.synchro_secrets.setChecked(False)
            self.synchro_secrets.blockSignals(False)
        self._maj_secrets()

    def _groupe_roles(self):
        """Rôles des comptes (0.9.58, comme PhilPDF) : les réglages se synchronisent sur un compte, les projets se déposent
        et se retrouvent sur un autre, les rushes (gros fichiers) sur un troisième si l'on veut."""
        g = QGroupBox(_("Rôle de chaque compte"))
        fg = QFormLayout(g)
        intro = QLabel(_("Un compte n'a pas forcément le même rôle qu'un autre : par exemple Google Drive pour les réglages, pCloud "
                         "pour les projets et les rushes. Ajoutez d'abord vos comptes dans la liste ci-dessus."))
        intro.setWordWrap(True)
        fg.addRow(intro)
        # réglages : le lieu de synchronisation
        from . import miroir
        c = miroir.compte_drive(self.params)
        lieu = miroir.libelle_compte(c) if c else (self.params.get("drive") or _("aucun : chaque poste reste indépendant"))
        self.lieu_synchro = QLabel(lieu)
        self.lieu_synchro.setWordWrap(True)
        b = QPushButton(_("Choisir…"))
        b.setToolTip(_("L'emplacement de synchronisation des réglages, de la session et de la bibliothèque entre vos postes"))
        b.clicked.connect(lambda: self.fenetre.bienvenue(seulement_synchro=True))
        fg.addRow(_("Réglages et session"), self._ligne(self.lieu_synchro, b))
        # projets : le compte « préféré » de PhilPDF
        self.projets_compte = ComboComptes(self.params, _("Ce poste seulement (dossier Vidéos)"), self.params.get("compte_prefere") or "")
        self.projets_compte.setToolTip(_("Fichier › « Ouvrir un projet depuis un emplacement » et « Enregistrer le projet vers un "
                                         "emplacement » proposent ce compte d'abord ; un projet ouvert depuis un compte y retourne "
                                         "à chaque Enregistrer."))
        fg.addRow(_("Projets (déposer, retrouver)"), self.projets_compte)
        self.projets_dossier = QLineEdit(self.params.get("projets_dossier") or "/PhilCut/Projets")
        self.projets_dossier.setToolTip(_("Dossier des projets sur ce compte, le même pour tous vos postes ; créé au premier envoi"))
        bp = QPushButton(_("Choisir…"))
        bp.clicked.connect(lambda: self._choisir_dossier(self.projets_compte, self.projets_dossier))
        lp = self._ligne(self.projets_dossier, bp)
        fg.addRow(_("Dossier des projets"), lp)
        self.projets_compte.currentIndexChanged.connect(lambda *_a: lp.setEnabled(bool(self.projets_compte.currentData())))
        lp.setEnabled(bool(self.projets_compte.currentData()))
        # rushes : grand espace
        self.rushs_compte = ComboComptes(self.params, _("Le lieu de synchronisation (comme les réglages)"),
                                         self.params.get("rushs_compte") or "")
        self.rushs_compte.setToolTip(_("Copies légères et originaux des rushes envoyés pour vos autres postes, et « Importer des "
                                       "rushes depuis un emplacement » : un compte avec beaucoup d'espace (pCloud, kDrive, NAS…)"))
        fg.addRow(_("Rushes (gros fichiers)"), self.rushs_compte)
        self.rushs_dossier = QLineEdit(self.params.get("rushs_dossier") or "/PhilCut")
        self.rushs_dossier.setToolTip(_("Dossier d'échange des rushes sur ce compte, le même pour tous vos postes. Il est créé "
                                        "au premier envoi s'il n'existe pas ; les copies vont dans son sous-dossier « Medias »."))
        br = QPushButton(_("Choisir…"))
        br.clicked.connect(lambda: self._choisir_dossier(self.rushs_compte, self.rushs_dossier))
        lr = self._ligne(self.rushs_dossier, br)
        fg.addRow(_("Dossier d'échange des rushes"), lr)
        self.rushs_compte.currentIndexChanged.connect(lambda *_a: lr.setEnabled(bool(self.rushs_compte.currentData())))
        lr.setEnabled(bool(self.rushs_compte.currentData()))
        return g

    @staticmethod
    def _ligne(champ, bouton):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(champ, 1)
        h.addWidget(bouton)
        return w

    def _choisir_dossier(self, combo, champ):
        """Parcourt le compte choisi (pCloud, kDrive…) pour désigner un dossier."""
        cid = combo.currentData()
        if not cid:
            return
        from .dialogues_distant import DialogueParcourir
        d = DialogueParcourir(self, self.params, mode="dossier", compte_id=cid, dossier=champ.text().strip() or None)
        d.comptes.setEnabled(False)
        if d.exec() == QDialog.Accepted and d.choisi:
            champ.setText(d.choisi)

    def _groupe_appareils(self):
        """Projets entre vos appareils (0.9.35) : copies légères, créations IA déposées, espace PhilCut, transparence."""
        g = QGroupBox(_("Projets entre vos appareils (PC, téléphone, tablette)"))
        fg = QFormLayout(g)
        intro = QLabel(_("Un projet ne contient que des liens vers vos vidéos : chaque appareil les retrouve tout seul (même dossier, "
                         "Téléchargements, Drive…). Pour monter ailleurs sans l'original, PhilCut peut déposer une copie légère "
                         "(720p) sur le Drive ; il le propose, il ne le fait jamais d'office."))
        intro.setWordWrap(True)
        fg.addRow(intro)
        self.proposer_copie = QCheckBox(_("Proposer la copie légère 720p sur le Drive à l'enregistrement d'un projet"))
        self.proposer_copie.setChecked(self.params.get("proposer_copie_legere", True))
        fg.addRow(self.proposer_copie)
        self.creations_drive = QComboBox()
        for k, lib in (("demander", _("Demander à l'enregistrement du projet")), ("toujours", _("Toujours (sans demander)")),
                       ("jamais", _("Jamais"))):
            self.creations_drive.addItem(lib, k)
        self.creations_drive.setCurrentIndex(max(0, self.creations_drive.findData(self.params.get("creations_drive", "demander"))))
        self.creations_drive.setToolTip(_("Une création IA déposée sur le Drive se reprend sur vos autres appareils sans être "
                                          "refaite ni payée une deuxième fois."))
        fg.addRow(_("Déposer les créations IA sur le Drive"), self.creations_drive)
        self.drive_jours = QComboBox()
        for j in (30, 90, 365):
            self.drive_jours.addItem(_("Proposer de supprimer ce qui n'a pas servi depuis {d}", d={30: _("30 jours"), 90: _("90 jours"),
                                                                                                   365: _("1 an")}[j]), j)
        self.drive_jours.setCurrentIndex(max(0, self.drive_jours.findData(int(self.params.get("drive_purge_jours", 90) or 90))))
        fg.addRow(_("Espace PhilCut sur le Drive"), self.drive_jours)
        b = QPushButton(_("Analyser l'espace PhilCut sur le Drive…"))
        b.clicked.connect(lambda: self.fenetre.espace_drive())
        fg.addRow(a_gauche(b))
        self.alpha = QCheckBox(_("Superpositions avec transparence (vidéos alpha : lucioles, feux d'artifice, cadres animés…)"))
        self.alpha.setChecked(self.params.get("superpositions_alpha", True))
        fg.addRow(self.alpha)
        note = QLabel(_("<span style='color:#c98a00'>Attention : certains téléphones Android lisent mal ces vidéos (fond noir, saccades). "
                        "Décochée, PhilCut n'utilise que les superpositions dessinées ou calculées : quelques effets ne sont alors "
                        "pas proposés. Ce réglage suit sur tous vos appareils.</span>"))
        note.setWordWrap(True)
        fg.addRow(note)
        return g

    # ---------------------------------------------------------------- Mises a jour
    def _maj(self):
        f = self._page(_("Mises à jour"))
        self.maj_auto = QCheckBox(_("Vérifier au démarrage (une fois par jour) ; la mise à jour est proposée, jamais imposée"))
        self.maj_auto.setChecked(self.params.get("maj_auto", True))
        f.addRow(self.maj_auto)
        self.maj_source = QComboBox()
        self.maj_source.addItem(_("GitHub (PhilouElChapo/PhilCut)"), "github")
        self.maj_source.addItem(_("Dossier synchronisé (Drive, NAS)"), "dossier")
        self.maj_source.setCurrentIndex(0 if self.params.get("maj_source", "github") == "github" else 1)
        f.addRow(_("Source"), self.maj_source)
        b = QPushButton(_("Vérifier maintenant"))
        b.clicked.connect(lambda: self.fenetre.verifier_maj(silencieux=False))
        f.addRow(a_gauche(b))
        f.addRow(QLabel(_("<span style='color:#999'>PhilCut {v} · FFmpeg {f} · Les moteurs open source sont surveillés chaque semaine sur GitHub : une nouvelle version recompilée et testée vous est proposée.</span>", v=VERSION, f=moteur.version() or "?")))

    # ---------------------------------------------------------------- outils
    def _dossier(self, champ):
        p = QFileDialog.getExistingDirectory(self, _("Choisir un dossier"), champ.text() or os.path.expanduser("~"))
        if p:
            champ.setText(p)

    def _vider_proxys(self):
        d = self.dossier_proxys.text()
        n = 0
        try:
            for f in os.listdir(d):
                if f.endswith(".mp4"):
                    os.remove(os.path.join(d, f))
                    n += 1
        except OSError:
            pass
        QMessageBox.information(self, _("Proxys"), _("{n} proxy(s) supprimé(s). Ils seront refaits à la demande.", n=n))

    def valider(self):
        p = self.params
        p["creations_purge_jours"] = self.purge.currentData() or 0
        p["proposer_copie_legere"] = self.proposer_copie.isChecked()
        p["compte_prefere"] = self.projets_compte.currentData() or None
        p["projets_dossier"] = self.projets_dossier.text().strip() or "/PhilCut/Projets"
        p["rushs_compte"] = self.rushs_compte.currentData() or ""
        p["rushs_dossier"] = self.rushs_dossier.text().strip() or "/PhilCut"
        p["creations_drive"] = self.creations_drive.currentData()
        p["drive_purge_jours"] = self.drive_jours.currentData() or 90
        p["superpositions_alpha"] = self.alpha.isChecked()
        p["secours_minutes"] = self.secours_minutes.currentData() or 0
        p["secours_versions"] = self.secours_versions.value()
        if hasattr(self.fenetre, "regler_sauvegarde_auto"):
            self.fenetre.regler_sauvegarde_auto()
        perso = {}
        for ligne in self.styles_perso.toPlainText().splitlines():
            if "=" in ligne:
                k, v = ligne.split("=", 1)
                if k.strip() and v.strip():
                    perso[k.strip()] = v.strip()
        p["styles_perso"] = perso
        p["auteur"] = self.auteur.text().strip()
        p["chaine_nom"] = self.chaine.text().strip()
        p["langue"] = self.langue.currentData()
        p["machine"] = self.machine.text().strip() or p.get("machine")
        p["tampons_guetter"] = self.guetter_tel.isChecked()
        p["ytdlp_accord"] = self.accord_ytdlp.isChecked()
        p["ytdlp_hauteur"] = self.ytdlp_hauteur.currentData()
        p["ytdlp_son_seul"] = self.ytdlp_son_seul.isChecked()
        p["ytdlp_resultats"] = self.ytdlp_resultats.value()
        p["tampons_classement"] = self.classement_tampons.currentData()
        p["tampons_son"] = self.son_tampons.currentData()
        p["tampons_placement"] = {"quand": self.pl_quand.currentData(), "comment": self.pl_comment.currentData(),
                                  "ajuster": self.pl_ajuster.currentData(), "son": self.pl_son.isChecked(), "demander": self.pl_demander.isChecked(),
                                  "cadrage": self.pl_cadrage.currentData()}
        p["proxys"] = self.proxys.isChecked()
        p["dossier_proxys"] = self.dossier_proxys.text().strip()
        p["ajout_auto"] = self.ajout_auto.isChecked()
        p["prevenir_modes"] = self.prevenir_modes.isChecked()
        p["barre_contexte"] = self.barre_contexte.isChecked()
        p["tri_import"] = self.tri_import.currentData()
        if self.assoc.isChecked() != p.get("association_video", False):
            from .config import associer_projets
            try:
                associer_projets(self.assoc.isChecked())
            except Exception:
                pass
        p["association_video"] = self.assoc.isChecked()
        p["theme"] = self.theme.currentData()
        p["barre_style"] = self.barre_style.currentData()
        p["barre_taille"] = self.barre_taille.value()
        p["volet"] = self.volet.currentData()
        p["apercu_images"] = self.apercu_images.isChecked()
        p["export_destination"] = self.dest.currentData()
        p["encodeur"] = self.enc.currentData()
        p["fondu_son_entree"] = round(self.fondu_e.value(), 2)
        p["fondu_son_sortie"] = round(self.fondu_s.value(), 2)
        from .export import regler_fondus
        regler_fondus(p)
        p["ducking"] = self.ducking.isChecked()
        p["son_transitions"] = self.son_transitions.isChecked()
        p["placement_transition"] = self.placement_transition.currentData()
        p["son_cible"] = self.son_cible.currentData() or "auto"
        p["son_normaliser"] = self.son_normaliser.isChecked()
        p["musiques_dossier"] = self.musiques.text().strip()
        p["assistant_niveau"] = self.niveau.currentData()
        p["ia_consignes_recette"] = self.consignes.toPlainText().strip()
        p["ia_moteur"] = self.moteur.currentData()
        p["ia_pilote"] = self.pilote.currentData()
        p["clef_claude"] = self.clef_claude.text().strip()
        from . import coffre, tampons as T
        for k, champ in getattr(self, "clefs_banques", {}).items():      # clefs Pixabay, Pexels : coffre du système
            v = champ.text().strip()
            if v != (coffre.lire(T.CLEFS[k]) or ""):
                coffre.enregistrer(T.CLEFS[k], v) if v else coffre.supprimer(T.CLEFS[k])
        p["clef_gemini"] = self.clef_gemini.text().strip()
        p["clef_fal"] = self.clef_fal.text().strip()
        p["clef_higgsfield"] = self.clef_higgsfield.text().strip()
        p["clef_heygen"] = self.clef_heygen.text().strip()
        p["clef_modal"] = self.clef_modal.text().strip()
        p["clef_xai"] = self.clef_xai.text().strip()
        p["veo_actif"] = self.veo.isChecked()
        p["ia_confirmer_cout"] = self.confirmer_cout.isChecked()
        p["dossier_flow"] = self.flow.text().strip()
        avant = set(p.get("effets_coches") or [])
        apres = {k for k, c in self.cases_packs.items() if c.isChecked()}
        p["effets_coches"] = sorted(apres)
        p["goodies_coches"] = sorted(k for k, c in self.cases_goodies.items() if c.isChecked())
        p["synchro"] = self.synchro.isChecked()
        p["synchro_modeles"] = self.synchro_modeles.isChecked()
        p["synchro_modeles_repos"] = self.synchro_modeles_repos.isChecked()
        p["synchro_secrets"] = self.synchro_secrets.isChecked()
        p["maj_auto"] = self.maj_auto.isChecked()
        p["maj_source"] = self.maj_source.currentData()
        if self.panneau_comptes is not None and hasattr(self.panneau_comptes, "appliquer"):
            try:
                self.panneau_comptes.appliquer()
            except Exception:
                pass
        p["ia_poste_leger"] = self.poste_leger.isChecked()
        p["ia_gpu"] = self.ia_gpu.isChecked()
        if hasattr(self, "ia_maj_verifier"):
            p["ia_maj_verifier"] = self.ia_maj_verifier.isChecked()
        if hasattr(self, "assistant_images_par"):
            p["assistant_images_par"] = self.assistant_images_par.currentData()
        if hasattr(self, "assistant_moteur"):
            p["assistant_moteur"] = self.assistant_moteur.currentData() or ""
        if hasattr(self, "assistant_compositeur"):
            p["assistant_compositeur"] = self.assistant_compositeur.currentData() or "gemini"
        if hasattr(self, "sequence_continue"):
            p["sequence_continue"] = self.sequence_continue.isChecked()
        if hasattr(self, "assistant_pas_a_pas"):
            p["assistant_pas_a_pas"] = self.assistant_pas_a_pas.isChecked()
        if hasattr(self, "assistant_realisateur"):
            p["assistant_realisateur"] = self.assistant_realisateur.isChecked()
        if hasattr(self, "aide_ia_niveau"):
            p["aide_ia_niveau"] = self.aide_ia_niveau.currentData()
            p["aide_ia_capture"] = self.aide_ia_capture.isChecked()
            p["aide_ia_piloter"] = self.aide_ia_piloter.isChecked()
        if hasattr(self, "motion_moteur"):
            p["motion_moteur"] = self.motion_moteur.currentData()
            p["motion_libre_moteur"] = self.motion_libre_moteur.currentData()
            p["motion_libre_bruitages"] = self.motion_libre_bruitages.isChecked()
            p["motion_sons_a_part"] = self.motion_sons_a_part.isChecked()
            p["motion_fond_images"] = self.motion_fond_images.currentData()
            p["motion_pro_dessins"] = self.motion_pro_dessins.isChecked()
            p["motion_pro_videos"] = self.motion_pro_videos.isChecked()
            p["motion_pro_blocs"] = self.motion_pro_blocs.isChecked()
            p["motion_pro_3d"] = self.motion_pro_3d.isChecked()
            p["motion_pro_tours"] = self.motion_pro_tours.value()
            p["motion_pro_modele"] = self.motion_pro_modele.currentData()
            p["motion_pro_eclate"] = self.motion_pro_eclate.currentData()
            p["motion_pro_details"] = self.motion_pro_details.currentData()
            p["motion_pro_video"] = self.motion_pro_video.currentData()
            p["motion_pro_guide"] = self.motion_pro_guide.currentData()
            p["motion_libre_caler"] = self.motion_libre_caler.isChecked()
            p["remotion_licence"] = self.remotion_licence.isChecked()
            p["pantin_style"] = self.pantin_style.currentData()
        gestion = getattr(self.fenetre, "telechargements", None)
        a_installer = [k for k, c in self.cases_ia.items() if c.isChecked() and not packs_ia.installe(k)
                       and not (gestion is not None and gestion.en_file(k))]
        a_retirer = [k for k, c in self.cases_ia.items() if not c.isChecked() and packs_ia.installe(k)]
        bl_installer, bl_retirer = self._blender_a_faire(gestion)
        if a_installer or a_retirer or bl_installer or bl_retirer:
            lignes = []
            if bl_installer:
                lignes.append(_("Télécharger {n} depuis blender.org dans le dossier de PhilCut (environ {t} Mo).",
                                n=blender.nom(), t=blender.TAILLE_MO))
            if bl_retirer:
                lignes.append(_("Retirer de ce poste : {l}.", l=blender.nom()))
            if a_installer:
                total = sum(packs_ia.a_telecharger(k) for k in a_installer)
                lignes.append(_("Télécharger dans le dossier de PhilCut : {l} ({t} en tout).", l=", ".join(packs_ia.modeles()[k]["nom"] for k in a_installer),
                                t=packs_ia.taille_texte(total)))
            if a_retirer:
                lignes.append(_("Retirer de ce poste : {l}.", l=", ".join((packs_ia.etat().get(k) or {}).get("nom", k) for k in a_retirer)))
            if QMessageBox.question(self, _("IA locale"), "\n\n".join(lignes) + "\n\n" + _("Continuer ?")) != QMessageBox.Yes:
                return
            for k in a_retirer:
                packs_ia.supprimer(k)
            if bl_retirer:
                blender.supprimer()
        p.enregistrer()
        if p.get("synchro_secrets"):                 # clefs et mots de passe vers les autres postes : phrase secrète une fois
            from . import coffre, reglages
            from .dialogues_phrase import demander_phrase
            if not coffre.lire(reglages.PHRASE):
                deja = reglages.chemin_secrets(p) and os.path.exists(reglages.chemin_secrets(p))
                demander_phrase(self, p, nouvelle=not deja)
            else:
                reglages.synchro_secrets_auto(p)
        for k in apres - avant:
            self.fenetre.telecharger_pack(k)
        if a_installer:
            self.fenetre.installer_ia(a_installer)
        if bl_installer and gestion is not None:
            gestion.ajouter([blender.CLE])
            if not a_installer and hasattr(self.fenetre, "voir_telechargements"):
                self.fenetre.voir_telechargements()
        self.accept()

    # ------------------------------------------------------------------ 1.4.90 : Blender dans les Préférences
    def _groupe_logiciels(self, f):
        g = QGroupBox(_("Logiciels libres utilisés par PhilCut"))
        fg = QFormLayout(g)
        gestion = getattr(self.fenetre, "telechargements", None)
        ici = blender.installe_ici()
        choisi = self.params.get("blender_chemin") or ""
        ailleurs = "" if ici else (choisi if os.path.isfile(choisi) else next(iter(blender._installes_poste()), ""))
        lib = f"{blender.nom()}  —  {blender.TAILLE_MO} Mo"
        if gestion is not None and gestion.en_file(blender.CLE):
            lib += "  ⬇ " + _("en cours de téléchargement")
        elif ici:
            lib += "  ✓ " + _("sur ce poste")
        elif ailleurs:
            lib += "  ✓ " + _("déjà installé sur ce poste")
        self.case_blender = QCheckBox(lib)
        self.case_blender.setChecked(bool(ici or ailleurs or (gestion is not None and gestion.en_file(blender.CLE))))
        self.case_blender.setEnabled(not ailleurs)            # celui du poste n'est pas à PhilCut : on n'y touche pas
        self.case_blender.setToolTip(_("Sert au brouillon 3D du motion design IA (plan 3D guidé). Source : blender.org"))
        fg.addRow(self.case_blender)
        note = QLabel("<span style='color:#999'>" + (
            _("Trouvé sur ce poste : {c}. PhilCut s'en sert tel quel.", c=ailleurs) if ailleurs else
            _("Sert au brouillon 3D du motion design IA : la caméra et les gestes d'un plan 3D guidé, rendus gratuitement "
              "sur ce poste. Décochez pour le retirer.")) + "</span>")
        note.setWordWrap(True)
        fg.addRow(note)
        f.addRow(g)

    def _blender_a_faire(self, gestion):
        c = getattr(self, "case_blender", None)
        if c is None or not c.isEnabled():
            return False, False
        ici = bool(blender.installe_ici())
        en_file = gestion is not None and gestion.en_file(blender.CLE)
        return c.isChecked() and not ici and not en_file, (not c.isChecked()) and ici


class ResultatEssai(QWidget):
    """Résultat du test d'un modèle, lisible : une ligne verte ou rouge (marche ou non, en combien de temps), sur quoi et
    quand, le bouton « Tester » ; en cas d'échec, la cause en clair et les solutions en boutons (PanneauDiagnostic)."""

    def __init__(self, params, genre, tester):
        super().__init__()
        from .dialogues_diagnostic import PanneauDiagnostic
        self.genre = genre
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 4, 0, 4)
        self.ligne = QLabel("")
        self.ligne.setWordWrap(True)
        v.addWidget(self.ligne)
        self.sous = QLabel("")
        self.sous.setWordWrap(True)
        self.sous.setStyleSheet("color:#9aa4b2")
        v.addWidget(self.sous)
        # test en cours : on le dit tout de suite (l'ancien résultat disparaît), avec sa progression
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.setMaximumHeight(12)
        self.barre.setTextVisible(False)
        self.barre.hide()
        v.addWidget(self.barre)
        self.panneau = PanneauDiagnostic(self, params, reessayer=tester)
        from PySide6.QtWidgets import QSizePolicy
        self.panneau.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        v.addWidget(self.panneau)
        from . import essai_ia
        self.b_tester = QPushButton(_("Tester ce modèle"))
        self.b_tester.setToolTip(_("Fait un petit travail réel avec ce modèle et chronomètre : {q}", q=essai_ia.ESSAIS.get(genre, "")))
        self.b_tester.clicked.connect(tester)
        v.addLayout(a_gauche(self.b_tester))
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)

    def _relayout(self):
        """Le cadre grandit ou rétrécit avec son contenu : rien ne s'écrase dans le groupe ni dans la page."""
        w = self
        while w is not None:
            if w.layout() is not None:
                w.layout().invalidate()
                w.layout().activate()
            w.updateGeometry()
            w = w.parentWidget()

    def en_cours(self, texte=""):
        self.panneau.hide()
        self.sous.hide()
        self.ligne.setStyleSheet("color:#c8ced8;font-weight:600")
        self.ligne.setText("⏳ " + (texte or _("Test en cours…")))
        self.barre.setValue(0)
        self.barre.show()
        self.b_tester.setEnabled(False)
        self._relayout()

    def avancer(self, f, texte=""):
        self.barre.setValue(int(max(0.0, min(1.0, f)) * 1000))
        if texte:
            self.ligne.setText("⏳ " + texte)

    def montrer(self, r):
        from . import essai_ia
        self.barre.hide()
        self.b_tester.setEnabled(True)
        self.ligne.setText(essai_ia.resume(r))
        couleur = "#9aa4b2" if not r else ("#5bd27a" if r.get("ok") else "#ff8a80")
        self.ligne.setStyleSheet(f"color:{couleur};font-weight:600")
        self.sous.setText(essai_ia.sous_titre(r))
        self.sous.setVisible(bool(r))
        if r and not r.get("ok") and r.get("message") != _("Test arrêté."):
            self.panneau.montrer(r.get("detail") or r.get("message", ""), self.genre, r.get("journal") or None, r.get("moteur") or None,
                                 r.get("peripherique") or "")
        else:
            self.panneau.hide()
        self._relayout()

    def setText(self, texte):              # compatibilité : ancien libellé simple
        self.ligne.setText(texte)
