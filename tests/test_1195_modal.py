"""1.4.96 : jeton Modal dans Préférences › IA (coffre du système), vérifié sur clic."""
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import calcul_modal as CM, config


class Modal(unittest.TestCase):
    def test_jeton(self):
        self.assertEqual(CM.jeton(" ak-1 : as-2 "), ("ak-1", "as-2"))
        self.assertIsNone(CM.jeton("ak-1"))
        self.assertIsNone(CM.jeton("ak-1:"))
        self.assertFalse(CM.verifier("sans-deux-points")[0])

    def test_coffre(self):
        self.assertIn("clef_modal", config.Parametres.CLEFS_COFFRE, "le jeton va dans le coffre, jamais en clair")

    def test_verifier(self):
        if not CM.disponible():
            ok, t = CM.verifier("ak-1:as-2")
            self.assertFalse(ok)
            self.assertIn("prochaine version", t)
            return
        from modal.client import Client
        with mock.patch.object(Client, "verify", lambda *a, **k: None):
            self.assertTrue(CM.verifier("ak-1:as-2")[0])
        with mock.patch.object(Client, "verify", side_effect=Exception("Token invalid")):
            ok, t = CM.verifier("ak-1:as-2")
            self.assertFalse(ok)
            self.assertIn("refuse", t)

    def test_preferences(self):
        from app.preferences import DialoguePreferences
        from app.config import Parametres
        from PySide6.QtWidgets import QWidget, QMessageBox
        pa = Parametres()
        pa["synchro_secrets"] = False
        fen = QWidget()
        d = DialoguePreferences(fen, pa)
        d.clef_modal.setText("ak-1:as-2")
        with mock.patch.object(CM, "verifier", lambda t: (True, "ok")), \
                mock.patch.object(QMessageBox, "information", lambda *a: None):
            self.assertTrue(d._verifier_modal())
        d.valider()
        self.assertEqual(pa["clef_modal"], "ak-1:as-2")


if __name__ == "__main__":
    unittest.main()
