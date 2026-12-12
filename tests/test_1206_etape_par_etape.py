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


    def test_retirer_l_etape(self):
        """1.4.108 (Philippe, 13/12 : une étape « Pilote Maxime » ajoutée en fin, « impossible de la supprimer »)."""
        dl = self.dl
        dl._fin_ia((self.a, "", []), None)
        self.assertFalse(dl.b_retirer_etape.isEnabled())
        dl.etapes.setCurrentRow(2)
        self.assertTrue(dl.b_retirer_etape.isEnabled())
        vu = {}

        def corriger(params, a, remarque="", erreur=""):
            vu["remarque"] = remarque
            b = dict(a)
            b["libre"] = dict(a["libre"], plan=a["libre"]["plan"][:2])
            return b
        with mock.patch.object(ML, "corriger", corriger), \
                mock.patch.object(type(dl), "_verifier_et_apercu", lambda s, t, a: (a, "", [])):
            self.assertTrue(dl.retirer_etape())
            dl.tache.wait(10000)
            self.attendre(lambda: "remarque" in vu and dl.etapes.count() == 2)
        self.assertIn("REMOVE step 3", vu["remarque"])
        self.assertIn("overrides the original description", vu["remarque"])
        self.assertEqual(dl.etapes.count(), 2)

    def test_nom_de_bibliotheque_pas_un_titre(self):
        from app import motion_pro as MP
        dl = self.dl
        dl.description.setPlainText("deux pilotes cartoon saluent")
        e = {"nom": "Pilote Maxime", "genre": "personnage"}
        with mock.patch("app.dialogues_bibliotheque_creations.choisir_entree", return_value=e):
            dl.citer_biblio()
        t = dl.description.toPlainText()
        self.assertTrue(t.startswith("deux pilotes cartoon saluent\n"))
        self.assertIn("Pilote Maxime (à utiliser, pas un texte à afficher)", t)
        c = MP.consigne_ressources({"ressources": {"images": {"pilote_maxime": {"en": "pilot", "nom_biblio": "Pilote Maxime"}}}})
        self.assertIn("never write these names on screen", c)
        self.assertIn("never a reason to add a scene", MP._texte_biblio([{"id": "m", "nom": "Pilote Maxime", "genre": "personnage",
                                                                           "description": "pilote"}]))


if __name__ == "__main__":
    unittest.main()
