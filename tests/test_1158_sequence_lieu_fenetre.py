"""1.4.41 (Philippe, 02/12 23h20, Séquence IA de la Directrice) : « une fois de plus le lieu a disparu » au plan 3 (la case
était vide alors que la vidéo recevait bien le seul lieu de la création) ; « les boutons du bas ne rentrant pas dans la
fenêtre, elle bouge » ; l'explication de Grok parlait de fal.ai."""
import unittest

import commun  # noqa: F401
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from app import sequence_ia as Q


def _fenetre(pt=None):
    from app.fenetre import Fenetre
    from app import dialogues_sequence as DS
    if pt:
        fo = app.font()
        fo.setPointSizeF(pt)
        app.setFont(fo)
    f = Fenetre()
    f.bienvenue = lambda *a, **k: None
    ed = f.nouveau_projet("16:9")
    seq = Q.nouvelle("16:9")
    seq["lieux"] = [{"nom": "Bureau Phimax", "description": "bureau", "images": []}]
    seq["plans"] = [{"action": "Directrice entre", "personnages": [], "lieu": "", "duree": 5},
                    {"action": "Directrice s'assoit, se tourne vers nous", "personnages": [], "lieu": "", "duree": 7}]
    return DS.DialogueSequence(ed, seq)


class TestSequenceLieuFenetre(unittest.TestCase):
    def tearDown(self):
        fo = app.font()
        fo.setPointSizeF(9)
        app.setFont(fo)

    def test_lieu_affiche(self):
        d = _fenetre()
        d._montrer_plan(1)
        self.assertEqual(d.p_lieu.currentText(), "Bureau Phimax", "la case montre le lieu que reçoit la vidéo")
        self.assertEqual(d.seq["plans"][1]["lieu"], "Bureau Phimax")
        d.close()

    def test_explication_grok(self):
        d = _fenetre()
        d.moteur.setCurrentIndex(d.moteur.findData("grok-15-ref"))
        d._expliquer_moteur()
        t = d.explication_moteur.text()
        self.assertIn("xAI", t)
        self.assertNotIn("fal.ai", t)
        d.close()

    def test_tient_en_1024_meme_en_grand_texte(self):
        d = _fenetre(12)
        d.show()
        app.processEvents()
        d.b_reduire.show()
        app.processEvents()
        self.assertLessEqual(d.minimumSizeHint().width(), 1024)
        self.assertLessEqual(d.minimumSizeHint().height(), 700, "le haut défile, les boutons restent visibles")
        d.close()


if __name__ == "__main__":
    unittest.main()
