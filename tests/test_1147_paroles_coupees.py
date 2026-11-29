"""1.4.16 (Philippe, 29/11 : paroles finies sur « Le ciel s' ») : une réponse coupée est complétée."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import paroles as PA, ia


class TestParoles(unittest.TestCase):
    def test_suite_demandee(self):
        reponses = ["[verse]\nOn avance, on avance\nLe ciel s'", "ouvre sur nos pas\n[outro]\nOn avance encore"]
        vus = []

        def faux(params, consignes, texte, images=None, json_attendu=False, max_jetons=4000):
            vus.append(texte)
            ia.dernier["coupe"] = len(vus) == 1
            return reponses[len(vus) - 1]
        anc = ia.demander
        ia.demander = faux
        try:
            r = PA.ecrire("le futur", "", "fr", "auto", 60, {"x": 1}, "cloud")
        finally:
            ia.demander = anc
        self.assertEqual(len(vus), 2)
        self.assertIn("Le ciel s'ouvre sur nos pas", r)
        self.assertIn("[outro]", r)

    def test_entiere_pas_de_suite(self):
        n = []

        def faux(*a, **k):
            n.append(1)
            ia.dernier["coupe"] = False
            return "[verse]\nOn avance, on avance"
        anc = ia.demander
        ia.demander = faux
        try:
            PA.ecrire("x", "", "fr", "auto", 30, {}, "cloud")
        finally:
            ia.demander = anc
        self.assertEqual(len(n), 1)
        self.assertTrue(PA.semble_coupe("Le ciel s'"))
        self.assertFalse(PA.semble_coupe("on avance"))


if __name__ == "__main__":
    unittest.main()
