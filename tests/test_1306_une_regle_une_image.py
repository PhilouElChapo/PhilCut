"""1.4.236 (Philippe, 30/12) : une seule règle pour le moteur conseillé (nos notes), « Partir d'une image » et ses trois choix, la vraie image d'une
pièce de tenue."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import assistant_creation as A, bibliotheque_creations as B, choix_moteur as CM, tenue_composee as TC
from test_1276_trace_deplacements import image

TOUS = ["muse-2-ref", "grok-15-ref", "kling-o3-ref", "seedance-26-flash-ref"]


class Regle(unittest.TestCase):
    def test_intention_et_conseil(self):
        for phrase, quoi, qui in (("Elle marche, contourne le bureau et arrive au fauteuil.", "trajet", "muse"), ("Elle sourit.", "visages", "muse"),
                                  ("Elle ouvre l'ordinateur.", "placement", "muse"), ("Elle regarde la mer.", "simple", "grok")):
            pl = {"action": phrase, "personnages": ["Manager"]}
            self.assertEqual(CM.intention(pl), quoi, phrase)
            ident, raison = CM.conseil(TOUS, [CM.intention(pl)])
            self.assertEqual(CM.famille(ident), qui, phrase)
            self.assertTrue(raison)
        self.assertEqual(CM.conseil([], ["trajet"]), ("", ""))
        self.assertEqual(CM.conseil(["grok-15-ref"], ["trajet"])[0], "grok-15-ref")          # Grok seul : il reste proposé

    def test_assistant_meme_regle(self):
        p = {"clef_xai": "x", "clef_fal": "a:b"}
        seq = {"personnages": [{"nom": "Manager"}], "plans": [{"action": "Elle se lève, marche et contourne le bureau.", "personnages": ["Manager"]}]}
        self.assertEqual(CM.famille(A.moteur_conseille(p, seq)), "muse")
        seq["plans"][0]["action"] = "Elle regarde la mer."
        self.assertEqual(CM.famille(A.moteur_conseille(p, seq)), "grok")


class Outils(unittest.TestCase):
    def setUp(self):
        from app.fenetre import Fenetre
        self.f = Fenetre()
        self.f.bienvenue = lambda *a, **k: None
        self.ed = self.f.nouveau_projet("16:9")

    def test_partir_d_une_image(self):
        from app.dialogues_image_depart import DialogueImageDepart
        ed, im = self.ed, image()
        d = DialogueImageDepart(ed)
        self.assertFalse(d.boutons["video"].isEnabled())
        d.poser(im)
        d.show()
        app.processEvents()
        self.assertLessEqual(d.height(), 700)
        if os.environ.get("PHILCUT_VUE"):
            d.grab().save(os.environ["PHILCUT_VUE"])
        d.prendre("video")
        self.assertEqual((d.quoi, d.chemin), ("video", im))
        v = ed.partir_d_une_image(im, "video")
        self.assertEqual(v.depart, im)
        v.hide()
        self.assertIsNone(ed.partir_d_une_image(im, "transition"))                           # aucun plan avant : c'est dit, rien n'est posé
        self.assertFalse(ed.projet.clips)

        def poser(chemins):                                                                  # l'import, sans attendre le calcul
            m = ed.projet.ajouter_media(chemins[0], {"genre": "image", "duree": 5})
            c = ed.ajouter_a_la_timeline(m["id"], *ed._piste_depot[:2])
            ed._piste_depot, apres = None, ed._apres_depot
            apres(c)
        with mock.patch.object(ed, "importer", poser), mock.patch.object(ed, "atelier_ia") as atelier, mock.patch.object(ed, "plan_liaison") as liaison:
            ed.partir_d_une_image(im, "mise")
            atelier.assert_called_once_with("video")
            a = ed.projet.clips[0]
            ed.timeline.aller_a(1.0)
            ed.timeline.scene().clearSelection() if hasattr(ed.timeline, "scene") and callable(ed.timeline.scene) else None
            ed.partir_d_une_image(image(), "transition")
            self.assertEqual(liaison.call_args[0][0]["id"], a["id"])
            self.assertEqual(len(ed.projet.clips), 2)

    def test_vraie_image_d_une_piece(self):
        from app.dialogues_tenue_composee import DialogueComposer
        from PySide6.QtWidgets import QWidget
        w = QWidget()
        w.params = self.ed.params
        with mock.patch.object(B, "dossier", return_value=tempfile.mkdtemp()):
            d = DialogueComposer(w, {"pour": "f", "pieces": [{"piece": "jupe", "matiere": "cuir", "couleur": "noir"}]}, True)
            d.onglets.setCurrentIndex(1)
            d.liste.setCurrentRow(0)
            self.assertTrue(d.b_vraie.isEnabled())
            d._lancer = lambda travail, _t, _a, fini: fini(travail())
            with mock.patch.object(TC, "dessiner", return_value=image()) as g, mock.patch.object(TC, "traduire", lambda c: c):
                d.dessiner_piece()
            self.assertEqual(len(g.call_args[0][1]["pieces"]), 1)
            p = d.compo["pieces"][0]
            self.assertEqual((p["piece"], TC.famille(p)), (TC.PERSO, "jupe"))
            self.assertTrue(os.path.isfile(p["image"]))
            self.assertEqual(len(B.lister(w.params, "tenue")), 1)
            self.assertIn("jupe", TC.description(d.compo).lower())


if __name__ == "__main__":
    unittest.main()
