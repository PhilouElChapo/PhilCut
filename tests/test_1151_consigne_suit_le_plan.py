"""1.4.33 (Philippe, 02/12) : dans « Régler moi-même », la consigne rédigée par PhilCut suit le texte du plan ; une consigne
retouchée à la main est gardée avec un avertissement ; en construction pas à pas, « Couper en deux plans » n'est plus
proposé (il casserait la chaîne des plans gardés)."""
import time
import unittest

import commun
from app import sequence_ia as Q

app = commun.application()


def _attendre(cond, delai=6):
    fin = time.time() + delai
    while time.time() < fin:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


class TestConsigneSuitLePlan(unittest.TestCase):
    def setUp(self):
        from app.fenetre import Fenetre
        from app.dialogues_sequence import DialogueSequence
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        self.anc = Q._anglais
        Q._anglais = lambda t, traduire=True: t
        seq = Q.nouvelle("16:9")
        seq["plans"] = [Q.plan("Directrice entre et va jusqu'à son bureau", [], "", 5)]
        self.d = DialogueSequence(ed, seq)
        self.d.liste.setCurrentRow(0)
        app.processEvents()

    def tearDown(self):
        Q._anglais = self.anc
        self.d.close()

    def test_la_consigne_de_philcut_est_reecrite(self):
        d = self.d
        d._rediger()
        self.assertIn("va jusqu'à son bureau", d.seq["plans"][0]["consigne"])
        d.p_action.setPlainText("Directrice regarde par la fenêtre")
        self.assertTrue(_attendre(lambda: "regarde par la fenêtre" in d.seq["plans"][0].get("consigne", "")),
                        "la consigne est réécrite d'après le nouveau texte")
        self.assertNotIn("va jusqu'à son bureau", d.seq["plans"][0]["consigne"])

    def test_une_consigne_retouchee_est_gardee(self):
        d = self.d
        d._rediger()
        d.p_consigne.anglais.setPlainText("My own prompt.")
        app.processEvents()
        d.p_action.setPlainText("Directrice regarde par la fenêtre")
        _attendre(lambda: False, 1.6)
        self.assertEqual(d.seq["plans"][0]["consigne"], "My own prompt.", "ce que l'utilisateur a écrit n'est pas perdu")
        self.assertTrue(d.p_consigne.etat.text(), "mais il est prévenu")

    def test_pas_de_couper_en_deux_en_pas_a_pas(self):
        d = self.d
        d.p_action.setPlainText("Directrice contourne le bureau et s'assoit")
        app.processEvents()
        self.assertTrue(d._alerte_actions(d.seq["plans"][0]))
        d.seq["pas_a_pas"] = True
        self.assertFalse(d._alerte_actions(d.seq["plans"][0]))


if __name__ == "__main__":
    unittest.main()
