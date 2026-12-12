"""1.4.107 (Philippe, 11/12 : « on ne peut pas sélectionner bloc par bloc pour améliorer ») : les étapes du plan s'affichent avec
une image de l'aperçu ; un clic montre l'étape ; « Changer cette étape » ne fait reprendre qu'elle."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import motion_libre as ML


class Etapes(unittest.TestCase):
    def setUp(self):
        from app.fenetre import Fenetre
        self.f = Fenetre()
        self.f.bienvenue = lambda *a, **k: None
        self.dl = self.f.nouveau_projet("16:9").animation_libre()
        self.dl._test_oui = True
        self.d = tempfile.mkdtemp()
        self.video = commun.video_test(self.d, "apercu.mp4", duree=6, son=False)
        a = ML.fiche("avion Phimax")
        a.setdefault("libre", {})["plan"] = [(0, 2, "the plane lands"), (2, 4, "the plane explodes"), (4, 6, "title rises")]
        self.a = a

    def tearDown(self):
        self.dl.close()

    def attendre(self, cond, s=20):
        fin = time.time() + s
        while time.time() < fin and not cond():
            app.processEvents()
            time.sleep(0.05)

    def test_liste_vignettes_et_choix(self):
        dl = self.dl
        dl._fin_ia((self.a, self.video, []), None)
        self.assertTrue(dl.g_etapes.isVisibleTo(dl))
        self.assertEqual(dl.etapes.count(), 3)
        self.assertIn("2–4 s", dl.etapes.item(1).text())
        self.attendre(lambda: not dl.etapes.item(2).icon().isNull())
        self.assertFalse(dl.etapes.item(2).icon().isNull())
        self.assertFalse(dl.b_changer_etape.isEnabled())
        dl.etapes.setCurrentRow(1)
        self.assertTrue(dl.b_changer_etape.isEnabled())

    def test_ne_change_que_l_etape(self):
        dl = self.dl
        dl._fin_ia((self.a, "", []), None)
        self.assertIsNone(dl.changer_etape())                        # aucune étape choisie
        dl.etapes.setCurrentRow(1)
        self.assertIsNone(dl.changer_etape())                        # rien d'écrit
        dl.remarque_etape.setText("l'avion éclate en plus de morceaux")
        vu = {}

        def corriger(params, a, remarque="", erreur=""):
            vu["remarque"] = remarque
            return a
        with mock.patch.object(ML, "corriger", corriger), \
                mock.patch.object(type(dl), "_verifier_et_apercu", lambda s, t, a: (a, "", [])):
            self.assertTrue(dl.changer_etape())
            dl.tache.wait(10000)
            self.attendre(lambda: "remarque" in vu and not dl.remarque_etape.text())
        self.assertIn("ONLY step 2", vu["remarque"])
        self.assertIn("the plane explodes", vu["remarque"])
        self.assertIn("plus de morceaux", vu["remarque"])
        self.assertEqual(dl.etapes.currentRow(), 1)


if __name__ == "__main__":
    unittest.main()
