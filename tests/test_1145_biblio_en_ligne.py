"""1.4.9 (Philippe, 29/11) : bibliothèque de créations : style musical, voix et style visuel cherchés en ligne comme pour
créer une musique ; style visuel décrit d'après une image ou une vidéo (jamais un visage)."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtWidgets import QPushButton, QWidget
from app import assistant_creation as A


def _dialogue(genre):
    from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations
    ed = QWidget()
    ed.params = {}
    d = DialogueBibliothequeCreations(ed)
    d.nouveau(genre)
    return d


def _boutons(d):
    return [b.text() for b in d.findChildren(QPushButton)]


class TestEnLigne(unittest.TestCase):
    def test_boutons(self):
        for g in ("style_musical", "voix", "style_visuel"):
            d = _dialogue(g)
            self.assertIn("Chercher en ligne…", _boutons(d), g)
            d.hide()
        self.assertIn("D'après une image ou une vidéo…", _boutons(_dialogue("style_visuel")))

    def test_timbre_demande_accord(self):
        d = _dialogue("voix")
        d.chercher_en_ligne("timbre")
        self.assertIn("accord", d.etat.text())

    def test_style_visuel_decrit(self):
        from PIL import Image
        f = os.path.join(tempfile.mkdtemp(), "ref.png")
        Image.new("RGB", (320, 180), (200, 120, 40)).save(f)
        vu = {}

        def faux(params, consigne, texte, images=(), niveau="claude", max_jetons=3000):
            vu["consigne"], vu["images"] = consigne, images
            return {"description": "Lumière chaude de fin de journée, grain léger.", "en": "Warm late-day light, light grain."}
        anc = A.demander
        A.demander = faux
        try:
            d = _dialogue("style_visuel")
            d._test_oui = True
            d.style_visuel_depuis(f)
            import time
            fin = time.time() + 5
            while time.time() < fin and "Lumière" not in d.desc.texte():
                app.processEvents()
                time.sleep(0.02)
        finally:
            A.demander = anc
        self.assertIn("Jamais qui sont les personnes", vu["consigne"])
        self.assertEqual(vu["images"], [f])
        self.assertIn("Lumière chaude", d.desc.texte())


if __name__ == "__main__":
    unittest.main()
