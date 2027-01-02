"""La fenetre principale de PhilCut : onglet Accueil + un onglet par projet, menus, barre personnalisable, session
partagee entre postes, mises a jour proposees, Fabrique, export, sous-titres, musique.

Memes regles que PhilPDF : rien de bloquant au demarrage, propositions laissees sur l'Accueil, encart de
progression non bloquant, journaux depuis l'Aide, mises a jour proposees jamais imposees."""
import datetime, os, posixpath, subprocess, sys, webbrowser

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QKeySequence, QDesktopServices
from PySide6.QtWidgets import (QMainWindow, QTabWidget, QMessageBox, QFileDialog, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QPushButton, QDialogButtonBox, QPlainTextEdit, QApplication, QInputDialog, QMenu, QWidget)

from . import mise_a_jour, moteur, outils as O, theme, fabrique as FAB
from .accueil import PageAccueil
from .config import Parametres, VERSION, est_portable, EXTENSION_PROJET, est_video, est_audio, est_image, dossier_donnees
from .editeur import Editeur, Encart
from .widgets import question_fr
from .icones import icone, logo
from .langue import _
from .projet import Projet
from .taches import Tache
from .widgets import boutons_fr
from .taches import texte_erreur


def resume_notes(notes, n=4):
    """Les quelques nouveautés de la dernière version (puces « - » du premier « ### ») au lieu des notes brutes."""
    import html as H
    lignes, dans = [], False
    for l in (notes or "").splitlines():
        l = l.strip()
        if l.startswith("### "):
            if dans:
                break
            dans = True
            continue
        if dans and l.startswith("- "):
            lignes.append("• " + H.escape(l[2:]))
    return "<br>".join(lignes[:n])


def progression_maj(tache):
    """Progression du téléchargement de la mise à jour : mise_a_jour.recuperer donne (octets reçus, taille totale)."""
    def suivre(fait, total=0):
        tache.avancer(fait / total if total else 0.0, f"{fait / 1e6:.0f} / {total / 1e6:.0f} Mo" if total else f"{fait / 1e6:.0f} Mo")
    return suivre



def sortie_directe(code=0):
    """Sortie sans destruction des objets par Python et Qt (voir philcut.sortir)."""
    import sys as _s
    try:
        from .journal import fin_normale
        fin_normale()
    except Exception:       # noqa: BLE001
        pass
    try:
        _s.stdout.flush()
        _s.stderr.flush()
    except Exception:       # noqa: BLE001
        pass
    if os.environ.get("PHILCUT_TEST_SORTIE"):          # les tests vérifient l'appel sans quitter
        os.environ["PHILCUT_TEST_SORTIE"] = "appelee"
        return
    os._exit(code)

def alpha(texte):
    """Clef de l'ordre alphabétique (accents et casse ignorés) : toute liste présentée est rangée ainsi."""
    import unicodedata
    return unicodedata.normalize("NFD", texte or "").encode("ascii", "ignore").decode().lower().lstrip("« ").strip()


