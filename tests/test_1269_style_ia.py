"""1.4.193 (Philippe, 24/12 21h59) : « Mon style » avec « The Offspring » : PhilCut figé, puis « Pas de proposition »."""
import os, sys, threading, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import styles_ia as S

N = "The Offspring"


class Reponse(unittest.TestCase):
    def test_reponses_presque_justes(self):
        for r in ('{"The Offspring": "fast skate punk, loud guitars"}', '{"The Offspring": {"genre": "fast skate punk", "sound": "loud guitars"}}',
                  '{"The Offspring": ["fast skate punk", "loud guitars"]}', '{"style": "fast skate punk, loud guitars"}',
                  '```json\n{"The Offspring": "fast skate punk, loud guitars",}\n```', "The Offspring: fast skate punk, loud guitars.",
                  '{"genre": "fast skate punk", "sound": "loud guitars"}', "<think>hm {x}</think>fast skate punk, loud guitars"):
            self.assertEqual(S.lire_reponse(r, [N]), {N: "fast skate punk, loud guitars"}, r)

    def test_mots_entiers(self):
        self.assertEqual(S.lire_reponse('{"The Offspring": "anthemic synthesizer, like the Offspring"}', [N])[N], "anthemic synthesizer, like")

    def test_refus_et_plusieurs_noms(self):
        self.assertEqual(S.lire_reponse("I'm sorry, I cannot describe this artist.", [N]), {})
        self.assertEqual(S.lire_reponse("", [N]), {})
        self.assertEqual(S.lire_reponse('{"A b": "x punk", "autre": "y"}', ["A b", "C d"]), {"A b": "x punk"})

    def test_seconde_question(self):
        with mock.patch("app.ia_locale.modele_actif", return_value="vision_leger"), \
                mock.patch("app.ia_locale.generer", side_effect=["{}", "fast skate punk, loud guitars"]) as g:
            self.assertEqual(S.transposer_ia([N], "musique", params={}), {N: "fast skate punk, loud guitars"})
        self.assertNotIn("JSON", g.call_args[0][1])

    def test_dans_la_liste(self):
        S.recharger_catalogue()
        r = S.transposer("une musique à la manière de The Offspring", "musique", {})
        self.assertIn("skate punk", r["ajout"])
        self.assertEqual(r["inconnus"], [])


class Fenetre(unittest.TestCase):
    def essai(self, rep):
        from PySide6.QtWidgets import QWidget
        from app.dialogues_creatif import editer_style
        w, vu = QWidget(), {}

        def lent(*a, **k):
            vu["fil"] = threading.current_thread() is threading.main_thread()
            time.sleep(0.3)
            return rep

        def regarder(d):
            d._nom.setText(N)
            t0 = time.time()
            d._b_ia.click()
            vu["clic"] = time.time() - t0
            self.assertFalse(d._b_ia.isEnabled())
            while d._travail["t"] is not None and time.time() - t0 < 10:
                app.processEvents()
                time.sleep(0.01)
            vu.update(desc=d._desc.toPlainText(), etat=d._etat.text(), pret=d._b_ia.isEnabled(), large=d.minimumSizeHint().width())
            return 0
        w._test_editer = regarder
        with mock.patch.object(S, "transposer_ia", lent):
            self.assertIsNone(editer_style(w, {"clef_claude": "x"}, "musique"))
        return vu

    def test_ne_fige_pas(self):
        vu = self.essai({N: "skate punk"})
        self.assertFalse(vu["fil"])
        self.assertLess(vu["clic"], 0.25)
        self.assertEqual((vu["desc"], vu["pret"]), ("skate punk", True))
        self.assertLess(vu["large"], 1000)

    def test_rien_trouve(self):
        self.assertIn("cloud", self.essai({})["etat"])


if __name__ == "__main__":
    unittest.main()
