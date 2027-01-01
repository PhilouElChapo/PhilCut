"""Fenêtre « Brouillon 3D » (1.4.88) : on regarde le brouillon gris rendu par Blender, on le corrige en clair (« les ailes
s'écartent plus », « la caméra reste fixe »), puis on le valide : le modèle vidéo (Kling, Grok) le rendra réel. Le brouillon
est gratuit ; rien n'est payé dans cette fenêtre, sauf la correction par l'IA de texte (quelques centimes)."""
import os
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDoubleSpinBox, QCheckBox, QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QProgressBar, QPushButton, QVBoxLayout, QWidget)

from . import decor_reel as DR
from .langue import _
from .widgets import choisir_clair
from .taches import Tache, texte_erreur


class DialogueBrouillon3D(QDialog):
    def __init__(self, parent, params, brouillon, description, modele=None, duree=None, dossier=None):
        super().__init__(parent)
        self.setWindowTitle(_("Brouillon 3D : la caméra et les gestes"))
        self.params, self.brouillon, self.dossier, self.tache = params, brouillon, dossier or os.path.dirname(brouillon["video"]), None
        self._n = 0
        v = QVBoxLayout(self)
        aide = QLabel(_("Ce brouillon gris fixe seulement la caméra, le cadrage et les mouvements, seconde par seconde. Le modèle "
                        "vidéo ({m}) le suivra, avec l'aspect de vos dessins. Regardez-le ; s'il faut changer quelque chose, "
                        "écrivez-le en clair puis « Corriger » (gratuit à rendre, quelques centimes pour l'IA).",
                        m=(modele or {}).get("nom", "?")))
        aide.setWordWrap(True)
        v.addWidget(aide)
        from .dialogues_creatif import ApercuCreation
        self.apercu = ApercuCreation(self)
        v.addWidget(self.apercu, 1)
        self.l_avis = QLabel("")                         # 1.4.190 : ce qui n'a pas marché (pièces 3D…) se lit ici, avant de payer
        self.l_avis.setWordWrap(True)
        self.l_avis.setStyleSheet("color:#e0a030")
        self.l_avis.hide()
        v.addWidget(self.l_avis)
        self._dire_oublies()
        v.addWidget(QLabel(_("Le plan, tel que l'IA l'a compris")))
        from .consigne_bilingue import ConsigneBilingue           # 1.4.196 (Philippe, 25/12 : « devrait aussi être traduit »)
        place = self.screen().availableGeometry().height() if self.screen() else 768      # 1.4.249 : les cases grandissent si l'écran a la place
        self.texte = ConsigneBilingue(58, maxi=max(58, min(200, 58 + (place - 900) // 2)))
        self.texte.setPlainText(description)
        v.addWidget(self.texte)
        self.z_images = QWidget()                              # 1.4.228 : ce qui part avec le brouillon, à corriger avant de payer
        self.v_images = QVBoxLayout(self.z_images)
        self.v_images.setContentsMargins(0, 0, 0, 0)
        self.z_images.hide()
        v.addWidget(self.z_images)
        h = QHBoxLayout()
        self.remarque = QLineEdit()
        self.remarque.setPlaceholderText(_("ex. : les ailes s'écartent davantage ; la caméra tourne plus lentement"))
        self.remarque.returnPressed.connect(self.corriger)
        h.addWidget(self.remarque, 1)
        self.b_corriger = QPushButton(_("Corriger"))
        self.b_corriger.clicked.connect(self.corriger)
        h.addWidget(self.b_corriger)
        v.addLayout(h)
        # 1.4.169 (Philippe, 21/12) : l'IA regarde le brouillon rendu et le corrige, 3 tours au plus ; œuf ou pantin par personne
        from . import brouillon3d as B3
        # 1.4.190 (Philippe, 23/12 : « ces touches-là auraient servi à quoi ? je ne vois pas trop l'intérêt ») : repliées, chacune avec sa
        # phrase ; elles ne servent que si le brouillon ne va pas
        self.b_outils = QPushButton("")
        self.b_outils.setCheckable(True)
        self.b_outils.setStyleSheet("text-align:left;padding:5px 10px")
        v.addWidget(self.b_outils)
        self.zone_outils = QWidget()
        go = QGridLayout(self.zone_outils)
        go.setContentsMargins(12, 0, 0, 0)
        v.addWidget(self.zone_outils)

        def deplier(on):
            self.zone_outils.setVisible(on)
            self.b_outils.setText(("▾ " if on else "▸ ") + _("Le brouillon ne va pas ? Outils facultatifs"))
        self.b_outils.toggled.connect(deplier)
        deplier(False)
        self.b_relire = QPushButton(_("🔍 Faire relire par l'IA (3 tours au plus, environ {p} $ en tout)",
                                      p=f"{B3.cout_relecture(params):.2f}".replace(".", ",")))
        self.b_relire.setToolTip(_("L'IA regarde quatre images du brouillon, dit ce qui ne va pas (sujet hors cadre, personne qui "
                                   "flotte, mauvaise place, tailles fausses), corrige la scène, et Blender le refait (gratuit). "
                                   "Elle s'arrête dès qu'elle ne voit plus de défaut."))
        self.b_relire.clicked.connect(self.relire)
        self.b_planche = QPushButton(_("🖼 Planche d'avis (6 images)"))
        self.b_planche.setToolTip(_("Six images datées du brouillon : vous cochez celles qui ne vont pas et écrivez un mot ; "
                                    "l'IA corrige d'après vos remarques (quelques centimes), Blender refait le brouillon (gratuit)."))
        self.b_planche.clicked.connect(self.planche)
        self.b_decor = QPushButton(_("🏞 Décor réel (Nano Banana 3, environ {p} $)", p=f"{DR.PRIX['1K']:.2f}".replace(".", ",")))
        self.b_decor.setToolTip(_("Blender rend le brouillon sans personnes ; l'IA en fait un vrai décor qui garde les formes et le "
                                  "cadrage ; vous le validez ; il part ensuite en première référence du plan. Rien ne part sans "
                                  "votre clic."))
        self.b_decor.clicked.connect(lambda: self.decor())
        self.b_consigne = QPushButton(_("📝 Consigne vidéo, seconde par seconde"))
        self.b_consigne.setToolTip(_("L'IA décrit le plan seconde par seconde d'après le brouillon (environ 0,01 $) ; vous la relisez "
                                     "et la corrigez avant de fabriquer."))
        self.b_consigne.clicked.connect(self.consigne)
        self.l_decor = None
        for n, (b, phrase) in enumerate((
                (self.b_planche, _("Vous montrez ce qui ne va pas, image par image ; l'IA corrige.")),
                (self.b_relire, _("L'IA cherche elle-même les défauts et les corrige.")),
                (self.b_decor, _("Un vrai lieu à la place du décor en volumes.")),
                (self.b_consigne, _("Lire et changer le texte exact envoyé à l'IA vidéo.")))):
            lb = QLabel(phrase)
            lb.setWordWrap(True)
            go.addWidget(b, n, 0)
            go.addWidget(lb, n, 1)
            if b is self.b_decor:
                self.l_decor = lb
        go.setColumnStretch(1, 1)
        ht = QHBoxLayout()                              # 1.4.188 : la vitesse et la face, sans IA
        ht.addWidget(QLabel(_("Durée du plan")))
        self.duree = QDoubleSpinBox()
        self.duree.setRange(2.0, 15.0)
        self.duree.setSingleStep(1.0)
        self.duree.setDecimals(1)
        self.duree.setSuffix(" s")
        ht.addWidget(self.duree)
        self.b_duree = QPushButton(_("🐢 Refaire à cette vitesse (gratuit)"))
        self.b_duree.setToolTip(_("Plus long = plus lent : tout le mouvement est étiré, rien d'autre ne change"))
        self.b_duree.clicked.connect(self.appliquer_duree)
        ht.addWidget(self.b_duree)
        self.b_tourner = QPushButton(_("↻ Tourner l'objet d'un quart de tour (gratuit)"))
        self.b_tourner.clicked.connect(self.tourner)
        ht.addStretch(1)
        v.addLayout(ht)
        hq = QHBoxLayout()
        hq.addWidget(self.b_tourner)
        hq.addStretch(1)
        v.addLayout(hq)
        self.zone_avis = QHBoxLayout()
        v.addLayout(self.zone_avis)
        self.zone_personnes = QVBoxLayout()
        v.addLayout(self.zone_personnes)
        self._choix = {}
        self._personnes()
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.setTextVisible(False)
        self.barre.hide()
        v.addWidget(self.barre)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        hb = QHBoxLayout()
        self.sans = False                                # 1.4.192 : ce bouton (et non la croix) : le plan se fait sans brouillon
        self.b_sans = b_sans = QPushButton(_("Sans plan 3D (fait en dessins)"))
        b_sans.clicked.connect(lambda: (setattr(self, "sans", True), self.reject()))
        hf = QHBoxLayout()                              # 1.4.189 : deux lignes, la fenêtre tient sur un petit écran
        hf.addStretch(1)
        hb.addWidget(b_sans)
        hb.addStretch(1)
        # 1.4.188 : un objet en vraies pièces peut être fini par Blender (gratuit), par Blender puis l'IA, ou refilmé par l'IA
        self.b_blender = QPushButton(_("Garder ce rendu Blender (gratuit)"))
        self.b_blender.setToolTip(_("Les pièces faites de votre image, rendues en qualité par Blender et posées sur le décor peint ; "
                                    "rien n'est redessiné par une IA vidéo"))
        self.b_blender.clicked.connect(lambda: self._finir("blender"))
        hf.addWidget(self.b_blender)
        self.b_embellir = QPushButton("")
        self.b_embellir.setToolTip(_("Le même rendu, puis l'IA vidéo ajoute matière et lumière en gardant les pièces et le mouvement"))
        self.b_embellir.clicked.connect(lambda: self._finir("embellir"))
        hf.addWidget(self.b_embellir)
        v.addLayout(hf)
        self.b_ok = QPushButton(_("Ce brouillon me va : fabriquer le plan"))
        self.b_ok.setStyleSheet("font-weight:600;padding:6px 14px")
        self.b_ok.clicked.connect(lambda: self._finir("video"))
        # 1.4.190 (Philippe, 23/12 : « pourquoi Seedance ? perso j'aurais pris Grok ou Muse ») : le modèle se choisit ici, prix à jour
        self.modele_par = QComboBox()
        self.modele_par.setAccessibleName(_("Modèle qui refilme le plan"))
        self.modele_par.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.modele_par.setMinimumContentsLength(16)
        self.modele_par.activated.connect(lambda _i: self.choisir_modele(self.modele_par.currentData()))
        self.modele_par.hide()
        hb.addWidget(self.modele_par)
        hb.addWidget(self.b_ok)
        v.addLayout(hb)
        if duree:
            self.etat.setText(_("Plan de {d} s. Prix du plan demandé au début : rien d'autre n'est payé ici.", d=duree))
        self.resize(820, 680)
        self.modele = modele
        self._montrer()
        self._finitions()

    def regler(self, plan, images, avis=()):
        """Le plan et ses images (fenêtre Motion design) : les roles de la consigne, et les finitions possibles."""
        self.plan, self.images = plan, images
        self.l_avis.setText("\n".join("⚠ " + a for a in avis or ()))
        self.l_avis.setVisible(bool(avis))
        from . import generateurs_video as GV
        self.modele_par.clear()
        for m in GV.guides(self.params):
            if m.get("max_images", 0) > 0 and not m.get("sans_video"):       # ceux qui reçoivent le brouillon ET mes images
                self.modele_par.addItem(str(m["nom"]).split(" :")[0], m["id"])
        self.modele_par.setCurrentIndex(max(0, self.modele_par.findData((self.modele or {}).get("id"))))
        self.modele_par.setVisible(self.modele_par.count() > 1 and self.modele_par.findData((self.modele or {}).get("id")) >= 0)
        joint = bool((self.brouillon.get("scene") or {}).get("jonction"))
        self.b_decor.setVisible(not joint)                       # le décor peint de l'animation est déjà là
        self.l_decor.setVisible(not joint)
        self._finitions()

    def montrer_images(self):
        """1.4.228 (Philippe, 28/12 : « j'aurais pu imposer le bureau ») : chaque image envoyée se voit, se décoche ; on ajoute une vue du lieu."""
        from PySide6.QtWidgets import QScrollArea
        from .grand_apercu import avec_image
        while self.v_images.count():
            w = self.v_images.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        t = QLabel(_("Images envoyées avec le brouillon : gardez cochées celles qui doivent rester identiques (visages, tenues, lieu)."))
        t.setWordWrap(True)
        self.v_images.addWidget(t)
        zone, w = QScrollArea(), QWidget()
        zone.setWidgetResizable(True)
        zone.setFixedHeight(142)
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        self.c_images = {}
        noms = {}
        for i, x in self.images.items():
            col = QVBoxLayout()
            im = QLabel()
            im.setPixmap(QPixmap(x["chemin"]).scaled(130, 84, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            avec_image(im, x["chemin"])
            col.addWidget(im, 0, Qt.AlignHCenter)
            if i == "set":
                col.addWidget(QLabel(_("départ du plan")), 0, Qt.AlignHCenter)
            else:
                lieu = i.startswith("decor")
                noms[lieu] = noms.get(lieu, 0) + 1
                c = QCheckBox(_("lieu {n}", n=noms[lieu]) if lieu else str(x.get("en") or i).split(":")[0].split(",")[0][:22])
                c.setChecked(i in self.plan["refs"])
                c.toggled.connect(lambda on, k=i: self._image_cochee(k, on))
                self.c_images[i] = c
                col.addWidget(c, 0, Qt.AlignHCenter)
            h.addLayout(col)
        b = QPushButton(_("+ Une vue du lieu…"))
        b.setToolTip(_("Une photo ou une image du décor, sans personne si possible : ce que la caméra découvre lui ressemblera"))
        b.setAutoDefault(False)
        b.clicked.connect(lambda: self.ajouter_decor())
        h.addWidget(b)
        h.addStretch(1)
        zone.setWidget(w)
        self.v_images.addWidget(zone)
        self.z_images.show()

    def _image_cochee(self, i, on):
        self.plan["refs"] = [k for k in self.images if k != "set" and (on if k == i else k in self.plan["refs"])]
        self.brouillon.pop("consigne", None)                  # elle cite les images par numéro

    def ajouter_decor(self, ch=None):
        from .trace_plan import LEGENDE_DECOR
        from .widgets import ouvrir_fichier
        ch = ch or ouvrir_fichier(self, _("Une vue du lieu"), _("Images") + " (*.png *.jpg *.jpeg *.webp)", "image", self.params)
        if not ch:
            return
        n = 1
        while f"decor{n}" in self.images:
            n += 1
        self.images[f"decor{n}"] = {"chemin": ch, "telle": True, "en": LEGENDE_DECOR}
        self._image_cochee(f"decor{n}", True)
        self.montrer_images()

    def choisir_modele(self, ident):
        from . import generateurs_video as GV
        m = next((x for x in GV.guides(self.params) if x["id"] == ident), None)
        if m is None:
            return
        self.modele = m
        self.brouillon["modele_guide"] = ident
        self.brouillon.pop("consigne", None)                     # les images ne sont pas citées pareil d'un modèle à l'autre
        self._finitions()
        self.etat.setText(str(m["nom"]).split(" :")[0] + " : " + str(m.get("note", "")))

    def _finitions(self):
        from . import brouillon3d as B3, generateurs_video as GV, magnifier as M
        sc = self.brouillon.get("scene") or {}
        pieces, duree = B3.en_pieces(sc), float(sc.get("duree") or 5)
        mots = M.moteurs(self.params)
        self.b_blender.setVisible(pieces)
        self.b_embellir.setVisible(pieces and bool(mots))
        self.b_tourner.setVisible(pieces)
        if mots:
            self.b_embellir.setText(_("Blender embelli par l'IA (environ {p} $)", p=f"{M.prix(mots[0], duree):.2f}".replace(".", ",")))
        m = self.modele or {}
        if m.get("prix_s") and getattr(self, "plan", None):
            self.b_ok.setText(_("Refilmer par {n} (environ {p} $)", n=str(m.get("nom", "")).split(" :")[0].split(" 2")[0],
                                p=f"{GV.prix_guide(m, duree):.2f}".replace(".", ",")))
            # un modèle qui ne reçoit pas d'images repeindrait le brouillon : jamais proposé pour mon image
            self.b_ok.setVisible(bool(m.get("max_images", 0)) or not self.plan.get("refs"))
            if self.b_ok.isHidden() and not pieces:
                self.etat.setText(_("« {m} » ne reçoit pas vos images et recopierait ces volumes : choisissez un autre modèle (« Plan 3D "
                                    "par »), ou « Sans plan 3D ».", m=m.get("nom", "")))
        self.duree.blockSignals(True)
        self.duree.setValue(duree)
        self.duree.blockSignals(False)

    def _finir(self, finition):
        self.brouillon["finition"] = finition
        self.accept()

    def changer_scene(self, scene, titre):
        """La même scène, plus lente ou tournée : refaite par Blender, gratuit, sans IA."""
        if self.tache is not None and self.tache.isRunning():
            return
        from . import brouillon3d as B3
        self._n += 1
        params, sortie = self.params, os.path.join(self.dossier, f"brouillon_regle_{self._n}_{time.strftime('%H%M%S')}.mp4")
        self.etat.setText(titre)

        def fin(r, err):
            self._occuper(False)
            if err:
                self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:300]))
                return
            self._adopter(r)
            self._montrer()
            self._finitions()
            self.etat.setText(_("Brouillon refait : plan de {d} s.", d=f"{r['scene']['duree']:g}".replace(".", ",")))
        self._lancer(lambda t: B3.fabriquer(scene, sortie, params, t.avancer, t.arret_demande), fin)

    def appliquer_duree(self):
        from . import brouillon3d as B3
        self.changer_scene(B3.etirer(self.brouillon["scene"], self.duree.value()), _("Blender refait le mouvement à cette vitesse…"))

    def tourner(self):
        from . import brouillon3d as B3
        self.changer_scene(B3.tourner(self.brouillon["scene"]), _("Blender tourne l'objet…"))

    MODELISATIONS = (("mannequin", "modélisation précise de mouvement (pantin)"),
                     ("oeuf", "modélisation simple type œuf (déplacement)"))

    def _personnes(self):
        """Une ligne par personne du brouillon : ce que l'IA a proposé (œuf ou pantin), que l'on change ici (gratuit)."""
        from . import brouillon3d as B3
        while self.zone_personnes.count():
            it = self.zone_personnes.takeAt(0)
            lay = it.layout()
            while lay is not None and lay.count():
                w = lay.takeAt(0).widget()
                if w is not None:
                    w.deleteLater()
        self._choix = {}
        libelles = {"mannequin": _("modélisation précise de mouvement (pantin)"),
                    "oeuf": _("modélisation simple type œuf (déplacement)")}
        couleurs = {i: c for i, _f, _en, c in B3.couleurs_personnes(self.brouillon["scene"])}
        for ident, forme in B3.personnes(self.brouillon["scene"])[:8]:
            h = QHBoxLayout()
            lb = QLabel(_("{n} :", n=ident.replace("_", " ")) + (f" <b>{couleurs[ident]}</b>" if couleurs.get(ident) else ""))
            lb.setToolTip(_("Sa couleur dans le brouillon : vérifiez que chacun est à sa place avant de payer"))
            h.addWidget(lb)
            c = QComboBox()
            for k, _l in self.MODELISATIONS:
                c.addItem(libelles[k], k)
            c.setCurrentIndex(0 if forme == "mannequin" else 1)
            c.activated.connect(lambda _i, ident=ident, c=c: self.changer_personne(ident, c.currentData()))
            h.addWidget(c)
            h.addStretch(1)
            self.zone_personnes.addLayout(h)
            self._choix[ident] = c

    def _occuper(self, oui):
        for b in (self.b_corriger, self.b_ok, self.b_relire, self.b_planche, self.b_decor, self.b_consigne, self.b_blender,
                  self.b_embellir, self.b_duree, self.b_tourner):
            b.setEnabled(not oui)
        for c in self._choix.values():
            c.setEnabled(not oui)
        self.barre.setVisible(oui)

    def _lancer(self, travail, suite):
        self._occuper(True)
        t = Tache(travail, _("Brouillon 3D"))
        t.progression.connect(lambda f, txt: (self.barre.setValue(int(f * 1000)), self.etat.setText(txt or "")), Qt.QueuedConnection)
        t.fini.connect(suite, Qt.QueuedConnection)
        self.tache = t
        t.start()

    def changer_personne(self, ident, forme):
        """Œuf ou pantin pour cette personne : la scène est changée ici (sans IA) et Blender refait le brouillon (gratuit)."""
        if self.tache is not None and self.tache.isRunning():
            return
        from . import brouillon3d as B3
        if dict(B3.personnes(self.brouillon["scene"])).get(ident) == forme:
            return
        params, scene = self.params, self.brouillon["scene"]
        self._n += 1
        sortie = os.path.join(self.dossier, f"brouillon_personne_{self._n}_{time.strftime('%H%M%S')}.mp4")

        def travail(t):
            neuve = B3.changer_modelisation(scene, ident, forme)
            return B3.fabriquer(neuve, sortie, params, lambda f, txt="": t.avancer(0.05 + 0.95 * f, txt), t.arret_demande)
        self._lancer(travail, self._personne_changee)

    def _adopter(self, r):
        """Le nouveau brouillon garde le décor réel validé ; sa consigne écrite ne vaut plus (la scène a changé)."""
        for k in ("decor_reel", "modele_guide", "depart"):
            if self.brouillon.get(k):
                r[k] = self.brouillon[k]
        r.pop("consigne", None)
        if self.brouillon.get("oublies") and not r.get("oublies"):
            self.l_avis.hide()
        self.brouillon = r

    def _personne_changee(self, r, err):
        self._occuper(False)
        if err:
            self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:300]))
        else:
            self._adopter(r)
            self._montrer()
            self.etat.setText(_("Brouillon refait : regardez-le de nouveau."))
        self._personnes()

    def relire(self):
        if self.tache is not None and self.tache.isRunning():
            return
        from . import brouillon3d as B3
        prix = f"{B3.cout_relecture(self.params):.2f}".replace(".", ",")
        if choisir_clair(self, _("Faire relire le brouillon par l'IA"),
                                _("L'IA va regarder le brouillon et le corriger, 3 tours au plus : environ {p} $ en tout, moins "
                                  "si elle s'arrête avant. Blender refait le brouillon gratuitement.", p=prix),
                                [_("Lancer (environ {p} $)", p=prix)]) != 0:
            return
        params, brouillon, description = self.params, self.brouillon, self.description()
        self._n += 1
        sortie = os.path.join(self.dossier, f"brouillon_relu_{self._n}_{time.strftime('%H%M%S')}.mp4")

        def travail(t):
            return B3.relire_et_corriger(params, brouillon, description, sortie, 3, t.avancer, t.arret_demande)
        self._lancer(travail, self._relu)

    def _relu(self, r, err):
        self._occuper(False)
        if err:
            self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:300]))
            return
        self._adopter(r[0])
        journal = r[1]
        lignes = []
        for k, defauts in journal:
            lignes.append(_("Relecture {k} : {d}", k=k, d=" ; ".join(defauts) if defauts else _("rien à corriger")))
        self._ajouter_texte("\n" + "\n".join(lignes))
        self._montrer()
        self._personnes()
        self._demander_avis(journal)
        corriges = sum(1 for _k, d in journal if d)
        self.etat.setText(_("Relecture finie : {n} tour(s), {c} avec corrections. Regardez le brouillon de nouveau.",
                            n=len(journal), c=corriges))

    def _demander_avis(self, journal):
        """« Utile / Pas utile » après une relecture : l'avis est gardé dans le journal, pour savoir si elle mérite d'être proposée
        d'office."""
        while self.zone_avis.count():
            w = self.zone_avis.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        self.zone_avis.addWidget(QLabel(_("La relecture de l'IA vous a-t-elle servi ?")))
        for texte, val in ((_("👍 Utile"), "utile"), (_("👎 Pas utile"), "pas utile")):
            b = QPushButton(texte)
            b.clicked.connect(lambda _c=False, val=val, journal=journal: self._noter_avis(val, journal))
            self.zone_avis.addWidget(b)
        self.zone_avis.addStretch(1)

    def _noter_avis(self, val, journal):
        from .journal import ecrire
        ecrire("relecture", f"avis={val} tours={len(journal)} defauts={sum(len(d) for _k, d in journal)}")
        while self.zone_avis.count():
            w = self.zone_avis.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        self.zone_avis.addWidget(QLabel(_("Merci : votre avis est noté ({v}).", v=val)))
        self.zone_avis.addStretch(1)

    # ------------------------------------------------------------ planche d'avis
    def planche(self):
        if self.tache is not None and self.tache.isRunning():
            return
        from . import brouillon3d as B3
        d = os.path.join(self.dossier, f"planche_{int(time.time())}")
        os.makedirs(d, exist_ok=True)
        try:
            vues = B3.images_relecture(self.brouillon["video"], d, 6)
        except Exception as e:      # noqa: BLE001
            self.etat.setText(_("✕ {e}", e=texte_erreur(e)[:300]))
            return
        dlg = DialoguePlanche(self, vues)
        if dlg.exec() != QDialog.Accepted:
            return
        remarque = B3.remarque_planche(dlg.avis())
        if not remarque:
            self.etat.setText(_("Aucune remarque : le brouillon reste tel quel."))
            return
        self.remarque.setText(remarque)
        self.corriger()

    # ------------------------------------------------------------ décor réel
    def decor(self, resolution="1K"):
        if self.tache is not None and self.tache.isRunning():
            return
        prix = f"{DR.PRIX.get(resolution, 0.04):.2f}".replace(".", ",")
        ok = getattr(self, "_test_oui", None)
        if ok is None:
            ok = choisir_clair(self, _("Décor réel"), _(
                "Blender rend d'abord le brouillon sans personnes (gratuit), puis Nano Banana 3 en fait un vrai décor "
                "(environ {p} $, votre compte fal.ai), puis l'IA le contrôle (environ 0,01 $). Seule l'image grise part.",
                p=prix), [_("Lancer (environ {p} $)", p=prix)]) == 0
        if not ok:
            return
        params, scene, description = self.params, self.brouillon["scene"], self.description()
        self._n += 1
        base = os.path.join(self.dossier, f"decor_{self._n}_{time.strftime('%H%M%S')}")

        def travail(t):
            t.avancer(0.05, _("Blender rend le décor gris, sans personnes…"))
            grise = DR.gris(params, scene, base + "_gris.png")
            t.avancer(0.35, _("Nano Banana 3 fait le décor réel…"))
            decor = DR.reel(params, grise, description, base + "_reel.png", resolution)
            t.avancer(0.85, _("L'IA contrôle le décor…"))
            try:
                verdict = DR.controler(params, grise, decor, description)
            except Exception:      # noqa: BLE001 : le contrôle ne doit pas perdre le décor
                verdict = None
            return grise, decor, verdict
        self._lancer(travail, self._decor_fait)

    def _decor_fait(self, r, err):
        self._occuper(False)
        if err:
            self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:300]))
            return
        grise, decor, verdict = r
        from . import controle_rendu as CR
        dlg = DialogueDecor(self, grise, decor, CR.phrase(*verdict) if verdict else _("Contrôle de l'IA indisponible."))
        rep = dlg.exec()
        if dlg.choix == "garder":
            self.brouillon["decor_reel"] = decor
            self.etat.setText(_("Décor réel gardé : il partira en première référence du plan."))
        elif dlg.choix == "refaire":
            self.etat.setText(_("Décor refusé : refaites-le (changez la description du plan si besoin)."))
        else:
            self.etat.setText(_("Décor non gardé."))
        return rep

    # ------------------------------------------------------------ consigne seconde par seconde
    def consigne(self):
        if self.tache is not None and self.tache.isRunning():
            return
        from . import brouillon3d as B3
        params, scene, description = self.params, self.brouillon["scene"], self.description()
        if self.brouillon.get("consigne"):
            self._consigne_fait(self.brouillon["consigne"], None)
            return
        from . import motion_pro as MP
        m = self.modele or MP.modele_guide(params) or {}
        plan = getattr(self, "plan", None) or {"en": description, "refs": []}        # 1.4.187 : posés par la fenêtre Motion design
        legendes = MP.references_plan(plan, getattr(self, "images", None), m, self.brouillon)[1]
        amorce = "" if m.get("muse") or m.get("sans_video") else B3.amorce_guide(legendes, B3.est_dessine(description, *legendes), bool(scene.get("jonction")))
        self._lancer(lambda t: amorce + B3.consigne_video(params, scene, description, legendes), self._consigne_fait)

    def _consigne_fait(self, texte, err):
        self._occuper(False)
        if err:
            self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:300]))
            return
        dlg = DialogueTexte(self, _("Consigne du plan, seconde par seconde"),
                            _("L'IA a décrit le plan d'après le brouillon. Relisez-la et corrigez-la : celle-ci partira au modèle "
                              "vidéo à la place de la consigne automatique."), texte)
        if dlg.exec() == QDialog.Accepted and dlg.texte().strip():
            self.brouillon["consigne"] = dlg.texte().strip()
            self.etat.setText(_("Consigne gardée : elle sera utilisée pour fabriquer le plan."))

    def _ajouter_texte(self, t):
        self.texte.setPlainText(self.texte.toPlainText() + "\n" + t.strip("\n"))

    def description(self):
        return self.texte.toPlainText().strip()

    def _montrer(self):
        try:
            self.apercu.charger(self.brouillon["video"], video=True)
        except Exception as e:      # noqa: BLE001 : l'aperçu ne doit pas empêcher de valider
            self.etat.setText(_("✕ {e}", e=texte_erreur(e)[:200]))

    def _dire_oublies(self):
        """1.4.216 : une personne nommée dans le plan et absente du brouillon se lit ici, avant de payer le plan."""
        noms = self.brouillon.get("oublies") or []
        if noms:
            self.l_avis.setText(_("⚠ Pas dans ce brouillon : {l}. Ecrivez dans « Corriger » où cette personne se trouve et ce qu'elle fait.",
                                  l=", ".join(noms)))
            self.l_avis.show()

    def corriger(self):
        remarque = self.remarque.text().strip()
        if not remarque or (self.tache is not None and self.tache.isRunning()):
            return
        from . import brouillon3d as B3
        params, scene = self.params, self.brouillon["scene"]
        self._n += 1
        sortie = os.path.join(self.dossier, f"brouillon_corrige_{self._n}_{time.strftime('%H%M%S')}.mp4")

        def travail(t):
            t.avancer(0.05, _("L'IA corrige la scène…"))
            neuve = B3.corriger(params, scene, remarque)
            return B3.fabriquer(neuve, sortie, params, lambda f, txt="": t.avancer(0.2 + 0.8 * f, txt), t.arret_demande)
        self.b_corriger.setEnabled(False)
        self.b_ok.setEnabled(False)
        self.barre.show()
        t = Tache(travail, _("Brouillon 3D"))
        t.progression.connect(lambda f, txt: (self.barre.setValue(int(f * 1000)), self.etat.setText(txt or "")), Qt.QueuedConnection)
        t.fini.connect(self._corrige, Qt.QueuedConnection)
        self.tache = t
        t.start()

    def _corrige(self, r, err):
        self.barre.hide()
        self.b_corriger.setEnabled(True)
        self.b_ok.setEnabled(True)
        if err:
            self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:300]))
            return
        self._adopter(r)
        self._ajouter_texte("\n" + _("Correction : {r}", r=self.remarque.text().strip()))
        self.remarque.clear()
        self._montrer()
        self.etat.setText(_("Brouillon corrigé : regardez-le de nouveau."))

    def done(self, r):
        if self.tache is not None and self.tache.isRunning():
            return
        try:
            self.apercu.arreter()
        except (RuntimeError, AttributeError):
            pass
        super().done(r)


