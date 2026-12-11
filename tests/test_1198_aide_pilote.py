"""1.4.98 : aide B — l'assistante pilote PhilCut une étape à la fois (« Suivant »), pose des questions, ne clique jamais un
bouton payant."""
import os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()


def attendre(d, maxi=10.0):
    t0 = time.time()
    while time.time() - t0 < maxi:
        app.processEvents()
        if (d.tache is None or not d.tache.isRunning()) and d.b_envoyer.isEnabled():
            for _ in range(5):
                app.processEvents()
                time.sleep(0.02)
            if d.b_envoyer.isEnabled():
                return
        time.sleep(0.02)


class Pilote(unittest.TestCase):
    def setUp(self):
        from app.fenetre import Fenetre
        self.f = Fenetre()
        self.f.bienvenue = lambda *a, **k: None
        self.ed = self.f.nouveau_projet("16:9")

    def fenetre_essai(self):
        from PySide6.QtWidgets import QDialog, QFormLayout, QLineEdit, QPushButton
        w = QDialog(self.f)
        w.setWindowTitle("Essai de fabrique")
        lay = QFormLayout(w)
        w.titre = QLineEdit()
        lay.addRow("Titre", w.titre)
        w.payes = 0
        b = QPushButton("Fabriquer (environ 0,40 $)")
        b.clicked.connect(lambda: setattr(w, "payes", w.payes + 1))
        lay.addRow(b)
        w.show()
        app.processEvents()
        return w

    def test_lire_tour(self):
        from app import aide_pilotage as P
        t = P.lire_tour({"dire": "Je remplis.", "etape": {"texte": "Titre", "montrer": {"champ": "Titre", "valeur": "Vol"},
                                                         "faire": True}, "question": "", "choix": ["a", "b", "c", "d", "e"]})
        self.assertTrue(t["etape"]["faire"])
        self.assertFalse(t["etape"]["payant"])
        self.assertEqual(len(t["choix"]), 4)
        t = P.lire_tour({"etape": {"texte": "Lancez", "montrer": {"bouton": "Fabriquer (environ 0,40 $)"}, "faire": True}})
        self.assertTrue(t["etape"]["payant"])                       # le prix dans le texte suffit, même si l'IA l'oublie
        self.assertFalse(t["etape"]["faire"])
        self.assertIsNone(P.lire_tour("n'importe quoi")["etape"])
        self.assertFalse(P.est_payant({"bouton": "Garder", "valeur": True}))

    def test_bibliotheque_dans_le_message(self):
        from app import aide_pilotage as P, bibliotheque_creations as B
        B.garder(self.ed.params, "personnage", "Pilote Maxime", "pilote")
        t = P.bibliotheque_texte(self.ed.params)
        self.assertIn("« Pilote Maxime »", t)
        txt = P.texte_tour("fais le plan 3 du tarmac", ["Ouvrir → réussi"], "ETAT", t, "Grok", [("Quelle IA ?", "Grok")])
        for morceau in ("# MISSION", "plan 3 du tarmac", "1. Ouvrir → réussi", "Quelle IA ?", "Utilisateur : Grok",
                        "# REPONSE DE L'UTILISATEUR"):
            self.assertIn(morceau, txt)

    def test_mission_etape_par_etape(self):
        from app.dialogues_aide_ia import DialogueAideIA
        w = self.fenetre_essai()
        d = DialogueAideIA(self.f, "")
        d.capture.setChecked(False)
        d.piloter.setChecked(True)
        d._attente_pilote = 0
        tours = [
            {"dire": "J'écris le titre.", "etape": {"texte": "Ecrire le titre", "montrer": {"champ": "Titre", "valeur": "Mon vol"},
                                                    "faire": True}},
            {"dire": "Quelle IA ?", "etape": None, "question": "Quelle IA vidéo ?", "choix": ["Grok", "Kling"]},
            {"dire": "A vous de lancer.", "etape": {"texte": "Lancez la fabrication",
                                                    "montrer": {"bouton": "Fabriquer (environ 0,40 $)"}, "faire": True}},
            {"dire": "Terminé.", "etape": None, "fini": True}]
        recus = []

        def faux(consignes, texte, images, niveau):
            recus.append(texte)
            return tours[len(recus) - 1]
        d._test_pilote = faux
        d.question.setPlainText("fais le plan 3 du tarmac")
        d.envoyer()
        attendre(d)
        self.assertTrue(d.pilote.isVisible() or not d.isVisible())
        self.assertIn("Ecrire le titre", d.l_pil.text())
        self.assertIn("CONSIGNE" if False else "# MISSION", recus[0])
        d.pil_suivant()                                     # l'étape 1 est faite, puis tour 2 (question)
        attendre(d)
        self.assertEqual(w.titre.text(), "Mon vol")
        self.assertIn("réussi", d.faites[0])
        self.assertEqual(d.flux_choix.count(), 2)
        self.assertFalse(d.b_pil_suiv.isEnabled())          # il faut d'abord répondre
        d.pil_repondre("Grok")                              # comme le clic sur le choix
        attendre(d)
        self.assertIn("Utilisateur : Grok", recus[2])
        self.assertIn("A vous", d.l_pil.text())             # bouton payant : montré, jamais cliqué
        d.pil_suivant()
        attendre(d)
        self.assertEqual(w.payes, 0)
        self.assertIn("utilisateur", d.faites[-1])
        self.assertIn("✓", d.l_pil.text())
        self.assertEqual(d.mission, "")
        self.assertFalse(d.b_pil_suiv.isEnabled())
        w.close()
        d.close()

    def test_echec_redemande(self):
        from app.dialogues_aide_ia import DialogueAideIA
        d = DialogueAideIA(self.f, "")
        d.capture.setChecked(False)
        d.piloter.setChecked(True)
        d._attente_pilote = 0
        tours = [{"etape": {"texte": "Cliquer", "montrer": {"bouton": "Bouton inexistant"}, "faire": True}},
                 {"dire": "Autre chose.", "etape": None, "fini": True}]
        recus = []
        d._test_pilote = lambda c, t, i, n: (recus.append(t), tours[len(recus) - 1])[1]
        d.question.setPlainText("essai")
        d.envoyer()
        attendre(d)
        d.pil_suivant()
        attendre(d)
        self.assertIn("ECHEC", d.faites[0])
        self.assertIn("ECHEC", recus[1])                    # l'IA sait que ça a raté
        d.close()


