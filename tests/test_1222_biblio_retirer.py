"""1.4.125 (Philippe, 13/12 22h07) : « Retirer ne fonctionne plus » (un son écouté tenait son fichier ouvert sous Windows) ;
« comment reprendre proprement la fiche en supprimant des informations » (retirer un fichier de la fiche)."""
import os, shutil, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import bibliotheque_creations as B


class Retirer(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        self.a = commun.musique_test(d, "voix_seule.mp3", duree=2)
        self.b = commun.musique_test(d, "extrait.mp3", duree=2)
        self.params = {}
        self.e = B.garder(self.params, "voix", "Essai 1222", "", {"voix_seule": self.a, "extrait": self.b}, {"accord": True})

    def tearDown(self):
        try:
            B.retirer(self.params, self.e)
        except Exception:
            pass

    def test_retirer_avec_fichier_ouvert(self):
        vrai = shutil.move
        with mock.patch.object(shutil, "move", side_effect=OSError("fichier ouvert (Windows)")):
            self.assertTrue(B.retirer(self.params, self.e))
        self.assertIsNone(next((x for x in B.lister(self.params, "voix") if x["id"] == self.e["id"]), None))
        corb = os.path.join(B.dossier(self.params), "_corbeille", "voix", self.e["id"], "fiche.json")
        self.assertTrue(os.path.exists(corb))

    def test_retirer_un_fichier(self):
        neuve = B.retirer_fichier(self.params, self.e, "extrait")
        self.assertEqual(set(neuve["fichiers"]), {"voix_seule"})
        self.assertEqual(set(B.lire(self.params, "voix", self.e["id"])["fichiers"]), {"voix_seule"})
        self.assertEqual(neuve["nom"], "Essai 1222")

    def test_fenetre(self):
        from app.fenetre import Fenetre
        from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        ed.params.update(self.params)
        d = DialogueBibliothequeCreations(ed)
        d._test_oui = True
        d.remplir(self.e["id"])
        lu = []
        d._lecteur = mock.Mock(stop=lambda: lu.append("stop"), setSource=lambda u: lu.append(u.toString()))   # sans carte son ici
        self.assertIsNotNone(d.retirer_fichier("extrait"))
        self.assertEqual(set(d.courante["fichiers"]), {"voix_seule"})
        d.retirer()
        self.assertIn("stop", lu)                                          # le son écouté lâche son fichier avant
        self.assertIsNone(d.courante)
        self.assertIn("corbeille", d.etat.text())
        d.close()


class EcouterLaVoix(unittest.TestCase):
    def test_essai_puis_fichiers(self):
        import time
        from PySide6.QtWidgets import QApplication, QPushButton
        from app.fenetre import Fenetre
        from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations
        from app import voix as VX
        d0 = tempfile.mkdtemp()
        params = {}
        e = B.garder(params, "voix", "Essai voix 1222", "", {"voix_seule": commun.musique_test(d0, "v.mp3", duree=2),
                                                             "extrait": commun.musique_test(d0, "x.mp3", duree=2)}, {"accord": True})
        self.addCleanup(lambda: B.retirer(params, e))
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        d = DialogueBibliothequeCreations(ed)
        d.remplir(e["id"])
        b = next(x for x in d.findChildren(QPushButton) if "Ecouter" in x.text())
        actions = [a.text() for a in b.menu().actions() if a.text()]
        self.assertIn("telle que PhilCut", actions[0])                    # d'abord la voix comme elle sert
        self.assertIn("phrase de mon choix", actions[1])                 # 1.4.154 : une phrase à dire
        self.assertTrue(all(a.startswith("Fichier de la fiche") for a in actions[2:]))
        vu, joue = {}, []
        d.ecouter = lambda ch: joue.append(ch)

        def dire(texte, sortie, params_, reference, *a, **k):
            vu.update(ref=reference)
            shutil.copy(reference, sortie)
            return sortie
        with mock.patch.object(VX, "lire_ma_voix", dire):
            t = d.essai_voix()
            fin = time.time() + 15
            while (t.isRunning() or not joue) and time.time() < fin:
                QApplication.processEvents()
                time.sleep(0.02)
        self.assertEqual(vu["ref"], e["fichiers"]["voix_seule"])
        self.assertTrue(joue and joue[0].endswith("essai_voix.wav"))
        d.close()


if __name__ == "__main__":
    unittest.main()
