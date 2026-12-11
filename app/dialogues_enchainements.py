"""Mes enchaînements (1.4.64) : la liste, lancer (valeurs demandées au départ, étapes cochables), composer en clair,
faire composer par l'IA, enregistrer mes gestes, proposer à l'import."""
import copy

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QSplitter, QVBoxLayout, QWidget)

from . import commande_ia as C, enchainements as EN
from .taches import texte_erreur
from .langue import _


class DialogueValeurs(QDialog):
    """Ce qui change à chaque lancement : une seule petite fenêtre."""
    def __init__(self, parent, e):
        super().__init__(parent)
        self.setWindowTitle(_("Lancer « {n} »", n=e["nom"]))
        f = QFormLayout(self)
        self.champs = {}
        for v in EN.variables(e):
            w = QLineEdit(str(v.get("defaut", "")))
            f.addRow(v.get("libelle") or v["clef"], w)
            self.champs[v["clef"]] = w
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(_("Continuer"))
        bb.button(QDialogButtonBox.Cancel).setText(_("Annuler"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def valeurs(self):
        return {k: w.text().strip() for k, w in self.champs.items()}


class DialogueEnregistrer(QDialog):
    """Nommer un enchaînement ; pour chaque texte d'une étape : « Demander ce texte à chaque lancement »."""
    def __init__(self, parent, e):
        super().__init__(parent)
        self.setWindowTitle(_("Enregistrer l'enchaînement"))
        self.e = copy.deepcopy(e)
        v = QVBoxLayout(self)
        f = QFormLayout()
        self.nom = QLineEdit(e.get("nom", ""))
        self.nom.setPlaceholderText(_("Par exemple : Ma vidéo de sortie"))
        self.desc = QLineEdit(e.get("description", ""))
        self.importer = QCheckBox(_("Le proposer à la fin d'un import de rushes"))
        self.importer.setChecked(bool(e.get("a_l_import")))
        f.addRow(_("Nom"), self.nom)
        f.addRow(_("Description"), self.desc)
        f.addRow(self.importer)
        v.addLayout(f)
        v.addWidget(QLabel(_("Etapes :")))
        self.demandes = []
        for i, a in enumerate(self.e.get("etapes") or []):
            lb = QLabel(f"{i + 1}. {C.decrire(a)}")
            lb.setWordWrap(True)
            v.addWidget(lb)
            for k in ("texte", "texte2"):
                if isinstance(a.get(k), str) and a[k] and not EN.VAR.search(a[k]):
                    cb = QCheckBox(_("Demander « {t} » à chaque lancement", t=a[k][:40]))
                    cb.setStyleSheet("margin-left:18px")
                    v.addWidget(cb)
                    self.demandes.append((i, k, cb))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(_("Enregistrer"))
        bb.button(QDialogButtonBox.Cancel).setText(_("Annuler"))
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def _ok(self):
        if not self.nom.text().strip():
            self.nom.setFocus()
            return
        self.accept()

    def resultat(self):
        e = self.e
        e["nom"], e["description"], e["a_l_import"] = self.nom.text().strip(), self.desc.text().strip(), self.importer.isChecked()
        variables = list(e.get("variables") or [])
        for n, (i, k, cb) in enumerate(self.demandes):
            if cb.isChecked():
                clef = f"{k}_{n + 1}"
                variables.append({"clef": clef, "libelle": _("Texte de l'étape {i}", i=i + 1), "defaut": e["etapes"][i][k]})
                e["etapes"][i][k] = "{{" + clef + "}}"
        e["variables"] = variables
        e.pop("catalogue", None)
        return e


class DialogueEnchainements(QDialog):
    def __init__(self, ed):
        super().__init__(ed)
        self.ed = ed
        self.setWindowTitle(_("Mes enchaînements"))
        self.resize(900, 560)
        v = QVBoxLayout(self)
        aide = QLabel(_("Une suite d'actions sous un nom, relancée d'un clic. Avant de lancer, les étapes s'affichent et se décochent ; "
                        "tout se défait d'un coup (Edition › Annuler). Les vôtres suivent vos postes ; ceux marqués ✦ viennent du "
                        "catalogue en ligne."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        sp = QSplitter(Qt.Horizontal)
        self.liste = QListWidget()
        self.liste.currentRowChanged.connect(self._montrer)
        self.liste.itemDoubleClicked.connect(lambda _it: self.lancer())
        sp.addWidget(self.liste)
        d = QWidget()
        vd = QVBoxLayout(d)
        vd.setContentsMargins(0, 0, 0, 0)
        self.l_desc = QLabel("")
        self.l_desc.setWordWrap(True)
        vd.addWidget(self.l_desc)
        self.etapes = QListWidget()
        self.etapes.setWordWrap(True)
        vd.addWidget(self.etapes, 1)
        hb = QHBoxLayout()
        self.b_lancer = QPushButton(_("Lancer…"))
        self.b_lancer.setDefault(True)
        self.b_lancer.clicked.connect(self.lancer)
        self.b_modif = QPushButton(_("Modifier…"))
        self.b_modif.clicked.connect(self.modifier)
        self.b_copie = QPushButton(_("Garder une copie"))
        self.b_copie.clicked.connect(self.copier)
        self.b_suppr = QPushButton(_("Supprimer"))
        self.b_suppr.clicked.connect(self.supprimer)
        for b in (self.b_lancer, self.b_modif, self.b_copie, self.b_suppr):
            hb.addWidget(b)
        vd.addLayout(hb)
        sp.addWidget(d)
        sp.setStretchFactor(1, 2)
        v.addWidget(sp, 1)
        hn = QHBoxLayout()
        b_clair = QPushButton(_("Nouveau : composer en clair…"))
        b_clair.setToolTip(_("Chaque étape s'écrit en une phrase (« mets une musique calme ») ; PhilCut la comprend et l'ajoute"))
        b_clair.clicked.connect(self.composer)
        b_ia = QPushButton(_("Nouveau : demander à l'IA…"))
        b_ia.setToolTip(_("Décrivez tout l'enchaînement ; l'IA qui pilote PhilCut (Préférences › IA) le compose"))
        b_ia.clicked.connect(self.par_ia)
        self.b_gestes = QPushButton(_("● Enregistrer mes gestes"))
        self.b_gestes.setToolTip(_("Fermez cette fenêtre et travaillez : titres d'après modèle, effets et transitions posés, table de "
                                   "mixage, « Dites-le en clair »… sont notés ; revenez ici pour arrêter et nommer l'enchaînement"))
        self.b_gestes.clicked.connect(self.gestes)
        for b in (b_clair, b_ia, self.b_gestes):
            hn.addWidget(b)
        hn.addStretch(1)
        b_f = QPushButton(_("Fermer"))
        b_f.clicked.connect(self.reject)
        hn.addWidget(b_f)
        v.addLayout(hn)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        self.remplir()

    # ---------------------------------------------------------------- liste
    def remplir(self, choisir=None):
        self.tous = EN.liste(self.ed.params)
        self.liste.clear()
        for e in self.tous:
            it = QListWidgetItem(("✦ " if e.get("catalogue") else "") + e["nom"])
            it.setToolTip(e.get("description", ""))
            self.liste.addItem(it)
        k = next((i for i, e in enumerate(self.tous) if e["nom"] == choisir), 0)
        self.liste.setCurrentRow(k if self.tous else -1)
        enr = EN.Enregistreur.actif is not None
        self.b_gestes.setText(_("■ Arrêter l'enregistrement ({n} geste(s))", n=len(EN.Enregistreur.actif.etapes)) if enr
                              else _("● Enregistrer mes gestes"))
        self._montrer(self.liste.currentRow())

    def courant(self):
        k = self.liste.currentRow()
        return self.tous[k] if 0 <= k < len(self.tous) else None

    def _montrer(self, _k):
        e = self.courant()
        self.etapes.clear()
        for b in (self.b_lancer, self.b_modif, self.b_copie, self.b_suppr):
            b.setEnabled(e is not None)
        if not e:
            self.l_desc.setText(_("Aucun enchaînement : composez-en un ci-dessous."))
            return
        self.l_desc.setText(f"<b>{e['nom']}</b><br>{e.get('description', '')}" +
                            ("<br>" + _("Demandé au lancement : {v}", v=", ".join(x.get("libelle", x["clef"]) for x in EN.variables(e)))
                             if EN.variables(e) else ""))
        for i, t in enumerate(EN.decrire(e)):
            self.etapes.addItem(f"{i + 1}. {t}")
        self.b_modif.setEnabled(not e.get("catalogue"))
        self.b_suppr.setEnabled(not e.get("catalogue"))
        self.b_copie.setVisible(bool(e.get("catalogue")))

    # ---------------------------------------------------------------- actions
    def lancer(self):
        e = self.courant()
        if not e:
            return
        valeurs = {}
        if EN.variables(e):
            dv = DialogueValeurs(self, e)
            if dv.exec() != QDialog.Accepted:
                return
            valeurs = dv.valeurs()
        acts = EN.etapes_a_faire(e, valeurs)
        from .dialogues_commande import DialogueCommande
        self.accept()
        dc = DialogueCommande(self.ed)
        dc.setWindowTitle(_("Enchaînement « {n} »", n=e["nom"]))
        dc._compris({"actions": acts, "source": _("enchaînement « {n} »", n=e["nom"])}, None)
        dc.exec()

    def _enregistrer(self, e):
        d = DialogueEnregistrer(self, e)
        if d.exec() != QDialog.Accepted:
            return
        r = d.resultat()
        EN.enregistrer(self.ed.params, r)
        self.remplir(r["nom"])
        self.etat.setText(_("Enchaînement « {n} » enregistré.", n=r["nom"]))

    def modifier(self):
        e = self.courant()
        if e and not e.get("catalogue"):
            self._enregistrer(e)

    def copier(self):
        e = self.courant()
        if e:
            e2 = dict(copy.deepcopy(e), nom=e["nom"] + " " + _("(ma copie)"))
            e2.pop("catalogue", None)
            self._enregistrer(e2)

    def supprimer(self):
        e = self.courant()
        if not e or e.get("catalogue"):
            return
        if QMessageBox.question(self, _("Supprimer"), _("Supprimer l'enchaînement « {n} » ?", n=e["nom"])) == QMessageBox.Yes:
            EN.supprimer(self.ed.params, e["nom"])
            self.remplir()

    def composer(self):
        """Une phrase par étape, comprise par « Dites-le en clair » ; « Ajouter » au lieu de « Faire »."""
        from .dialogues_commande import DialogueCommande
        etapes = []
        while True:
            dc = DialogueCommande(self.ed)
            dc.setWindowTitle(_("Etape {n} de l'enchaînement", n=len(etapes) + 1))
            dc.mode_composer = True
            dc.b_faire.setText(_("Ajouter cette étape"))
            if dc.exec() != QDialog.Accepted:
                break
            etapes.extend(getattr(dc, "ajoutees", []))
            if QMessageBox.question(self, _("Mes enchaînements"), _("{n} étape(s). En ajouter une autre ?", n=len(etapes))) != QMessageBox.Yes:
                break
        if etapes:
            self._enregistrer({"nom": "", "description": "", "etapes": etapes})

    def par_ia(self):
        from . import ia
        from .taches import Tache
        d = QDialog(self)
        d.setWindowTitle(_("Demander l'enchaînement à l'IA"))
        f = QVBoxLayout(d)
        f.addWidget(QLabel(_("Décrivez ce que l'enchaînement doit faire, dans l'ordre :")))
        t = QPlainTextEdit()
        t.setPlaceholderText(_("Par exemple : stabilise tout, étalonnage automatique, un titre « nom et fonction » au début dont je donne "
                               "le texte à chaque fois, une musique calme et le volume à la norme YouTube"))
        f.addWidget(t)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(_("Composer"))
        bb.button(QDialogButtonBox.Cancel).setText(_("Annuler"))
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        f.addWidget(bb)
        if d.exec() != QDialog.Accepted or not t.toPlainText().strip():
            return
        params = self.ed.params
        ms = ia.moteurs_pilote(params)
        if not ms:
            self.etat.setText(_("✕ Aucune clef d'IA cloud : Edition › Préférences › IA."))
            return
        if not ia.confirmer_cout(self, params, 3000, 0, _("Composer un enchaînement"), moteurs_choisis=ms):
            return
        demande = t.toPlainText().strip()
        texte = f"Demande : {demande}\nActions possibles :\n{C.consigne()}"
        self.etat.setText(_("L'IA compose l'enchaînement…"))
        self._t = Tache(lambda tache: ia.demander(params, EN.CONSIGNE_COMPOSER, texte, json_attendu=True, max_jetons=3000,
                                                  moteurs_choisis=ms), _("Composer un enchaînement"))
        self._t.progression.connect(lambda fr, txt: self.etat.setText(txt or _("L'IA compose l'enchaînement…")))

        def fini(r, e):
            if e:
                self.etat.setText(_("✕ {e}", e=texte_erreur(e)))
                return
            etapes = [a for a in (r or {}).get("etapes") or [] if isinstance(a, dict) and a.get("action") in C.connues()]
            if not etapes:
                self.etat.setText(_("L'IA n'a proposé aucune étape reconnue ; reformulez."))
                return
            self.etat.setText("")
            self._enregistrer({"nom": str(r.get("nom") or ""), "description": str(r.get("description") or demande[:120]), "etapes": etapes})
        self._t.fini.connect(fini)
        self._t.start()

    def gestes(self):
        if EN.Enregistreur.actif is None:
            EN.Enregistreur.demarrer()
            self.ed.encart.message(_("● Enregistrement de vos gestes : travaillez, puis Montage › Mes enchaînements pour l'arrêter et le nommer."),
                                   10000)
            self.reject()
            return
        etapes = EN.Enregistreur.arreter()
        self.remplir()
        if not etapes:
            self.etat.setText(_("Aucun geste noté pendant l'enregistrement."))
            return
        self._enregistrer({"nom": "", "description": "", "etapes": etapes})