class Elements(unittest.TestCase):
    """1.4.101 : onglets, lignes de listes, boutons au même texte, champs sans étiquette directe, boutons payants."""
    def setUp(self):
        from app.fenetre import Fenetre
        self.f = Fenetre()
        self.f.bienvenue = lambda *a, **k: None
        self.ed = self.f.nouveau_projet("16:9")

    def fenetre(self):
        from PySide6.QtWidgets import (QComboBox, QDialog, QGroupBox, QHBoxLayout, QLabel, QListWidget, QPushButton, QTabWidget,
                                       QVBoxLayout, QWidget)
        w = QDialog(self.f)
        w.setWindowTitle("Essai")
        v = QVBoxLayout(w)
        w.onglets = QTabWidget()
        a, b = QWidget(), QWidget()
        la = QVBoxLayout(a)
        w.liste = QListWidget()
        w.liste.addItems(["Pilote Maxime", "Directrice"])
        w.ouverts = []
        w.liste.itemDoubleClicked.connect(lambda it: w.ouverts.append(it.text()))
        la.addWidget(w.liste)
        lb = QVBoxLayout(b)
        w.b_cache = QPushButton("Bouton du second onglet")
        lb.addWidget(w.b_cache)
        w.onglets.addTab(a, "Personnages")
        w.onglets.addTab(b, "Mouvements")
        v.addWidget(w.onglets)
        for titre in ("Style", "Voix"):
            g = QGroupBox(titre)
            QVBoxLayout(g).addWidget(QPushButton("Récents"))
            v.addWidget(g)
        h = QHBoxLayout()
        h.addWidget(QLabel("Taille voulue :"))
        h.addWidget(QPushButton("?"))
        w.taille = QComboBox()
        w.taille.addItems(["1080p", "4K"])
        h.addWidget(w.taille)
        v.addLayout(h)
        w.b_payant = QPushButton("Fabriquer les plans")
        v.addWidget(w.b_payant)
        w.show()
        app.processEvents()
        return w

    def test_onglets_lignes_doublons(self):
        from app import aide_pilote as AP, aide_pilotage as P
        w = self.fenetre()
        el = AP.elements(w)
        textes = [(g, t) for g, t, _w in el]
        self.assertIn(("onglet", "Mouvements"), textes)
        self.assertIn(("ligne", "Pilote Maxime"), textes)
        self.assertIn(("bouton", "Récents (Style)"), textes)          # deux « Récents » : le cadre les distingue
        self.assertIn(("bouton", "Récents (Voix)"), textes)
        self.assertIn(("liste", "Taille voulue"), textes)              # le texte d'avant, même un bouton plus loin
        self.assertNotIn(("bouton", "Bouton du second onglet"), textes)
        self.assertTrue(AP.faire({"onglet": "Mouvements"}))
        app.processEvents()
        self.assertTrue(AP.visible({"bouton": "Bouton du second onglet"}))
        AP.faire({"onglet": "Personnages"})
        self.assertTrue(AP.faire({"ligne": "Directrice"}))
        self.assertEqual(w.liste.currentItem().text(), "Directrice")
        self.assertTrue(AP.faire({"ligne": "Pilote Maxime", "valeur": True}))
        self.assertEqual(w.ouverts, ["Pilote Maxime"])
        self.assertTrue(AP.montrer({"ligne": "Directrice"}))
        self.assertIn("onglets : Personnages | Mouvements", AP.decrire())
        self.assertTrue(P.est_payant({"bouton": "Fabriquer les plans"}))   # pas de prix dans le texte, mais il lance une dépense
        self.assertFalse(P.est_payant({"bouton": "Récents (Voix)"}))
        w.close()

    def test_fenetres_de_la_fabrique_nommees(self):
        """Les champs importants des fenêtres que l'assistante pilote ont un nom (sinon elle ne peut pas les remplir)."""
        from app import aide_pilote as AP
        self.ed.assistant_creation()
        app.processEvents()
        d = next(x for x in AP.fenetres() if type(x).__name__ == "DialogueAssistant")
        noms = [t for g, t, _w in AP.elements(d) if g == "champ"]
        self.assertIn("Que voulez-vous faire ?", noms)
        self.assertIn("Dites-le en clair", noms)
        d.close()
        self.ed.fabrique_musique()
        app.processEvents()
        d = next(x for x in AP.fenetres() if type(x).__name__ == "DialogueFabriqueMusique")
        noms = [t for g, t, _w in AP.elements(d) if g in ("champ", "liste")]
        for n in ("Famille de style", "Style", "Tonalité", "Voix", "Phrase"):
            self.assertIn(n, noms)
        d.close()


if __name__ == "__main__":
    unittest.main()
