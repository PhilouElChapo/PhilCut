"""1.4.226 (Philippe, 28/12 : « quand je décrivais une tenue je pouvais améliorer par IA, cela a disparu »)."""
import os, sys, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import assistant_idee as I, dialogues_tenues as DT
from app.dialogues_tenue_composee import DialogueLibre


class Ameliorer(unittest.TestCase):
    def essai(self, d, choix):
        d._test_proposition = lambda _d, vieux, neuf, _p: neuf if choix else None
        with mock.patch.object(I, "ameliorer_texte", lambda p, t, quoi, *a: (f"{quoi} : {t}, en laine", "")):
            d.champ.b.click()
            fin = time.time() + 5
            while d.tache is not None and time.time() < fin:
                app.processEvents()
                time.sleep(0.01)

    def test_nouvelle_tenue(self):
        d = DT.DialogueNouvelleTenue(None, {})
        self.assertFalse(d.champ.b.isHidden())
        d.champ.b.click()                                   # rien d'écrit : c'est dit, rien ne part
        self.assertIsNone(d.tache)
        d.desc.setPlainText("jupe noire, collants")
        self.essai(d, False)
        self.assertEqual(d.desc.toPlainText(), "jupe noire, collants")      # je garde mon texte
        self.essai(d, True)
        self.assertEqual(d.desc.toPlainText(), "tenue : jupe noire, collants, en laine")
        self.assertTrue(d.b_garder.isEnabled())
        d.show()
        app.processEvents()
        d.grab().save(os.environ.get("VUE", os.devnull), "PNG")

    def test_tenue_libre(self):
        from PySide6.QtWidgets import QWidget
        parent = QWidget()
        parent.ed, parent.params = None, {}
        d = DialogueLibre(parent)
        d.phrase.setText("robe rouge")
        self.essai(d, True)
        self.assertEqual(d.phrase.text(), "tenue : robe rouge, en laine")
        self.assertIn("collants", I.QUOI["tenue"])


if __name__ == "__main__":
    unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0)