class Fenetre(QMainWindow):
    def __init__(self, fichiers=()):
        super().__init__()
        self.params = Parametres()
        from .export import regler_fondus
        regler_fondus(self.params)
        from . import projet as _projet_mod
        _projet_mod.PARAMS = self.params          # appareil et Drive pour les liens virtuels (0.9.35)
        from . import videos_en_ligne as _vl
        _vl.vider_ecoute()                        # 1.4.70 : les copies d'écoute d'une session précédente
        self.setWindowTitle("PhilCut")
        self.setWindowIcon(logo(64))
        self.setAcceptDrops(True)
        self.resize(1480, 920)
        self.onglets = QTabWidget()
        self.onglets.setDocumentMode(True)
        self.onglets.setTabsClosable(True)
        self.onglets.setMovable(True)
        self.onglets.tabCloseRequested.connect(self.fermer_onglet)
        self.onglets.currentChanged.connect(lambda _i: self.maj_son())
        self.onglets.setStyleSheet("QTabBar::tab{padding:9px 18px;font-size:13px} QTabWidget::pane{border:none}")
        self.accueil = PageAccueil(self.params)
        self.accueil.nouveau.connect(self.nouveau_projet)
        self.accueil.ouvrir.connect(self.ouvrir)
        self.accueil.ouvrir_dialogue.connect(self.dialogue_ouvrir)
        self.accueil.importer_rushes.connect(self.rushes_vers_projet)
        self.accueil.action_fichier.connect(self.action_fichier)
        self.accueil.reprendre.connect(lambda machine, fichiers: self._reprendre(fichiers, machine))
        self.onglets.addTab(self.accueil, icone("ouvrir", theme.COULEURS["texte2"]), _("Accueil"))
        self.onglets.tabBar().setTabButton(0, self.onglets.tabBar().ButtonPosition.RightSide, None)
        self.setCentralWidget(self.onglets)
        from .taches import ListeTaches
        self.taches = ListeTaches(self)
        self.encart_global = Encart(self)          # progression visible même sans projet ouvert (téléchargements…)
        self.statusBar().addPermanentWidget(self.encart_global, 1)
        from .telechargements import GestionTelechargements
        from . import activite
        self.telechargements = GestionTelechargements(self.params, self)
        self.fenetre_telech = None
        self.centre = activite.centre()
        self.centre.telechargements = self.telechargements
        # barre d'information : toujours là, dit ce qui se passe ; un clic ouvre le Centre d'activité
        self.b_activite = QPushButton(_("Prêt"))
        self.b_activite.setFlat(True)
        self.b_activite.setCursor(Qt.PointingHandCursor)
        self.b_activite.setToolTip(_("Ce que PhilCut fait en ce moment (imports, exports, IA, téléchargements). Clic : le détail."))
        self.b_activite.clicked.connect(self.voir_activite)
        # 1.4.1 : volume du film (LUFS) à la ligne rouge, d'après la dernière mesure ; clic : mesurer, cible
        self.b_son = QPushButton("♪ —")
        self.b_son.setFlat(True)
        self.b_son.setCursor(Qt.PointingHandCursor)
        self.b_son.setToolTip(_("Volume du film (EBU R128) : clic pour le mesurer ou choisir la cible"))
        self.b_son.clicked.connect(self.menu_son)
        self.statusBar().addPermanentWidget(self.b_son)
        self.statusBar().addPermanentWidget(self.b_activite)
        self.fenetre_activite = None
        self.centre.change.connect(self._etat_activite)
        self.telechargements.change.connect(self._etat_activite)
        self.telechargements.termine.connect(self._telech_termine)
        self._minut_activite = QTimer(self)
        self._minut_activite.timeout.connect(self._etat_activite)
        self._minut_activite.start(1000)
        self._menus()
        self.statusBar().showMessage(_("PhilCut {v}", v=VERSION) + (_(" · version portable") if est_portable() else "") +
                                     (_(" · FFmpeg {f}", f=moteur.version()) if moteur.disponible() else _(" · FFmpeg INTROUVABLE : import et export impossibles")))
        if self.telechargements.non_finis():
            n = len(self.telechargements.non_finis())
            self.encart_global.suivre_message(_("⏸ {n} téléchargement(s) non terminé(s) la dernière fois ; ils reprendront où ils "
                                                "s'étaient arrêtés.", n=n), (_("▶ Reprendre"), lambda: (self.telechargements.reprendre(),
                                                                                                   self.voir_telechargements())), 30000)
        for f in fichiers:
            self.ouvrir(f)
        if not os.environ.get("PHILCUT_SANS_IA_COMMUNE"):
            def _ia_commune():
                try:
                    from .dialogues_ia_partagee import demarrage
                    demarrage(self, self.params)
                except Exception as e:      # noqa: BLE001 : jamais bloquant
                    from .journal import ecrire
                    ecrire("ia locale", f"dossier commun : {e}")
            QTimer.singleShot(1200, _ia_commune)
        if not moteur.disponible():
            QTimer.singleShot(800, lambda: self.accueil.proposer(_("FFmpeg est introuvable : PhilCut en a besoin pour lire et fabriquer les vidéos. "
                                                                   "Le paquet tout-en-un l'embarque dans le dossier « bin » ; sinon installez-le et relancez."), _("Voir comment"),
                                                                 lambda: webbrowser.open("https://github.com/PhilouElChapo/PhilCut#ffmpeg")))
        if getattr(self.params, "nouveau", False) or not self.params.get("bienvenue_vue"):
            QTimer.singleShot(600, self.bienvenue)
        if self.params.get("maj_auto", True) and self.params.get("maj_derniere") != datetime.date.today().isoformat():
            self.params["maj_derniere"] = datetime.date.today().isoformat()
            self.params.enregistrer()
            QTimer.singleShot(3000, lambda: self.verifier_maj(silencieux=True))
        QTimer.singleShot(1500, self.synchro_demarrage)
        if self.params.get("creations_purge_derniere") != datetime.date.today().isoformat():
            QTimer.singleShot(20000, self.nettoyer_creations)
        self._catalogues()
        if self.params.get("ia_maj_verifier", True) and not os.environ.get("PHILCUT_SANS_RESEAU"):
            QTimer.singleShot(45000, self._verifier_maj_ia)
        self._minuterie = QTimer(self)
        self._minuterie.timeout.connect(self.ecrire_session)
        self._minuterie.start(60000)
        self._minuterie_secours = QTimer(self)                  # sauvegarde automatique (0.9.22)
        self._minuterie_secours.timeout.connect(self.sauvegarde_auto)
        self.regler_sauvegarde_auto()
        QTimer.singleShot(1200, self.proposer_recuperation)
        from .journal import noter_version
        noter_version(VERSION)
        from .journal import installer_suivi_http
        installer_suivi_http()

    # ---------------------------------------------------------------- menus
    def _menus(self):
        mb = self.menuBar()
        m = mb.addMenu(_("&Fichier"))
        m.addAction(icone("clap"), _("Nouveau projet 16:9"), lambda: self.nouveau_projet("16:9"), QKeySequence.New)
        m.addAction(icone("format"), _("Nouveau projet 9:16"), lambda: self.nouveau_projet("9:16"))
        m.addAction(icone("ouvrir"), _("Ouvrir un projet…"), self.dialogue_ouvrir, QKeySequence.Open)
        m.addAction(icone("nuage"), _("Ouvrir un projet depuis un emplacement (cloud, NAS)…"), lambda: self.ouvrir_distant(),
                    "Ctrl+Shift+O")
        self.menu_recents = m.addMenu(_("Projets récents"))
        self.menu_recents.aboutToShow.connect(self._remplir_recents)
        m.addSeparator()
        m.addAction(icone("importer"), _("Importer des rushes…"), lambda: self._editeur_ou_nouveau().importer(), "Ctrl+I")
        m.addAction(icone("nuage"), _("Importer des rushes depuis un emplacement (cloud, NAS)…"), lambda: self.importer_distant())
        m.addSeparator()
        m.addAction(icone("enregistrer"), _("Enregistrer"), self.enregistrer, QKeySequence.Save)
        m.addAction(_("Enregistrer sous…"), lambda: self.enregistrer(sous=True), "Ctrl+Shift+S")
        m.addAction(icone("nuage"), _("Enregistrer le projet vers un emplacement (cloud, NAS)…"), lambda: self.enregistrer_distant())
        m.addAction(_("Revenir à une sauvegarde automatique…"), self.revenir_sauvegarde)
        m.addSeparator()
        m.addAction(_("Médias introuvables sur ce poste…"), lambda: self.medias_introuvables())
        m.addAction(_("Retrouver ce projet sur mes autres appareils (Drive)…"), self.preparer_appareils)
        m.addAction(_("Espace PhilCut sur le Drive…"), self.espace_drive)
        m.addAction(_("Emporter ou reprendre tout PhilCut (disque externe)…"), self.emporter_tout)
        m.addSeparator()
        m.addAction(icone("exporter"), _("Exporter la vidéo…"), self.exporter, "Ctrl+E")
        m.addAction(icone("nuage"), _("Exporter la vidéo vers un emplacement (cloud, NAS)…"), self.exporter_vers)
        m.addAction(icone("nuage"), _("Envoyer une vidéo déjà exportée vers un emplacement (cloud, NAS)…"), self.partager)
        m.addSeparator()
        m.addAction(_("Fermer le projet"), lambda: self.fermer_onglet(self.onglets.currentIndex()), "Ctrl+W")
        m.addAction(_("Quitter"), self.close, QKeySequence.Quit)
        e = mb.addMenu(_("&Edition"))
        e.addAction(icone("annuler"), _("Annuler|action"), lambda: self._ed(lambda ed: ed.annuler()), QKeySequence.Undo)
        e.addAction(icone("retablir"), _("Rétablir"), lambda: self._ed(lambda ed: ed.refaire()), "Ctrl+Y")
        e.addSeparator()
        e.addAction(icone("couper"), _("Couper au curseur"), lambda: self._ed(lambda ed: ed.timeline.couper_au_curseur()), "C")
        e.addAction(icone("supprimer"), _("Supprimer et refermer"), lambda: self._ed(lambda ed: ed.timeline.supprimer_selection(True)))
        e.addSeparator()                                 # 1.4.15 : aussi d'un projet ouvert à l'autre (onglets)
        e.addAction(_("Copier les plans sélectionnés") + "\tCtrl+C", lambda: self._ed(lambda ed: ed.timeline.copier_selection()))
        e.addAction(_("Couper les plans sélectionnés pour les coller ailleurs") + "\tCtrl+X",
                    lambda: self._ed(lambda ed: ed.timeline.copier_selection(couper=True)))
        e.addAction(_("Coller à la ligne rouge") + "\tCtrl+V", lambda: self._ed(lambda ed: ed.timeline.coller()))
        e.addAction(_("Resserrer la piste vidéo (supprimer les trous)"), lambda: self._ed(lambda ed: (ed.projet.marquer(), ed.projet.resserrer("video"), ed.rafraichir())))
        e.addSeparator()
        e.addAction(icone("parametres"), _("Préférences…"), self.preferences, "Ctrl+,")
        a = mb.addMenu(_("&Affichage"))
        a.addAction(_("Lecture / pause"), lambda: self._ed(lambda ed: ed.lecture_auto()), "Space")
        a.addAction(_("Tout voir dans la timeline"), lambda: self._ed(lambda ed: ed.timeline.ajuster()), "Ctrl+0")
        a.addAction(_("Zoom avant"), lambda: self._ed(lambda ed: ed.timeline.zoomer(1.3)), "Ctrl++")
        a.addAction(_("Zoom arrière"), lambda: self._ed(lambda ed: ed.timeline.zoomer(1 / 1.3)), "Ctrl+-")
        a.addAction(_("Lire avec les effets (▶✦ : 3 s préparées, la suite pendant la lecture)"), lambda: self._ed(lambda ed: ed.lire_rendu()), "Shift+Space")
        af = a.addAction(_("Image fidèle à l'arrêt (effets, transitions, textes rendus)"))
        af.setCheckable(True)
        af.setChecked(bool(self.params.get("apercu_fidele", True)))
        af.toggled.connect(lambda on: self._ed(lambda ed: ed.b_fidele.setChecked(on)))
        a.addSeparator()
        a.addAction(_("Images de la timeline plus grandes (Alt + molette)"), lambda: self._ed(lambda ed: ed.timeline.hauteur_images(1.3)), "Alt++")
        a.addAction(_("Images de la timeline plus petites"), lambda: self._ed(lambda ed: ed.timeline.hauteur_images(1 / 1.3)), "Alt+-")
        a.addSeparator()
        a.addAction(_("Table de mixage : montrer / replier"), lambda: self._ed(lambda ed: ed.montrer_mixage(not ed.b_mix.isChecked())), "F6")
        a.addAction(_("Colonne des médias : complète / repliée"), lambda: self._ed(lambda ed: ed.replier_gauche()), "F3")
        a.addAction(_("Volet de droite : complet / icônes / masqué"), lambda: self._ed(lambda ed: ed.basculer_volet()), "F4")
        a.addAction(_("Personnaliser la barre d'outils…"), self.personnaliser_barre)
        mo = mb.addMenu(_("&Montage"))
        mo.setToolTipsVisible(True)

        def act(ic, lib, aide, fonction, raccourci=None):
            """Libellé court ; l'explication en bulle au survol et dans la barre d'information du bas."""
            a_ = mo.addAction(ic, lib, fonction) if ic is not None else mo.addAction(lib, fonction)
            if raccourci:
                a_.setShortcut(raccourci)
            a_.setToolTip(aide)
            a_.setStatusTip(aide)
            return a_
        # 0.9.46 : cinq sous-menus par ordre alphabétique, entrées par ordre alphabétique (accents ignorés)
        def outil(oid, lib=None):
            o = O.outil(oid)
            return (icone(o[2]), lib or o[3], o[4], lambda: self._editeur_ou_nouveau().outil(oid), None)
        groupes = [
            (icone("recadrer"), _("Image du plan"), [
                outil("recadrer"), outil("effets"),
                (icone("effets"), _("Étalonnage du plan…"), _("Couleurs et lumière du plan à la ligne rouge : roues de couleur, avant / "
                                                              "après, auto, accorder sur un autre plan"), lambda: self._ed(lambda ed: ed.etalonner()),
                 "Ctrl+Shift+E"),
                (None, _("Figer l'image…"), _("Le film s'arrête sur l'image de la ligne rouge, avec un cadre photo et une légende, puis reprend"),
                 lambda: self._ed(lambda ed: ed.figer_image()), None),
                outil("stabiliser"), outil("vitesse"), outil("zone", _("Zone à flouter, pixelliser ou cacher")),
                # 1.4.102 : ce que le clic droit d'un plan propose aussi, sur le plan choisi
                (None, _("Couper ou remettre le son du plan (muet)"), _("Le plan choisi (ou sous la ligne rouge) devient muet, ou retrouve "
                                                                    "son son"),
                 lambda: self._ed(lambda ed: (lambda c: ed.timeline._muet(c) if c else ed.sur_plan_choisi("", "image"))(
                     ed.plan_choisi("image"))), None),
                (None, _("Supprimer le plan en laissant un trou"), _("Le plan sélectionné disparaît, la suite ne bouge pas"),
                 lambda: self._ed(lambda ed: ed.timeline.supprimer_selection(False)), None),
                (None, _("Enregistrer une copie du fichier du plan sous…"), _("Le fichier d'origine du plan choisi, copié ailleurs"),
                 lambda: self._ed(lambda ed: ed.sur_plan_choisi("copie", "image")), None),
                (None, _("Prendre l'image de la ligne rouge comme vignette du fichier"), _("L'image que montre l'explorateur pour "
                                                                                         "le fichier exporté"),
                 lambda: self._ed(lambda ed: ed._demande_menu("", "vignette")), None)]),
            (icone("assistant"), _("Montage automatique"), [
                (icone("assistant"), _("Dites-le en clair…"), _("Une phrase (« coupe les silences et mets une musique calme ») devient des "
                                                                 "actions"), lambda: self._ed(lambda ed: ed.dites_le()), None),
                (icone("assistant"), _("Mes enchaînements…"), _("Une suite d'actions sous un nom, relancée d'un clic : composée en clair, "
                                                                 "par l'IA, ou en enregistrant vos gestes"),
                 lambda: self._ed(lambda ed: ed.enchainements()), None),
                (icone("clap"), _("Shorts ou résumé…"), _("Les meilleurs passages (paroles, action, IA) deviennent des Shorts 9:16 "
                                                           "ou un résumé YouTube avec chapitres, dans de nouveaux projets"),
                 lambda: self._ed(lambda ed: ed.shorts()), None),
                (icone("clap"), _("Modèles de montage…"), _("Vlog voyage 30 s, Short dynamique, Vol en avion, Souvenirs de famille… : vos "
                                                             "rushes montés à la façon du modèle"), lambda: self._editeur_ou_nouveau().modeles_montage(), None),
                (icone("sous_titres"), _("Couper en supprimant des phrases (texte de ce qui est dit)…"),
                 _("PhilCut écrit ce qui est dit dans la vidéo : effacer une phrase coupe la vidéo à cet endroit ; « euh » et silences "
                   "enlevés d'un clic"), lambda: self._ed(lambda ed: ed.monter_par_texte()), "Ctrl+T"),
                (icone("sous_titres"), _("Relire le montage (bafouillages restés, éclairs d'image)…"),
                 _("PhilCut réécoute le film monté : redites, « euh », longs blancs restés et éclairs d'image à côté des plans "
                   "posés au-dessus ; vous cochez ce qu'il corrige"), lambda: self._ed(lambda ed: ed.relire_montage()), None),
                (icone("piste_video"), _("Multicaméra (plusieurs caméras du même moment)…"),
                 _("2 à 4 vidéos du même moment calées par le son ; vous choisissez l'angle dans une mosaïque pendant la lecture"),
                 lambda: self._ed(lambda ed: ed.multicam()), None),
                (icone("image"), _("Présentation de photos animée…"), _("Lancer de cartes, explosion en particules, puzzle, mur de photos, "
                                                                         "carrousel 3D, éventail, polaroïds sur une corde"),
                 lambda: self._editeur_ou_nouveau().presentation_photos(), None),
                (icone("effets"), _("Transitions automatiques…"), _("A chaque coupe, la transition qui va avec les images et la musique"),
                 lambda: self._ed(lambda ed: ed.transitions_auto()), None)]),
            (icone("piste_video"), _("Pistes et passage choisi (partie jaune)"), [
                (None, _("Ajouter une piste de sons"), _("Une piste de plus pour une musique, une voix ou des bruitages"),
                 lambda: self._ed(lambda ed: ed.timeline._ajouter_piste("audio")), None),
                (None, _("Ajouter une piste vidéo"), _("Une piste au-dessus du film : incrustation, image dans l'image, logo"),
                 lambda: self._ed(lambda ed: ed.timeline._ajouter_piste("video")), None),
                (None, _("Caler les coupes sur le rythme de la musique"), _("Chaque coupe tombe sur un temps de la musique"),
                 lambda: self._ed(lambda ed: ed.caler_rythme(False)), None),
                (None, _("Caler les coupes sur les mesures de la musique"), _("Coupes sur les débuts de mesure : plus posé"),
                 lambda: self._ed(lambda ed: ed.caler_rythme(True)), None),
                (None, _("Partie jaune : la faire commencer à la ligne rouge"),
                 _("La partie jaune est le passage que vous choisissez sur la timeline (surligné en jaune) ; elle commence ici "
                   "(ou double-clic sur la règle des temps)"), lambda: self._ed(lambda ed: ed.timeline.marquer_zone(0)), "I"),
                (None, _("Partie jaune : la faire finir à la ligne rouge"),
                 _("Le passage choisi (surligné en jaune) finit ici (ou second double-clic sur la règle)"),
                 lambda: self._ed(lambda ed: ed.timeline.marquer_zone(1)), "O"),
                (None, _("Partie jaune : garder seulement ce passage"), _("Tout le reste du film est retiré"),
                 lambda: self._ed(lambda ed: ed.partie(True)), None),
                (None, _("Partie jaune : supprimer ce passage"), _("Le passage choisi est retiré et la suite se recolle"),
                 lambda: self._ed(lambda ed: ed.partie(False)), None),
                (icone("ia"), _("Plan de liaison entre deux plans…"),
                 _("Un plan qui part de la dernière image du plan à la ligne rouge et arrive à la première image du suivant (aussi "
                   "dans Fabrique IA › Vidéo)"), lambda: self._ed(lambda ed: ed.plan_liaison()), None),
                (None, _("Poser un marqueur à la ligne rouge"), _("Un repère sur la règle des temps : clic dessus pour y revenir, clic droit "
                                                                 "pour le nommer ou le supprimer"),
                 lambda: self._ed(lambda ed: ed.timeline.poser_marqueur()), "M")]),
            (icone("musique"), _("Son"), [
                (icone("musique"), _("Bruitages…"), _("Whoosh, impact, déclic, bip… fabriqués sur ce poste, libres de droits"),
                 lambda: self._ed(lambda ed: ed.bruitage()), None),
                (icone("musique"), _("Ambiance sonore d'après l'image…"), _("Un fond par scène (mer, forêt, ville, pluie…) et des "
                                                                            "bruitages, d'après ce que montrent les plans"),
                 lambda: self._ed(lambda ed: ed.ambiance()), None),
                (icone("musique"), _("Sonoriser le film d'après les images (musique, ambiance, bruitages)…"),
                 _("Tout d'un coup : la musique de fond, un fond sonore par scène et les bruitages, d'après ce que montrent les plans ; "
                   "vous écoutez et décochez avant de poser"),
                 lambda: self._ed(lambda ed: ed.ambiance(sonoriser=True)), None),
                (icone("ia"), _("Continuer avec ma voix…"),
                 _("Une nouvelle phrase dite avec votre voix (ou celle d'une personne d'accord), à partir d'un extrait du film"),
                 lambda: self._ed(lambda ed: ed.continuer_voix()), None),
                (icone("musique"), _("Atelier son : modifier le son du plan…"),
                 _("Couper, nettoyer, voix, effets, sur le plan choisi (ou sous la ligne rouge)"),
                 lambda: self._ed(lambda ed: ed.sur_plan_choisi("atelier_son", "son")), None),
                (icone("ia"), _("Séparer voix, musique et bruits du plan…"), _("Sur ce poste, gratuit."),
                 lambda: self._ed(lambda ed: ed.sur_plan_choisi("separer", "son")), None),
                (icone("musique"), _("Séparer les instruments du plan (12 pistes)…"), _("Sur ce poste, gratuit ; usage non commercial."),
                 lambda: self._ed(lambda ed: ed.sur_plan_choisi("instruments", "son")), None),
                outil("musique"), outil("voix")]),
            (icone("texte"), _("Textes et habillage"), [
                outil("goodies"), outil("sous_titres"),
                (icone("clap"), _("Tampons vidéo…"), _("Petites séquences toutes faites (rembobinage, « tadaa », bip…), vos clips, extraits "
                                                       "YouTube et Internet Archive"), lambda: self._ed(lambda ed: ed.tampons()), None),
                outil("texte")]),
        ]
        for ic, titre, entrees in sorted(groupes, key=lambda g: alpha(g[1])):
            sm = mo.addMenu(ic, titre)
            sm.setToolTipsVisible(True)
            for ic_, lib, aide, fonction, raccourci in sorted(entrees, key=lambda e: alpha(e[1])):
                a_ = sm.addAction(ic_, lib, fonction) if ic_ is not None else sm.addAction(lib, fonction)
                if raccourci:
                    a_.setShortcut(raccourci)
                a_.setToolTip(aide)
                a_.setStatusTip(aide)
        asst = mb.addMenu(_("A&ssistant"))
        asst.addAction(icone("assistant"), _("Analyser et proposer un montage"), lambda: self._editeur_ou_nouveau().outil("assistant"), "Ctrl+Shift+A")
        asst.addAction(icone("info"), _("Fiche vidéo du plan sélectionné"), lambda: self._ed(lambda ed: ed.outil("fiche")))
        asst.addAction(_("Changer le niveau (sans IA, locale, cloud)…"), lambda: self.preferences("Assistant"))
        asst.addAction(_("Connecter une IA (obtenir et tester ma clef)…"), self.connecter_ia)
        fb = mb.addMenu(_("Fa&brique IA"))
        self.remplir_fabrique(fb)
        ou = mb.addMenu(_("&Outils"))
        ou.addAction(_("Publier (YouTube, Instagram, TikTok…)…"), self.publier)
        ou.addAction(_("Vignette de la vidéo (miniature YouTube)…"), lambda: self._ed(lambda ed: ed.vignette_composee("vignette")))
        ou.addAction(icone("nuage"), _("Envoyer une vidéo exportée vers un emplacement (cloud, NAS)…"), self.partager)
        ou.addAction(_("Synchroniser maintenant"), self.synchro_demarrage)
        ou.addAction(_("Centre d'activité (tâches en cours, téléchargements)…"), self.voir_activite)
        ou.addAction(_("Journal des échanges (Drives, IA)…"), self.journal_echanges)
        ou.addAction(_("Journal des plantages et erreurs…"), self.journal_plantages)
        ou.addAction(_("Journal du motion design…"), lambda: self.journal_echanges(
            __import__("app.journal", fromlist=["x"]).chemin_motion(), _("Journal du motion design"), _("Aucune construction notée pour l'instant.")))
        ou.addAction(_("Ouvrir le dossier des données"), lambda: self.ouvrir_externe(dossier_donnees()))
        ai = mb.addMenu(_("&Aide"))
        ai.addAction(_("Crédits et recharges des IA…"), lambda: self.credits_ia())      # 1.4.196 (Philippe : « et aide »)
        a = ai.addAction(icone("ia"), _("Demander à l'aide (discussion avec l'IA)…"), self.aide_ia)      # 1.1.12
        a.setToolTip(_("Posez votre question en clair : l'aide connaît les menus et les guides de PhilCut, voit l'écran si vous "
                       "le voulez, et vous montre où cliquer"))
        f_ = a.font()
        f_.setBold(True)
        a.setFont(f_)
        a = ai.addAction(_("Comment faire… (guides pas à pas)"), self.guides)     # 0.9.52
        ai.addSeparator()
        ai.addAction(_("Raccourcis clavier"), self.raccourcis)
        ai.addAction(_("Vérifier les mises à jour…"), lambda: self.verifier_maj(silencieux=False))
        ai.addAction(_("Mises à jour des IA (locales et cloud)…"), self.maj_ia)
        ai.addAction(_("Nouveautés du catalogue (Goodies, modèles, styles)…"), self.voir_nouveautes)
        ai.addAction(_("Site du projet (GitHub)"), lambda: webbrowser.open("https://github.com/PhilouElChapo/PhilCut"))
        ai.addSeparator()
        ai.addAction(_("A propos de PhilCut"), self.a_propos)

    def aide_ia(self, question=""):
        """1.1.12 : l'aide par discussion (l'IA reçoit le manuel de PhilCut tiré des vrais menus et des guides)."""
        from .dialogues_aide_ia import ouvrir
        return ouvrir(self, question if isinstance(question, str) else "")

    def guides(self, guide=None):
        """Les guides pas à pas, à côté du film (non bloquants) : « Montrez-moi » ouvre les bons menus."""
        from .dialogues_guide import ouvrir_guides
        return ouvrir_guides(self, guide)

    def _remplir_recents(self):
        from . import cloud_projets as CP
        self.menu_recents.clear()
        for p in (self.params.get("recents") or [])[:15]:
            o = CP.origine(self.params, p)
            self.menu_recents.addAction(("☁ " + o.get("lieu", "") + " — " if o else "") + os.path.basename(p), lambda p=p: self.ouvrir(p))

    # ---------------------------------------------------------------- projets et onglets
    def labo_grok(self):
        """1.4.53 : le Labo Grok (essais de vidéo à la main)."""
        from .dialogues_labo_grok import DialogueLaboGrok
        d = getattr(self, "_labo_grok", None)
        try:
            if d is not None:
                d.show()
                d.raise_()
                return
        except RuntimeError:
            pass
        self._labo_grok = DialogueLaboGrok(self, self.params)
        self._labo_grok.show()

    def editeur_courant(self):
        w = self.onglets.currentWidget()
        return w if isinstance(w, Editeur) else None

    def editeurs(self):
        return [self.onglets.widget(i) for i in range(self.onglets.count()) if isinstance(self.onglets.widget(i), Editeur)]

    def _ed(self, f):
        ed = self.editeur_courant()
        if ed:
            f(ed)

    def _editeur_ou_nouveau(self):
        ed = self.editeur_courant()
        if not ed:
            ed = self.nouveau_projet("16:9")
        return ed

    def nouveau_projet(self, format_="16:9", nom=None):
        n = nom or _("Projet {d}", d=datetime.datetime.now().strftime("%d-%m-%Y %Hh%M"))
        p = Projet(n, format_)
        return self.ajouter_onglet(p)

    def ajouter_onglet(self, projet):
        ed = Editeur(self, projet, self.params)
        ed.titre_change.connect(lambda ed=ed: self._maj_titre(ed))
        ed.demande_outil.connect(self.outil_global)
        i = self.onglets.addTab(ed, icone("projet", theme.COULEURS["accent"]), projet.nom)
        self.onglets.setCurrentIndex(i)
        ed.appliquer_volet()
        QTimer.singleShot(0, self.tenir_dans_ecran)
        return ed

    def tenir_dans_ecran(self):
        """La fenêtre ne dépasse jamais l'écran (ouvrir un projet ne doit pas l'agrandir sous la barre des tâches)."""
        if self.isMaximized() or self.isFullScreen():
            return
        ecr = self.screen() or QApplication.primaryScreen()
        if not ecr:
            return
        dispo = ecr.availableGeometry()
        g = self.frameGeometry()
        if dispo.contains(g):
            return
        marge_h = g.height() - self.height()
        marge_l = g.width() - self.width()
        w = min(self.width(), dispo.width() - marge_l)
        h = min(self.height(), dispo.height() - marge_h)
        self.resize(max(640, w), max(400, h))
        g = self.frameGeometry()
        self.move(max(dispo.left(), min(g.left(), dispo.right() - g.width())), max(dispo.top(), min(g.top(), dispo.bottom() - g.height())))

    def _maj_titre(self, ed):
        i = self.onglets.indexOf(ed)
        if i >= 0:
            o = getattr(ed.projet, "distant", None)
            self.onglets.setTabText(i, ("☁ " if o else "") + ed.projet.nom + (" •" if ed.projet.modifie else ""))
            self.onglets.setTabToolTip(i, _("Ouvert depuis {l} : {c}\nChaque Enregistrer l'y renvoie.", l=o.get("lieu", ""),
                                            c=o.get("chemin", "")) if o else (ed.projet.chemin or ""))

    def rushes_vers_projet(self):
        filtres = _("Vidéos, sons, images") + " (*.mp4 *.mov *.mkv *.m4v *.webm *.avi *.mts *.m2ts *.3gp *.mp3 *.wav *.m4a *.jpg *.jpeg *.png *.heic);;" + _("Tous") + " (*)"
        from .session import dossier_systeme
        depart = self.params.get("dossier_rushes") or dossier_systeme("videos")      # Vidéos du système, puis le dernier dossier
        chemins, _f = QFileDialog.getOpenFileNames(self, _("Rushes du nouveau projet"), depart, filtres)
        if not chemins:
            return
        self.params["dossier_rushes"] = os.path.dirname(chemins[0])
        vert = sum(1 for c in chemins if c.lower().endswith(".mp4") and False)
        ed = self.nouveau_projet("16:9", os.path.splitext(os.path.basename(chemins[0]))[0])
        ed.importer(chemins)
        ed.outil("assistant")

    def dialogue_ouvrir(self):
        from .session import dossier_systeme
        p, _f = QFileDialog.getOpenFileName(self, _("Ouvrir"), self.params.get("dernier_dossier") or dossier_systeme("videos"),
                                            _("Projets PhilCut et vidéos") + " (*.philcut *.mp4 *.mov *.mkv *.m4v *.webm *.avi *.mts *.m2ts *.3gp)")
        if p:
            self.ouvrir(p)

    def ouvrir(self, chemin, verifier_cloud=True):
        from . import cloud_projets as CP
        o = CP.origine(self.params, chemin)
        if not os.path.exists(chemin):
            if o:                                            # copie de travail effacée : on la reprend sur le compte
                return self.ouvrir_distant(o.get("compte"), o.get("chemin"), o.get("cle"))
            QMessageBox.warning(self, _("Ouvrir"), _("Introuvable : {p}", p=chemin))
            return None
        if chemin.lower().endswith(EXTENSION_PROJET):
            for ed in self.editeurs():
                if ed.projet.chemin and os.path.normcase(ed.projet.chemin) == os.path.normcase(chemin):
                    self.onglets.setCurrentWidget(ed)
                    return ed
            try:
                p = Projet.ouvrir(chemin)
            except Exception as e:    # noqa: BLE001
                QMessageBox.warning(self, _("Ouvrir"), _("Ce projet n'a pas pu être lu : {e}", e=e))
                return None
            self.params.ajouter_recent(chemin)
            self.params["dernier_dossier"] = os.path.dirname(chemin)
            try:                                   # liens virtuels : même fichier ailleurs sur ce poste, ou copie légère du Drive
                r = p.retrouver_medias()
            except Exception:    # noqa: BLE001
                r = {"trouves": [], "copies": [], "manquants": p.manquants()}
            if o:
                p.distant = dict(o)
            ed = self.ajouter_onglet(p)
            self._maj_titre(ed)
            if o and verifier_cloud:
                self._verifier_version_cloud(ed)
            if r["trouves"] or r["copies"]:
                p.modifie = True
            if r["manquants"] or r["copies"]:
                n = len(r["manquants"])
                texte = (_("{n} média(s) introuvable(s) sur ce poste ; ils restent dans le projet, grisés.", n=n) if n else "")
                if r["copies"]:
                    texte += (" " if texte else "") + _("{c} vidéo(s) montée(s) sur leur copie légère du Drive.", c=len(r["copies"]))
                ed.encart.suivre_message(texte, (_("Où sont-ils ?…"), lambda: self.medias_introuvables(ed)), 30000)
            elif r["trouves"]:
                ed.encart.message(_("{n} média(s) retrouvé(s) à un autre emplacement sur ce poste.", n=len(r["trouves"])), 6000)
            try:                                       # créations IA à calculer ou à refaire : proposées, jamais lancées seules
                from . import recettes_ia
                n_rec = len(recettes_ia.a_traiter(p, self.params))
            except Exception:      # noqa: BLE001
                n_rec = 0
            if n_rec:
                QTimer.singleShot(1500, lambda: ed.encart.suivre_message(
                    _("{n} création(s) IA à refaire ou à calculer sur ce poste.", n=n_rec),
                    (_("Voir la liste…"), lambda: self.creations_a_traiter(ed)), 30000))
            if getattr(p, "plus_recent", False):
                QMessageBox.information(self, _("Ouvrir"), _("Ce projet a été enregistré par une version plus récente de PhilCut (un autre "
                                                              "appareil à jour). Il s'ouvre ; ce que cette version ne connaît pas est "
                                                              "gardé tel quel et sera réécrit à l'identique. Pensez à mettre PhilCut à jour."))
            # proxys et vignettes manquants : refaits en arriere-plan
            for m in p.medias:
                if m.get("genre") == "video" and os.path.exists(m["chemin"]) and (not m.get("vignettes") or not os.path.exists(m.get("vignettes") or "")):
                    ed._file_import = getattr(ed, "_file_import", [])
            self._reconstruire_medias(ed)
            self.accueil.rafraichir()
            return ed
        if est_video(chemin) or est_audio(chemin) or est_image(chemin):
            ed = self.editeur_courant() or self.nouveau_projet("16:9", os.path.splitext(os.path.basename(chemin))[0])
            ed.importer([chemin])
            return ed
        QMessageBox.information(self, _("Ouvrir"), _("PhilCut ouvre des projets .philcut et des vidéos, sons ou images."))
        return None

    def _reconstruire_medias(self, ed):
        """Au chargement d'un projet : proxys, vignettes et ondes sont refaits si absents (ils ne sont pas dans le fichier projet)."""
        from .taches import importer_media
        a_faire = [m for m in ed.projet.medias if os.path.exists(m["chemin"]) and (not m.get("vignettes") or not os.path.exists(m["vignettes"]) or
                                                                                   (m.get("genre") == "video" and self.params.get("proxys", True) and not os.path.exists(m.get("proxy") or "")))]
        if not a_faire:
            return

        def travail(tache):
            for i, m in enumerate(a_faire):
                try:
                    r = importer_media(tache, m["chemin"], self.params)
                except InterruptedError:
                    raise
                except Exception as e:      # noqa: BLE001 — 1.4.39 : un rush qui échoue n'arrête plus les autres
                    from . import journal
                    journal.ecrire("Préparation", f"{m['chemin']} : {e}")
                    continue
                m.update(fiche=r["fiche"], proxy=r.get("proxy", ""), vignettes=r.get("vignettes", ""), onde=r.get("onde") or [], niveaux=r.get("niveaux"))
                tache.avancer((i + 1) / len(a_faire), m["nom"])
                if tache.arret:
                    break
            return True
        t = Tache(travail, _("Préparation"))
        self.taches.append(t)
        ed.encart.suivre(t, _("Préparation des rushes (proxys, vignettes)"))
        t.fini.connect(lambda r, e: (ed.biblio.remplir(ed.projet), ed.rafraichir()))
        t.start()

    def enregistrer(self, sous=False):
        ed = self.editeur_courant()
        if not ed:
            return False
        p = ed.projet
        chemin = p.chemin
        if sous or not chemin:
            depart = os.path.join(self.params.get("dernier_dossier") or os.path.expanduser("~"), p.nom.replace("/", "-") + EXTENSION_PROJET)
            chemin, _f = QFileDialog.getSaveFileName(self, _("Enregistrer le projet"), depart, "PhilCut (*" + EXTENSION_PROJET + ")")
            if not chemin:
                return False
            p.nom = os.path.splitext(os.path.basename(chemin))[0]
        try:
            p.enregistrer(chemin)
        except OSError as e:
            QMessageBox.warning(self, _("Enregistrer"), str(e))
            return False
        if getattr(p, "conflit", None):
            c = p.conflit
            ed.encart.suivre_message(_("Ce projet avait aussi été modifié sur {a} ({q}). Votre version, la plus récente, est enregistrée ; "
                                       "l'autre est gardée dans Fichier › Revenir à une sauvegarde automatique.", a=c["appareil"], q=c["quand"].replace("T", " ")),
                                     (_("Voir les versions"), self.revenir_sauvegarde), 30000)
        # vignette du projet pour l'Accueil
        try:
            png = ed.apercu.image_courante(320)
            if png:
                with open(chemin[:-len(EXTENSION_PROJET)] + "_vignette.png", "wb") as f:
                    f.write(png)
        except Exception:
            pass
        self.params.ajouter_recent(chemin)
        self.params["dernier_dossier"] = os.path.dirname(chemin)
        self.params.enregistrer()
        from . import secours
        secours.effacer(p)                        # enregistré : les copies de secours ne servent plus
        ed._secours_empreinte = None
        self._maj_titre(ed)
        self.accueil.rafraichir()
        self.ecrire_session()
        if getattr(p, "distant", None) and not sous:
            self._renvoyer_cloud(ed)
        elif sous:
            p.distant = None                         # « Enregistrer sous » sur ce poste : la copie n'a plus d'origine
            self._maj_titre(ed)
        if not getattr(self, "_sans_proposition_drive", False):
            try:
                from .dialogues_drive import proposer_apres_enregistrement
                proposer_apres_enregistrement(ed)
            except Exception as e:    # noqa: BLE001
                ed.encart.message(_("Dépôt sur le Drive non proposé : {e}", e=e), 6000)
        return True

    def medias_introuvables(self, ed=None):
        ed = ed or self.editeur_courant()
        if ed:
            from .dialogues_drive import DialogueManquants
            DialogueManquants(ed).exec()

    def emporter_tout(self):
        """1.4.245 : tout retrouver sur un autre ordinateur, par un disque externe."""
        from .dialogues_emporter import DialogueEmporter
        DialogueEmporter(self).exec()

    def espace_drive(self):
        from .dialogues_drive import DialogueEspaceDrive
        utilises = {m.get("copie_drive") for ed in self.editeurs() for m in ed.projet.medias if m.get("copie_drive")}
        DialogueEspaceDrive(self, self.params, frozenset(utilises)).exec()

    def preparer_appareils(self):
        ed = self.editeur_courant()
        if not ed:
            return
        ed.projet.d.pop("appareils_preparer", None)
        from .dialogues_drive import proposer_apres_enregistrement
        from . import drive_philcut as DP
        if not DP.disponible(self.params):
            QMessageBox.information(self, _("Drive"), _("Choisissez d'abord un lieu de synchronisation : Préférences › Comptes et synchro."))
            return
        avant = (DP.a_copier(ed.projet), [m for m in ed.projet.medias if os.path.exists((m.get("chemin") or "") + ".ia.json") and not m.get("copie_drive")])
        if not avant[0] and not avant[1]:
            ed.encart.message(_("Tout est déjà prêt : les vidéos ont leur copie légère et les créations sont déposées."), 6000)
            return
        proposer_apres_enregistrement(ed)

    def fermer_onglet(self, i):
        w = self.onglets.widget(i)
        if not isinstance(w, Editeur):
            return
        if w.projet.modifie:
            r = question_fr(self, _("Fermer"), _("Enregistrer les modifications de « {n} » ?", n=w.projet.nom),
                                     QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
            if r == QMessageBox.Cancel:
                return
            if r == QMessageBox.Save:
                self.onglets.setCurrentIndex(i)
                if not self.enregistrer():
                    return
        from . import secours
        secours.effacer(w.projet)                  # fermeture voulue : enregistré, ou « Ne pas enregistrer »
        w.apercu.arreter()
        w.preparation.fermer()
        w.catalogue.fermer()
        self.onglets.removeTab(i)
        w.deleteLater()
        self.ecrire_session()

    def afficher(self):
        """Première ouverture : plein écran (maximisée), la barre d'état du bas toujours visible au-dessus de la barre des
        tâches ; ensuite la taille et la place de la dernière fois, si elles tiennent dans l'écran actuel."""
        from PySide6.QtCore import QByteArray, QRect
        g = self.params.get("fenetre_geometrie")
        ok = False
        if g and not self.params.get("fenetre_maximisee", True):
            try:
                self.restoreGeometry(QByteArray.fromBase64(g.encode()))
                ecr = self.screen() or QApplication.primaryScreen()
                dispo = ecr.availableGeometry() if ecr else QRect()
                ok = dispo.isNull() or dispo.contains(self.frameGeometry())
            except Exception:    # noqa: BLE001
                ok = False
        if ok:
            self.show()
        else:
            self.showMaximized()

    @staticmethod
    def description_taches(taches):
        """« • Export : 42 % — encodage… » : une ligne par opération en cours."""
        lignes = []
        for t in taches:
            f, texte = getattr(t, "dernier", (0.0, ""))
            titre = getattr(t, "titre", "") or _("Opération")
            if "|" in (texte or ""):             # progression brute (octets) : on ne la montre pas
                texte = ""
            lignes.append(f"• {titre} : {int(f * 100)} %" + (f" — {texte[:80]}" if texte else ""))
        return "\n".join(lignes)

    def _quitter_malgre(self, en_cours):
        """Dire quelles opérations tournent (comme PhilPDF), les montrer d'un clic, ou quitter quand même."""
        m = QMessageBox(self)
        m.setIcon(QMessageBox.Question)
        m.setWindowTitle(_("Quitter"))
        m.setText(_("{n} opération(s) encore en cours :", n=len(en_cours)))
        m.setInformativeText(self.description_taches(en_cours) + "\n\n" + _("Les quitter maintenant les arrête."))
        voir = m.addButton(_("Voir les opérations"), QMessageBox.ActionRole)
        quitter = m.addButton(_("Quitter quand même"), QMessageBox.DestructiveRole)
        m.addButton(_("Rester"), QMessageBox.RejectRole)
        m.exec()
        if m.clickedButton() is voir:
            self.voir_activite()
            return False
        return m.clickedButton() is quitter

    def _retenir_geometrie(self):
        try:
            self.params["fenetre_maximisee"] = self.isMaximized()
            if not self.isMaximized():
                self.params["fenetre_geometrie"] = bytes(self.saveGeometry().toBase64()).decode()
        except Exception:    # noqa: BLE001
            pass

    def closeEvent(self, e):
        self._retenir_geometrie()
        for ed in self.editeurs():
            if ed.projet.modifie:
                self.onglets.setCurrentWidget(ed)
                r = question_fr(self, _("Quitter"), _("Enregistrer les modifications de « {n} » ?", n=ed.projet.nom),
                                         QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
                if r == QMessageBox.Cancel:
                    self._apres_fermeture = None
                    e.ignore()
                    return
                if r == QMessageBox.Save and not self.enregistrer():
                    self._apres_fermeture = None
                    e.ignore()
                    return
        # 0.9.97 : la synchronisation de fond s'interrompt sans rien perdre (elle reprend au prochain lancement) : elle ne
        # bloque plus la sortie (Philippe, 19/11 : « il me met toujours ça alors qu'il n'y a pas de synchro »)
        en_cours = [t for t in self.taches + sum((ed.taches for ed in self.editeurs()), [])
                    if t.isRunning() and not getattr(t, "interruptible", False)]
        if self.telechargements.tache is not None:
            en_cours.append(self.telechargements.tache)
        if en_cours and not self._quitter_malgre(en_cours):
            self._apres_fermeture = None
            e.ignore()
            return
        for t in en_cours:
            t.stopper()
        self.statusBar().showMessage(_("Fermeture : arrêt des opérations en cours et du son…"))
        self.arreter_sons()
        for ed in self.editeurs():
            try:
                ed.apercu.arreter()
                ed.preparation.fermer()
                ed.catalogue.fermer()
            except Exception:    # noqa: BLE001 : on ferme quand même
                pass
        self.ecrire_session()
        self.params.enregistrer()
        from . import secours
        for ed in self.editeurs():                 # fermeture normale : rien à récupérer au prochain démarrage
            secours.effacer(ed.projet)
        self.attendre_taches(3000)
        e.accept()
        lancer = getattr(self, "_apres_fermeture", None)
        if lancer is not None:                     # mise à jour : tout est enregistré et arrêté, on lance l'installation
            try:                                   # puis on sort tout de suite, sans laisser Qt détruire les objets
                lancer()                           # (plantage pyside6.abi3.dll signalé par Windows au redémarrage)
            finally:
                sortie_directe(0)

    def quitter_pour_maj(self, lancer):
        """Fermeture pour installer une mise à jour : mêmes questions qu'à la fermeture (enregistrer, opérations en
        cours), puis `lancer()` et sortie directe. Renvoie False si la personne a annulé."""
        self._apres_fermeture = lancer
        self.close()
        ok = getattr(self, "_apres_fermeture", None) is not None
        self._apres_fermeture = None
        return ok

    @staticmethod
    def arreter_sons():
        """Tous les lecteurs audio et vidéo arrêtés et vidés avant de quitter : le service audio de Windows n'est pas
        laissé avec un flux ouvert au moment où le programme s'arrête."""
        try:
            from PySide6.QtMultimedia import QMediaPlayer
            from PySide6.QtCore import QUrl
        except ImportError:
            return
        for w in QApplication.topLevelWidgets():
            for lp in w.findChildren(QMediaPlayer):
                try:
                    lp.stop()
                    lp.setSource(QUrl())
                except RuntimeError:
                    pass
        QApplication.processEvents()

    def attendre_taches(self, ms=30000):
        """Demande l'arrêt de toutes les tâches de fond puis attend, au plus ms en tout (pas par tâche), en laissant la
        fenêtre répondre : Windows ne la croit jamais « bloquée ». Ce qui ne s'arrête pas à temps (un téléchargement
        coincé sur le réseau) est abandonné proprement par la sortie directe du programme."""
        import time as _t
        autres = [self.telechargements.tache] if getattr(self, "telechargements", None) and self.telechargements.tache else []
        taches = list(self.taches) + sum((list(ed.taches) for ed in self.editeurs()), []) + autres
        for t in taches:
            try:
                if t.isRunning():
                    t.stopper()
            except RuntimeError:
                pass
        fin = _t.monotonic() + ms / 1000
        while _t.monotonic() < fin:
            try:
                vivantes = [t for t in taches if t.isRunning()]
            except RuntimeError:
                vivantes = []
            if not vivantes:
                return
            QApplication.processEvents()
            vivantes[0].wait(50)

    # ---------------------------------------------------------------- glisser-deposer sur la fenetre
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        chemins = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        projets = [c for c in chemins if c.lower().endswith(EXTENSION_PROJET)]
        medias = [c for c in chemins if est_video(c) or est_audio(c) or est_image(c)]
        for p in projets:
            self.ouvrir(p)
        if medias:
            ed = self.editeur_courant() or self.nouveau_projet("16:9", os.path.splitext(os.path.basename(medias[0]))[0])
            ed.importer(medias)

    # ---------------------------------------------------------------- outils globaux
    def outil_global(self, oid):
        if oid == "exporter":
            self.exporter()
        elif oid == "fabrique":
            self.fabrique()
        elif oid == "musique":
            self.musique()
        elif oid == "sous_titres":
            self.sous_titres()
        elif oid == "voix":
            self.voix()
        elif oid == "partager":
            self.partager()

    def exporter_vers(self):
        """0.9.78 : exporter puis envoyer vers le NAS, Google Drive, pCloud… (case cochée d'office dans la fenêtre d'export)."""
        self._exporter_vers = True
        try:
            self.exporter()
        finally:
            self._exporter_vers = False

    def exporter(self):
        ed = self.editeur_courant()
        if not ed or not ed.projet.clips:
            QMessageBox.information(self, _("Exporter"), _("Rien à exporter : posez des plans dans la timeline."))
            return
        utilises = {c["media"] for c in ed.projet.clips}
        absents = [m for m in ed.projet.medias if m["id"] in utilises and not os.path.exists(m.get("chemin") or "")]
        legeres = [m for m in ed.projet.medias if m["id"] in utilises and m.get("copie_legere")]
        if absents:
            b = QMessageBox.question(self, _("Exporter"), _("{n} média(s) utilisé(s) dans le film sont introuvables sur ce poste : {l}.\n\n"
                                                            "Les rattacher d'abord (recommandé) ?", n=len(absents),
                                                            l=", ".join(m.get("nom", "") for m in absents[:5])),
                                     QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
            if b == QMessageBox.Cancel:
                return
            if b == QMessageBox.Yes:
                self.medias_introuvables(ed)
                return
        if legeres:
            QMessageBox.information(self, _("Exporter"), _("{n} vidéo(s) seront exportées depuis leur copie légère 720p (l'original n'est "
                                                           "pas sur ce poste) : la qualité de ces passages sera réduite.", n=len(legeres)))
        from .dialogues_video import DialogueExport
        from . import export, titres
        # 1.4.168 (Philippe, 21/12 : « export de la sélection ou de tout le projet ») : des plans sont sélectionnés dans la
        # timeline : PhilCut demande s'il faut n'exporter qu'eux
        pj = ed.projet
        choisis = [i for i in ed.timeline.selection() if ed.projet.clip(i)]
        partiel = getattr(self, "_test_export_selection", None)
        if choisis and len(choisis) < len(ed.projet.clips) and partiel is None and not os.environ.get("PHILCUT_TESTS"):
            mb = QMessageBox(self)
            mb.setWindowTitle(_("Exporter"))
            mb.setText(_("{n} plan(s) sont sélectionnés dans la timeline. Exporter seulement cette sélection (avec les textes "
                         "sélectionnés), ou tout le projet ?", n=len(choisis)))
            b_sel = mb.addButton(_("La sélection"), QMessageBox.AcceptRole)
            b_tout = mb.addButton(_("Tout le projet"), QMessageBox.AcceptRole)
            mb.addButton(_("Annuler"), QMessageBox.RejectRole)
            mb.exec()
            if mb.clickedButton() not in (b_sel, b_tout):
                return
            partiel = mb.clickedButton() is b_sel
        if partiel and choisis:
            pj = export.selection(ed.projet, choisis, ed.timeline.selection_calques()) or ed.projet
        d = DialogueExport(self, pj, self.params)
        if d.exec() != QDialog.Accepted:
            return
        sortie = d.chemin.text().strip()
        if not sortie:
            return
        if not os.path.splitext(sortie)[1]:                 # 1.4.184 (journal du 22/12 : « Hyperframes » sans .mp4, export refusé)
            sortie += ".mp4"
        os.makedirs(os.path.dirname(sortie) or ".", exist_ok=True)
        self.params["dernier_dossier_export"] = os.path.dirname(sortie)
        self.params["export_destination"] = d.dest.currentData()
        self.params.enregistrer()
        dest, enc, qual = d.dest.currentData(), d.enc.currentData(), d.qualite.currentData()
        st = list(pj.d.get("sous_titres") or [])
        pj.d["ducking"] = self.params.get("ducking", True)
        # 1.4.1 : volume du film. Ramené à la cible (conseillé) ; laissé tel quel s'il est demandé, après avertissement
        from . import niveau_sonore as NS
        tel_quel = not self.params.get("son_normaliser", True)
        _k, lufs, crete = NS.cible(pj, self.params, dest)
        if tel_quel:
            mes = NS.a_jour(pj)
            etat, phrase = NS.verdict(mes, lufs, crete) if mes else ("ok", "")
            if etat != "ok":
                q = QMessageBox(QMessageBox.Warning, _("Volume du film"), phrase + "\n\n" + _(
                    "Vous avez choisi de laisser le volume tel quel (Préférences › Export). « Corriger » le ramène à la cible "
                    "pour cet export."), QMessageBox.NoButton, self)
                b_corr = q.addButton(_("Corriger"), QMessageBox.AcceptRole)
                b_tel = q.addButton(_("Exporter tel quel"), QMessageBox.DestructiveRole)
                q.addButton(_("Annuler"), QMessageBox.RejectRole)
                q.exec()
                if q.clickedButton() is b_corr:
                    tel_quel = False
                elif q.clickedButton() is not b_tel:
                    return
        import copy
        projet_copie = copy.deepcopy(pj)
        projet_copie.d["son_tel_quel"], projet_copie.d["son_lufs"] = tel_quel, lufs
        travaux = [(projet_copie, sortie, dest)]
        noms = {sortie}
        for dest2 in d.autres_formats():                    # exports en série (0.9.25) : un fichier par format coché
            if dest2 == dest:
                continue
            nom = export.nom_autre(sortie, dest2)
            if nom in noms:
                b, x = os.path.splitext(nom)
                nom = f"{b}_{dest2}{x}"
            noms.add(nom)
            pj2 = export.autre_format(pj, dest2)
            pj2.d["son_tel_quel"], pj2.d["son_lufs"] = tel_quel, NS.cible(pj, self.params, dest2)[1]
            travaux.append((pj2, nom, dest2))

        def travail(tache):
            journal = []
            for k, (pj, sor, de) in enumerate(travaux):
                ex = export.Exportateur(pj, sor, de, qualite=qual, encodeur=enc, params=self.params)
                try:
                    ex.lancer(progression=lambda f, k=k: tache.avancer((k + f) / len(travaux), os.path.basename(sor)),
                              arret=lambda: tache.arret, sous_titres=st)
                    try:                             # 1.4.1 : le volume du fichier fait, mesuré et dit
                        m = NS.mesurer(sor)
                        journal.append("♪ " + _("Son de {f} : {v}", f=os.path.basename(sor),
                                         v=NS.verdict(m, pj.d["son_lufs"], -1.0)[1]))
                    except Exception as e:               # noqa: BLE001 : le film est fait, la mesure est un plus
                        journal.append(f"Mesure du son : {e}")
                    if d.srt.isChecked() and st:
                        with open(os.path.splitext(sor)[0] + ".srt", "w", encoding="utf-8") as f:
                            f.write(titres.srt(st))
                    journal += ex.journal
                finally:
                    ex.nettoyer()
            return journal
        t = Tache(travail, _("Export"))
        self.taches.append(t)
        ed.encart.suivre(t, _("Export vers {f}", f=os.path.basename(sortie)), (_("Publier…"), lambda: self.publier(sortie)))
        t.fini.connect(lambda r, e: self._exporte(sortie, r, e, d.drive.isChecked()))
        t.start()

    def publier(self, fichier=""):
        ed = self._editeur_ou_nouveau()
        from .dialogues_publication import DialoguePublier
        from .widgets import non_bloquante
        return non_bloquante(self, ("publier", id(ed)), lambda: DialoguePublier(self, ed.projet, self.params, fichier))

    def _exporte(self, sortie, journal, erreur, deposer):
        from .journal import ecrire
        if erreur:
            ecrire("export", f"✕ {sortie} : {erreur}")
            return
        ed = self.editeur_courant()
        if ed:
            ed.projet.d["dernier_export"] = sortie
        ecrire("export", f"✓ {sortie}" + (f" ({'; '.join(journal)})" if journal else ""))
        son = [j for j in journal or [] if j.startswith("♪ ")]
        if son:
            self.statusBar().showMessage(son[0], 15000)
        if deposer:
            self.partager(sortie)

    def ouvrir_externe(self, chemin):
        if os.path.exists(chemin):
            QDesktopServices.openUrl(QUrl.fromLocalFile(chemin))

    def action_fichier(self, chemin, action):
        if action == "dossier":
            self.ouvrir_externe(os.path.dirname(chemin))
        elif action == "retirer":
            self.params["recents"] = [p for p in self.params.get("recents") or [] if p != chemin]
            self.params.enregistrer()
            self.accueil.rafraichir()

    def atelier_logo(self):
        """Atelier de logo ; « Enregistrer et animer » enchaîne sur la Fabrique avec ce logo."""
        from .dialogues_logo import DialogueLogo
        from .widgets import non_bloquante

        def fabriquer():
            d = DialogueLogo(self, self.params)
            d.accepted.connect(lambda: d.png and self.fabrique(image=d.png, texte=d.logo.get("nom")))
            return d
        return non_bloquante(self, "logo", fabriquer)

    def remplir_fabrique(self, fb, ed=None):
        """Le menu Fabrique IA (0.9.46) : le seul endroit où l'on crée vidéo, musique, image et logo. Le même menu sert à la
        barre de menus et aux clics droits (« Fabrique IA › ») : un seul endroit à apprendre. Sous-menus et entrées par
        ordre alphabétique (accents ignorés)."""
        from PySide6.QtWidgets import QWidgetAction
        fb.setToolTipsVisible(True)
        quand = (lambda f: (lambda: f(ed))) if ed is not None else (lambda f: (lambda: self._ed(f)))

        def ent(ic, lib, aide, fonction, raccourci=None):
            return (ic, lib, aide, fonction, raccourci)
        groupes = [
            (icone("image"), _("Image"), _("Retoucher une image du film par l'IA de ce poste (gratuite) : dessin animé, 3D, peinture…"), [
                ent(icone("ia"), _("Retoucher l'image du film (dessin animé, 3D, peinture…)…"),
                    _("A partir de l'image à la ligne rouge, sur ce poste, gratuitement."), quand(lambda e: e.atelier_ia("image")))]),
            (icone("logo"), _("Logo, intro et vignette"), _("Votre logo, puis ce qui l'utilise : logo animé, intro ou fin, vignette de la "
                                                               "vidéo pour YouTube, image fixe. L'IA peut proposer des idées."), [
                ent(icone("assistant"), _("Image ou logo dessiné par l'IA de ce poste…"),
                    _("Une image dessinée à partir d'une phrase : rien n'est envoyé, rien n'est payé ; plus lent sans carte graphique."),
                    quand(lambda e: e.atelier_ia("logo"))),
                ent(None, _("Image fixe à poser dans le film…"), _("Une image composée au format du film, posée au-dessus à la ligne rouge."),
                    quand(lambda e: e.vignette_composee("image"))),
                ent(icone("assistant"), _("Assistant de création : une intro ou un logo animé, guidé pas à pas…"),
                    _("Dites en quelques mots l'intro voulue ; l'assistant en déduit logo, style, fond et son, vous fait choisir d'où "
                      "vient chacun, montre l'aperçu animé, fabrique avec le son, puis la pose au début, à la fin ou à la ligne rouge."),
                    quand(lambda e: e.assistant_creation(intro=True))),
                ent(icone("fabrique"), _("Logo animé, intro ou fin de vidéo…"),
                    _("Des modèles animés avec votre texte ou votre logo, posés au début ou à la fin du film."),
                    lambda: self.fabrique(onglet=0), "Ctrl+Shift+F" if ed is None else None),
                ent(icone("logo"), _("Mon logo : le dessiner ou le modifier (Atelier de logo)…"),
                    _("Gabarits, textes et formes à la souris ; « Idées par l'IA » demande des propositions à l'IA cloud (votre clef). "
                      "Votre logo est ensuite proposé dans la Fabrique (logo animé) et dans la vignette de la vidéo."), self.atelier_logo),
                ent(icone("image"), _("Vignette de la vidéo (miniature YouTube)…"),
                    _("L'image qu'on voit sur YouTube avant de cliquer : à partir d'une image du film, avec titre, flèche et votre logo ; "
                      "elle part avec l'export et la publication."), quand(lambda e: e.vignette_composee("vignette")))]),
            (icone("fabrique"), _("Animation (motion design)"),
             _("Chiffres qui montent, barres qui poussent, courbe qui se trace, titres animés, aux couleurs de votre charte : "
               "moteur de PhilCut, HyperFrames, HeyGen ou Remotion, au choix (PhilCut conseille)."), [
                ent(icone("fabrique"), _("Motion design IA (look pro) : décrivez-la, l'IA la construit…"),
                    _("Tout ce que vous imaginez, avec la méthode des outils en ligne : l'IA choisit des blocs éprouvés, fait "
                      "dessiner les objets (Gemini), filmer les effets réalistes (vidéo IA), écrit la composition avec le modèle "
                      "adapté, puis regarde son rendu et se corrige ; chaque coût est demandé."),
                    quand(lambda e: e.animation_libre())),
                ent(icone("fabrique"), _("Eclaté d'un objet par Blender (hamburger, montre…)…"),
                    _("Une phrase ou une photo : l'IA invente les pièces, Blender les écarte en image et en vidéo (gratuit), puis l'IA leur donne leur "
                      "vraie matière si vous le voulez. Le nombre de détails se règle."),
                    quand(lambda e: e.eclate_blender())),
                ent(icone("fabrique"), _("Personnage animé (pantin) : il bouge, il parle…"),
                    _("Un personnage créé par l'IA, ou d'après une photo (personne d'accord), découpé en pièces : vous lui "
                      "donnez des mouvements (saluer, marcher, montrer, sauter…), des expressions, et sa bouche suit la voix. "
                      "Environ 0,09 $ pour créer le personnage ; tout le reste est gratuit, sur ce poste."),
                    quand(lambda e: e.pantin())),
                ent(icone("fabrique"), _("Animations explicatives d'après ce qui est dit (série)…"),
                    _("PhilCut lit ce qui est dit et propose toute une série d'animations dans le même style : cartes de chapitre, "
                      "chiffres, comparaisons, listes, citation ; la première pour accord, puis les autres ; sur ce poste, gratuit."),
                    quand(lambda e: e.serie_animations())),
                ent(icone("fabrique"), _("Animation simple : chiffres, graphiques, titre (avec 1 ou 2 images)…"),
                    _("Chiffres, barres, courbe, camembert, jauge, comparaison, classement, chronologie, liste, citation, titre ou "
                      "appel à l'action : dites ce que vous voulez ou collez vos chiffres ; trois propositions, des curseurs, l'aperçu "
                      "immédiat ; puis le moteur conseillé fabrique, vous regardez, vous posez."), quand(lambda e: e.animation())),
                ent(icone("fabrique"), _("Sous-titres animés (les mots dits)…"),
                    _("Mettez la partie en jaune sur ce qui est dit : mot surligné, mots qui sautent, un mot à la fois ou karaoké, "
                      "posés au-dessus du film au bon moment."), quand(lambda e: e.animation(genre="sous_titres"))),
                ent(icone("fabrique"), _("Habillage : bandeau, barre de progression, capture qui défile…"),
                    _("Le nom et la fonction de qui parle, une barre qui avance sur toute la vidéo avec vos chapitres, une capture "
                      "qui défile dans un cadre."), quand(lambda e: e.animation(genre="bandeau"))),
                ent(icone("logo"), _("Ma charte (couleurs, polices, logo)…"),
                    _("Renseignée une fois (ou tirée de votre logo ou de votre site), reprise par toutes les animations."),
                    quand(lambda e: e.ma_charte()))]),
            (icone("musique"), _("Musique"), _("Créer une musique sur ce poste (gratuit) ou en chercher une en ligne, avec ce qui est "
                                                 "permis expliqué."), [
                ent(icone("assistant"), _("Assistant de création : une musique ou une chanson, guidé pas à pas…"),
                    _("Dites en quelques mots la musique voulue ; l'assistant en déduit style, voix, paroles et déroulé, vous fait "
                      "choisir d'où vient chacun (morceau à vous, en ligne, description, liste), puis crée partie par partie sur ce poste."),
                    quand(lambda e: e.assistant_creation(musique=True))),
                ent(icone("telecharger"), _("Chercher une musique en ligne (YouTube Music, YouTube, archives libres)…"),
                    _("Chercher, écouter et télécharger le son d'un titre."), (lambda: self.musique_en_ligne(ed))),
                ent(icone("ia"), _("Continuer avec ma voix…"),
                    _("Une nouvelle phrase dite avec la voix d'un plan du film (la vôtre, ou celle d'une personne d'accord) : pour "
                      "continuer un commentaire sans tout réenregistrer. Sur ce poste, gratuit."),
                    quand(lambda e: e.continuer_voix())),
                ent(icone("ia"), _("Créer une musique par IA (Fabrique musique)…"),
                    _("Style, ambiance, tempo, instruments, voix : une consigne solide, améliorable par l'IA ; créée sur ce poste, gratuitement."),
                    quand(lambda e: e.fabrique_musique())),
                ent(icone("ia"), _("Séparer voix, musique et bruits…"),
                    _("Du plan choisi dans le film, sinon d'un fichier : retirer la voix d'une chanson, garder une voix nette, isoler "
                      "l'ambiance. Sur ce poste, gratuit."),
                    quand(lambda e: e.separer_sons())),
                ent(icone("musique"), _("Séparer les instruments (12 pistes)…"),
                    _("Du plan choisi dans le film, sinon d'un fichier : batterie, basse, guitares, piano, cordes, vents… chacun sur sa piste, "
                      "pour baisser, retirer ou garder un instrument. Sur ce poste, gratuit ; usage non commercial."),
                    quand(lambda e: e.separer_sons(instruments=True)))]),
            (icone("camera"), _("Vidéo"), _("Créer des plans qui manquent au film : à partir d'une phrase, d'une histoire ou d'une image du "
                                              "film. D'abord l'IA de ce poste (gratuite), puis Gemini (votre clef, prix annoncé), puis Google Flow."), [
                ent(icone("assistant"), _("Assistant de création : guidé pas à pas…"),
                    _("Dites en quelques mots ce que vous voulez ; l'assistant en déduit personnes, objets et plans, pré-remplis, "
                      "vous fait valider carte par carte, prépare les images, fabrique, relit chaque plan ; budget affiché. Pour "
                      "continuer un rush, créer une scène, ou une musique."),
                    quand(lambda e: e.assistant_creation())),
                ent(icone("ia"), _("Laisser faire l'IA : une vidéo en une fois…"),
                    _("Une phrase, un personnage de votre bibliothèque si vous voulez, et l'IA fait le reste au hasard : ultra rapide, prix annoncé."),
                    quand(lambda e: e.video_libre())),
                ent(icone("ia"), _("Partir d'une image : mise en scène, mini vidéo ou transition…"),
                    _("Une image, trois choix : la mettre en mouvement avec un effet, en faire une mini vidéo par l'IA, ou créer un passage entre "
                      "votre plan et elle."),
                    quand(lambda e: e.partir_d_une_image())),
                ent(icone("ia"), _("Labo Grok : essayer une vidéo à la main…"),
                    _("Image de départ, instants clés, références nommées, consigne courte : vous voyez exactement ce qui part "
                      "chez Grok (votre clef xAI, prix annoncé). Pour essayer une idée et comparer les essais."),
                    self.labo_grok),
                ent(None, _("Effets tout faits sur le film (en images)…"),
                    _("Plus de cinquante effets tout faits, chacun montré en mouvement sur votre image : fondre, gonfler, changer la tenue, "
                      "pluie, neige, dessin animé, ralenti… Gratuits sur ce poste, ou par l'IA cloud avec le prix avant."), quand(lambda e: e.atelier_ia("video"))),
                ent(None, _("Histoire en plusieurs plans (Séquence IA)…"),
                    _("Plusieurs plans qui se suivent avec les mêmes personnages, leurs répliques et une musique. Reprend votre dernière "
                      "histoire ; « Nouvelle histoire » dans la fenêtre pour repartir de zéro."), quand(lambda e: e.sequence_ia())),
                ent(None, _("Mes plans IA déjà fabriqués (dossier)…"),
                    _("Les plans vidéo générés et les logos fabriqués sont gardés dans ce dossier, même s'ils ne sont plus dans un projet."),
                    self._dossier_fabrique),
                ent(icone("ia"), _("Magnifier le plan choisi (mêmes éléments, plus beau)…"),
                    _("Une animation finie repassée par une IA vidéo : matière, lumière, ombres, fluidité ; prix annoncé, original gardé"),
                    quand(lambda e: e.sur_plan_choisi("magnifier", "video"))),
                ent(icone("ia"), _("Plan de liaison entre deux plans…"),
                    _("Un plan qui part de la dernière image d'un plan et arrive à la première image du suivant : l'IA regarde les "
                      "deux images et propose des passages. Transition 3D gratuite, IA de ce poste, ou Gemini (prix annoncé)."),
                    quand(lambda e: e.plan_liaison())),
                ent(icone("ia"), _("Clip de groupe d'après une chanson…"),
                    _("PhilCut écoute la chanson (parties, mesures, voix), invente le groupe, propose les plans calés sur les "
                      "mesures ; fabrication par le cloud, prix total demandé avant, lèvres du chanteur sur la voix."),
                    quand(lambda e: e.clip_groupe())),
                ent(icone("ia"), _("Reel face caméra (une vidéo où vous parlez)…"),
                    _("Blancs et « euh » coupés, son au niveau des réseaux, grands mots, accents, sous-titres mot à mot, plans "
                      "de coupe (vos rushes, Pexels, ou l'IA, prix demandé), écrans partagés : un reel 9:16 dans un nouveau "
                      "projet, modifiable à la main, retouché par une phrase."),
                    quand(lambda e: self.reel_face(e))),
                ent(icone("ia"), _("Reel d'après ma voix (voix off, cadres de verre)…"),
                    _("Une voix off devient un reel documentaire : plans dans des cadres de verre, grille pendant les "
                      "énumérations, pages machine à écrire, grand mot et cartes, présentateur dans une vieille télévision, "
                      "bruitages ; 9:16 ou 16:9, dans un nouveau projet, retouché par une phrase."),
                    quand(lambda e: self.reel_voix(e))),
                ent(icone("ia"), _("Vidéo de narration d'après ce qui est dit…"),
                    _("La voix est transcrite sur ce poste et découpée en idées ; une image animée par idée (proposée, modifiable), "
                      "posée exactement sous les mots ; un présentateur peut apparaître. Cloud, prix total demandé avant."),
                    quand(lambda e: e.narration())),
                ent(icone("ia"), _("Personnage qui parle (une image et votre son)…"),
                    _("Une image du personnage devient une vidéo qui dit votre son (voix, chanson) : les lèvres suivent le son. "
                      "fal.ai, prix annoncé. Pour un plan déjà fait : clic droit sur le plan › « Faire parler ce plan… »."),
                    quand(lambda e: e.faire_parler(genre="image"))),
                ent(icone("ia"), _("Plan vidéo à partir d'une phrase…"),
                    _("Décrivez le plan (« survol de collines au lever du soleil ») : IA de ce poste, Gemini ou Flow."),
                    lambda: self.fabrique(onglet=1))]),
        ]
        # 1.4.102 (Philippe, 11/12 22h11) : tout ce que propose le clic droit d'un plan se retrouve ici, rangé par genre ; ces
        # entrées agissent sur le plan choisi dans la timeline (sinon celui sous la ligne rouge)
        def plan(lib, quoi, genre, aide):
            return ent(None, lib, aide + " " + _("Sur le plan choisi (ou sous la ligne rouge)."),
                       quand(lambda e, q=quoi, g=genre: e.sur_plan_choisi(q, g)))
        sur_plan = {
            _("Image"): [
                ent(icone("image"), _("Atelier image : retoucher l'image du plan (effacer, ajouter, objets, 3D, lumière)…"),
                    _("La fenêtre de retouche : effacer, ajouter un objet, le tourner, changer la lumière, Nano Banana 3."),
                    quand(lambda e: e.sur_plan_choisi("atelier_image", "image"))),
                plan(_("Retirer le fond de la photo…"), "fond_retirer", "photo", _("Sur une photo posée dans le film.")),
                plan(_("Remplacer un élément de l'image par un de ma bibliothèque…"), "remplacer", "image",
                     _("Un objet ou une personne de l'image remplacé par une création gardée.")),
                plan(_("Mettre en valeur un personnage…"), "valeur", "image", _("Suivi, éclairé, le fond atténué.")),
                plan(_("Visages plus nets…"), "pers_nets", "image", _("Chaque visage refait net puis recollé.")),
                plan(_("Retouche beauté…"), "pers_beaute", "image", _("Yeux, dents, visage, maquillage léger.")),
                plan(_("Silhouette…"), "pers_silhouette", "image", _("Affiner, allonger les jambes.")),
                ent(None, _("Enregistrer l'image à la ligne rouge…"), _("L'image du film à la ligne rouge, en fichier."),
                    quand(lambda e: e._demande_menu("", "image")))],
            _("Vidéo"): [
                plan(_("Continuer ce plan avec l'assistant IA…"), "assistant", "image",
                     _("La suite du plan, à partir de sa dernière image.")),
                plan(_("Effacer un objet de ce plan…"), "effacer_objet", "video", _("Un objet effacé sur tout le plan.")),
                plan(_("Changer un objet dans ce plan (le reste intact)…"), "objet_video", "video",
                     _("D'après une phrase, ou d'après une photo (une voiture par une autre) ; prix montré avant.")),
                plan(_("Effet sur un objet qui bouge…"), "effet_objet", "video", _("Un effet qui suit l'objet.")),
                plan(_("Mise au point après coup…"), "mise_au_point", "video", _("Le net passe d'un sujet à l'autre.")),
                plan(_("Agrandir en haute définition (Modal, jusqu'à la 4K)…"), "agrandir_hd", "video",
                     _("SeedVR2 chez Modal ; prix montré avant.")),
                plan(_("Faire parler ce plan sur le son dessous…"), "levres", "image",
                     _("Les lèvres suivent la voix posée sous le plan.")),
                plan(_("Prolonger ce plan (image tenue, ralenti ou IA)…"), "prolonger", "image",
                     _("Quelques secondes de plus, au début ou à la fin.")),
                plan(_("Fond vert : poser un décor dessous…"), "decor", "image", _("Le vert devient transparent.")),
                plan(_("Illustrer ce qui est dit dans ce plan (vidéo de narration)…"), "narration", "son",
                     _("Une image animée par idée, sous les mots.")),
                plan(_("Réunir avec les sons posés dessous (un seul plan)"), "reunir_sons", "image",
                     _("Bruitages et musique entrent dans le plan.")),
                plan(_("Aplatir ce plan (le refaire en un seul fichier)…"), "aplatir", "image",
                     _("Effets et réglages calculés une fois pour toutes."))],
            # 1.4.119 (Philippe, 13/12 20h58 : « les deux dernières lignes du menu sont identiques ») : « Séparer… » et
            # « Continuer avec ma voix… » du menu Musique prennent déjà le plan choisi ; pas de doublon « du plan »
            _("Musique"): [
                plan(_("Atelier son : modifier le son du plan…"), "atelier_son", "son",
                     _("Couper, nettoyer, voix, effets ; le son d'une vidéo est détaché d'abord.")),
                plan(_("Créer le clip du groupe d'après ce morceau…"), "clip_groupe", "son",
                     _("Le clip calé sur les mesures du morceau choisi.")),
                plan(_("Chanter avec ma voix…"), "chanter", "son", _("Le chant du morceau refait avec votre voix.")),
                plan(_("Son d'après l'image (IA)…"), "son_video", "video", _("Moteur, pas, porte, vent… fabriqués d'après la vidéo ; prix montré avant.")),
                plan(_("Couper ce son à la fin de la vidéo"), "son_fin", "son", _("La musique s'arrête avec la vidéo, en fondu."))],
        }
        for ic, titre, explication, entrees in sorted(groupes, key=lambda g: alpha(g[1])):
            sm = fb.addMenu(ic, titre)
            sm.setToolTipsVisible(True)
            lb = QLabel(explication)
            lb.setWordWrap(True)
            lb.setFixedWidth(430)
            lb.setStyleSheet("color:palette(placeholder-text);padding:6px 12px 8px 12px;font-style:italic")
            wa = QWidgetAction(sm)
            wa.setDefaultWidget(lb)
            wa.setEnabled(False)
            sm.addAction(wa)
            sm.addSeparator()
            for ic_, lib, aide, fonction, raccourci in sorted(entrees + sur_plan.get(titre, []), key=lambda e: alpha(e[1])):
                a_ = sm.addAction(ic_, lib, fonction) if ic_ is not None else sm.addAction(lib, fonction)
                if raccourci:
                    a_.setShortcut(raccourci)
                a_.setToolTip(aide)
                a_.setStatusTip(aide)
        fb.addSeparator()
        a_ = fb.addAction(_("Créations à refaire ou à calculer…"),
                          (lambda: self.creations_a_traiter(ed)) if ed is not None else (lambda: self._ed(lambda e: self.creations_a_traiter(e))))
        a_.setToolTip(_("Les créations IA demandées sur un autre appareil, ou dont le fichier manque : les calculer ici gratuitement ou "
                        "les refaire, comparer avant / après, sans jamais payer deux fois."))
        a_ = fb.addAction(_("Reprendre une création en cours…"),
                          (lambda: ed.reprendre_en_cours()) if ed is not None else (lambda: self._ed(lambda e: e.reprendre_en_cours())))
        a_.setToolTip(_("Fabrique musique, assistant (musique ou vidéo), clip de groupe, motion design IA, personnage animé : gardés "
                        "à chaque changement, repris là où vous en étiez, même après un plantage ; rien de déjà payé n'est refait."))
        a_ = fb.addAction(_("Ma bibliothèque de créations (personnages, lieux, voix, styles…)…"),
                          (lambda: ed.bibliotheque_creations()) if ed is not None else (lambda: self._ed(lambda e: e.bibliotheque_creations())))
        a_.setToolTip(_("Ce que vous avez gardé pour le réutiliser tel quel : personnages et musiciens avec leur fiche, objets, lieux, "
                        "voix (chanteur, chanteuse, narration), styles nommés, musiques, images. Elle vous suit sur vos autres postes."))
        a_ = fb.addAction(_("Crédits et recharges des IA…"), self.credits_ia)
        a_.setToolTip(_("Chaque service payant (Claude, Gemini, fal.ai, Higgsfield, HeyGen) : à quoi il sert, son crédit, ce que "
                        "PhilCut y a dépensé ce mois, « Recharger… » et « Connecter… »."))
        a_ = fb.addAction(_("Mises à jour des IA (locales et cloud)…"), self.maj_ia)
        a_.setToolTip(_("Moteurs et modèles de l'IA locale à mettre à jour (essayés, retour arrière possible) ; "
                        "adresses, prix et état des IA cloud."))
        return fb

    def fabrique(self, image=None, texte=None, recette=None, onglet=None):
        ed = self._editeur_ou_nouveau()
        from .dialogues_video import DialogueFabrique
        d = DialogueFabrique(self, ed.projet, self.params)
        if onglet is not None:
            d.onglets.setCurrentIndex(onglet)
        if recette:                                    # 0.9.40 : reprendre un plan IA avec ses réglages d'origine
            d.onglets.setCurrentIndex(1)
            d.sujet.setPlainText(recette.get("sujet") or "")
            if recette.get("style"):
                d.style.setCurrentText(recette["style"])
            d.duree_ia.setValue(int(recette.get("duree") or 8))
            d.consigne.setPlainText(recette.get("consigne") or "")
            if recette.get("voie") == "locale" and d.voie_locale.isEnabled():
                d.voie_locale.setChecked(True)
            elif recette.get("voie") == "cloud" and d.voie_veo.isEnabled():
                d.voie_veo.setChecked(True)
                i = d.modele_veo.findData(recette.get("modele"))
                if i >= 0:
                    d.modele_veo.setCurrentIndex(i)
            else:
                d.voie_flow.setChecked(True)
        if image:
            d.image.setText(image)
            d.onglets.setCurrentIndex(0)
        if texte:
            d.texte.setText(texte)
        if d.exec() != QDialog.Accepted:
            if getattr(d, "vers_sequence", False):
                ed.sequence_ia()
            return
        L, H = ed.projet.taille
        if d.onglets.currentIndex() == 0:
            texte = d.texte.text().strip() or "PhilCut"
            modele, duree, usage = d.modele.currentData(), d.duree.value(), d.usage.currentData()
            dossier = os.path.join(dossier_donnees(), "fabrique")
            os.makedirs(dossier, exist_ok=True)
            sortie = os.path.join(dossier, f"logo_{modele}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4")
            image = d.image.text().strip() or None
            sous = d.sous.text().strip()

            from . import intros as IN
            oi = d.options_intro()

            def travail(tache):
                if modele in IN.MODELES:
                    return IN.fabriquer(sortie, modele, texte, sous, L, H, ed.projet.cadence, duree, fond=oi["fond"], couleurs=oi["couleurs"],
                                        image_film=oi["image_film"], logo=image, progression=lambda f: tache.avancer(f))
                return FAB.fabriquer_logo(sortie, texte, modele, L, H, ed.projet.cadence, duree, progression=lambda f: tache.avancer(f), image_logo=image, sous_texte=sous)
            t = Tache(travail, _("Fabrique"))
            self.taches.append(t)
            ed.encart.suivre(t, _("Fabrication du logo « {t} »", t=texte))
            t.fini.connect(lambda r, e: self._logo_pret(ed, sortie, usage, e))
            t.start()
        else:
            consigne = d.consigne.toPlainText().strip() or FAB.consigne_plan("illustration", d.sujet.toPlainText().strip(), d.style.currentText().strip(), d.duree_ia.value(), ed.projet.format, params=self.params, traduire=True)
            self.params["fabrique_style"] = d.style.currentText().strip()
            self.params["dossier_flow"] = d.dossier.text().strip()
            self.params.enregistrer()
            if d.voie_locale.isChecked():
                self._plan_local(ed, d, consigne)
                return
            if d.voie_veo.isChecked():
                from . import generateurs_video as GV
                modele = d.modele_veo.currentData()
                mo = GV.modele(modele, self.params)
                if not mo:
                    return
                prix = GV.prix(mo, d.duree_ia.value())
                fourn = GV.FOURNISSEURS[mo["fournisseur"]]["nom"]
                if QMessageBox.question(self, _("Plan IA"), _("Générer ce plan avec {m} pour au plus {p} $ environ (facturé sur votre clef {f}) ?",
                                                             m=mo["nom"], p=prix, f=fourn)) != QMessageBox.Yes:
                    return
                dossier = FAB.dossier_plans()
                sortie = os.path.join(dossier, f"plan_ia_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4")
                rec = FAB.recette_plan(d, consigne, "cloud", modele, ed.projet.format)
                rec.update(paye=True, cout_max=prix)
                params, duree_ia, fmt = self.params, d.duree_ia.value(), ed.projet.format

                def travail(tache):
                    # Google ne dit pas où il en est : PhilCut montre le temps écoulé et une barre estimée (pas un faux « 2 % »)
                    import threading
                    import time as _t
                    fin = threading.Event()
                    t0 = _t.monotonic()

                    def battement():
                        while not fin.wait(1.0):
                            e = int(_t.monotonic() - t0)
                            tache.avancer(min(0.95, e / 150.0), _("{m} calcule le plan : {e} s écoulées. D'habitude 1 à 3 min ; la barre est une "
                                                                  "estimation, le service ne donne pas son avancement.", m=fourn, e=e))
                    threading.Thread(target=battement, daemon=True).start()
                    try:
                        return GV.generer(params, modele, consigne, sortie, duree_ia, fmt, progression=None, arret=lambda: tache.arret)
                    finally:
                        fin.set()

                def fini(r, e):
                    if e:
                        QMessageBox.warning(self, _("Plan IA"), str(e))
                        return
                    from . import creations
                    creations.ecrire(sortie, rec)
                    ed.importer([sortie])
                    ed.encart.suivre_message(_("Plan IA rangé dans {d} ; il est dans les médias du projet.", d=dossier),
                                             (_("Ouvrir le dossier"), lambda: self._ouvrir_dans_systeme(dossier)), 30000)
                t = Tache(travail, _("Plan IA"))
                self.taches.append(t)
                ed.encart.suivre(t, _("Génération du plan par IA"))
                t.fini.connect(fini, Qt.QueuedConnection)
                t.start()
            else:
                avant = FAB.preparer_flow(consigne, d.dossier.text().strip())
                self._surveiller_flow(ed, d.dossier.text().strip(), avant, FAB.recette_plan(d, consigne, "flow", "", ed.projet.format))

    def _plan_local(self, ed, d, consigne):
        """Plan vidéo par l'IA de ce poste (Wan) à partir de la phrase : gratuit, rien n'est envoyé ; on le regarde avant de
        l'intégrer (insérer, garder dans les médias ou jeter)."""
        from . import creatif
        dossier = FAB.dossier_plans()
        sortie = os.path.join(dossier, f"plan_local_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4")
        rec = FAB.recette_plan(d, consigne, "locale", "", ed.projet.format)
        secondes = min(5.0, float(d.duree_ia.value()))
        L, H = (272, 480) if ed.projet.format == "9:16" else (480, 272)
        params = self.params

        def travail(tache):
            return creatif.video(consigne, sortie, params, secondes=secondes, largeur=L, hauteur=H,
                                 progression=lambda f, t="": tache.avancer(f, t or _("L'IA de ce poste calcule le plan…")),
                                 arret=lambda: tache.arret)

        def fini(r, e):
            if e:
                QMessageBox.warning(self, _("Plan IA"), str(e))
                return
            from . import creations
            from .dialogues_video import DialogueClipRecu
            creations.ecrire(sortie, rec)
            DialogueClipRecu(ed, sortie, _("Plan calculé sur ce poste")).exec()
        t = Tache(travail, _("Plan IA"))
        self.taches.append(t)
        ed.encart.suivre(t, _("Plan vidéo par l'IA de ce poste ({s} s)", s=int(secondes)))
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()

    def _logo_pret(self, ed, sortie, usage, erreur):
        if erreur:
            return
        ed.importer([sortie])
        if usage in ("debut", "fin"):
            def placer():
                m = ed.projet.media(sortie) or next((x for x in ed.projet.medias if x["chemin"] == sortie), None)
                if not m:
                    QTimer.singleShot(1500, placer)
                    return
                ed.projet.marquer()
                if usage == "debut":
                    d = float((m.get("fiche") or {}).get("duree") or 2.5)
                    for c in ed.projet.clips_piste("video"):
                        c["debut"] += d
                    from .projet import decaler_suivi
                    for x in ed.projet.titres + ed.projet.goodies:
                        x["debut"] += d
                        x["fin"] += d
                        decaler_suivi(x, lambda t: t + d)
                    ed.projet.ajouter_clip(m["id"], "video", 0.0)
                else:
                    ed.projet.ajouter_clip(m["id"], "video")
                ed.projet.ranger("video")
                ed.rafraichir()
            QTimer.singleShot(1500, placer)

    def _surveiller_flow(self, ed, dossier, avant, recette=None):
        """Attente du clip téléchargé depuis Flow : tâche suivie dans la barre du bas (étape, temps écoulé, Arrêter),
        puis aperçu avant intégration."""
        def travail(tache):
            return FAB.attendre_clip(dossier, avant, tache)
        t = Tache(travail, _("Clip Flow"))
        self.taches.append(t)
        ed.encart.suivre(t, _("Consigne copiée, Flow ouvert : PhilCut attend le clip dans « {d} »", d=os.path.basename(dossier) or dossier))

        def fini(r, e):
            if e or not r:
                return
            from .dialogues_video import DialogueClipRecu
            from . import creations
            for chemin in r:
                if recette:                            # la recette suit le clip : « Reprendre la création » rouvre la Fabrique remplie
                    creations.ecrire(chemin, recette)
                DialogueClipRecu(ed, chemin, _("Clip reçu de Flow")).exec()
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()

    def musique(self):
        ed = self._editeur_ou_nouveau()
        m = QMenu(self)
        ac = "#9b7bff"                                     # mêmes petites icônes, couleur PhilCut, pour toutes les lignes
        m.addAction(icone("importer", ac), _("Importer une musique…"), lambda: ed.importer())
        m.addAction(icone("musique", ac), _("Mes musiques (chercher, écouter, poser)…"), lambda: self.mes_musiques(ed))
        m.addAction(icone("telecharger", ac), _("Bibliothèque musicale libre (chercher, écouter, télécharger)…"), lambda: self.bibliotheque_musicale(ed))
        m.addAction(icone("fabrique", ac), _("Fabrique IA › Musique : créer par IA, chercher en ligne…"), lambda: self.menu_fabrique(ed, _("Musique")))
        from .widgets import fenetre_choix
        fenetre_choix(self, m, _("Musique"), _("D'où vient la musique ? Elle est posée sur la piste Musique, sous la vidéo."))

    def menu_fabrique(self, ed=None, domaine=None):
        """Ouvre le menu Fabrique IA (ou un de ses sous-menus) sous la souris : le même que dans la barre de menus."""
        from PySide6.QtGui import QCursor
        m = self.remplir_fabrique(QMenu(self), ed)
        if domaine:
            sm = next((a.menu() for a in m.actions() if a.menu() and a.text() == domaine), None)
            if sm is not None:
                m = sm
        m.exec(QCursor.pos())

    def creations_a_traiter(self, ed=None):
        ed = ed or self.editeur_courant()
        if ed:
            from .dialogues_recettes import DialogueCreations
            DialogueCreations(ed).exec()

    def musique_en_ligne(self, ed=None):
        """Chercher, écouter, télécharger un son (YouTube Music, YouTube, archives libres) ; le poser dans le film."""
        ed = ed or self._editeur_ou_nouveau()
        from .dialogues_musique_ia import DialogueMusiqueEnLigne
        DialogueMusiqueEnLigne(self, self.params, poser=lambda chemin: self._poser_musique(ed, chemin)).exec()

    def mes_musiques(self, ed=None):
        """Mon dossier de musiques et les musiques libres téléchargées, dans une fenêtre (recherche, classement, écoute)."""
        ed = ed or self._editeur_ou_nouveau()
        from .dialogues_mes_musiques import DialogueMesMusiques
        d = DialogueMesMusiques(self, self.params)
        if d.exec() == QDialog.Accepted and d.chemin:
            self._poser_musique(ed, d.chemin)
            self.statusBar().showMessage(_("Musique posée sur la piste Musique : {n}", n=os.path.basename(d.chemin)), 6000)

    def _choisir_dossier_musiques(self):
        from .session import dossier_systeme
        d = QFileDialog.getExistingDirectory(self, _("Mon dossier de musiques"), self.params.get("musiques_dossier") or dossier_systeme("musique"))
        if d:
            self.params["musiques_dossier"] = d
            self.params.enregistrer()
            self.statusBar().showMessage(_("Dossier de musiques : {d}", d=d), 6000)

    def bibliotheque_musicale(self, ed=None, ambiance=None):
        ed = ed or self._editeur_ou_nouveau()
        from .dialogues_musiques import DialogueMusiques
        amb = ambiance or ((ed.projet.d.get("recette") or {}).get("musique") or {}).get("ambiance")
        corresp = {"energique": "energique", "chaleureuse": "calme", "douce": "calme", "legere": "joyeuse"}
        d = DialogueMusiques(self, self.params, corresp.get(amb, amb))
        if d.exec() == QDialog.Accepted and d.chemin:
            self._poser_musique(ed, d.chemin)

    def _poser_musique(self, ed, chemin):
        ed._piste_depot = ("audio", 0.0)
        ed.importer([chemin])

    def sous_titres(self):
        ed = self.editeur_courant()
        if not ed:
            return
        m = QMenu(self)
        m.addAction(_("Sous-titres automatiques (voix transcrite sur ce poste)"), lambda: self._transcrire(ed))
        m.addAction(_("Sous-titres karaoké (chaque mot s'allume quand il est dit)"), lambda: self._transcrire(ed, karaoke=True))
        m.addAction(_("Importer un fichier .srt…"), lambda: self._importer_srt(ed))
        m.addSeparator()
        a = m.addAction(_("Seulement les échanges radio (pilote, tour de contrôle)…"), ed.radio)
        a.setToolTip(_("Pour un film d'avion : PhilCut écoute le son, garde seulement les phrases dites à la radio et les écrit en haut "
                       "de l'image, style radio. Les autres paroles ne sont pas sous-titrées."))
        m.setToolTipsVisible(True)
        if ed.projet.d.get("sous_titres"):
            m.addAction(_("Retirer les sous-titres"), lambda: (ed.projet.marquer(), ed.projet.d.__setitem__("sous_titres", []), ed.rafraichir()))
        from .widgets import fenetre_choix
        fenetre_choix(self, m, _("Sous-titres"), _("Les paroles du film écrites à l'image, sur ce poste (rien n'est envoyé)."))

    def _importer_srt(self, ed):
        from . import titres
        from .widgets import ouvrir_fichier
        p = ouvrir_fichier(self, _("Sous-titres"), "SRT (*.srt)", "documents", self.params)
        if p:
            with open(p, encoding="utf-8", errors="replace") as f:
                ed.projet.marquer()
                ed.projet.d["sous_titres"] = titres.lire_srt(f.read())
            ed.encart.message(_("{n} sous-titres importés (rendus à l'export).", n=len(ed.projet.d["sous_titres"])))

    def _transcrire(self, ed, karaoke=False):
        from . import sous_titres as ST
        if not ST.disponible():
            QMessageBox.information(self, _("Sous-titres"), _("Cochez un modèle « Voix (sous-titres automatiques) » dans Edition › Préférences › IA locale : "
                                                             "il se range dans le dossier de PhilCut, rien n'est installé dans Windows."))
            return
        t = Tache(lambda tache: ST.transcrire_projet(ed.projet, self.params, progression=tache.avancer, karaoke=karaoke), _("Transcription"))
        self.taches.append(t)
        ed.encart.suivre(t, _("Transcription de la voix (local)"))
        t.fini.connect(lambda r, e: (ed.projet.d.__setitem__("sous_titres", r), ed.encart.message(_("{n} sous-titres.", n=len(r)))) if r and not e else None)
        t.start()

    def voix(self):
        ed = self.editeur_courant()
        if not ed:
            return
        c = ed._clip_selectionne()
        m = QMenu(self)
        from .export import VOIX
        m.addAction(_("Enregistrer une voix off au micro…"), self.enregistrer_voix)
        m.addAction(_("Voix off lue par une voix de synthèse…"), self.voix_synthese)
        m.addAction(_("Continuer avec ma voix…"), lambda: ed.continuer_voix(c))
        m.addAction(_("Doubler la vidéo dans une autre langue…"), self.doubler)
        m.addAction(_("Lire les sous-titres avec une voix (narration)…"), self.lire_sous_titres)    # 1.4.146
        if c:
            m.addAction(_("Transformer la voix (plus grave, plus aiguë, masculine, féminine)…"), lambda: ed.transformer_voix(c))
            m.addAction(_("Autotune : corriger la justesse du chant de ce plan…"), lambda: ed.autotune(c))
            m.addAction(_("▶ Ecouter ce plan avec ses retouches"), lambda: self._ecouter_retouches(ed, c))
        if not c:
            m.addSeparator()
            m.addAction(_("(choisissez un plan pour retoucher sa voix)")).setEnabled(False)
            from .widgets import fenetre_choix
            fenetre_choix(self, m, _("Voix"), _("Voix off, voix de synthèse, doublage ; cliquez d'abord un plan pour retoucher sa voix."))
            return
        m.addSeparator()
        for eid, lib in VOIX:
            a = m.addAction(_(lib), lambda eid=eid: self._effet_audio(ed, c, eid))
            a.setCheckable(True)
            a.setChecked(eid in (c.get("effets_audio") or []))
        m.addSeparator()
        for lib, v in ((_("Volume 50 %"), 0.5), (_("Volume 100 %"), 1.0), (_("Volume 150 %"), 1.5)):
            m.addAction(lib, lambda v=v: (ed.projet.marquer(), c.__setitem__("volume", v), ed.rafraichir()))
        a = m.addAction(_("Muet"), lambda: (ed.projet.marquer(), c.__setitem__("muet", not c.get("muet")), ed.rafraichir()))
        a.setCheckable(True)
        a.setChecked(bool(c.get("muet")))
        from .widgets import fenetre_choix
        fenetre_choix(self, m, _("Voix de « {n} »", n=c.get("nom", "")), _("Voix off, synthèse, doublage, ou une retouche de la voix de ce "
                                                                        "plan (✓ : déjà appliquée ; la choisir à nouveau la retire)."))

    # ---------------------------------------------------------------- voix off, synthèse, doublage
    def _poser_voix(self, ed, chemin, debut, effets=()):
        ed._piste_depot = ("voix", float(debut), {"effets_audio": list(effets)} if effets else {})
        ed.importer([chemin])

    def enregistrer_voix(self):
        ed = self.editeur_courant()
        if not ed:
            return
        from .dialogues_voix import DialogueEnregistrement
        debut = ed.timeline.position
        d = DialogueEnregistrement(self, self.params, debut, getattr(ed, "apercu", None))
        if d.exec() == QDialog.Accepted and d.chemin:
            self._poser_voix(ed, d.chemin, debut, d.effets)

    def voix_synthese(self):
        ed = self.editeur_courant()
        if not ed:
            return
        from .dialogues_voix import DialogueSynthese
        from . import voix as V
        debut = ed.timeline.position
        d = DialogueSynthese(self, self.params, debut)
        if d.exec() != QDialog.Accepted:
            return
        r = d.reglages
        if r["moteur"] == "gemini":
            if QMessageBox.question(self, _("Voix de synthèse"), _("Lecture par Gemini : environ {p} $ sur votre compte. Continuer ?",
                                    p=f"{V.prix_gemini(r['texte']):.3f}".replace(".", ","))) != QMessageBox.Yes:
                return
        sortie = V.nouveau_nom(self.params, "synthese")
        t = Tache(lambda tache: V.lire(r["texte"], sortie, self.params, r["moteur"], r["voix"], r["vitesse"]), _("Voix de synthèse"))
        self.taches.append(t)
        ed.encart.suivre(t, _("Lecture du texte par la voix de synthèse"))
        t.fini.connect(lambda res, e: self._poser_voix(ed, res, debut, d.effets) if res and not e else
                       (e and QMessageBox.warning(self, _("Voix de synthèse"), str(e))))
        t.start()

    def doubler(self):
        ed = self.editeur_courant()
        if not ed:
            return
        from .dialogues_voix import DialogueDoublage
        from . import voix as V
        d = DialogueDoublage(self, self.params)
        if d.exec() != QDialog.Accepted:
            return
        r = d.reglages
        sortie = V.nouveau_nom(self.params, f"doublage_{r['langue']}")
        import copy
        projet = copy.deepcopy(ed.projet)
        t = Tache(lambda tache: V.doubler(projet, self.params, r["langue"], sortie, r["voix"], r["moteur"], r["en_ligne"],
                                          progression=tache.avancer, arret=lambda: tache.arret), _("Doublage"))
        self.taches.append(t)
        ed.encart.suivre(t, _("Doublage en cours (écoute, traduction, lecture)"))

        def fini(res, e):
            if e or not res:
                if e:
                    QMessageBox.warning(self, _("Doublage"), str(e))
                return
            chemin, st = res
            ed.projet.marquer()
            V.baisser_originaux(ed.projet)
            if r["sous_titres"]:
                ed.projet.d["sous_titres"] = st
            self._poser_voix(ed, chemin, 0.0)
            ed.encart.message(_("Doublage posé sur la piste Voix ; la voix d'origine est baissée (Voix › Volume pour la régler)."))
        t.fini.connect(fini)
        t.start()

    def reel_face(self, ed=None):
        """1.4.150 : l'assistant « Reel face caméra » (non bloquant)."""
        from .dialogues_reel_face import DialogueReelFace
        d = DialogueReelFace(self, self.params, ed or self.editeur_courant())
        self._reel_face = d
        d.show()
        return d

    def reel_voix(self, ed=None):
        """1.4.151 : l'assistant « Reel d'après ma voix » (non bloquant)."""
        from .dialogues_reel_voix import DialogueReelVoix
        d = DialogueReelVoix(self, self.params, ed or self.editeur_courant())
        self._reel_voix = d
        d.show()
        return d

    def lire_sous_titres(self):
        """1.4.146 (Philippe, 15/12 12h41) : la narration fabriquée d'après les sous-titres, avec une voix gardée (celle de la
        personne qui fait la narration) ou une voix de synthèse ; traduite si on le veut."""
        ed = self.editeur_courant()
        if not ed:
            return
        from .dialogues_voix import DialogueSousTitresLus
        from . import voix as V
        if not ed.projet.d.get("sous_titres"):
            QMessageBox.information(self, _("Lire les sous-titres"), _("Ce projet n'a pas de sous-titres : faites-les d'abord "
                                                                       "(Sous-titres automatiques, ou importez un fichier .srt)."))
            return
        d = DialogueSousTitresLus(self, self.params)
        if d.exec() != QDialog.Accepted:
            return
        r = d.reglages
        sortie = V.nouveau_nom(self.params, f"sous_titres_lus_{r['langue']}")
        import copy
        projet = copy.deepcopy(ed.projet)
        t = Tache(lambda tache: V.lire_sous_titres(projet, self.params, sortie, r["voix"], r["moteur"], r["langue"],
                                                   r["en_ligne"], r["langue_source"], progression=tache.avancer,
                                                   arret=lambda: tache.arret), _("Sous-titres lus"))
        self.taches.append(t)
        ed.encart.suivre(t, _("Lecture des sous-titres"))

        def fini(res, e):
            if e or not res:
                if e:
                    QMessageBox.warning(self, _("Lire les sous-titres"), texte_erreur(e))
                return
            chemin, st = res
            ed.projet.marquer()
            if r["remplacer"]:
                ed.projet.d["sous_titres"] = [list(x) for x in st]
            if r["baisser"]:
                V.baisser_originaux(ed.projet)
            self._poser_voix(ed, chemin, 0.0)
            ed.encart.message(_("Narration posée sur la piste Voix, chaque phrase au moment de son sous-titre."))
        t.fini.connect(fini)
        t.start()

    def _effet_audio(self, ed, c, eid):
        from .export import basculer_retouche
        ed.projet.marquer()
        c["effets_audio"] = basculer_retouche(c.get("effets_audio"), eid)
        ed.rafraichir()
        self._ecouter_retouches(ed, c)            # 0.9.73 : on entend tout de suite ce que la retouche donne

    def _ecouter_retouches(self, ed, c):
        """Ouvre l'Inspecteur sur le plan (les cases y montrent les retouches) et joue 15 s avec elles."""
        ed._ouvrir_volet(1)
        ed.timeline.selectionner(c["id"])
        ed.inspecteur.montrer_clip(c["id"])
        ed.inspecteur.ecouter(c)

    def partager(self, chemin=None):
        """Envoie une vidéo exportée vers un emplacement (0.9.58) : le compte des projets d'abord, dossier « Exports »."""
        from . import cloud_projets as CP, distant
        from .session import dossier_systeme
        if not chemin:
            depart = self.params.get("dernier_dossier_export") or dossier_systeme("videos")
            chemin, _f = QFileDialog.getOpenFileName(self, _("Vidéo à envoyer"), depart, _("Vidéos") + " (*.mp4 *.mov *.mkv *.webm)")
            if not chemin:
                return None
        if not self._comptes_ou_preferences():
            return None
        from .dialogues_distant import DialogueParcourir
        pref = CP.compte_projets(self.params)
        dernier = self.params.get("envoi_export_dernier") or {}
        d = DialogueParcourir(self, self.params, "enregistrer", nom=os.path.basename(chemin),
                              compte_id=dernier.get("compte") or (pref["id"] if pref else None),
                              dossier=dernier.get("dossier") or posixpath.join(posixpath.dirname(CP.dossier_projets(self.params)), "Exports"),
                              extensions=(".mp4", ".mov", ".mkv", ".webm"))
        d.setWindowTitle(_("Envoyer la vidéo vers un emplacement"))
        d.b_ok.setText(_("Envoyer ici"))
        if d.exec() != QDialog.Accepted or not d.choisi:
            return None
        c, e, dest = d.compte(), d.e, d.choisi
        self.params["envoi_export_dernier"] = {"compte": c["id"], "dossier": posixpath.dirname(dest)}
        lieu = distant.libelle(c)
        return self._tache_cloud(_("Envoi vers {l}", l=lieu),
                                 lambda t: CP.envoyer(e, chemin, dest, lambda f: t.avancer(f, os.path.basename(chemin)), lambda: t.arret),
                                 lambda r, err: self.statusBar().showMessage(
                                     _("✓ Vidéo envoyée sur {l} : {d}", l=lieu, d=dest) if not err else
                                     _("✕ Envoi vers {l} impossible : {e}", l=lieu, e=texte_erreur(err)), 15000))

    # ---------------------------------------------------------------- projets et rushes dans les clouds (0.9.58)
    def _preparer_dossiers_cloud(self):
        """Rôles des comptes changés (0.9.62) : le dossier des projets et celui des rushes sont créés sur leurs comptes s'ils
        manquent, en tâche de fond ; le résultat s'affiche dans la barre du bas."""
        from . import cloud_projets as CP
        if not (CP.compte_projets(self.params) or CP.compte_rushs(self.params)):
            return None

        def fin(r, err):
            if err or not r:
                return
            ok = [f"{l} : {d}" for l, d, ex in r if ex is None]
            ko = [f"{l} : {d} ({texte_erreur(ex)})" for l, d, ex in r if ex is not None]
            self.statusBar().showMessage((_("✓ Dossiers prêts — {l}", l=" ; ".join(ok)) if ok else "")
                                         + ("   " if ok and ko else "")
                                         + (_("✕ Dossier non créé — {l}", l=" ; ".join(ko)) if ko else ""), 15000)
        return self._tache_cloud(_("Dossiers des projets et des rushes"), lambda t: CP.preparer_dossiers(self.params), fin)

    def _comptes_ou_preferences(self):
        if self.params.get("comptes"):
            return True
        QMessageBox.information(self, _("Emplacements"), _("Ajoutez d'abord votre cloud (pCloud, Google Drive, OneDrive…), NAS ou FTP : "
                                                           "Edition › Préférences › Comptes et synchro."))
        self.preferences(_("Comptes et synchro"))
        return False

    def _tache_cloud(self, titre, travail, fin, ed=None):
        """Echange avec un compte en tâche de fond : progression dans l'encart du projet, sinon dans la barre du bas."""
        t = Tache(travail, titre)
        self.taches.append(t)
        if ed is not None:
            ed.encart.suivre(t, titre)
        else:
            t.progression.connect(lambda f, txt: self.statusBar().showMessage(
                f"{titre} — {int(f * 100)} %" + (f" — {txt}" if txt else "")), Qt.QueuedConnection)
            self.statusBar().showMessage(titre + "…")
        t.fini.connect(fin, Qt.QueuedConnection)
        t.start()
        return t

    def ouvrir_distant(self, compte_id=None, chemin=None, cle=None):
        """Ouvre un projet d'un cloud, d'un NAS ou d'un FTP : copie de travail sur ce poste, chaque Enregistrer l'y renvoie."""
        from . import cloud_projets as CP, distant
        if not self._comptes_ou_preferences():
            return None
        c = CP.compte(self.params, compte_id) or CP.compte_par_cle(self.params, cle)
        e = None
        if chemin is None or c is None:
            from .dialogues_distant import DialogueParcourir
            pref = CP.compte_projets(self.params)
            d = DialogueParcourir(self, self.params, "ouvrir", compte_id=(c or pref or {}).get("id"),
                                  dossier=CP.dossier_projets(self.params), extensions=CP.EXT_PROJET)
            d.setWindowTitle(_("Ouvrir un projet depuis un emplacement"))
            if d.exec() != QDialog.Accepted or not d.choisi:
                return None
            c, e, chemin = d.compte(), d.e, d.choisi
        lieu = distant.libelle(c)

        def fin(r, err):
            if err:
                QMessageBox.warning(self, _("Ouvrir"), _("✕ Projet non téléchargé depuis {l} : {e}", l=lieu, e=texte_erreur(err)))
                return
            local, info = r
            self.statusBar().showMessage(_("Ouvert depuis {l} : {c}", l=lieu, c=chemin), 8000)
            self.ouvrir(local, verifier_cloud=False)
            self.params.enregistrer()
        return self._tache_cloud(_("Téléchargement depuis {l}", l=lieu),
                                 lambda t: CP.ouvrir_projet(self.params, c, chemin, e, lambda f: t.avancer(f, posixpath.basename(chemin)),
                                                            lambda: t.arret), fin)

    def _verifier_version_cloud(self, ed):
        """Projet récent d'un cloud rouvert depuis sa copie de travail : si le compte en a une version plus récente
        (modifiée sur un autre poste), on le dit, sans rien remplacer."""
        from . import cloud_projets as CP, distant
        o = getattr(ed.projet, "distant", None) or {}
        c = CP.compte(self.params, o.get("compte")) or CP.compte_par_cle(self.params, o.get("cle"))
        if not c or not o.get("date"):
            return

        def travail(_t):
            return CP._date_distante(distant.emplacement(c), o["chemin"])

        def fin(date, err):
            if err or not date or date == o.get("date"):
                return
            ed.encart.suivre_message(_("Une version plus récente de ce projet est sur {l} (enregistrée sur un autre poste).", l=o.get("lieu", "")),
                                     (_("La reprendre"), lambda: self._recharger_cloud(ed)), 60000)
        t = Tache(travail, _("Vérification"))
        self.taches.append(t)
        t.fini.connect(fin, Qt.QueuedConnection)
        t.start()

    def _recharger_cloud(self, ed):
        o = getattr(ed.projet, "distant", None) or {}
        if ed.projet.modifie and QMessageBox.question(self, _("Reprendre"), _("Vos modifications non enregistrées de ce projet seront "
                                                                             "remplacées par la version du cloud. Continuer ?")) != QMessageBox.Yes:
            return
        ed.projet.modifie = False
        self.fermer_onglet(self.onglets.indexOf(ed))
        self.ouvrir_distant(o.get("compte"), o.get("chemin"), o.get("cle"))

    def _renvoyer_cloud(self, ed, forcer=False):
        """Après l'enregistrement sur ce poste : la copie de travail repart vers son compte, en tâche de fond."""
        from . import cloud_projets as CP
        p = ed.projet
        o = dict(p.distant)
        lieu = o.get("lieu", "")

        def fin(r, err):
            if isinstance(err, CP.ConflitDistant):
                b = QMessageBox(self)
                b.setWindowTitle(_("Enregistrer"))
                b.setText(_("Ce projet a aussi été modifié sur {l} depuis que vous l'avez ouvert (un autre poste).", l=lieu))
                b.setInformativeText(_("Que faire de votre version ?"))
                rempl = b.addButton(_("Remplacer celle du cloud"), QMessageBox.AcceptRole)
                deux = b.addButton(_("Garder les deux"), QMessageBox.ActionRole)
                b.addButton(_("Plus tard"), QMessageBox.RejectRole)
                b.exec()
                if b.clickedButton() is rempl:
                    self._renvoyer_cloud(ed, forcer=True)
                elif b.clickedButton() is deux:
                    base, ext = posixpath.splitext(o["chemin"])
                    p.distant = dict(o, chemin=f"{base} ({self.params.get('machine', _('ce poste'))}){ext}", date="")
                    self._renvoyer_cloud(ed, forcer=True)
                    self._maj_titre(ed)
                return
            if err:
                ed.encart.suivre_message(_("✕ Projet enregistré sur ce poste, mais pas renvoyé sur {l} : {e}", l=lieu, e=texte_erreur(err)),
                                         (_("Réessayer"), lambda: self._renvoyer_cloud(ed)), 60000)
                return
            p.distant = r
            self.params.enregistrer()
            self.statusBar().showMessage(_("✓ Projet renvoyé sur {l} : {c}", l=lieu, c=o.get("chemin", "")), 8000)
        return self._tache_cloud(_("Envoi du projet vers {l}", l=lieu),
                                 lambda t: CP.envoyer_projet(self.params, p.chemin, o, forcer=forcer,
                                                             progression=lambda f: t.avancer(f, posixpath.basename(o["chemin"])),
                                                             arret=lambda: t.arret), fin, ed)

    def enregistrer_distant(self):
        """Enregistre le projet sur un compte (cloud, NAS, FTP) : il y retournera à chaque Enregistrer."""
        from . import cloud_projets as CP
        ed = self.editeur_courant()
        if not ed or not self._comptes_ou_preferences():
            return False
        from .dialogues_distant import DialogueParcourir
        pref = CP.compte_projets(self.params)
        d = DialogueParcourir(self, self.params, "enregistrer", nom=ed.projet.nom.replace("/", "-") + EXTENSION_PROJET,
                              compte_id=pref["id"] if pref else None, dossier=CP.dossier_projets(self.params), extensions=CP.EXT_PROJET)
        d.setWindowTitle(_("Enregistrer le projet vers un emplacement"))
        if d.exec() != QDialog.Accepted or not d.choisi:
            return False
        c, e, chemin = d.compte(), d.e, d.choisi
        try:
            deja = posixpath.basename(chemin) in {x.nom for x in e.lister(posixpath.dirname(chemin) or "/")}
        except Exception:                                  # noqa: BLE001
            deja = False
        if deja and QMessageBox.question(self, d.windowTitle(), _("« {n} » existe déjà dans ce dossier. Le remplacer ?",
                                                                  n=posixpath.basename(chemin))) != QMessageBox.Yes:
            return False
        local = CP.cache_projet(c, chemin)
        info = CP.info_distante(c, chemin)
        CP.retenir(self.params, local, info)
        ed.projet.nom = posixpath.splitext(posixpath.basename(chemin))[0]
        ed.projet.chemin = local
        ed.projet.distant = info
        return self.enregistrer()

    def importer_distant(self):
        """Télécharge des rushes choisis sur un compte (pCloud, NAS…) dans Vidéos, puis les importe dans le projet."""
        from . import cloud_projets as CP, distant
        if not self._comptes_ou_preferences():
            return None
        from .dialogues_distant import DialogueParcourir
        cr = CP.compte_rushs(self.params) or CP.compte_projets(self.params)
        d = DialogueParcourir(self, self.params, "ouvrir", compte_id=cr["id"] if cr else None, extensions=CP.EXT_RUSHES, multiple=True,
                              dossier=CP.dossier_rushs(self.params) if CP.compte_rushs(self.params) else None)
        d.setWindowTitle(_("Importer des rushes depuis un emplacement"))
        d.b_ok.setText(_("Importer"))
        if d.exec() != QDialog.Accepted or not d.choisis:
            return None
        c, e, chemins = d.compte(), d.e, list(d.choisis)
        tailles = {}
        for i in range(d.liste.count()):
            x = d.liste.item(i).data(Qt.UserRole)
            if x and x != ".." and not x.dossier:
                tailles[x.chemin] = x.taille
        ed = self._editeur_ou_nouveau()
        dossier = CP.dossier_import(self.params, c)
        lieu = distant.libelle(c)

        def fin(r, err):
            if err:
                ed.encart.message(_("✕ Rushes non téléchargés depuis {l} : {e}", l=lieu, e=texte_erreur(err)), 15000)
                return
            ed.importer(r)
            ed.encart.message(_("{n} rush(es) téléchargé(s) depuis {l} dans « {d} », importé(s).", n=len(r), l=lieu, d=dossier), 10000)
        return self._tache_cloud(_("Rushes depuis {l}", l=lieu),
                                 lambda t: CP.importer(self.params, c, chemins, dossier, lambda f, txt="": t.avancer(f, txt),
                                                       lambda: t.arret, e, tailles), fin, ed)

    # ---------------------------------------------------------------- barre, preferences, aide
    def personnaliser_barre(self):
        from PySide6.QtWidgets import QListWidget
        d = QDialog(self)
        d.setWindowTitle(_("Personnaliser la barre d'outils"))
        d.resize(720, 520)
        v = QVBoxLayout(d)
        lb = QLabel(_("Glissez pour changer l'ordre. La barre passe sur plusieurs lignes si la fenêtre est étroite. Elle est la même sur tous vos postes."))
        lb.setWordWrap(True)
        v.addWidget(lb)
        h = QHBoxLayout()
        dispo, barre = QListWidget(), QListWidget()
        barre.setDragDropMode(QListWidget.InternalMove)
        libelles = dict(O.ELEMENTS_BARRE)
        libelles.update({o[0]: o[3] for o in O.OUTILS})

        def item(cle):
            it = QListWidgetItem(libelles.get(cle, cle))
            it.setData(Qt.UserRole, cle)
            return it
        actuelle = list(self.params.get("barre") or O.BARRE_DEFAUT)
        for c in actuelle:
            barre.addItem(item(c))
        cles = [k for k, _l in O.ELEMENTS_BARRE] + [o[0] for o in O.OUTILS]

        def remplir():
            dispo.clear()
            presents = {barre.item(i).data(Qt.UserRole) for i in range(barre.count())}
            for c in cles:
                if c not in presents or c == "|":
                    dispo.addItem(item(c))
        remplir()
        vg = QVBoxLayout()
        vg.addWidget(QLabel(_("<b>Disponibles</b>")))
        vg.addWidget(dispo)
        h.addLayout(vg, 1)
        vb = QVBoxLayout()
        vb.addStretch(1)
        b_aj, b_ret = QPushButton(_("Ajouter →")), QPushButton(_("← Retirer"))
        vb.addWidget(b_aj)
        vb.addWidget(b_ret)
        vb.addStretch(1)
        h.addLayout(vb)
        vd = QVBoxLayout()
        vd.addWidget(QLabel(_("<b>Dans la barre</b> (de gauche à droite)")))
        vd.addWidget(barre)
        h.addLayout(vd, 1)
        v.addLayout(h, 1)

        def ajouter():
            for it in dispo.selectedItems():
                ligne = barre.currentRow() + 1 if barre.currentRow() >= 0 else barre.count()
                barre.insertItem(ligne, item(it.data(Qt.UserRole)))
            remplir()

        def retirer():
            for it in barre.selectedItems():
                barre.takeItem(barre.row(it))
            remplir()
        b_aj.clicked.connect(ajouter)
        b_ret.clicked.connect(retirer)
        dispo.itemDoubleClicked.connect(lambda _i: ajouter())
        barre.itemDoubleClicked.connect(lambda _i: retirer())
        hb = QHBoxLayout()
        b_def = QPushButton(_("Barre par défaut"))
        b_def.clicked.connect(lambda: (barre.clear(), [barre.addItem(item(c)) for c in O.BARRE_DEFAUT], remplir()))
        hb.addWidget(b_def)
        hb.addStretch(1)
        bb = boutons_fr(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        hb.addWidget(bb)
        v.addLayout(hb)
        if d.exec() != QDialog.Accepted:
            return
        self.params["barre"] = [barre.item(i).data(Qt.UserRole) for i in range(barre.count())]
        self.params.enregistrer()
        self.reconstruire_barres()

    def reconstruire_barres(self):
        for ed in self.editeurs():
            ed.construire_barre()
            ed.appliquer_volet()

    def preferences(self, onglet=None):
        from .preferences import DialoguePreferences
        avant = (self.params.get("theme"), self.params.get("langue"))
        roles = lambda: tuple(self.params.get(k) for k in ("compte_prefere", "projets_dossier", "rushs_compte", "rushs_dossier"))
        roles_avant = roles()
        d = DialoguePreferences(self, self.params, onglet)
        if d.exec() == QDialog.Accepted:
            if roles() != roles_avant:
                self._preparer_dossiers_cloud()
            self.reconstruire_barres()
            if avant != (self.params.get("theme"), self.params.get("langue")):
                if QMessageBox.question(self, _("Préférences"), _("Le thème ou la langue a changé : relancer PhilCut maintenant ?")) == QMessageBox.Yes:
                    self.redemarrer()

    def connecter_ia(self):
        from .dialogues_connexion_ia import DialogueConnexionIA
        DialogueConnexionIA(self, self.params).exec()

    def redemarrer(self):
        """Relance PhilCut : fermeture normale (questions comprises), nouveau PhilCut lancé, sortie directe."""
        cmd = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, os.path.abspath(sys.argv[0])]
        self.quitter_pour_maj(lambda: subprocess.Popen(cmd))

    def suivre_tache(self, t, texte, action=None):
        """Progression d'une tâche : dans l'encart du projet ouvert, sinon dans la barre du bas de la fenêtre."""
        ed = self.editeur_courant()
        (ed.encart if ed else self.encart_global).suivre(t, texte, action)      # l'encart inscrit aussi la tâche au Centre d'activité

    def voir_telechargements(self):
        self.voir_activite()

    def voir_activite(self):
        from .activite import FenetreActivite
        if self.fenetre_activite is None:
            self.fenetre_activite = FenetreActivite(self, self.centre)
        self.fenetre_activite.show()
        self.fenetre_activite.raise_()
        self.fenetre_activite.activateWindow()

    # ---------------------------------------------------------------- volume du film (1.4.1)
    def maj_son(self, ed=None, t=None):
        """L'indicateur de la barre du bas : le volume court terme mesuré à la ligne rouge, coloré selon la cible."""
        from . import niveau_sonore as NS
        if not hasattr(self, "b_son"):
            return
        ed = ed or self.editeur_courant()
        if not ed:
            self.b_son.setText("♪ —")
            self.b_son.setStyleSheet("")
            return
        mes = NS.a_jour(ed.projet)
        _k, lufs, crete = NS.cible(ed.projet, self.params)
        if not mes:
            self.b_son.setText(_("♪ à mesurer") if ed.projet.d.get("son_mesure") else "♪ —")
            self.b_son.setStyleSheet(f"color:{theme.COULEURS['texte2']}")
            self.b_son.setToolTip(_("Volume du film pas encore mesuré (ou le son a changé depuis) : clic › « Mesurer le volume du film »"))
            return
        if t is None:
            t = float(getattr(ed.timeline, "position", 0.0) or 0.0)
        v = NS.court_terme(mes, t)
        etat, phrase = NS.verdict(mes, lufs, crete)
        self.b_son.setText(_("♪ {v} LUFS · film {i}", v=f"{v:.0f}" if v is not None and v > -69 else "—", i=f"{mes['integre']:.1f}"))
        self.b_son.setStyleSheet("color:%s" % {"ok": "#4cd47a", "fort": "#ff8c5c", "sature": "#ff5c5c"}.get(etat, "#ffcc4d"))
        self.b_son.setToolTip(phrase + "\n" + _("A gauche : le volume sur 3 s à la ligne rouge ; à droite : le film entier. Clic : mesurer, "
                                                 "cible."))

    def menu_son(self):
        from . import niveau_sonore as NS
        ed = self.editeur_courant()
        m = QMenu(self)
        if not ed:
            m.addAction(_("Ouvrez un projet pour mesurer son volume")).setEnabled(False)
            m.exec(self.b_son.mapToGlobal(self.b_son.rect().topLeft()))
            return
        m.addAction(_("Mesurer le volume du film"), lambda: self.mesurer_son(ed))
        sm = m.addMenu(_("Cible de ce film"))
        actuel = ed.projet.d.get("son_cible") or ""
        defaut = sm.addAction(_("Celle des Préférences"))
        defaut.setCheckable(True)
        defaut.setChecked(not actuel)
        defaut.triggered.connect(lambda: self._cible_son(ed, ""))
        for k, lib in NS.choix_cibles():
            a = sm.addAction(lib)
            a.setCheckable(True)
            a.setChecked(actuel == k)
            a.triggered.connect(lambda _c=False, k=k: self._cible_son(ed, k))
        m.addAction(_("Réglages du volume (Préférences › Export)…"), lambda: self.preferences("Export"))
        m.exec(self.b_son.mapToGlobal(self.b_son.rect().topLeft()))

    def _cible_son(self, ed, k):
        ed.projet.marquer()
        if k:
            ed.projet.d["son_cible"] = k
        else:
            ed.projet.d.pop("son_cible", None)
        ed.projet.modifie = True
        self.maj_son(ed)
        if hasattr(ed, "inspecteur") and ed.inspecteur._cible is None:
            ed.inspecteur.vide()

    def mesurer_son(self, ed=None):
        """Mesure du film entier, hors de la fenêtre, avec sa progression (barre du bas, Centre d'activité)."""
        from . import niveau_sonore as NS
        from .taches import Tache
        ed = ed or self.editeur_courant()
        if not ed or not ed.projet.clips:
            self.statusBar().showMessage(_("Rien à mesurer : posez des plans dans la timeline."), 6000)
            return
        import copy
        pj, params = copy.deepcopy(ed.projet), self.params
        t = Tache(lambda tache: NS.mesurer_projet(pj, params, lambda f, x="": tache.avancer(f, x), lambda: tache.arret),
                  _("Mesure du volume du film"))
        self.taches.append(t)
        ed.encart.suivre(t, _("Mesure du volume du film"))

        def fin(r, e):
            if e or not r:
                return
            ed.projet.d["son_mesure"] = r
            ed.projet.modifie = True
            self.maj_son(ed)
            _k, lufs, crete = NS.cible(ed.projet, self.params)
            self.statusBar().showMessage(NS.verdict(r, lufs, crete)[1], 15000)
            if hasattr(ed, "inspecteur") and ed.inspecteur._cible is None:
                ed.inspecteur.vide()
        t.fini.connect(fin)
        t.start()
        return t

    def _etat_activite(self):
        txt, actif = self.centre.resume()
        self.b_activite.setText(("● " if actif else "✓ ") + txt)
        self.b_activite.setStyleSheet("QPushButton{color:%s;font-weight:600}" % theme.COULEURS["accent"] if actif else "")

    def _telech_termine(self, cle, erreur):
        if erreur is not None and not isinstance(erreur, InterruptedError):
            self.encart_global.message(_("✕ Téléchargement de {c} : {e}", c=cle, e=texte_erreur(erreur)[:160]), 15000)

    def installer_ia(self, cles):
        """Télécharge des modèles d'IA locale (et leur moteur) : file d'attente visible. La première fois, PhilCut demande où
        ranger les IA, dans un dossier commun à tous les logiciels PhilFactory (0.9.46)."""
        if not self.params.get("ia_dossier_commun") and not self.params.get("ia_commun_propose") and not os.environ.get("PHILCUT_SANS_IA_COMMUNE"):
            from .dialogues_ia_partagee import DialogueIACommune
            DialogueIACommune(self, self.params).exec()
            self.params["ia_commun_propose"] = True
            self.params.enregistrer()
        self.telechargements.ajouter(cles)
        self.voir_telechargements()

    def _installer_ia_ancien(self, cles):
        from . import packs_ia
        ed = self.editeur_courant()

        def travail(tache):
            for i, k in enumerate(cles):
                packs_ia.installer(k, lambda f, t="", i=i: tache.avancer((i + f) / len(cles), t), arret=lambda: tache.arret)
                genre = (packs_ia.modeles(avec_essai=True).get(k) or {}).get("genre")
                if genre:
                    choix = dict(self.params.get("ia_locale_modeles") or {})
                    choix[genre] = k
                    self.params["ia_locale_modeles"] = choix
            return True
        t = Tache(travail, _("IA locale"))
        self.taches.append(t)
        texte = _("Téléchargement de l'IA locale dans le dossier de PhilCut")
        self.suivre_tache(t, texte)
        t.fini.connect(lambda r, e: e and QMessageBox.warning(self, _("IA locale"), _("✕ {t} : {e}", t=texte, e=texte_erreur(e))))
        t.fini.connect(lambda r, e: self.params.enregistrer())
        t.start()

    def telecharger_pack(self, cle):
        from . import effets as E
        p = E.PACKS.get(cle)
        if p and p.get("ia"):
            from . import packs_ia
            if not packs_ia.modele_actif(p["ia"]):
                self.installer_ia([packs_ia.DEFAUT[p["ia"]]])
            return
        if not p or not p.get("pip"):
            return
        if getattr(sys, "frozen", False):
            QMessageBox.information(self, _("Pack"), _("Dans la version tout-en-un, le pack « {n} » sera téléchargé sous forme de module séparé dans une prochaine version. "
                                                        "En attendant, lancez PhilCut depuis les sources (lancer.bat) et cochez-le : pip l'installe.", n=p["nom"]))
            return
        ed = self.editeur_courant()

        def travail(tache):
            tache.avancer(0.1, " ".join(p["pip"]))
            r = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet"] + p["pip"], capture_output=True, text=True)
            if r.returncode != 0:
                raise RuntimeError(r.stderr[-400:])
            return True
        t = Tache(travail, _("Pack"))
        self.taches.append(t)
        self.suivre_tache(t, _("Téléchargement du pack « {n} »", n=p["nom"]))
        t.start()

    def bienvenue(self, seulement_synchro=False):
        try:
            from .bienvenue import DialogueBienvenue
            d = DialogueBienvenue(self, self.params, seulement_synchro)
            if d.exec() == QDialog.Accepted:
                if d.appliquer():
                    self.redemarrer()
        except Exception as e:    # noqa: BLE001 : l'assistant de bienvenue ne doit jamais bloquer
            self.params["bienvenue_vue"] = True
            self.params.enregistrer()
            from .journal import ecrire
            ecrire("bienvenue", f"non affiché : {e}")

    def exporter_reglages(self, parent=None):
        from . import reglages
        p, _f = QFileDialog.getSaveFileName(parent or self, _("Exporter les préférences"), "PhilCut_preferences.json", "JSON (*.json);;" + _("Chiffré") + " (*.philcutprefs)")
        if not p:
            return
        phrase = None
        if QMessageBox.question(self, _("Préférences"), _("Inclure les mots de passe et clefs (fichier chiffré par une phrase secrète) ?")) == QMessageBox.Yes:
            phrase, ok = QInputDialog.getText(self, _("Phrase secrète"), _("Phrase secrète (à retenir)"), echo=2)
            if not ok or not phrase:
                return
        d = reglages.instantane(self.params, avec_secrets=bool(phrase))
        d["philcut"] = 1
        reglages.exporter(p, d, phrase)
        QMessageBox.information(self, _("Préférences"), _("Préférences exportées."))

    def importer_reglages(self):
        from . import reglages
        from .widgets import ouvrir_fichier
        p = ouvrir_fichier(self, _("Importer des préférences"), _("Préférences PhilCut") + " (*.json *.philcutprefs)", "documents", self.params)
        if not p:
            return
        phrase = None
        while True:
            try:
                d = reglages.importer(p, phrase)
                break
            except reglages.PhraseRequise:
                phrase, ok = QInputDialog.getText(self, _("Phrase secrète"), _("Ce fichier est chiffré : phrase secrète"), echo=2)
                if not ok:
                    return
            except Exception as e:     # noqa: BLE001
                QMessageBox.warning(self, _("Préférences"), str(e))
                return
        reglages.appliquer(self.params, d)
        self.reconstruire_barres()
        QMessageBox.information(self, _("Préférences"), _("Préférences importées."))

    def journal_plantages(self):
        from .journal import chemin_plantages
        self.journal_echanges(chemin_plantages(), _("Journal des plantages et erreurs"),
                              _("Aucun plantage ni erreur noté pour l'instant."))

    def journal_echanges(self, fichier=None, titre=None, vide=None):
        from .journal import chemin as _chemin_echanges
        fichier = fichier or _chemin_echanges()
        chemin = lambda: fichier                       # noqa: E731
        d = QDialog(self)
        d.setWindowTitle(titre or _("Journal des échanges"))
        d.resize(820, 520)
        v = QVBoxLayout(d)
        t = QPlainTextEdit()
        t.setReadOnly(True)
        try:
            with open(chemin(), encoding="utf-8", errors="replace") as f:
                t.setPlainText(f.read()[-200000:])
        except OSError:
            t.setPlainText(vide or _("Aucun échange noté pour l'instant."))
        t.moveCursor(t.textCursor().MoveOperation.End)
        v.addWidget(t)
        h = QHBoxLayout()
        b_cp = QPushButton(_("Copier"))
        b_cp.setToolTip(_("Copie la sélection, ou tout le journal si rien n'est sélectionné (pour le coller dans un message)"))

        def copier():
            txt = t.textCursor().selectedText().replace("\u2029", "\n") or t.toPlainText()
            QApplication.clipboard().setText(txt)
            b_cp.setText(_("✓ Copié"))
            QTimer.singleShot(1800, lambda: b_cp.setText(_("Copier")))
        b_cp.clicked.connect(copier)
        h.addWidget(b_cp)
        b_ou = QPushButton(_("Ouvrir le fichier"))
        b_ou.clicked.connect(lambda: self._ouvrir_dans_systeme(chemin()))
        h.addWidget(b_ou)
        h.addStretch(1)
        b_f = QPushButton(_("Fermer"))
        b_f.clicked.connect(d.reject)
        h.addWidget(b_f)
        v.addLayout(h)
        d.exec()

    def _dossier_fabrique(self):
        """Vidéos › PhilCut › Plans IA ; les plans et logos d'avant 0.9.40 restent dans l'ancien dossier, ouvert aussi s'il en a."""
        d = FAB.dossier_plans()
        self._ouvrir_dans_systeme(d)
        ancien = os.path.join(dossier_donnees(), "fabrique")
        if os.path.isdir(ancien) and os.listdir(ancien):
            self._ouvrir_dans_systeme(ancien)

    def _ouvrir_dans_systeme(self, chemin):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        if chemin and os.path.exists(chemin):
            QDesktopServices.openUrl(QUrl.fromLocalFile(chemin))

    def raccourcis(self):
        QMessageBox.information(self, _("Raccourcis"), _(
            "Espace : lecture / pause\nC : couper au curseur\nSuppr : supprimer et refermer (Maj+Suppr : laisser un trou)\n"
            "← → : image par image (Maj : seconde)\nOrigine / Fin : début / fin\nMolette : zoom de la timeline (Maj + molette : défiler) · Ctrl+0 : tout voir\nDouble-clic sur la règle : début puis fin de la partie jaune\n"
            "Ctrl+Z / Ctrl+Y : annuler / rétablir\nCtrl+I : importer · Ctrl+S : enregistrer · Ctrl+E : exporter\nF4 : volet de droite\n"
            "Ctrl+T : monter par le texte · Ctrl+Maj+E : étalonnage du plan\nCtrl + molette, ou molette sur les noms des pistes : monter / descendre dans les pistes\n"
            "Double-clic sur un plan : effets et transition · clic droit : vitesse, cadrage, muet"))

    def a_propos(self):
        QMessageBox.about(self, _("A propos de PhilCut"), _(
            "<h3>PhilCut {v}</h3><p>Montage vidéo libre (GPL v3) : simple, efficace, effet wahou. Par Philippe Delaye, avec Claude.</p>"
            "<p>Moteurs : FFmpeg {f} (GPL), Qt / PySide6 (LGPL), OpenCV (Apache 2.0), police Nunito (SIL OFL).</p>"
            "<p>Vos rushes restent où ils sont ; rien n'est envoyé à une IA sans votre clic.</p>", v=VERSION, f=moteur.version() or "?"))

    # ---------------------------------------------------------------- mises a jour (proposees, jamais imposees)
    def verifier_maj(self, silencieux=True):
        t = Tache(lambda tache: mise_a_jour.chercher(self.params), _("Mise à jour"))
        self.taches.append(t)
        t.fini.connect(lambda r, e: self._maj_trouvee(r, e, silencieux))
        t.start()

    def _maj_trouvee(self, res, erreur, silencieux):
        if erreur or res is None or (isinstance(res, dict) and ("erreur" in res or "preparation" in res)):
            if not silencieux:
                if isinstance(res, dict) and res.get("preparation"):
                    QMessageBox.information(self, _("Mise à jour"), _("La version {v} est publiée ; son paquet est encore en fabrication. Réessayez dans quelques minutes.", v=res["preparation"]))
                elif isinstance(res, dict) and res.get("erreur"):
                    QMessageBox.information(self, _("Mise à jour"), _("Impossible de vérifier : {e}", e=res["erreur"]))
                elif erreur:
                    QMessageBox.information(self, _("Mise à jour"), str(erreur))
                else:
                    QMessageBox.information(self, _("Mise à jour"), _("PhilCut {v} est à jour.", v=VERSION))
            return
        version, paquet, notes = res
        texte = _("PhilCut {n} est disponible (vous avez {v}).", n=version, v=VERSION) + \
            (f"<br><span style='color:#999'>{resume_notes(notes)}</span>" if resume_notes(notes) else "")
        self.accueil.proposer(texte, _("Télécharger et installer"), lambda: self._installer_maj(paquet, version))
        self.onglets.setCurrentIndex(0) if not silencieux else None

    def _installer_maj(self, paquet, version=""):
        """Fenêtre de mise à jour : progression visible tout de suite (Mo, vitesse, temps restant), arrêt possible,
        puis « Installer et redémarrer ». Suivie aussi dans la barre du bas et le Centre d'activité."""
        from .dialogues_maj import DialogueMaj
        d = getattr(self, "_dialogue_maj", None)
        if d is not None and d.tache.isRunning():
            d.show()
            d.raise_()
            return
        d = DialogueMaj(self, version or _("nouvelle version"), paquet)
        self._dialogue_maj = d
        t = d.demarrer()
        self.taches.append(t)
        try:
            self.encart_global.suivre(t, _("Téléchargement de la mise à jour"), action=(_("Installer et redémarrer"), d.installer),
                                      pendant=(_("Afficher"), lambda: (d.showNormal(), d.raise_())))
            self.centre.suivre(t, _("Mise à jour de PhilCut"))
        except Exception:      # noqa: BLE001 : la fenêtre suffit
            pass

    def _catalogues(self):
        """Catalogues d'effets : copie locale tout de suite, mise à jour depuis GitHub en arrière-plan (sans bloquer)."""
        import threading
        from . import effets as E, catalogue_ligne
        from . import nouveautes as NV
        E.catalogue_en_ligne(reseau=False)
        NV.integrer(reseau=False)
        if os.environ.get("PHILCUT_SANS_RESEAU") or not self.params.get("effets_en_ligne", True):
            return
        fil = threading.Thread(target=lambda: [catalogue_ligne.telecharger(n, 8) for n in ("effets.json", "effets_gl.json", "effets_ia.json", "effets_tout_faits.json", NV.FICHIER, "elements.json", "guides.json", "aide.json", "styles.json", "ia.json", "prompts.json")] + [__import__("app.styles_ia", fromlist=["x"]).recharger_catalogue()],
                               daemon=True)
        fil.start()

        def fusion():
            if fil.is_alive():
                QTimer.singleShot(2000, fusion)
            else:
                E.catalogue_en_ligne(reseau=False)
                NV.integrer(reseau=False)
                self.params["nouveautes_verifie"] = datetime.datetime.now().strftime("%d/%m/%Y %Hh%M")
                from . import catalogue_ia as CI
                CI.recharger()
                for texte in CI.annonces():
                    self.statusBar().showMessage("✦ " + texte, 15000)
                n = NV.nombre_nouveaux(self.params)
                if n:                                  # discret : la barre du bas, avec le chemin pour les voir
                    self.statusBar().showMessage(_("✦ {n} nouveauté(s) dans le catalogue : Aide › Nouveautés du catalogue.", n=n), 15000)
        QTimer.singleShot(2000, fusion)

    # ---------------------------------------------------------------- session partagee
    # ---------------------------------------------------------------- Drive en direct, NAS, FTP (0.9.10)
    def _compte_synchro(self):
        if not self.params.get("synchro", True):
            return None
        try:
            from . import miroir
            return miroir.compte_drive(self.params)
        except Exception:      # noqa: BLE001
            return None

    # ---------------------------------------------------------------- mises à jour des IA (0.9.85)
    def credits_ia(self):
        """« Crédits et recharges des IA » (1.0.1) : une seule fenêtre, non bloquante."""
        from .dialogues_credits import DialogueCredits
        from .widgets import non_bloquante
        return non_bloquante(self, "credits_ia", lambda: DialogueCredits(self, self.params))

    def maj_ia(self):
        """« Mises à jour des IA » : une seule fenêtre, non bloquante."""
        from .dialogues_maj_ia import DialogueMajIA
        from .widgets import non_bloquante
        return non_bloquante(self, "maj_ia", lambda: DialogueMajIA(self, self.params))

    def _verifier_maj_ia(self, forcer=False):
        """Une fois par semaine, en fond : relit les catalogues et dit dans la barre du bas s'il y a des mises à jour d'IA.
        Rien n'est téléchargé ni installé."""
        derniere = self.params.get("ia_maj_derniere") or ""
        try:
            if not forcer and derniere and (datetime.date.today() - datetime.date.fromisoformat(derniere)).days < 7:
                if self.params.get("ia_maj_nombre"):
                    self._signaler_maj_ia(self.params["ia_maj_nombre"])
                return
        except ValueError:
            pass
        from . import maj_ia as MI, packs_ia as P

        def travail(tache):
            if not P.etat():
                return []
            P.manifeste(rafraichir=True)
            return MI.a_mettre_a_jour()
        t = Tache(travail, _("Vérification des IA"))
        self.taches.append(t)

        def fin(r, e):
            if e is not None:
                return
            self.params["ia_maj_derniere"] = datetime.date.today().isoformat()
            self.params["ia_maj_nombre"] = len(r or [])
            self.params.enregistrer()
            self._signaler_maj_ia(len(r or []))
        t.fini.connect(fin)
        t.start()

    def _signaler_maj_ia(self, n):
        """Bouton discret dans la barre du bas, tant qu'il reste des mises à jour d'IA à voir."""
        from PySide6.QtWidgets import QToolButton
        b = getattr(self, "_b_maj_ia", None)
        if not n:
            if b is not None:
                b.hide()
            return
        if b is None:
            b = QToolButton()
            b.setAutoRaise(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(self.maj_ia)
            self.statusBar().addPermanentWidget(b)
            self._b_maj_ia = b
        b.setText(_("✦ IA : {n} mise(s) à jour", n=n))
        b.setToolTip(_("Cliquez pour voir ce qui change et choisir ce que vous mettez à jour"))
        b.show()

    # ---------------------------------------------------------------- sauvegarde automatique (0.9.22)
    def _maj_bouton_synchro(self, recus, envoyes):
        """Bouton discret dans la barre du bas : la dernière synchronisation ; un clic montre ce qui a été échangé (0.9.31)."""
        from PySide6.QtWidgets import QToolButton
        b = getattr(self, "_b_synchro", None)
        if b is None:
            b = QToolButton()
            b.setAutoRaise(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(self.voir_synchro)
            self.statusBar().addPermanentWidget(b)
            self._b_synchro = b
        b.setText(_("⇅ {h} : {r} reçu(s), {e} envoyé(s)", h=datetime.datetime.now().strftime("%Hh%M"), r=recus, e=envoyes))
        b.setToolTip(_("Cliquez pour voir ce qui a été reçu et envoyé"))

    def voir_synchro(self):
        from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem
        from . import miroir
        d = QDialog(self)
        d.setWindowTitle(_("Ce qu'échange la synchronisation"))
        d.resize(720, 460)
        v = QVBoxLayout(d)
        t = QLabel(_("Chaque minute, PhilCut échange avec votre Drive les fichiers qui ont vraiment changé : réglages communs, projets "
                     "ouverts, bibliothèque… Jamais vos vidéos. Voici les dernières synchronisations qui ont échangé quelque chose."))
        t.setWordWrap(True)
        v.addWidget(t)
        arbre = QTreeWidget()
        arbre.setHeaderLabels([_("Quand"), _("Fichier"), _("Ce que c'est")])
        arbre.setColumnWidth(0, 150)
        arbre.setColumnWidth(1, 200)
        arbre.setWordWrap(True)
        for h in miroir.HISTORIQUE:
            tete = QTreeWidgetItem([f"{h['quand']}", h["lieu"], ""])
            for sens, rel in h["fichiers"]:
                QTreeWidgetItem(tete, ["↑ " + _("envoyé") if sens == "envoye" else "↓ " + _("reçu"), rel, miroir.expliquer(rel)])
            arbre.addTopLevelItem(tete)
            tete.setExpanded(True)
        if not miroir.HISTORIQUE:
            arbre.addTopLevelItem(QTreeWidgetItem(["", _("Rien d'échangé depuis le démarrage."), ""]))
        v.addWidget(arbre, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(d.reject)
        v.addWidget(bb)
        d.exec()

    def voir_nouveautes(self):
        from .dialogues_nouveautes import DialogueNouveautes
        d = DialogueNouveautes(self, self.params)
        d.exec()
        return d

    def regler_sauvegarde_auto(self):
        from . import secours
        m = int(self.params.get("secours_minutes", secours.INTERVALLE_DEFAUT) or 0)
        if m:
            self._minuterie_secours.start(m * 60000)
        else:
            self._minuterie_secours.stop()

    def sauvegarde_auto(self):
        """Copie de secours de chaque projet modifié depuis la dernière copie ; le fichier de l'utilisateur n'est pas touché."""
        import hashlib, json
        from . import secours
        n = 0
        for ed in self.editeurs():
            if not ed.projet.modifie:
                continue
            secours.cle(ed.projet)
            emp = hashlib.md5(json.dumps(ed.projet.d, sort_keys=True, default=str).encode()).hexdigest()
            if emp == getattr(ed, "_secours_empreinte", None):
                continue
            try:
                secours.sauver(ed.projet, int(self.params.get("secours_versions", secours.VERSIONS_DEFAUT) or 5), self.params.get("machine", ""))
                ed._secours_empreinte = emp
                n += 1
            except OSError:
                pass
        if n:
            self.statusBar().showMessage(_("Sauvegarde automatique : {h}", h=datetime.datetime.now().strftime("%Hh%M")), 4000)
        return n

    def proposer_recuperation(self):
        """Au démarrage : des copies de secours restent, PhilCut ne s'est pas fermé normalement. On propose de reprendre."""
        from . import secours
        ouverts = {ed.projet.d.get("secours_id") for ed in self.editeurs()}
        liste = [r for r in secours.a_recuperer(ouverts) if r["plus_recent"]]
        if not liste:
            for r in secours.a_recuperer(ouverts):              # rien de plus récent que le fichier enregistré : inutile
                secours.jeter(r["cle"])
            return None
        if os.environ.get("QT_QPA_PLATFORM") == "offscreen" and not getattr(self, "_recuperation_test", False):
            return None
        d = DialogueRecuperation(self, liste)
        d.exec()
        return d

    def revenir_sauvegarde(self):
        ed = self.editeur_courant()
        if not ed:
            return
        from . import secours
        v = secours.versions(secours.cle(ed.projet))
        if not v:
            QMessageBox.information(self, _("Sauvegardes automatiques"), _("Pas encore de sauvegarde automatique pour ce projet "
                                                                            "(une copie est faite chaque minute dès qu'il est modifié)."))
            return
        d = DialogueVersions(self, ed, v)
        d.exec()

    def nettoyer_creations(self, silencieux=True):
        """Une fois par jour, en tâche de fond : les créations IA plus vieilles que la durée choisie (Préférences › Assistant
        et IA) et qu'aucun projet récent ou ouvert n'utilise sont supprimées. La barre du bas le dit."""
        from . import creations as CR
        from .taches import Tache
        jours = CR.duree(self.params)
        self.params["creations_purge_derniere"] = datetime.date.today().isoformat()
        self.params.enregistrer()
        if not jours:
            return None
        projets = [ed.projet for ed in self.editeurs()]
        accord = bool(self.params.get("creations_purge_accord"))      # 1.4.245 : la première fois, on montre avant de supprimer
        t = Tache(lambda tache: (CR.nettoyer if accord else CR.prevoir)(jours, CR.en_usage(self.params, projets)), _("Créations IA"))

        def fin(r, err):
            if not accord:
                if not err and r and r[0]:
                    self._premier_menage(jours, *r)
                return
            if not err and r and r[0]:
                self.statusBar().showMessage(_("Créations IA de plus de {j} jours, utilisées par aucun projet : {n} fichier(s) supprimé(s), "
                                               "{m} Mo libérés.", j=jours, n=r[0], m=round(r[1] / 1e6, 1)), 12000)
        t.fini.connect(fin, Qt.QueuedConnection)
        self.taches.append(t)
        t.start()
        return t

    def _premier_menage(self, jours, n, octets):
        """1.4.245 : ce que le ménage va supprimer, dit une fois ; ensuite il se fait seul."""
        if os.environ.get("PHILCUT_TESTS") and not hasattr(self, "_test_menage"):
            return
        d = QMessageBox(QMessageBox.Question, _("Ménage des créations de l'IA"), _(
            "{n} création(s) de l'IA n'ont pas servi depuis {j} jours et ne sont dans aucun projet récent : {m} Mo (images, essais, vidéos de l'assistant).\n\n"
            "Les supprimer, et laisser PhilCut le faire seul ensuite ? La durée se règle dans Préférences.", n=n, j=jours, m=round(octets / 1e6)),
            QMessageBox.NoButton, self)
        oui = d.addButton(_("Supprimer"), QMessageBox.AcceptRole)
        d.addButton(_("Pas maintenant"), QMessageBox.RejectRole)
        voir = d.addButton(_("Voir le dossier"), QMessageBox.HelpRole)
        choix = self._test_menage if hasattr(self, "_test_menage") else (d.exec(), {oui: "oui", voir: "voir"}.get(d.clickedButton()))[1]
        if choix == "voir":
            from . import creations as CR
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl.fromLocalFile(CR.dossier_sequences()))
        elif choix == "oui":
            self.params["creations_purge_accord"] = True
            self.params.enregistrer()
            self.nettoyer_creations()

    def synchro_demarrage(self):
        """Au démarrage, comme PhilPDF : ce qui arrive de vos autres postes (réglages, tampons, session…) est montré
        dans la fenêtre « Synchronisation avec … » ; sinon, l'échange se fait sans rien demander. La barre du bas dit
        ce qui se passe. Ensuite seulement, la session des autres postes est lue (projets ouverts ailleurs)."""
        compte = self._compte_synchro()
        if compte is None:
            self.verifier_session()
            return
        from . import miroir, synchro_plan
        lieu = miroir.libelle_compte(compte)
        self.statusBar().showMessage(_("Synchronisation avec {l} : recherche de ce qui a changé…", l=lieu))

        def plan(t):
            t.avancer(0.1, _("Synchronisation avec {l} : recherche de ce qui a changé…", l=lieu))
            return synchro_plan.decrire(miroir.planifier(self.params, compte), self.params, compte)
        t = Tache(plan, _("Synchronisation"))
        self.taches.append(t)
        try:
            self.centre.suivre(t, _("Synchronisation avec {l}", l=lieu))
        except Exception:      # noqa: BLE001
            pass

        def vu(lignes, err):
            if err:
                self.statusBar().showMessage(_("✕ Synchronisation avec {l} impossible : {e}. Nouvel essai dans une minute.", l=lieu,
                                               e=str(err)[:160]), 15000)
                self.verifier_session()
                return
            lignes = lignes or []
            choix = None
            if synchro_plan.merite_fenetre(lignes):
                d = synchro_plan.DialoguePlan(self, lignes, lieu)
                if d.exec() != QDialog.Accepted:
                    self.statusBar().showMessage(_("Synchronisation remise à plus tard : rien n'a été reçu ni envoyé."), 8000)
                    self.verifier_session()
                    return
                choix = d.choisis()
            self._synchroniser(compte, choix=choix, apres=self.verifier_session)
        t.fini.connect(vu, Qt.QueuedConnection)
        t.start()

    def _synchroniser(self, compte, choix=None, sens=None, apres=None, silencieux=False):
        """Echange avec le lieu de synchronisation en tâche de fond ; puis les réglages venus d'un autre poste sont repris."""
        from . import miroir
        if getattr(self, "_tache_synchro", None) is not None and self._tache_synchro.isRunning():
            return self._tache_synchro
        lieu = miroir.libelle_compte(compte)

        def travail(t):
            t.avancer(0.2, _("Synchronisation avec {l} : envoi et réception…", l=lieu))
            r = miroir.synchroniser(self.params, compte, choix=choix, sens=sens)
            from . import drive_philcut as DP
            rc = DP.compte_rushs(self.params)
            if rc is not None and (sens is None or "envoyer" in sens):     # copies légères des rushes, sur leur propre compte
                t.avancer(0.6, _("Copies légères des rushes avec {l} : envoi et réception…", l=miroir.libelle_compte(rc)))
                try:
                    # 0.9.58 : le compte des rushes n'est plus reçu d'office (copies légères, originaux : au choix, rush par
                    # rush, dans « Médias introuvables ») ; seul l'index des copies est partagé
                    r2 = miroir.synchroniser(self.params, rc, sens={"envoyer", "recevoir:Medias/index.json",
                                                                     "fusionner:Medias/index.json"})
                    r = (r[0] + r2[0], r[1] + r2[1])
                except Exception as e:      # noqa: BLE001 : le lieu de synchro principal a bien été traité
                    miroir.journal(f"rushes {miroir.libelle_compte(rc)} : {e}")
            return r
        t = Tache(travail, _("Synchronisation"))
        t.reseau_discret = True                      # 1.4.163 : réseau absent : pas de ligne au journal des plantages
        t.interruptible = t.de_fond = True           # copie de travail locale : rien n'est perdu si on quitte en route
        self._tache_synchro = t
        self.taches.append(t)
        if not silencieux:
            self.statusBar().showMessage(_("Synchronisation avec {l} : envoi et réception…", l=lieu))

        def fin(r, err):
            reseau = self._synchro_resultat(err)
            if err:
                if not silencieux:
                    self.statusBar().showMessage(_("✕ Synchronisation avec {l} impossible : pas de réseau. Nouvel essai dans quelques "
                                                   "minutes.", l=lieu) if reseau else
                                                 _("✕ Synchronisation avec {l} impossible : {e}. Nouvel essai dans une minute.", l=lieu,
                                                   e=str(err)[:160]), 15000)
            else:
                recus, envoyes = r or (0, 0)
                repris = None
                if recus:
                    try:
                        from . import reglages
                        repris = reglages.reprendre_communs_drive(self.params)
                    except Exception:      # noqa: BLE001
                        repris = None
                self._maj_bouton_synchro(recus, envoyes)
                if recus or envoyes or not silencieux:
                    msg = _("✓ Synchronisation avec {l} : {r} reçu(s), {e} envoyé(s).", l=lieu, r=recus, e=envoyes)
                    if repris:
                        msg += " " + _("Réglages repris de « {p} ».", p=repris[0])
                    self.statusBar().showMessage(msg, 10000)
            if apres:
                apres()
        t.fini.connect(fin, Qt.QueuedConnection)
        t.start()
        return t

    def ecrire_session(self):
        if not self.params.get("synchro", True):
            return
        try:
            from .session import session_de
            s = session_de(self.params)
            ouverts = [(ed.projet.chemin, 0, 1.0, getattr(ed.projet, "distant", None)) for ed in self.editeurs() if ed.projet.chemin]
            s.ecrire(ouverts)
            from . import reglages
            reglages.ecrire_drive(self.params)
            n = reglages.synchro_secrets_auto(self.params)        # clefs et mots de passe (chiffrés) entre les postes
            if n:
                self.statusBar().showMessage(_("{n} mot(s) de passe ou clef(s) repris de vos autres postes.", n=n), 8000)
            compte = self._compte_synchro()
            if compte is not None and self._synchro_permise():    # Drive en direct, NAS, FTP : les changements de ce poste partent
                from . import miroir
                self._synchroniser(compte, sens=set(miroir.ENVOIS), silencieux=True)
                self.synchro_modeles(compte)
        except Exception as e:    # noqa: BLE001
            from .journal import ecrire
            ecrire("synchro", f"session non écrite : {e}")

    def synchro_modeles(self, compte):
        """1.4.220 : les modèles de voix (400 Mo), à part, si la case est cochée ; au repos seulement si l'autre l'est aussi."""
        from . import synchro_modeles as SM
        t = getattr(self, "_tache_modeles", None)
        if not SM.voulu(self.params) or (t is not None and t.isRunning()):
            return None
        if not hasattr(self, "_repos"):
            self._repos = SM.Repos(self)
            self._regard = QTimer(self)
            self._regard.timeout.connect(self._regarder_repos)
        self._regard.start(3000)
        self._au_repos = self._repos.regarder()
        if self.params.get("synchro_modeles_repos", True) and not self._au_repos:
            return None
        from . import miroir
        lieu = miroir.libelle_compte(compte)

        def dire(sens, fait, total):
            x = {"l": lieu, "a": int(fait / 1e6), "b": int(total / 1e6)}
            t.avancer(fait / total if total else 0.0, _("Modèle de voix envoyé vers {l} : {a} Mo sur {b}", **x) if sens == "envoyer" else
                      _("Modèle de voix reçu de {l} : {a} Mo sur {b}", **x))
        t = Tache(lambda t: SM.avancer(self.params, compte, lambda: not t.arret and SM.voulu(self.params) and (
            self._au_repos or not self.params.get("synchro_modeles_repos", True)), dire), _("Modèles de voix"))
        t.reseau_discret = t.interruptible = t.de_fond = True
        self._tache_modeles = t
        self.taches.append(t)
        try:
            self.centre.suivre(t, _("Modèles de voix avec {l}", l=lieu))
        except Exception:      # noqa: BLE001
            pass

        def fin(r, err):
            if err is not None:
                miroir.journal(f"modèles de voix : {err}")
            elif r and (r[0] or r[1]):
                self.statusBar().showMessage(_("✓ Modèles de voix : {e} envoyé(s), {r} reçu(s).", e=r[0], r=r[1]), 10000)
        t.fini.connect(fin, Qt.QueuedConnection)
        t.start()
        return t

    def _regarder_repos(self):
        self._au_repos = self._repos.regarder()
        t = getattr(self, "_tache_modeles", None)
        if t is None or not t.isRunning():
            self._regard.setInterval(10000)                # la minute de calme se compte même sans copie en route

    @staticmethod
    def erreur_reseau(err):
        from .reseau import erreur_reseau
        return erreur_reseau(err)

    def _synchro_permise(self):
        """1.4.163 (Philippe, 19/12 : une erreur « Synchronisation » par minute pendant une coupure du réseau) : après un échec
        dû au réseau, les essais s'espacent (2, 4, 8 puis 15 minutes) ; dès qu'un essai réussit, on revient à chaque minute."""
        import time as _t
        return _t.monotonic() >= getattr(self, "_synchro_pause_jusqua", 0.0)

    def _synchro_resultat(self, err):
        import time as _t
        from .journal import ecrire
        if err is not None and self.erreur_reseau(err):
            n = getattr(self, "_synchro_echecs", 0) + 1
            self._synchro_echecs = n
            attente = min(15, 2 ** n)
            self._synchro_pause_jusqua = _t.monotonic() + attente * 60
            if n == 1:
                ecrire("synchro", f"réseau absent ({str(err)[:120]}) : nouveaux essais espacés (jusqu'à 15 minutes)")
            return True
        if err is None and getattr(self, "_synchro_echecs", 0):
            ecrire("synchro", f"réseau revenu après {self._synchro_echecs} essai(s) manqué(s)")
        self._synchro_echecs = 0
        self._synchro_pause_jusqua = 0.0
        return False

    def verifier_session(self):
        try:
            from .session import session_de, date_fr, nb_fichiers
            s = session_de(self.params)
            self._secrets_au_demarrage()
            autres = s.autres_machines()
            donnees = s.lire()
            self.accueil.rafraichir(autres, [(m, dte, donnees.get(m, {}).get("fichiers", [])) for m, dte, _n in autres])
            d = s.discordance([ed.projet.chemin for ed in self.editeurs() if ed.projet.chemin])
            if d:
                machine, date, fichiers = d
                self.accueil.proposer(_("Sur « {m} » ({d}), {n} projet(s) étaient ouverts : {l}. Les rouvrir ici ?", m=machine, d=date_fr(date), n=len(fichiers),
                                        l=", ".join(f.get("nom", "") for f in fichiers[:4])), _("Reprendre"), lambda: self._reprendre(fichiers, machine))
        except Exception as e:    # noqa: BLE001
            from .journal import ecrire
            ecrire("synchro", f"session non lue : {e}")

    def _secrets_au_demarrage(self):
        """Clefs partagées par les autres postes : reprises tout de suite si la phrase est connue ici, sinon proposées."""
        from . import coffre, reglages
        if not self.params.get("synchro_secrets"):
            return
        chemin = reglages.chemin_secrets(self.params)
        if coffre.lire(reglages.PHRASE):
            n = reglages.synchro_secrets_auto(self.params)
            if n:
                self.statusBar().showMessage(_("{n} mot(s) de passe ou clef(s) repris de vos autres postes.", n=n), 8000)
        elif chemin and os.path.exists(chemin):
            from .dialogues_phrase import demander_phrase
            self.accueil.proposer(_("Vos autres postes partagent des mots de passe et clefs (IA, Pixabay, Pexels…). Donnez votre "
                                    "phrase secrète une fois pour les reprendre ici."), _("Donner la phrase…"),
                                  lambda: demander_phrase(self, self.params, nouvelle=False))

    def _reprendre(self, fichiers, machine=None):
        s = None
        for f in fichiers:
            p = f.get("chemin")
            if machine and not (p and os.path.exists(p)):
                try:                                   # même dossier par défaut, Drive, NAS, dossier déjà appris…
                    from .session import session_de
                    s = s or session_de(self.params)
                    p = s.retrouver_direct(machine, f)[0] or p
                except Exception:    # noqa: BLE001
                    pass
            if p and p.startswith("distant:"):              # projet d'un cloud : même compte ici, on le rouvre là-bas
                _x, cid, chemin = p.split(":", 2)
                self.ouvrir_distant(cid, chemin)
            elif p and os.path.exists(p):
                self.ouvrir(p)
            else:
                self.statusBar().showMessage(_("Introuvable ici : {n}", n=f.get("nom", "")), 8000)


class DialogueRecuperation(QDialog):
    """PhilCut ne s'est pas fermé normalement : les projets non enregistrés, cochés, à récupérer (0.9.22)."""

    def __init__(self, fenetre, liste):
        super().__init__(fenetre)
        from PySide6.QtWidgets import QListWidgetItem, QPushButton
        from . import secours
        self.fenetre, self.liste_r = fenetre, liste
        self.setWindowTitle(_("Récupérer le travail"))
        self.resize(640, 360)
        v = QVBoxLayout(self)
        t = QLabel(_("PhilCut ne s'est pas fermé normalement la dernière fois (plantage, coupure de courant, redémarrage de Windows). "
                     "Ces projets ont des modifications qui n'étaient pas enregistrées ; la sauvegarde automatique les a gardées."))
        t.setWordWrap(True)
        v.addWidget(t)
        from .journal import chemin_plantages
        if os.path.exists(chemin_plantages()):             # 0.9.50 : ce qui s'est passé, à transmettre
            bj = QPushButton(_("Voir le journal des plantages (à copier pour le signaler)…"))
            bj.clicked.connect(fenetre.journal_plantages)
            v.addWidget(bj)
        self.liste = QListWidget()
        for r in liste:
            ou = r["origine"] or _("jamais enregistré")
            it = QListWidgetItem(_("« {n} » — {q}, {p} plan(s)\n{o}", n=r["nom"], q=secours.depuis(r["quand"]), p=r["plans"], o=ou))
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked)
            it.setData(Qt.UserRole, r)
            self.liste.addItem(it)
        v.addWidget(self.liste, 1)
        h = QHBoxLayout()
        b1 = QPushButton(_("Récupérer les projets cochés"))
        b1.setDefault(True)
        b1.clicked.connect(self.recuperer)
        b2 = QPushButton(_("Jeter les projets cochés"))
        b2.clicked.connect(self.jeter)
        b3 = QPushButton(_("Plus tard"))
        b3.setToolTip(_("Les copies sont gardées : la question reviendra au prochain démarrage."))
        b3.clicked.connect(self.reject)
        for b in (b1, b2, b3):
            h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        self.ouverts = []

    def _coches(self):
        return [self.liste.item(i).data(Qt.UserRole) for i in range(self.liste.count()) if self.liste.item(i).checkState() == Qt.Checked]

    def recuperer(self):
        from . import secours
        for r in self._coches():
            try:
                p = secours.recuperer(r["chemin"])
            except Exception as e:    # noqa: BLE001
                QMessageBox.warning(self, _("Récupérer"), _("Copie illisible : {e}", e=e))
                continue
            ed = self.fenetre.ajouter_onglet(p)
            self.fenetre._reconstruire_medias(ed)
            self.fenetre._maj_titre(ed)
            ed.encart.message(_("Projet récupéré ({q}). Enregistrez-le pour le garder.", q=secours.depuis(r["quand"])), 10000)
            self.ouverts.append(ed)
        self.accept()

    def jeter(self):
        from . import secours
        coches = self._coches()
        if coches and question_fr(self, _("Jeter"), _("Jeter les modifications non enregistrées de {n} projet(s) ?", n=len(coches)),
                                  QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        for r in coches:
            secours.jeter(r["cle"])
        self.accept()


class DialogueVersions(QDialog):
    """Fichier › Revenir à une sauvegarde automatique : les dernières copies du projet ; Annuler revient en arrière."""

    def __init__(self, fenetre, ed, versions):
        super().__init__(fenetre)
        from PySide6.QtWidgets import QListWidgetItem, QPushButton
        from . import secours
        self.ed = ed
        self.setWindowTitle(_("Sauvegardes automatiques"))
        self.resize(520, 320)
        v = QVBoxLayout(self)
        t = QLabel(_("Choisissez une version : le projet revient à cet état (Annuler, Ctrl+Z, ramène l'état actuel)."))
        t.setWordWrap(True)
        v.addWidget(t)
        self.liste = QListWidget()
        for r in versions:
            it = QListWidgetItem(_("{q} — {p} plan(s) — version enregistrée sur {a}", q=secours.depuis(r["quand"]), p=r["plans"], a=r["poste"] or "?")
                                 if r.get("autre") else _("{q} — {p} plan(s)", q=secours.depuis(r["quand"]), p=r["plans"]))
            it.setData(Qt.UserRole, r)
            self.liste.addItem(it)
        self.liste.setCurrentRow(0)
        self.liste.itemDoubleClicked.connect(lambda _i: self.revenir())
        v.addWidget(self.liste, 1)
        h = QHBoxLayout()
        b = QPushButton(_("Revenir à cette version"))
        b.clicked.connect(self.revenir)
        h.addWidget(b)
        b2 = QPushButton(_("Fermer"))
        b2.clicked.connect(self.reject)
        h.addWidget(b2)
        h.addStretch(1)
        v.addLayout(h)

    def revenir(self):
        it = self.liste.currentItem()
        if not it:
            return
        import json
        with open(it.data(Qt.UserRole)["chemin"], encoding="utf-8") as f:
            d = json.load(f)
        d.pop("_secours", None)
        p = self.ed.projet
        p.marquer()
        for m in d.get("medias") or []:                       # proxys et vignettes de la version actuelle, s'ils existent
            ancien = p.media(m.get("id"))
            if ancien:
                for k in ("proxy", "vignettes", "onde"):
                    if ancien.get(k) and not m.get(k):
                        m[k] = ancien[k]
        d["secours_id"] = p.d.get("secours_id")
        p.d.clear()
        p.d.update(d)
        self.ed.biblio.remplir(p)
        self.ed.rafraichir()
        self.ed.encart.message(_("Projet revenu à la sauvegarde de {q} (Ctrl+Z pour annuler).", q=it.text().split(" — ")[0]), 8000)
        self.accept()