class DialoguePlanche(QDialog):
    """1.4.171 : six images datées du brouillon ; une case « pas bon » et un mot par image."""
    def __init__(self, parent, vues):
        super().__init__(parent)
        self.setWindowTitle(_("Planche d'avis du brouillon"))
        v = QVBoxLayout(self)
        a = QLabel(_("Cochez les images qui ne vont pas et écrivez en clair ce qui ne va pas (« Laura sort du cadre »). "
                     "Vous pouvez aussi écrire un mot sur une image que vous gardez."))
        a.setWordWrap(True)
        v.addWidget(a)
        g = QGridLayout()
        self._lignes = []
        for k, (t, ch) in enumerate(vues):
            case = QVBoxLayout()
            im = QLabel()
            px = QPixmap(ch)
            if not px.isNull():
                im.setPixmap(px.scaledToWidth(300, Qt.SmoothTransformation))
            case.addWidget(im)
            ligne = QHBoxLayout()
            c = QCheckBox(_("Pas bon"))
            ligne.addWidget(QLabel(f"{t:g} s"))
            ligne.addWidget(c)
            case.addLayout(ligne)
            e = QLineEdit()
            e.setPlaceholderText(_("ce qui ne va pas"))
            case.addWidget(e)
            g.addLayout(case, k // 3, k % 3)
            self._lignes.append((t, c, e))
        v.addLayout(g)
        h = QHBoxLayout()
        b0 = QPushButton(_("Annuler"))
        b0.clicked.connect(self.reject)
        h.addWidget(b0)
        h.addStretch(1)
        b1 = QPushButton(_("Envoyer mes remarques à l'IA"))
        b1.setStyleSheet("font-weight:600;padding:6px 14px")
        b1.clicked.connect(self.accept)
        h.addWidget(b1)
        v.addLayout(h)

    def avis(self):
        return [(t, not c.isChecked(), e.text()) for t, c, e in self._lignes]


class DialogueDecor(QDialog):
    """1.4.171 : l'image grise et le décor réel côte à côte, le verdict de l'IA, puis Garder / Refaire / Fermer."""
    def __init__(self, parent, grise, decor, verdict):
        super().__init__(parent)
        self.choix = ""
        self.setWindowTitle(_("Décor réel"))
        v = QVBoxLayout(self)
        h = QHBoxLayout()
        for titre, ch in ((_("Décor gris (Blender)"), grise), (_("Décor réel (Nano Banana 3)"), decor)):
            c = QVBoxLayout()
            c.addWidget(QLabel("<b>" + titre + "</b>"))
            im = QLabel()
            px = QPixmap(ch)
            if not px.isNull():
                im.setPixmap(px.scaledToWidth(420, Qt.SmoothTransformation))
            c.addWidget(im)
            h.addLayout(c)
        v.addLayout(h)
        lb = QLabel(verdict)
        lb.setWordWrap(True)
        v.addWidget(lb)
        hb = QHBoxLayout()
        for texte, val in ((_("Fermer sans garder"), ""), (_("Refaire"), "refaire")):
            b = QPushButton(texte)
            b.clicked.connect(lambda _c=False, val=val: self._fin(val))
            hb.addWidget(b)
        hb.addStretch(1)
        bg = QPushButton(_("Garder ce décor"))
        bg.setStyleSheet("font-weight:600;padding:6px 14px")
        bg.clicked.connect(lambda: self._fin("garder"))
        hb.addWidget(bg)
        v.addLayout(hb)

    def _fin(self, val):
        self.choix = val
        self.accept()


class DialogueTexte(QDialog):
    def __init__(self, parent, titre, aide, texte):
        super().__init__(parent)
        self.setWindowTitle(titre)
        v = QVBoxLayout(self)
        a = QLabel(aide)
        a.setWordWrap(True)
        v.addWidget(a)
        self.zone = QPlainTextEdit(texte)
        self.zone.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        v.addWidget(self.zone, 1)
        h = QHBoxLayout()
        b0 = QPushButton(_("Fermer"))
        b0.clicked.connect(self.reject)
        h.addWidget(b0)
        h.addStretch(1)
        b1 = QPushButton(_("Utiliser cette consigne"))
        b1.setStyleSheet("font-weight:600;padding:6px 14px")
        b1.clicked.connect(self.accept)
        h.addWidget(b1)
        v.addLayout(h)
        self.resize(700, 500)

    def texte(self):
        return self.zone.toPlainText()
