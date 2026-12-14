"""1.4.138 (Philippe, 14/12 23h15 : « moteur vidéo Grok, donc tu devrais montrer Grok ») : les lignes de crédit suivent le
moteur vidéo et les cases choisies."""
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()


class Credits(unittest.TestCase):
    def test_lignes(self):
        from app.credit_ia import LignesCredit
        l = LignesCredit({}, ["google", "fal"])
        l.regler(["google", "xai", None, "xai"])
        self.assertEqual(l.visibles(), ["google", "xai"])
        l.regler(["fal"])
        self.assertEqual(l.visibles(), ["fal"])

    def test_clip(self):
        from app.fenetre import Fenetre
        from app.dialogues_clip_groupe import DialogueClipGroupe
        from app import generateurs_video as GV
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        ed.params.update(clef_gemini="g", clef_xai="x", clef_fal="f")
        mods = [m for m in GV.modeles(ed.params, en_ligne=False) if m["id"] in ("grok-15-ref", "kling-3-pro")]
        with mock.patch.object(GV, "disponibles", lambda p: mods), mock.patch("app.clip_groupe.ou_levres", lambda p, pl=None: "local"):
            d = DialogueClipGroupe(ed)
            d.moteur.setCurrentIndex(d.moteur.findData("grok-15-ref"))
            d._maj_credits()
            self.assertIn("xai", d.credits.visibles())
            self.assertNotIn("fal", d.credits.visibles())
            d.moteur.setCurrentIndex(d.moteur.findData("kling-3-pro"))
            self.assertEqual(set(d.credits.visibles()) - {"google"}, {"fal"})
        d.close()


if __name__ == "__main__":
    unittest.main()
