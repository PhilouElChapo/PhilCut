"""Fenêtre « Clip de groupe d'après la chanson » (0.9.66), non bloquante. 1. PhilCut écoute le morceau ; 2. lieu, rendu et
musiciens inventés ; 3. plans calés sur les mesures, modifiables (idées par l'IA sur clic) ; 4. fabrication par le cloud,
prix total demandé avant ; 5. aperçu de chaque plan, puis pose sous la chanson (un seul Annuler)."""
import copy
import math
import os

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFrame, QGroupBox, QHBoxLayout, QHeaderView,
                               QInputDialog, QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton, QScrollArea, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from . import clip_groupe as CG
from .grand_apercu import avec_image
from .langue import _
from .taches import Tache, texte_erreur

COULEURS = {"intro": "#4b5d7a", "couplet": "#3f7f6a", "montee": "#b08a2e", "refrain": "#b5473a", "solo": "#7a4fa0", "fin": "#4b5d7a"}


def _tc(t):
    t = max(0.0, float(t))
    return f"{int(t // 60)}:{int(t % 60):02d}"


class BandeParties(QWidget):
    """Les parties du morceau en couleurs, à l'échelle du temps."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.secs, self.duree = [], 1.0
        self.setMinimumHeight(30)
        self.setMaximumHeight(30)

    def poser(self, secs, duree):
        self.secs, self.duree = secs or [], max(0.1, duree)
        self.setToolTip("\n".join(f"{_tc(s['debut'])}–{_tc(s['fin'])} : {CG.PARTIES.get(s['type'], s['type'])}" for s in self.secs))
        self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        w, h = self.width(), self.height()
        for s in self.secs:
            x0, x1 = s["debut"] / self.duree * w, s["fin"] / self.duree * w
            r = QRectF(x0, 0, max(1.0, x1 - x0 - 1), h)
            c = QColor(COULEURS.get(s["type"], "#555"))
            c.setAlphaF(0.45 + 0.55 * float(s.get("energie") or 0))
            p.fillRect(r, c)
            if x1 - x0 > 46:
                p.setPen(QColor("white"))
                p.drawText(r.adjusted(3, 0, -2, 0), Qt.AlignVCenter | Qt.AlignLeft, CG.PARTIES.get(s["type"], s["type"]))
        p.end()


class DialogueClipGroupe(QDialog):
    def __init__(self, ed, clip_son=None, chemin=None, prefs=None):
        super().__init__(ed)
        from . import creations
        self.ed, self.params, self.clip_son = ed, ed.params, clip_son
        self.setModal(False)
        self.setWindowTitle(_("Clip de groupe d'après la chanson"))
        self.resize(900, 720)
        self.tache, self.clip = None, None
        prefs = dict(prefs or {})
        m = ed.projet.media(clip_son["media"]) if clip_son else None
        self.chemin = (m or {}).get("chemin") or chemin
        rec = creations.lire(self.chemin or "") or {}
        self.fiche = rec.get("fiche") if rec.get("famille") == "musique" else None
        if self.fiche and self.fiche.get("clip"):
            prefs = dict(self.fiche["clip"], **prefs)
        self._prefs_groupe = prefs.get("groupe", "")
        racine = QVBoxLayout(self)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        zone.setFrameShape(QFrame.NoFrame)
        racine.addWidget(zone, 1)
        corps = QWidget()
        zone.setWidget(corps)
        v = QVBoxLayout(corps)
        intro = QLabel(_("PhilCut écoute <b>{f}</b>, en déduit les parties (intro, couplets, refrains…), un groupe inventé et un "
                         "découpage plan par plan calé sur les mesures. Vous corrigez tout ; rien n'est payé avant « Fabriquer ».",
                         f=os.path.basename(self.chemin or "")))
        intro.setWordWrap(True)
        v.addWidget(intro)
        # 1. écoute
        g1 = QGroupBox(_("1. Le morceau"))
        l1 = QVBoxLayout(g1)
        h = QHBoxLayout()
        self.separer = QCheckBox(_("Séparer la voix (savoir quand on chante, lèvres du chanteur)"))
        from . import separation as S
        sep = S.manquant(self.params) is None
        self.separer.setChecked(sep)
        self.separer.setEnabled(sep)
        if not sep:
            self.separer.setToolTip(_("Installez « Séparer voix, musique et bruits » (Préférences › IA locale)"))
        h.addWidget(self.separer, 1)
        self.b_ecouter = QPushButton(_("Ecouter le morceau"))
        self.b_ecouter.clicked.connect(self.ecouter)
        h.addWidget(self.b_ecouter)
        l1.addLayout(h)
        # 1.4.205 (Philippe, 25/12 : « plans pas raccord avec l'instrumentation ») : qui joue, instrument par instrument
        from . import instruments as INS
        hi = QHBoxLayout()
        self.instruments = QCheckBox(_("Reconnaître les instruments : chaque plan montre le musicien que l'on entend"))
        self.instruments.setToolTip(INS.AVERTISSEMENT)
        hi.addWidget(self.instruments, 1)
        self.b_instruments = QPushButton(_("Installer DeFormer…"))
        self.b_instruments.setToolTip(_("Environ 200 Mo, sur ce poste, gratuit.") + " " + INS.AVERTISSEMENT)
        self.b_instruments.clicked.connect(lambda: self._installer_instruments())
        hi.addWidget(self.b_instruments)
        l1.addLayout(hi)
        self._etat_instruments()
        self.bande = BandeParties()
        l1.addWidget(self.bande)
        self.resume = QLabel(_("Pas encore écouté."))
        self.resume.setWordWrap(True)
        self.resume.setStyleSheet("color:#9aa4b2")
        l1.addWidget(self.resume)
        v.addWidget(g1)
        # 2. scène et groupe
        g2 = QGroupBox(_("2. La scène et le groupe"))
        l2 = QVBoxLayout(g2)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Lieu")))
        self.lieu = QComboBox()
        for k in ("concert", "ailleurs"):
            self.lieu.addItem(CG.LIEUX[k], k)
        self.lieu.setCurrentIndex(max(0, self.lieu.findData(prefs.get("lieu", "concert"))))
        h.addWidget(self.lieu)
        self.lieu_texte = QLineEdit()
        self.lieu_texte.setPlaceholderText(_("où : une plage au coucher du soleil, un toit en ville la nuit…"))
        h.addWidget(self.lieu_texte, 1)
        self.anime = QCheckBox(_("Dessin animé"))
        self.anime.setChecked(bool(prefs.get("anime")))
        h.addWidget(self.anime)
        self.format = QComboBox()
        self.format.setAccessibleName(_("Format"))
        self.format.addItem(_("Paysage 16:9"), "16:9")
        self.format.addItem(_("Vertical 9:16"), "9:16")
        h.addWidget(self.format)
        l2.addLayout(h)
        self.table_groupe = QTableWidget(0, 3)
        self.table_groupe.setHorizontalHeaderLabels([_("Rôle"), _("Nom"), _("A quoi il ressemble (modifiable)")])
        self.table_groupe.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table_groupe.verticalHeader().hide()
        self.table_groupe.setMaximumHeight(150)
        l2.addWidget(self.table_groupe)
        h = QHBoxLayout()
        b = QPushButton(_("Ajouter un musicien"))
        b.clicked.connect(self._ajouter_membre)
        h.addWidget(b)
        b = QPushButton(_("Retirer"))
        b.clicked.connect(self._retirer_membre)
        h.addWidget(b)
        b = QPushButton(_("Mes musiciens…"))
        b.setToolTip(_("Vos musiciens gardés (avec leur visage), un ou plusieurs à la fois (Ctrl-clic) : chacun prend la place du "
                       "musicien proposé qui joue le même instrument, sinon il s'ajoute"))
        b.clicked.connect(lambda: self._membre_biblio(plusieurs=True))
        h.addWidget(b)
        b = QPushButton(_("☆ Garder"))
        b.setToolTip(_("Ranger le musicien choisi dans « Ma bibliothèque de créations »"))
        b.clicked.connect(self._garder_membre)
        h.addWidget(b)
        h.addStretch(1)
        l2.addLayout(h)
        h = QHBoxLayout()                                  # 1.1.12 : le groupe entier, sur sa rangée (G7)
        h.addWidget(QLabel(_("Groupe entier :")))
        b = QPushButton(_("Prendre un groupe de ma bibliothèque…"))
        b.setToolTip(_("Les mêmes musiciens, avec leurs visages, que dans vos autres clips"))
        b.clicked.connect(lambda: self._groupe_biblio())
        h.addWidget(b)
        # 1.3.12 (Philippe, 27/11 : « pourquoi Voix du chant ? ») : la chanson du clip est déjà chantée ; cette voix ne sert
        # qu'à la Fabrique musique, pour les prochains morceaux du groupe gardé. Le bouton le dit (fonction gardée).
        # 1.3.13 (Philippe, 27/11 11h04 : redondant avec la voix Archangel de la bibliothèque) : plus de bouton ici ; « ☆ Garder
        # ce groupe… » relie d'office la voix de même nom de la bibliothèque, ou propose d'en choisir une (fonction gardée)
        self.voix_chant_info = QLabel("")
        self.voix_chant_info.hide()
        b = QPushButton(_("☆ Garder ce groupe…"))
        b.setToolTip(_("Range le groupe (et chaque musicien qui n'y est pas encore) dans « Ma bibliothèque de créations »"))
        b.clicked.connect(self._garder_groupe)
        h.addWidget(b)
        h.addStretch(1)
        l2.addLayout(h)
        v.addWidget(g2)
        # 3. plans
        g3 = QGroupBox(_("3. Les plans, calés sur les mesures"))
        l3 = QVBoxLayout(g3)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([_("De"), _("Partie"), _("Plan (modifiable)"), _("Chant"), _("Etat")])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setWordWrap(True)                      # jamais de texte coupé : la ligne s'agrandit
        self.table.setTextElideMode(Qt.ElideNone)
        self.table.horizontalHeader().sectionResized.connect(lambda *_a: self.table.resizeRowsToContents())
        self.table.setMinimumHeight(200)
        self.table.currentCellChanged.connect(lambda r, *_a: self._voir_plan(r))
        l3.addWidget(self.table)
        self.reutiliser = QCheckBox(_("Un refrain qui revient reprend les plans du premier (bien moins cher)"))
        self.reutiliser.setChecked(True)
        self.reutiliser.toggled.connect(self.redecouper)
        l3.addWidget(self.reutiliser)
        h = QHBoxLayout()
        b = QPushButton(_("Refaire le découpage"))
        b.clicked.connect(self.redecouper)
        h.addWidget(b)
        self.b_idees = QPushButton(_("Idées avec l'IA (ambiance, paroles)"))
        self.b_idees.clicked.connect(self.idees)
        h.addWidget(self.b_idees)
        self.niveau = self._choix_niveau()
        h.addWidget(self.niveau)
        h.addStretch(1)
        l3.addLayout(h)
        # 1.3.12 (choix de Philippe, 27/11) : les lèvres d'un plan qui chante se refont seules, sur ce poste (gratuit) ou
        # dans le cloud si le résultat ne va pas ; la vidéo payée est gardée
        from .widgets import FluxLayout
        zone = QWidget()
        h = FluxLayout(zone, marge=0, espace=6)              # six boutons : à la ligne, jamais plus larges que la fenêtre
        self.b_levres = QPushButton(_("Refaire les lèvres de ce plan"))
        self.b_levres.setToolTip(_("Sur ce poste si c'est installé (gratuit, autant de prises que vous voulez), sinon par fal.ai"))
        self.b_levres.clicked.connect(lambda: self.refaire_levres(False))
        h.addWidget(self.b_levres)
        self.b_levres_cloud = QPushButton(_("Lèvres par le cloud…"))
        self.b_levres_cloud.setToolTip(_("Si le résultat ne va pas : choix du moteur dans le cloud (LatentSync, lipsync-2, lipsync-2-pro, sync-3), "
                                         "prix affiché avant"))
        self.b_levres_cloud.clicked.connect(lambda: self.refaire_levres(True))
        h.addWidget(self.b_levres_cloud)
        self.b_comparer = QPushButton(_("Comparer ce poste / cloud (20 s)…"))       # 1.4.143
        self.b_comparer.setToolTip(_("Un essai payant de 20 s au plus dans le cloud, à côté des lèvres faites sur ce poste, "
                                     "avec la chanson : vous jugez avant de payer tout le clip"))
        self.b_comparer.clicked.connect(lambda: self.comparer_levres())
        h.addWidget(self.b_comparer)
        self.b_comparer_muse = QPushButton(_("Muse chante ce plan (comparer)…"))      # 1.4.158 (Philippe, 19/12)
        self.b_comparer_muse.setToolTip(_("Muse Video 2 fait chanter le plan sur la voix séparée de la chanson (lèvres créées "
                                          "avec l'image, pas recollées après) ; à côté de la version actuelle, avec la "
                                          "chanson ; prix demandé avant"))
        self.b_comparer_muse.clicked.connect(lambda: self.comparer_muse())
        h.addWidget(self.b_comparer_muse)
        self.b_comparer_seedance = QPushButton(_("Seedance suit la chanson (comparer)…"))       # 1.4.205
        self.b_comparer_seedance.setToolTip(_("Seedance 2.6 refait le plan guidé par le passage exact de la chanson : lèvres si l'on chante, "
                                              "gestes du musicien sinon ; à côté de la version actuelle ; prix demandé avant"))
        self.b_comparer_seedance.clicked.connect(lambda: self.comparer_muse(seedance=True))
        h.addWidget(self.b_comparer_seedance)
        self.b_garder_muse = QPushButton(_("Garder la version {m}", m="Muse"))
        self.b_garder_muse.clicked.connect(lambda: self.garder_muse())
        self.b_garder_muse.hide()
        h.addWidget(self.b_garder_muse)
        self.b_garder_cloud = QPushButton(_("Garder la version du cloud"))
        self.b_garder_cloud.clicked.connect(lambda: self.garder_levres_cloud())
        self.b_garder_cloud.hide()
        h.addWidget(self.b_garder_cloud)
        l3.addWidget(zone)
        v.addWidget(g3)
        # 4. fabrication
        g4 = QGroupBox(_("4. Fabrication par le cloud"))
        l4 = QVBoxLayout(g4)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Moteur vidéo")))
        self.moteur = QComboBox()
        from . import generateurs_video as GV
        for mo in sorted(GV.disponibles(self.params), key=lambda x: CG._net(x["nom"])):
            self.moteur.addItem(mo["nom"], mo["id"])
        self.moteur.currentIndexChanged.connect(self._maj)
        self.moteur.currentIndexChanged.connect(lambda _i: self._maj_credits())
        h.addWidget(self.moteur, 1)
        l4.addLayout(h)
        self.images = QCheckBox(_("Mêmes visages dans tous les plans : portraits et images de départ par Gemini (conseillé)"))
        self.images.setChecked(bool(self.params.get("clef_gemini")))
        self.images.setEnabled(bool(self.params.get("clef_gemini")))
        self.images.toggled.connect(self._maj)
        self.images.toggled.connect(lambda _v: self._maj_credits())
        l4.addWidget(self.images)
        # 1.3.12 (Philippe, 27/11) : ses propres musiciens sont permis s'ils sont d'accord ; jamais une célébrité
        self.accord = QCheckBox(_("Musiciens inventés, ou réels et d'accord pour être animés (moi, mon groupe) ; jamais une "
                                  "célébrité ni un groupe connu"))
        self.accord.toggled.connect(self._maj)
        l4.addWidget(self.accord)
        self.cout = QLabel("")
        self.cout.setWordWrap(True)
        self.cout.setStyleSheet("font-weight:600")
        l4.addWidget(self.cout)
        v.addWidget(g4)
        from .dialogues_creatif import ApercuCreation
        self.apercu = ApercuCreation(self)
        self.apercu.hide()
        v.addWidget(self.apercu)
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.hide()
        racine.addWidget(self.barre)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        racine.addWidget(self.etat)
        from .credit_ia import LignesCredit           # 0.9.95
        self.credits = LignesCredit(self.ed.params, ["google", "fal"], self).surveiller(self.etat)
        self._maj_credits()
        racine.addWidget(self.credits)
        # 1.4.124 (Philippe, 13/12 21h34 : arrêt après chaque plan ; raccords « selon le cas ») : plan par plan
        self.pas = QCheckBox(_("Plan par plan : je regarde et je garde chaque plan avant le suivant (conseillé)"))
        self.pas.setChecked(bool(self.ed.params.get("clip_pas_a_pas", True)))
        self.pas.toggled.connect(lambda v: (self.ed.params.__setitem__("clip_pas_a_pas", bool(v)), self._maj()))
        racine.addWidget(self.pas)
        self.boite_pas = QWidget()
        bp = QHBoxLayout(self.boite_pas)
        bp.setContentsMargins(0, 0, 0, 0)
        self.img_depart = QLabel()
        self.img_depart.setFixedSize(240, 136)
        self.img_depart.setAlignment(Qt.AlignCenter)
        self.img_depart.setStyleSheet("background:#111;border:1px solid #333")
        bp.addWidget(self.img_depart)
        cp = QVBoxLayout()
        self.l_pas = QLabel("")
        self.l_pas.setWordWrap(True)
        cp.addWidget(self.l_pas)
        hp = QHBoxLayout()
        self.b_depart = QPushButton(_("Préparer le plan suivant"))
        self.b_depart.clicked.connect(lambda: self.pas_depart(False))
        self.b_autre_img = QPushButton(_("Autre image de départ (environ 0,04 $)"))
        self.b_autre_img.clicked.connect(lambda: self.pas_depart(True))
        self.b_video = QPushButton(_("Fabriquer le plan"))
        self.b_video.setStyleSheet("font-weight:600")
        self.b_video.clicked.connect(self.pas_video)
        self.b_garder = QPushButton(_("✓ Garder ce plan"))
        self.b_garder.setStyleSheet("font-weight:600")
        self.b_garder.clicked.connect(self.pas_garder)
        self.b_prise = QPushButton(_("Une autre prise"))
        self.b_prise.clicked.connect(self.pas_autre_prise)
        for b in (self.b_depart, self.b_autre_img, self.b_video, self.b_garder, self.b_prise):
            hp.addWidget(b)
        hp.addStretch(1)
        cp.addLayout(hp)
        bp.addLayout(cp, 1)
        racine.addWidget(self.boite_pas)
        hb = QHBoxLayout()
        self.b_fabriquer = QPushButton(_("Fabriquer les plans"))
        self.b_fabriquer.setStyleSheet("font-weight:600")
        self.b_fabriquer.clicked.connect(self.fabriquer)
        hb.addWidget(self.b_fabriquer)
        self.b_arreter = QPushButton(_("Arrêter"))
        self.b_arreter.clicked.connect(lambda: self.tache and self.tache.stopper())
        self.b_arreter.hide()
        hb.addWidget(self.b_arreter)
        self.b_poser = QPushButton(_("Poser le clip sous la chanson"))
        self.b_poser.clicked.connect(self.poser)
        hb.addWidget(self.b_poser)
        self.b_exporter = QPushButton(_("Enregistrer le clip avec la chanson…"))     # 1.3.11 (Philippe, 27/11)
        self.b_exporter.setToolTip(_("Un fichier vidéo à part (MP4) : les plans à leur place, avec la chanson ; rien n'est posé "
                                     "dans le film"))
        self.b_exporter.clicked.connect(lambda: self.exporter())
        hb.addWidget(self.b_exporter)
        hb.addStretch(1)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.close)
        hb.addWidget(b)
        racine.addLayout(hb)
        for w in (self.lieu, self.format):
            w.currentIndexChanged.connect(self._scene_changee)
        self.anime.toggled.connect(self._scene_changee)
        self.lieu_texte.editingFinished.connect(self._scene_changee)
        self._charger()
        self._maj()
        from . import en_cours as EC                 # 1.2.1 : gardé à chaque changement
        EC.suivre(self, "clip_groupe", lambda: {"chemin": self.chemin, "clip": self.clip} if self.clip else None,
                  lambda: os.path.basename(self.chemin or ""))

    # ------------------------------------------------------------------ état
    def _charger(self):
        """Un clip déjà préparé pour ce morceau (clip.json dans son dossier) est repris."""
        import json
        m = self.ed.projet.media(self.clip_son["media"]) if self.clip_son else None
        d = (m or {}).get("clip_groupe")
        if d and os.path.exists(os.path.join(d, "clip.json")):
            try:
                with open(os.path.join(d, "clip.json"), encoding="utf-8") as f:
                    self.clip = json.load(f)
            except (OSError, ValueError):
                self.clip = None
        if self.clip:
            for w in (self.lieu, self.anime, self.lieu_texte, self.format):
                w.blockSignals(True)
            self.lieu.setCurrentIndex(max(0, self.lieu.findData(self.clip["lieu"])))
            self.anime.setChecked(bool(self.clip.get("anime")))
            self.lieu_texte.setText(self.clip.get("lieu_texte", ""))
            self.format.setCurrentIndex(max(0, self.format.findData(self.clip.get("format", "16:9"))))
            for w in (self.lieu, self.anime, self.lieu_texte, self.format):
                w.blockSignals(False)
            self.reutiliser.blockSignals(True)
            self.reutiliser.setChecked(self.clip.get("reutiliser", True))
            self.reutiliser.blockSignals(False)
            self._afficher()

    def _en_calcul(self):
        return self.tache is not None and self.tache.isRunning()

    def _choix_niveau(self):
        """Pour écrire les idées : Claude d'abord (le meilleur pour cela), Gemini ou l'IA de ce poste au choix."""
        from . import ia
        c = QComboBox()
        clefs = {m for m, _k in ia.moteurs(dict(self.params, ia_moteur="claude"))}
        if "claude" in clefs:
            c.addItem(_("Claude (cloud, le meilleur pour écrire)"), "claude")
        if "gemini" in clefs:
            c.addItem(_("Gemini (cloud)"), "gemini")
        c.addItem(_("IA locale (sur ce poste, gratuit)"), "locale")
        return c

    def _fournisseur_moteur(self):
        from . import generateurs_video as GV
        mid = self.moteur.currentData()
        return next((m["fournisseur"] for m in GV.modeles(self.params, en_ligne=False) if m["id"] == mid), None)

    def _maj_credits(self):
        """1.4.138 : les lignes de crédit suivent les choix : Gemini pour les images de départ, le service du moteur vidéo
        (Grok, Kling, Omni…), fal.ai si les lèvres y sont refaites."""
        if not hasattr(self, "credits"):
            return
        from . import clip_groupe as CG
        f = ["google" if self.images.isChecked() else None, self._fournisseur_moteur()]
        try:
            if CG.ou_levres(self.params) == "cloud":
                f.append("fal")
        except Exception:      # noqa: BLE001
            pass
        self.credits.regler(f)

    def _maj(self, *_a):
        pret = self.clip is not None
        for w in (self.b_idees,):
            w.setEnabled(pret and not self._en_calcul())
        self.lieu_texte.setVisible(self.lieu.currentData() == "ailleurs")
        manque = None
        if not pret:
            manque = _("Commencez par « Ecouter le morceau ».")
        elif not self.moteur.count():
            manque = _("Aucun moteur vidéo : ajoutez une clef Gemini ou fal.ai (Préférences › Assistant et IA).")
        if pret:
            self.clip["moteur"] = self.moteur.currentData() or ""
            v, l, im, t = CG.prix_detail(self.clip, self.params, self.images.isChecked())
            n = len(CG.a_fabriquer(self.clip))
            fait = sum(1 for i in range(len(self.clip["plans"])) if CG.fichier_du_plan(self.clip, i) and
                       os.path.exists(CG.fichier_du_plan(self.clip, i)))
            texte = _("{n} plans à fabriquer sur {t} (les autres reprennent un plan) : environ {p} $ — vidéo {v} $, lèvres {l} $, "
                      "images {i} $. Demandé avant de lancer.", n=n, t=len(self.clip["plans"]), p=_d(t), v=_d(v), l=_d(l), i=_d(im))
            if n == 0:
                texte = _("Tous les plans sont prêts : regardez-les (cliquez une ligne), puis « Poser le clip sous la chanson ».")
            self.cout.setText(manque or texte)
            self.b_poser.setEnabled(fait > 0 and not self._en_calcul())
            self.b_exporter.setEnabled(fait > 0 and not self._en_calcul())
        else:
            self.cout.setText(manque)
            self.b_poser.setEnabled(False)
            self.b_exporter.setEnabled(False)
        self.cout.setStyleSheet("font-weight:600;color:#c98a00" if manque else "font-weight:600")
        self.b_fabriquer.setEnabled(pret and not manque and self.accord.isChecked() and not self._en_calcul()
                                    and bool(CG.a_fabriquer(self.clip)))
        self.b_ecouter.setEnabled(not self._en_calcul())
        self._maj_pas()

    # ------------------------------------------------------------------ 1.4.124 : plan par plan
    def _oui(self, titre, texte):
        if getattr(self, "_test_oui", False):
            return True
        return QMessageBox.question(self, titre, texte) == QMessageBox.Yes

    def _maj_pas(self):
        if not hasattr(self, "boite_pas"):              # pendant la construction de la fenêtre
            return
        pas = self.pas.isChecked() and self.clip is not None
        self.boite_pas.setVisible(pas)
        self.b_fabriquer.setVisible(not self.pas.isChecked())
        if not pas:
            return
        libre = not self._en_calcul() and self.accord.isChecked() and bool(self.moteur.count())
        i = CG.prochain(self.clip)
        for b in (self.b_depart, self.b_autre_img, self.b_video, self.b_garder, self.b_prise):
            b.hide()
            b.setEnabled(libre)
        if i is None:
            self.l_pas.setText(_("✓ Tous les plans sont gardés : « Poser le clip sous la chanson »."))
            self.img_depart.clear()
            return
        pl = self.clip["plans"][i]
        n_tot = sum(1 for p in self.clip["plans"] if p.get("reprend") is None)
        n = sum(1 for p in self.clip["plans"][:i + 1] if p.get("reprend") is None)
        tete = _("Plan {n} sur {t} ({p}, {d:.1f} s) : {a}", n=n, t=n_tot, p=CG.PARTIES.get(pl["partie"], pl["partie"]),
                 d=pl["fin"] - pl["debut"], a=pl.get("action", ""))
        prix = CG.prix_plan(self.clip, i, self.params)
        if pl.get("fichier") and os.path.exists(pl["fichier"]):
            self.l_pas.setText(tete + "\n" + _("Regardez-le : bon, « Garder » ; sinon « Une autre prise » (même image de départ)."))
            self.b_prise.setText(_("Une autre prise ({p} $)", p=_d(prix)))
            for b in (self.b_garder, self.b_prise):
                b.show()
        elif pl.get("image") and os.path.exists(pl["image"]):
            orig = _("part de la dernière image du plan d'avant (raccord, gratuit)") if pl.get("depart") == "raccord" else \
                _("image de départ composée avec les visages du groupe")
            self.l_pas.setText(tete + "\n" + orig + ". " + _("Elle vous va ? Alors seulement la vidéo est payée."))
            self.b_video.setText(_("Cette image me va : fabriquer le plan ({p} $)", p=_d(prix)))
            for b in (self.b_video, self.b_autre_img):
                b.show()
        else:
            j = CG.continue_de(self.clip, i)
            self.l_pas.setText(tete + "\n" + (_("Il continue le plan d'avant : il partira de sa dernière image (gratuit).")
                                                if j is not None else
                                                _("Nouvel angle ou autres musiciens : une image de départ sera composée (environ 0,04 $).")))
            self.b_depart.setText(_("Préparer le plan suivant (gratuit)") if j is not None else
                                  _("Préparer le plan suivant (environ 0,04 $)"))
            self.b_depart.show()
        self._montrer_depart(pl)

    def _montrer_depart(self, pl):
        from PySide6.QtGui import QPixmap
        ch = pl.get("image")
        avec_image(self.img_depart, ch)
        if ch and os.path.exists(ch):
            self.img_depart.setPixmap(QPixmap(ch).scaled(self.img_depart.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.img_depart.clear()

    def pas_depart(self, nouvelle=False):
        """L'image de départ du plan suivant : raccord (gratuit) ou composée (payante, demandée avant)."""
        if not self.clip or self._en_calcul():
            return None
        self._lire_tables()
        i = CG.prochain(self.clip)
        if i is None:
            return None
        payant = nouvelle or CG.continue_de(self.clip, i) is None
        avec = self.images.isChecked()
        portraits = [k for k, g in enumerate(self.clip["groupe"]) if avec and g["role"] in self.clip["plans"][i]["qui"]
                     and not (g.get("image") and os.path.exists(g["image"]))]
        if payant:
            from .recettes_ia import PRIX_GEMINI
            p = PRIX_GEMINI["image"] * (1 + len(portraits))
            if not self._oui(_("Image de départ"), _("Composer l'image de départ du plan (et {n} portrait(s) du groupe) : environ "
                                                    "{p} $ chez Gemini ?", n=len(portraits), p=_d(p))):
                return None
        clip, params = self.clip, self.params
        self._noter_dossier()

        def travail(t):
            if payant:
                for k in portraits:
                    t.avancer(0.1, _("Portrait : {m}", m=clip["groupe"][k]["nom"]))
                    CG.portrait(clip, k, params)
            t.avancer(0.5, _("Image de départ du plan {n}…", n=i + 1))
            return CG.preparer_depart(clip, i, params, nouvelle=nouvelle)

        def fin(r, err):
            if not err:
                self.etat.setText(_("Image de départ prête : regardez-la, puis « Fabriquer le plan »."))
        self._lancer(travail, _("Clip : image de départ"), fin)
        return self.tache

    def pas_video(self):
        if not self.clip or self._en_calcul():
            return None
        i = CG.prochain(self.clip)
        if i is None:
            return None
        prix = CG.prix_plan(self.clip, i, self.params)
        if not self._oui(_("Fabriquer le plan"), _("Fabriquer ce plan pour environ {p} $, facturé sur votre compte ?", p=_d(prix))):
            return None
        clip, params = self.clip, self.params

        def travail(t):
            return CG.fabriquer_plan(clip, i, params, True, t.avancer, lambda: t.arret)

        def fin(r, err):
            if not err:
                self.table.selectRow(i)
                self._voir_plan(i)
                from . import clip_son
                dit = clip_son.verdict(clip["plans"][i])
                self.etat.setText(_("Plan fabriqué : regardez-le, puis « Garder » ou « Une autre prise ».") + (" " + dit if dit else ""))
            for row in range(self.table.rowCount()):
                self._etat_plan(row)
        self._lancer(travail, _("Clip : plan {n}", n=i + 1), fin)
        return self.tache

    def pas_garder(self):
        i = CG.prochain(self.clip) if self.clip else None
        if i is None:
            return
        CG.garder(self.clip, i)
        self.etat.setText(_("✓ Plan {n} gardé.", n=i + 1))
        self._maj()

    def pas_autre_prise(self):
        i = CG.prochain(self.clip) if self.clip else None
        if i is None:
            return
        CG.autre_prise(self.clip, i)
        self.apercu.arreter()
        self.apercu.hide()
        self._maj()
        self.pas_video()

    def _lire_tables(self):
        if not self.clip:
            return
        g = []
        for r in range(self.table_groupe.rowCount()):
            cb = self.table_groupe.cellWidget(r, 0)
            role = cb.currentData() if cb else "guitare"
            nom = (self.table_groupe.item(r, 1) or QTableWidgetItem("")).text().strip()
            desc = (self.table_groupe.item(r, 2) or QTableWidgetItem("")).text().strip()
            anc = self.clip["groupe"][r] if r < len(self.clip["groupe"]) else {}
            meme = anc.get("description") == desc and anc.get("role") == role
            img = anc.get("image", "") if meme else ""
            m = {"role": role, "nom": nom or CG.ROLES.get(role, role), "description": desc, "image": img}
            if anc.get("role") == role and anc.get("joue_en"):   # 1.4.205 : guitare acoustique ou électrique, d'après l'écoute
                m["joue_en"] = anc["joue_en"]
            if meme and anc.get("biblio"):                 # 1.1.12 : le lien vers la fiche de la bibliothèque est gardé
                m.update(biblio=anc["biblio"], genre=anc.get("genre", "musicien"))
            g.append(m)
        self.clip["groupe"] = g
        for r, p in enumerate(self.clip["plans"]):
            it = self.table.item(r, 2)
            if it and it.text().strip() and it.text().strip() != p["action"] and p.get("reprend") is None:
                p.update(action=it.text().strip(), action_en="", consigne="")
            ch = self.table.cellWidget(r, 3)
            if isinstance(ch, QCheckBox) and p.get("reprend") is None:
                p["chant"] = ch.isChecked()
        self.clip["lieu_texte"] = self.lieu_texte.text().strip() or self.clip.get("lieu_texte", "")

    def _afficher(self):
        from . import clip_son, instruments as INS
        c = self.clip
        an = c["analyse"]
        self.bande.poser(an["sections"], an["duree"])
        self.resume.setText(_("{b} battements par minute, {n} parties. {r}", b=int(an.get("bpm") or 0), n=len(an["sections"]),
                              r=an.get("resume", "")) + ((" " + _("Voix : {v}.", v=an["voix_fr"])) if an.get("voix_fr") else "") +
                            ((" " + _("On entend : {l}.", l=INS.resume(an["instruments"]))) if (an.get("instruments") or {}).get("presents")
                             else ""))
        if not self.lieu_texte.text():
            self.lieu_texte.setText(c.get("lieu_texte", ""))
        self.table_groupe.setRowCount(0)
        for m in c["groupe"]:
            self._ligne_membre(m)
        self.table.setRowCount(len(c["plans"]))
        for r, p in enumerate(c["plans"]):
            self.table.setItem(r, 0, _fixe(_tc(p["debut"])))
            self.table.setItem(r, 1, _fixe(CG.PARTIES.get(p["partie"], p["partie"])))
            it = QTableWidgetItem(p["action"])
            if p.get("reprend") is not None:
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                it.setForeground(QColor("#9aa4b2"))
                it.setToolTip(_("Reprend le plan {n}", n=p["reprend"] + 1))
            elif clip_son.entendu(p):
                it.setToolTip(_("On entend surtout : {l}", l=clip_son.entendu(p)))
            self.table.setItem(r, 2, it)
            duo = CG.est_duo(c) and c["analyse"].get("chante") and p.get("reprend") is None and \
                (p.get("voix") or any(x in p["qui"] for x in CG.CHANTEURS))
            if duo:                                      # 1.4.140 : duo : qui chante, deviné, corrigé d'un clic
                cb = QComboBox()
                noms = {m["role"]: m.get("nom") or CG.ROLES[m["role"]] for m in c["groupe"] if m["role"] in CG.CHANTEURS}
                for k in CG.CHANTEURS:
                    cb.addItem(_("{n} (lèvres)", n=noms.get(k, CG.ROLES[k])), k)
                cb.addItem(_("Les deux, plan large"), "les_deux")
                cb.addItem(_("Personne face caméra"), "")
                if p.get("voix") == "les_deux":
                    cur = "les_deux"
                elif p.get("chant"):
                    cur = p.get("voix") or next((x for x in CG.CHANTEURS if x in p["qui"]), "chant")
                else:
                    cur = ""
                cb.setCurrentIndex(max(0, cb.findData(cur)))
                cb.setToolTip(_("Deviné d'après la voix (grave ou aiguë, ou les deux) : corrigez si besoin. Les deux ensemble : "
                                "plan large, sans lèvres refaites"))
                cb.currentIndexChanged.connect(lambda _i, r=r, cb=cb: self.choisir_voix(r, cb.currentData()))
                self.table.setCellWidget(r, 3, cb)
            elif p.get("reprend") is None and c["analyse"].get("chante") and "chant" in p["qui"]:
                # 1.4.141 (Philippe, 14/12 23h42 : « quand tu le coches on ne peut pas savoir ») : la part chantée est dite
                part = CG.part_chantee(c, p["debut"], p["fin"])
                ch = QCheckBox(_("chanté {p} %", p=int(round(part * 100))) if part is not None else "")
                ch.setChecked(bool(p.get("chant")))
                ch.setToolTip(_("Lèvres calées sur la voix. Le pourcentage est la part du plan où l'on entend chanter : en dessous "
                                "de 60 %, la bouche bougerait sur un silence (déconseillé ; sous 30 %, les lèvres ne sont pas "
                                "refaites)."))
                if part is not None and part < CG.CHANTE_MINI:
                    ch.setStyleSheet("color:#e0a040")
                ch.toggled.connect(lambda _c: (self._lire_tables(), self._maj()))
                self.table.setCellWidget(r, 3, ch)
            else:
                self.table.removeCellWidget(r, 3)
                self.table.setItem(r, 3, _fixe(""))
            self._etat_plan(r)
        self.table.resizeColumnToContents(0)
        self.table.resizeRowsToContents()
        self.table.resizeColumnToContents(1)
        self._maj()

    def choisir_voix(self, r, voix):
        """1.4.140 : le chanteur d'un plan de duo, choisi à la main."""
        if not self.clip:
            return
        self._lire_tables()
        CG.regler_voix(self.clip, r, voix)
        it = self.table.item(r, 2)
        if it is not None:
            it.setText(self.clip["plans"][r]["action"])
        CG.enregistrer(self.clip)
        self._maj()

    def _etat_plan(self, r):
        f = CG.fichier_du_plan(self.clip, r)
        p = self.clip["plans"][r]
        t = "✓" if f and os.path.exists(f) else (_("reprend {n}", n=p["reprend"] + 1) if p.get("reprend") is not None else "")
        self.table.setItem(r, 4, _fixe(t))

    def _ligne_membre(self, m):
        r = self.table_groupe.rowCount()
        self.table_groupe.insertRow(r)
        cb = QComboBox()
        for k, lib in sorted(CG.ROLES.items(), key=lambda kv: CG._net(kv[1])):
            cb.addItem(lib, k)
        cb.setCurrentIndex(max(0, cb.findData(m["role"])))
        self.table_groupe.setCellWidget(r, 0, cb)
        self.table_groupe.setItem(r, 1, QTableWidgetItem(m.get("nom", "")))
        self.table_groupe.setItem(r, 2, QTableWidgetItem(m.get("description", "")))

    def _ajouter_membre(self):
        if not self.clip:
            return
        self._lire_tables()
        self.clip["groupe"].append({"role": "claviers", "nom": CG.ROLES["claviers"],
                                    "description": CG.LOOKS[len(self.clip["groupe"]) % len(CG.LOOKS)], "image": ""})
        self._ligne_membre(self.clip["groupe"][-1])
        self._maj()

    def _membre_biblio(self, plusieurs=False):
        """0.9.83 : un musicien (ou un personnage) de la bibliothèque rejoint le groupe, avec son image.
        1.3.11 (Philippe, 27/11) : plusieurs à la fois, et chacun prend la place du musicien proposé (pas encore à vous) qui
        joue le même instrument : plus besoin de retirer la liste proposée."""
        from . import bibliotheque_creations as B
        from .dialogues_bibliotheque_creations import choisir_entree
        if not self.clip:
            return
        choix = choisir_entree(self, self.params, ("musicien", "personnage", "groupe"), _("Mes musiciens"), plusieurs=plusieurs,
                               vide=_("Aucun musicien gardé dans votre bibliothèque. Fabrique IA › « Ma bibliothèque de "
                                      "créations… » › « Nouveau… » › Musicien (ou Personnage), avec ses photos ; ou « ☆ Garder » "
                                      "sur un musicien de ce tableau."))
        choix = choix if plusieurs else ([choix] if choix else [])
        if not choix:
            return
        self._lire_tables()
        import re
        nouveaux = []
        for e in choix:
            if e["genre"] == "groupe":
                nouveaux += [{"role": m.get("role") if m.get("role") in CG.ROLES else
                              (CG._roles_depuis_texte(m.get("role", "") + " " + m.get("description", "")) or ["claviers"])[0],
                              "nom": m.get("nom", ""), "description": m.get("description", ""), "image": m.get("image", ""),
                              "biblio": m.get("biblio"), "genre": m.get("genre", "musicien")} for m in B.membres(self.params, e)]
                continue
            d = e.get("donnees") or {}
            texte = d.get("instrument", "") + " " + e.get("description", "")
            roles = (["chant"] if re.search(r"chant|voix|vocal|sing", d.get("instrument", ""), re.I) else []) or \
                CG._roles_depuis_texte(texte) or ["claviers"]
            nouveaux.append({"role": roles[0], "nom": e["nom"], "description": e.get("description", ""),
                             "image": (e.get("fichiers") or {}).get("planche") or B.apercu(e), "biblio": e["id"], "genre": e["genre"]})
        for m in nouveaux:
            if any(x.get("biblio") and x.get("biblio") == m.get("biblio") for x in self.clip["groupe"]):
                continue                                # déjà dans le groupe
            k = next((j for j, x in enumerate(self.clip["groupe"]) if x["role"] == m["role"] and not x.get("biblio")), None)
            if k is None:
                self.clip["groupe"].append(m)
            else:
                self.clip["groupe"][k] = m              # remplace le musicien proposé du même instrument
        self.table_groupe.setRowCount(0)
        for m in self.clip["groupe"]:
            self._ligne_membre(m)
        self._maj()

    def _groupe_biblio(self, e=None):
        """1.1.12 : un groupe de la bibliothèque remplace les musiciens du clip (question si le groupe actuel a été changé).
        1.2.1 : `e` donné = le groupe choisi dans la Fabrique musique, repris sans question."""
        from . import bibliotheque_creations as B
        from .dialogues_bibliotheque_creations import choisir_entree
        if not self.clip:
            return
        demande = e is None
        if demande:
            e = choisir_entree(self, self.params, ("groupe",), _("Prendre un groupe"), vide=_(
                "Aucun groupe n'est encore gardé dans votre bibliothèque (un morceau, un style ou une voix gardés ne sont pas un "
                "groupe). Mettez vos musiciens dans le tableau avec « Mes musiciens… », puis « ☆ Garder ce groupe… » : il "
                "reviendra d'un clic dans chaque clip."))
        if e is None:
            return
        self._lire_tables()
        if demande and any(m.get("biblio") or m.get("image") for m in self.clip["groupe"]) and getattr(self, "_test_biblio", None) is None:
            from PySide6.QtWidgets import QMessageBox
            if QMessageBox.question(self, _("Prendre un groupe"), _("Les musiciens actuels seront remplacés par ceux de « {n} ». "
                                    "Continuer ?", n=e["nom"])) != QMessageBox.Yes:
                return
        nouveaux = []
        for m in B.membres(self.params, e):
            role = m.get("role") if m.get("role") in CG.ROLES else (CG._roles_depuis_texte(m.get("role", "") + " " +
                                                                                          m.get("description", "")) or ["claviers"])[0]
            nouveaux.append({"role": role, "nom": m.get("nom", ""), "description": m.get("description", ""),
                             "image": m.get("image", ""), "biblio": m.get("biblio"), "genre": m.get("genre", "musicien")})
        if not nouveaux:
            return
        self.clip["groupe"] = nouveaux
        self.clip["groupe_biblio"] = e["id"]
        if (e.get("donnees") or {}).get("voix"):
            self.clip["voix_chant"] = dict(e["donnees"]["voix"])
            self.voix_chant_info.setText(self.clip["voix_chant"].get("nom", ""))
        self.table_groupe.setRowCount(0)
        for m in nouveaux:
            self._ligne_membre(m)
        self._maj()

    def _garder_groupe(self):
        from PySide6.QtWidgets import QInputDialog, QLineEdit, QMessageBox
        from . import bibliotheque_creations as B
        if not self.clip or not self.clip["groupe"]:
            return
        self._lire_tables()
        anc = B.lire(self.params, "groupe", self.clip.get("groupe_biblio") or "") if self.clip.get("groupe_biblio") else None
        essai = getattr(self, "_test_precision", None)
        if essai is not None:
            nom, ok = essai or (anc or {}).get("nom") or _("Mon groupe"), True
        else:
            nom, ok = QInputDialog.getText(self, _("Garder ce groupe"), _("Nom du groupe :"), QLineEdit.Normal,
                                           (anc or {}).get("nom") or _("Mon groupe"))
        if not ok or not (nom or "").strip():
            return
        if not self.clip.get("voix_chant"):              # 1.3.13 : la voix de même nom de la bibliothèque, d'office
            from . import voix_familles as VF
            meme = next((v for v in VF.mes_voix(self.params) if VF._net(v["nom"]) == VF._net(nom)), None)
            if meme:
                c = VF.choix(meme)
                self.clip["voix_chant"] = {k: c.get(k) for k in ("nom", "entree", "variante", "catalogue") if c.get(k)}
            elif essai is None and QMessageBox.question(
                    self, _("Garder ce groupe"),
                    _("Aucune voix « {n} » dans votre bibliothèque. Choisir maintenant la voix du chant du groupe (elle servira "
                      "à la Fabrique musique pour ses prochains morceaux) ?", n=nom.strip())) == QMessageBox.Yes:
                self._voix_chant()
        try:
            e = B.garder_groupe(self.params, nom.strip(), self.clip["groupe"], (anc or {}).get("id"),
                                (self.clip.get("style") or {}).get("nom", "") if isinstance(self.clip.get("style"), dict) else "",
                                self.clip.get("voix_chant"))
        except (ValueError, OSError) as err:
            from .taches import texte_erreur
            QMessageBox.warning(self, _("Garder ce groupe"), texte_erreur(err))
            return
        self.clip["groupe_biblio"] = e["id"]
        for m, x in zip(self.clip["groupe"], e["donnees"]["membres"]):
            m.update(biblio=x["biblio"], genre=x["genre"])
        self.etat.setText(_("✓ Groupe « {n} » gardé dans votre bibliothèque.", n=e["nom"]) +
                          ((" " + _("Voix du chant : {v}.", v=self.clip["voix_chant"].get("nom", "")))
                           if self.clip.get("voix_chant") else ""))

    def _voix_chant(self):
        from .dialogues_mes_voix import choisir_voix
        if not self.clip:
            return None
        c = choisir_voix(self, self.params)
        if c:
            self.clip["voix_chant"] = {k: c.get(k) for k in ("nom", "entree", "variante", "catalogue") if c.get(k)}
            self.voix_chant_info.setText(c["nom"])
        return c

    def _garder_membre(self):
        from .dialogues_bibliotheque_creations import garder_rapide
        r = self.table_groupe.currentRow()
        if not self.clip or not (0 <= r < len(self.clip["groupe"])):
            return
        self._lire_tables()
        m = self.clip["groupe"][r]
        fichiers = {"image1": m["image"]} if m.get("image") and os.path.exists(m["image"]) else None
        garder_rapide(self, self.params, "musicien", m.get("nom") or CG.ROLES.get(m["role"], ""), m.get("description", ""), fichiers,
                      {"instrument": CG.ROLES.get(m["role"], m["role"])})

    def _retirer_membre(self):
        r = self.table_groupe.currentRow()
        if self.clip and 0 <= r < len(self.clip["groupe"]):
            self._lire_tables()
            del self.clip["groupe"][r]
            self.table_groupe.removeRow(r)
            self._maj()

    def _scene_changee(self, *_a):
        if not self.clip:
            self._maj()
            return
        self._lire_tables()
        self.clip.update(lieu=self.lieu.currentData(), anime=self.anime.isChecked(), format=self.format.currentData())
        for g in self.clip["groupe"]:
            g["image"] = ""                    # le rendu change : portraits à refaire
        self.redecouper()

    def redecouper(self, *_a):
        if not self.clip:
            return
        if any(p.get("fichier") for p in self.clip["plans"]) and QMessageBox.question(
                self, _("Refaire le découpage"), _("Des plans sont déjà fabriqués : les oublier et refaire le découpage ?")) != QMessageBox.Yes:
            return
        self._lire_tables()
        self.clip["reutiliser"] = self.reutiliser.isChecked()
        self.clip["plans"] = CG.decouper(self.clip)
        self._afficher()

    # ------------------------------------------------------------------ calculs
    def _lancer(self, travail, titre, fin):
        self.tache = Tache(travail, titre)
        self.tache.lier(self)
        from .widgets import suivre_en_fond
        suivre_en_fond(self, self.tache, titre)
        self.tache.progression.connect(lambda f, t: (self.barre.setValue(int(f * 1000)), t and self.etat.setText(t)), Qt.QueuedConnection)
        self.tache.fini.connect(lambda r, e: self._fin(r, e, fin), Qt.QueuedConnection)
        self.barre.setValue(0)
        self.barre.show()
        self.b_arreter.show()
        self._maj()
        self.tache.start()

    def _fin(self, r, err, fin):
        self.barre.hide()
        self.b_arreter.hide()
        if err:
            self.etat.setText(_("Arrêté.") if isinstance(err, InterruptedError) else _("✕ {e}", e=texte_erreur(err)[:400]))
        fin(r, err)
        self._maj()

    def ecouter(self):
        if self._en_calcul() or not self.chemin:
            return
        chemin, params, separer = self.chemin, self.params, self.separer.isChecked()
        instruments = self.instruments.isChecked() and self.instruments.isEnabled()

        def fin(an, err):
            if err:
                return
            self.clip = CG.nouveau(chemin, an, self.fiche, self.lieu.currentData(), self.anime.isChecked(), self.format.currentData())
            if self.lieu_texte.text().strip():
                self.clip["lieu_texte"] = self.lieu_texte.text().strip()
            self.clip["reutiliser"] = self.reutiliser.isChecked()
            self.clip["plans"] = CG.decouper(self.clip)
            self._noter_dossier()
            self._afficher()
            gid = (self.fiche or {}).get("groupe", {}).get("id") or self._prefs_groupe
            if gid:                                    # 1.2.1 : le groupe choisi dans la Fabrique joue le clip
                from . import bibliotheque_creations as B
                g = B.lire(self.params, "groupe", gid)
                if g:
                    self._groupe_biblio(g)
            self.etat.setText(_("✓ Morceau écouté : relisez le groupe et les plans, puis fabriquez."))
        self._lancer(lambda t: CG.analyser(chemin, params, separer, t.avancer, lambda: t.arret, instruments=instruments), _("Clip : écoute du morceau"), fin)

    def _etat_instruments(self):
        from . import instruments as INS
        manque = INS.manque()
        self.instruments.setEnabled(not manque)
        lent = INS.lent()
        self.instruments.setChecked(not manque and not lent)
        self.instruments.setToolTip(" ".join(x for x in (lent, INS.AVERTISSEMENT) if x))
        self.b_instruments.setVisible(bool(manque))

    def _installer_instruments(self):
        from . import instruments as INS, labo_local as LL
        from .telechargements import installer_modele
        installer_modele(self, self.ed, LL.MODELES[INS.GENRE], self._etat_instruments, self.resume)

    def reprendre(self, e):
        """1.2.1 : le clip tel qu'il était (groupe, plans, plans déjà fabriqués)."""
        if e.get("clip"):
            self.clip = e["clip"]
            for w in (self.lieu, self.anime, self.lieu_texte, self.format):
                w.blockSignals(True)
            self.lieu.setCurrentIndex(max(0, self.lieu.findData(self.clip.get("lieu"))))
            self.anime.setChecked(bool(self.clip.get("anime")))
            self.lieu_texte.setText(self.clip.get("lieu_texte", ""))
            for w in (self.lieu, self.anime, self.lieu_texte, self.format):
                w.blockSignals(False)
            self._afficher()
            if self.clip.get("voix_chant"):
                self.voix_chant_info.setText(self.clip["voix_chant"].get("nom", ""))
            self.etat.setText(_("Clip repris là où vous en étiez ; les plans déjà fabriqués sont gardés."))
        self._maj()

    def _noter_dossier(self):
        CG.enregistrer(self.clip)
        m = self.ed.projet.media(self.clip_son["media"]) if self.clip_son else None
        if m is not None:
            m["clip_groupe"] = CG.dossier(self.clip)

    def idees(self):
        if not self.clip or self._en_calcul():
            return
        self._lire_tables()
        from .dialogues_musique_ia import _avec_moteur
        niveau = self.niveau.currentData()
        clip, params = self.clip, self.params

        def fin(n, err):
            if not err:
                self._afficher()
                self.etat.setText(_("✓ {n} plans réécrits par l'IA : modifiez ce qui ne vous plaît pas.", n=n))
        self._lancer(lambda t: _avec_moteur(niveau, lambda: CG.idees_ia(clip, params, "locale" if niveau == "locale" else "cloud")),
                     _("Clip : idées de plans"), fin)

    def fabriquer(self):
        if not self.clip or self._en_calcul() or not self.accord.isChecked():
            return
        self._lire_tables()
        avec = self.images.isChecked()
        v, l, im, total = CG.prix_detail(self.clip, self.params, avec)
        a_faire = CG.a_fabriquer(self.clip)
        if QMessageBox.question(self, _("Fabriquer les plans"),
                                _("Fabriquer {n} plans pour environ {p} $ (vidéo {v} $, lèvres {l} $, images {i} $), facturés sur vos "
                                  "comptes ? Vous pourrez fermer la fenêtre : la barre du bas suit.", n=len(a_faire), p=_d(total),
                                  v=_d(v), l=_d(l), i=_d(im))) != QMessageBox.Yes:
            return
        clip, params = self.clip, self.params
        self._noter_dossier()

        def travail(t):
            n = len(a_faire) + (len(clip["groupe"]) if avec else 0)
            k = 0
            if avec:
                for j, g in enumerate(clip["groupe"]):
                    if not (g.get("image") and os.path.exists(g["image"])):
                        t.avancer(k / n, _("Portrait : {m}", m=g["nom"]))
                        CG.portrait(clip, j, params)
                    k += 1
                    if t.arret:
                        raise InterruptedError()
            faits, erreurs = 0, []
            for i in a_faire:
                if t.arret:
                    raise InterruptedError()
                try:
                    CG.fabriquer_plan(clip, i, params, avec, lambda f, x="", k=k: t.avancer((k + f) / n, x), lambda: t.arret)
                    faits += 1
                except InterruptedError:
                    raise
                except Exception as e:     # noqa: BLE001 : un plan raté n'arrête pas les autres
                    erreurs.append((i, texte_erreur(e)))
                k += 1
            CG.enregistrer(clip)
            return faits, erreurs

        def fin(r, err):
            for row in range(self.table.rowCount()):
                self._etat_plan(row)
            if err:
                return
            faits, erreurs = r
            msg = _("✓ {n} plans fabriqués. Cliquez une ligne pour regarder, puis « Poser le clip sous la chanson ».", n=faits)
            if erreurs:
                msg += " " + _("{n} plans ratés (relancez « Fabriquer » pour eux seuls) : {e}", n=len(erreurs), e=erreurs[0][1][:200])
            self.etat.setText(msg)
        self._lancer(travail, _("Clip : fabrication des plans"), fin)

    def _voir_plan(self, r):
        if not self.clip or not 0 <= r < len(self.clip["plans"]):
            return
        f = CG.fichier_du_plan(self.clip, r)
        try:                                            # 1.4.139 : le plan avec son passage de la chanson (lèvres)
            f = CG.apercu_avec_chanson(self.clip, r) or f
        except Exception:      # noqa: BLE001 : sans FFmpeg, le plan seul
            pass
        if f and os.path.exists(f):
            self.apercu.show()
            self.apercu.charger(f, video=True)
            from . import clip_son
            dit = clip_son.verdict(self.clip["plans"][r])
            if dit and not self._en_calcul():
                self.etat.setText(_("Plan {n} : {v}", n=r + 1, v=dit))
            self.apercu.fondu_e.hide()
            self.apercu.fondu_s.hide()
        else:
            self.apercu.arreter()
            self.apercu.hide()

    def _choisir_moteur_levres(self, duree):
        """1.4.142 : quel moteur de lèvres dans le cloud, avec le prix pour ce plan ; gardé pour tout le clip (et repris par
        « Fabriquer »). Renvoie False si l'on annule."""
        from . import levres as LV
        noms = []
        for k in LV.CLOUD_VIDEO:
            m = LV.moteur_ia(k)
            noms.append(_("{n} : environ {p} $ — {e}", n=m["nom"], p=f"{LV.prix(k, duree):.2f}", e=m["explication"]))
        actuel = LV.CLOUD_VIDEO.index(CG.moteur_levres(self.clip))
        if getattr(self, "_test_moteur_levres", None):
            self.clip["levres_moteur"] = self._test_moteur_levres
            return True
        choix, ok = QInputDialog.getItem(self, _("Lèvres par le cloud"),
                                         _("Quel moteur ? Les plus fins rendent mieux la bouche et les dents, mais coûtent "
                                           "plus. Le choix est gardé pour tout le clip."), noms, actuel, False)
        if not ok:
            return False
        self.clip["levres_moteur"] = LV.CLOUD_VIDEO[noms.index(choix)]
        CG.enregistrer(self.clip)
        self._maj()
        return True

    def refaire_levres(self, cloud=False):
        """1.3.12 : nouvelles lèvres pour le plan choisi (qui chante), sans refaire sa vidéo."""
        r = self.table.currentRow()
        if not self.clip or self._en_calcul() or not 0 <= r < len(self.clip["plans"]):
            return
        pl = self.clip["plans"][r]
        if not pl.get("chant"):
            self.etat.setText(_("Ce plan ne chante pas : cochez « Chant » sur sa ligne (un plan moyen, de face)."))
            return
        from . import levres as LV
        if cloud or CG.ou_levres(self.params, pl) == "cloud":
            if not LV.clef(self.params):
                self.etat.setText(_("Pas de clef fal.ai : « Mes clefs IA »."))
                return
            d = int(pl["fin"] - pl["debut"]) + 1
            if cloud and not self._choisir_moteur_levres(d):
                return
            m = CG.moteur_levres(self.clip)
            prix = LV.prix(m, d)
            if not getattr(self, "_test_oui", False) and QMessageBox.question(
                    self, _("Lèvres par le cloud"), _("Refaire les lèvres du plan {i} avec {m} : environ {p} $, facturés sur "
                                                      "votre compte fal.ai. Continuer ?", i=r + 1, m=LV.moteur_ia(m)["nom"],
                                                      p=f"{prix:.2f}")) != QMessageBox.Yes:
                return
        clip, params = self.clip, self.params

        def fin(res, e):
            if res and not e:
                self.etat.setText(_("✓ Lèvres refaites pour le plan {i}.", i=r + 1))
                self._voir_plan(r)
        self._lancer(lambda t: CG.refaire_levres(clip, r, params, cloud, lambda f, x: t.avancer(f, x), lambda: t.arret),
                     _("Lèvres du plan {i}", i=r + 1), fin)

    def comparer_levres(self):
        r = self.table.currentRow()
        if not self.clip or self._en_calcul() or not 0 <= r < len(self.clip["plans"]):
            return
        pl = self.clip["plans"][r]
        if not pl.get("chant"):
            self.etat.setText(_("Ce plan ne chante pas : cochez « Chant » sur sa ligne (un plan moyen, de face)."))
            return
        from . import levres as LV
        if not LV.clef(self.params):
            self.etat.setText(_("Pas de clef fal.ai : « Mes clefs IA »."))
            return
        d = int(math.ceil(min(CG.COMPARER_S, pl["fin"] - pl["debut"])))
        if not self._choisir_moteur_levres(d):
            return
        m = CG.moteur_levres(self.clip)
        if not getattr(self, "_test_oui", False) and QMessageBox.question(
                self, _("Comparer les lèvres"), _("Essai de {s} s avec {m} : environ {p} $, facturés sur votre compte fal.ai. "
                                                  "Continuer ?", s=d, m=LV.moteur_ia(m)["nom"], p=f"{LV.prix(m, d):.2f}")) \
                != QMessageBox.Yes:
            return
        clip, params = self.clip, self.params

        def fin(res, e):
            if res and not e:
                self.apercu.show()
                self.apercu.charger(res[1], video=True)
                self.b_garder_cloud.show()
                self._essai_ligne = r
                self.etat.setText(_("Comparaison du plan {i} : à gauche ce poste, à droite {m}. Si la droite est mieux : "
                                    "« Garder la version du cloud ».", i=r + 1, m=LV.moteur_ia(m)["nom"]))
        self._lancer(lambda t: CG.comparer_levres(clip, r, params, lambda f, x: t.avancer(f, x), lambda: t.arret),
                     _("Comparaison des lèvres du plan {i}", i=r + 1), fin)

    def comparer_muse(self, seedance=False):
        """Le plan refait en suivant la chanson, par Muse Video 2 ou (1.4.205) Seedance 2.6, à côté de la version actuelle."""
        from . import clip_son, generateurs_video as GV
        r = self.table.currentRow()
        if not self.clip or self._en_calcul() or not 0 <= r < len(self.clip["plans"]):
            return
        pl = self.clip["plans"][r]
        if seedance and not (GV.clef(self.params, "fal") and clip_son.possible(pl)):
            self.etat.setText(_("Seedance refait un plan de 30 s au plus, avec une clef fal.ai (Préférences › IA › Connecter une IA)."))
            return
        if not seedance and not CG.chant_par_muse(self.clip, r, self.params):
            self.etat.setText(_("Muse fait chanter un plan « Chant » de 30 s au plus où l'on chante, avec la voix séparée de la "
                                "chanson et une clef fal.ai."))
            return
        if not (pl.get("fichier") and os.path.exists(pl["fichier"])):
            self.etat.setText(_("Fabriquez d'abord ce plan : la comparaison se fait avec sa version actuelle."))
            return
        if pl.get("reprend") is not None:
            self.etat.setText(_("Ce plan reprend le plan {n} : choisissez le plan {n}.", n=pl["reprend"] + 1))
            return
        nom = "Seedance" if seedance else "Muse"
        p = GV.prix(clip_son.modele_essai(self.params), clip_son.duree_payee(pl)) if seedance else CG.prix_muse(self.clip, r, self.params)
        if not getattr(self, "_test_oui", False) and QMessageBox.question(
                self, _("Comparer"), _("Le plan {i} refait par {m} en suivant le passage exact de la chanson : environ {p} $, facturés sur votre "
                                       "compte fal.ai. Puis côte à côte avec la version actuelle. Continuer ?", i=r + 1, m=nom, p=f"{p:.2f}")) \
                != QMessageBox.Yes:
            return
        clip, params = self.clip, self.params

        def fin(res, e):
            if res and not e:
                self.apercu.show()
                self.apercu.charger(res[1], video=True)
                self.b_garder_muse.setText(_("Garder la version {m}", m=nom))
                self.b_garder_muse.show()
                self._essai_muse = r
                self.etat.setText(_("Comparaison du plan {i} : à gauche la version actuelle, à droite {m}. Si la droite est mieux : « Garder "
                                    "la version {m} ».", i=r + 1, m=nom) + (" " + clip_son.verdict(clip["plans"][r]) if seedance else ""))
        self._lancer(lambda t: CG.comparer_muse(clip, r, params, lambda f, x="": t.avancer(f, x), lambda: t.arret, seedance=seedance),
                     _("{m} suit la chanson, plan {i}", m=nom, i=r + 1), fin)

    def garder_muse(self):
        r = getattr(self, "_essai_muse", None)
        if not self.clip or r is None or self._en_calcul():
            return
        try:
            CG.garder_muse(self.clip, r)
        except ValueError as e:
            self.etat.setText(str(e))
            return
        self.b_garder_muse.hide()
        nom = (self.clip["plans"][r].get("essai_muse") or {}).get("moteur") or "Muse"
        self.etat.setText(_("✓ Plan {i} : version {m} gardée ; l'ancienne reste dans les prises.", i=r + 1, m=nom))
        self._voir_plan(r)

    def garder_levres_cloud(self):
        r = getattr(self, "_essai_ligne", None)
        if not self.clip or r is None or self._en_calcul():
            return
        from . import levres as LV
        pl = self.clip["plans"][r]
        e = pl.get("essai_cloud") or {}
        if e.get("duree", 0) < (pl["fin"] - pl["debut"]) - 0.25:
            m = e.get("moteur") or CG.moteur_levres(self.clip)
            d = int(pl["fin"] - pl["debut"]) + 1
            if not getattr(self, "_test_oui", False) and QMessageBox.question(
                    self, _("Lèvres par le cloud"), _("L'essai ne couvrait qu'une partie du plan : refaire tout le plan {i} avec "
                                                      "{m}, environ {p} $. Continuer ?", i=r + 1, m=LV.moteur_ia(m)["nom"],
                                                      p=f"{LV.prix(m, d):.2f}")) != QMessageBox.Yes:
                return
        clip, params = self.clip, self.params

        def fin(res, e):
            if res and not e:
                self.b_garder_cloud.hide()
                self.etat.setText(_("✓ Plan {i} : lèvres du cloud gardées.", i=r + 1))
                self._voir_plan(r)
        self._lancer(lambda t: CG.garder_levres_cloud(clip, r, params, lambda f, x: t.avancer(f, x), lambda: t.arret),
                     _("Lèvres du plan {i}", i=r + 1), fin)

    def poser(self):
        """1.3.12 : les plans sont d'abord remis au format du projet (lecture fluide), puis posés."""
        if not self.clip or self._en_calcul():
            return
        self.apercu.arreter()
        self._lire_tables()
        clip, taille, cadence = self.clip, self.ed.projet.taille, getattr(self.ed.projet, "cadence", 25) or 25

        def fin(r, e):
            if not e:
                self._poser()
        self._lancer(lambda t: CG.preparer_pose(clip, taille, cadence, lambda f, x: t.avancer(f, x), lambda: t.arret),
                     _("Préparation des plans pour la timeline"), fin)

    def _poser(self):
        if not self.clip:
            return
        ed, p = self.ed, self.ed.projet
        self.apercu.arreter()
        p.marquer()
        if self.clip_son and p.clip(self.clip_son["id"]) is not None:
            c = p.clip(self.clip_son["id"])
            t0 = c["debut"] - c["src_debut"]
            fen = (c["src_debut"], c["src_fin"])
        else:
            from . import moteur
            t0 = ed.timeline.position
            m = p.ajouter_media(self.chemin, moteur.sonder(self.chemin))
            c = p.ajouter_clip(m["id"], p.pistes_audio()[0], t0)
            self.clip_son = c
            fen = None
        n = CG.monter(p, self.clip, t0, fen)
        ed.rafraichir()
        self.etat.setText(_("✓ {n} plans posés sous la chanson, chaque coupe sur une mesure. Edition › Annuler pour revenir.", n=n))

    def exporter(self, sortie=None):
        """1.3.11 : le clip en un fichier à part, avec la chanson (la vidéo et la musique ensemble)."""
        from .widgets import enregistrer_fichier
        if not self.clip or self._en_calcul():
            return
        self._lire_tables()
        chanson = self.clip.get("chemin") or self.chemin
        if not chanson or not os.path.exists(chanson):
            self.etat.setText(_("✕ La chanson n'est plus là : {c}", c=chanson or "?"))
            return
        if sortie is None:
            sortie = getattr(self, "_test_sortie", None) or enregistrer_fichier(
                self, _("Enregistrer le clip avec la chanson"),
                os.path.splitext(os.path.basename(chanson))[0] + "_clip.mp4", "MP4 (*.mp4)", "videos", self.params)
        if not sortie:
            return
        if not sortie.lower().endswith(".mp4"):
            sortie += ".mp4"
        clip = copy.deepcopy(self.clip)

        def fin(r, e):
            if r and not e:
                self.etat.setText(_("✓ Clip enregistré avec la chanson : {f}", f=r))
        self._lancer(lambda t: CG.exporter(clip, chanson, sortie, lambda x: t.avancer(x, _("Enregistrement du clip"))),
                     _("Enregistrement du clip avec la chanson"), fin)

    def closeEvent(self, ev):
        from .widgets import garder_calcul
        self.apercu.arreter()
        if garder_calcul(self, self._en_calcul()):
            ev.ignore()
            return
        if self.clip:
            self._lire_tables()
            CG.enregistrer(self.clip)
        super().closeEvent(ev)

    def done(self, r):
        from .widgets import garder_calcul
        if garder_calcul(self, self._en_calcul()):
            return
        super().done(r)


def _d(x):
    return f"{x:.2f}".replace(".", ",")


def _fixe(t):
    it = QTableWidgetItem(t)
    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
    return it
