"""1.4.154 (Philippe, 16/12 22h36) : le reel ne reste plus bloqué (avancement, Arrêter) ; bibliothèque : pastilles par genre,
ce qu'est un style ou un modèle, fidélité de la voix (gras / ✦ inventé), phrase d'essai, voix entraînée dans « Continuer avec
ma voix »."""
import os, shutil, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import bibliotheque_creations as B, moteur, voix as V, voix_familles as VF
from app.dialogues_bibliotheque_creations import icone_entree, texte_fidelite, DialogueBibliothequeCreations


class Bibliotheque(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1245-")
        self.son = os.path.join(self.d, "son1.wav")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=200:d=4", self.son])
        self.params = {}

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def entree(self, nom, fichiers, donnees):
        e = B.garder(self.params, "voix", nom, "", fichiers, donnees)
        self.addCleanup(lambda: B.retirer(self.params, e))
        return e

    def test_pastilles(self):
        for g in ("voix", "style_musical", "modele_musique"):
            e = {"genre": g, "fichiers": {}, "donnees": {}}
            ic = icone_entree(e)
            self.assertIsNotNone(ic, g)

    def test_fidelite(self):
        modele = os.path.join(self.d, "modele_entraine.pth")
        open(modele, "wb").write(b"x")
        e = {"genre": "voix", "fichiers": {"son1": self.son, "modele_entraine": modele}, "donnees": {"accord": True}}
        t = texte_fidelite(e, self.son)
        self.assertIn("<b>presque identique à votre voix (voix entraînée)</b>", t)
        self.assertIn("✦", t)
        e2 = {"genre": "voix", "fichiers": {}, "donnees": {}}
        t2 = texte_fidelite(e2, None)
        self.assertNotIn("<b>presque", t2)
        self.assertIn("voix inventée par l'IA", t2)

    def test_voix_entrainee_dans_continuer(self):
        modele = os.path.join(self.d, "modele_entraine.pth")
        open(modele, "wb").write(b"x")
        e = self.entree("Narration 1245", {"son1": self.son, "modele_entraine": modele}, {"accord": True, "role": "narration"})
        noms = [x["nom"] for x in VF.voix_parlees(self.params)]
        self.assertIn("Narration 1245 (voix entraînée)", noms)
        sans = self.entree("Sans accord 1245", {"son1": self.son}, {"accord": False})
        self.assertFalse(any(n.startswith("Sans accord 1245") for n in [x["nom"] for x in VF.voix_parlees(self.params)]))

    def test_fiche_et_phrase(self):
        e = self.entree("Voix 1245 fiche", {"son1": self.son}, {"accord": True, "role": "narration",
                                                                 "voix_decrite": {"fr": "voix grave et posée"}})
        from PySide6.QtWidgets import QWidget
        ed = QWidget()
        ed.params = self.params
        dlg = DialogueBibliothequeCreations(ed)
        dlg._test_oui = True
        dlg.courante = e
        dlg._detail()
        self.assertEqual(dlg.desc.texte(), "voix grave et posée")
        self.assertIn("Fidélité", dlg.lb_fidelite.text())
        ref = e["fichiers"]["son1"]                      # la bibliothèque garde sa copie
        self.assertEqual(dlg._reference_voix(dlg.courante), ref)
        vus = []
        import app.voix as VX
        orig = VX.lire_ma_voix

        def faux(texte, sortie, params, ref, **k):
            vus.append((texte, ref))
            shutil.copy(self.son, sortie)
            return sortie
        VX.lire_ma_voix = faux
        dlg.ecouter = lambda ch: dlg.etat.setText("▶ " + ch)       # pas de QMediaPlayer dans les essais
        try:
            t = dlg.phrase_essai(texte="Un essai de phrase.")
            t.wait(20000)
            t0 = time.time()
            while "Lecture" not in dlg.etat.text() and "▶" not in dlg.etat.text() and time.time() - t0 < 10:
                app.processEvents()
        finally:
            VX.lire_ma_voix = orig
        self.assertEqual(vus, [("Un essai de phrase.", ref)])
        self.assertIn("Un essai de phrase.", dlg.lb_detail_essai.text())
        dlg.arreter_ecoute()

    def test_description_automatique(self):
        """1.4.155 : un son ajouté à une voix sans description la fait décrire toute seule."""
        from unittest import mock
        from PySide6.QtWidgets import QWidget
        e = self.entree("Voix 1245 auto", {}, {"accord": True, "role": "narration"})
        ed = QWidget()
        ed.params = self.params
        dlg = DialogueBibliothequeCreations(ed)
        dlg.courante = e
        dlg._detail()
        with mock.patch("app.creatif.separation_manquante", lambda p: "pas de séparateur"), \
                mock.patch("app.musique_ia.decrire_voix", lambda ch, p=None, a=None: {"fr": "voix grave", "en": "deep voice"}), \
                mock.patch("app.widgets.ouvrir_fichiers", lambda *a, **k: [self.son]):
            dlg.ajouter_fichier()
            t0 = time.time()
            while "Voix décrite" not in dlg.etat.text() and time.time() - t0 < 15:
                app.processEvents()
                time.sleep(0.02)
        self.assertIn("voix grave", dlg.etat.text())
        x = B.lire(self.params, "voix", e["id"])
        self.assertEqual(x["donnees"]["voix_decrite"]["fr"], "voix grave")
        self.assertEqual(x["description"], "voix grave")


class Enregistreur(unittest.TestCase):
    def test_attend_le_fichier(self):
        """1.4.155 (Philippe, 16/12 23h20 : « je fais Arrêter et rien ne se passe ») : on attend l'arrêt réel et un fichier
        stable, à l'endroit où Qt l'a vraiment écrit."""
        from unittest import mock
        from PySide6.QtCore import QUrl
        from app import dialogues_voix as DV
        d = tempfile.mkdtemp(prefix="philcut-t1245e-")
        self.addCleanup(lambda: shutil.rmtree(d, ignore_errors=True))
        vrai = os.path.join(d, "vrai.wav")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=200:d=3", vrai])
        with mock.patch.object(DV, "micros", lambda: ([], None)):
            dlg = DV.DialogueEnregistrement(None, {}, 0.0, None)

        class FauxEnr:
            class RecorderState:
                StoppedState = 0
            etat = 1

            def recorderState(self):
                return self.etat

            def actualLocation(self):
                return QUrl.fromLocalFile(vrai)

            def stop(self):
                self.etat = 0
        dlg.enregistreur = FauxEnr()
        dlg.chemin = os.path.join(d, "demande.wav")             # Qt a écrit ailleurs
        dlg._preparer_apres = lambda jouer=False: setattr(dlg, "_prepare", True)
        dlg.minuteur.stop()
        dlg.apercu = None
        dlg.enregistreur.stop()
        dlg._attente = {"n": 0, "taille": -1}
        for _i in range(3):
            dlg._attendre_fichier()
        self.assertEqual(dlg.chemin, vrai)
        self.assertTrue(getattr(dlg, "_prepare", False))


class Reel(unittest.TestCase):
    def test_arreter_rend_la_main(self):
        from app.dialogues_reel_voix import DialogueReelVoix
        dlg = DialogueReelVoix(None, {}, None)
        t = dlg._lancer(lambda tache: [time.sleep(0.05) for _i in range(200) if not tache.arret], "Long", lambda r: None)
        app.processEvents()
        self.assertFalse(dlg.b_micro.isEnabled())
        self.assertFalse(dlg.b_arreter.isHidden())
        dlg.arreter()
        self.assertTrue(dlg.b_micro.isEnabled())
        self.assertTrue(dlg.b_arreter.isHidden())
        t.wait(15000)

    def test_avancement_amelioration(self):
        d = tempfile.mkdtemp(prefix="philcut-t1245r-")
        self.addCleanup(lambda: shutil.rmtree(d, ignore_errors=True))
        src = os.path.join(d, "p.wav")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=180:d=6", src])
        vu = []
        V.rendu_ecoute(src, ["a_studio"], os.path.join(d, "e.wav"), progression=vu.append)
        self.assertTrue(vu and vu[-1] > 0.5)


if __name__ == "__main__":
    unittest.main()
