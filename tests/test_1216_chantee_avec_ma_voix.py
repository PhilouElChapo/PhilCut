"""1.4.122 (Philippe, 13/12 21h27 : « c'est lourd … il faut que ce soit intégré ») : dans la Fabrique musique, « Chantée
avec : Ma voix » refait le chant du morceau créé avec la vraie voix gardée dans la bibliothèque, tout seul après la création."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtWidgets import QApplication
from app import bibliotheque_creations as B, labo_local as LL


class ChanteeAvecMaVoix(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.voix = commun.musique_test(self.d, "ma_voix.mp3", duree=4)
        self.params = {}
        self.e = B.garder(self.params, "voix", "Philippe 1216", "ma voix", {"voix_seule": self.voix}, {"accord": True})
        self.voix = self.e["fichiers"]["voix_seule"]                    # copié dans la bibliothèque

    def tearDown(self):
        try:
            B.retirer(self.params, self.e)
        except Exception:
            pass

    def _dialogue(self):
        from app.dialogues_musique_ia import DialogueFabriqueMusique
        return DialogueFabriqueMusique(None, self.params)

    def test_liste_et_souvenir(self):
        d = self._dialogue()
        noms = [d.ma_voix.itemText(i) for i in range(d.ma_voix.count())]
        self.assertTrue(any("Philippe 1216" in n for n in noms), noms)
        d.ma_voix.setCurrentIndex(d.ma_voix.findData(self.e["id"]))
        self.assertEqual(self.params["musique_ma_voix"], self.e["id"])
        self.assertEqual(d.ref_ma_voix(), self.voix)
        d2 = self._dialogue()
        self.assertEqual(d2.ma_voix.currentData(), self.e["id"])        # le choix reste
        d.close(), d2.close()

    def test_enchaine_apres_creation(self):
        d = self._dialogue()
        d.ma_voix.setCurrentIndex(d.ma_voix.findData(self.e["id"]))
        morceau = commun.musique_test(self.d, "cree.mp3", duree=3)
        vu = {}

        def chanter(src, ref, sortie, *a, **k):
            vu.update(src=src, ref=ref)
            import shutil
            shutil.copy(src, sortie)
            return sortie
        with mock.patch.object(LL, "manque", lambda g: ""), mock.patch.object(LL, "chanter_avec_ma_voix", chanter):
            d._fini({"instrumental": False}, (morceau, {}), None)
            fin = time.time() + 20
            while not str(d.resultat).endswith("_ma_voix.wav") and time.time() < fin:
                QApplication.processEvents()
                time.sleep(0.02)
        self.assertEqual(vu, {"src": morceau, "ref": self.voix})
        self.assertTrue(d.resultat.endswith("_ma_voix.wav"))
        d.close()

    def test_voix_du_moteur_par_defaut(self):
        d = self._dialogue()
        self.assertEqual(d.ma_voix.currentData(), "")
        self.assertIsNone(d.ref_ma_voix())
        d.close()


if __name__ == "__main__":
    unittest.main()
