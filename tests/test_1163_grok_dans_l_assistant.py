"""1.4.54 (Philippe, 06/12 11h29 : « nos découvertes sur Grok doivent être intégrées à notre fabrication IA ») : consigne
courte, personnes qui entrent d'abord, instants clés, images d'une personne dites ensemble."""
import os
import tempfile
import unittest

import commun  # noqa: F401
commun.application()
from app import generateurs_video as GV, pas_a_pas as P, sequence_ia as Q


def _png(chemin):
    from PySide6.QtGui import QImage, QColor
    img = QImage(64, 36, QImage.Format_RGB32)
    img.fill(QColor(60, 90, 120))
    img.save(chemin)
    return chemin


def _seq(d, moteur="grok-15-ref"):
    gens = []
    for nom, desc in (("Amie", "femme brune, manteau de fourrure"), ("Maxime", "pilote, cheveux poivre et sel"),
                      ("Inconnu", "homme en gilet jaune")):
        p = {"nom": nom, "genre": "personne", "description": desc}
        if nom != "Inconnu":
            p["planche"] = _png(os.path.join(d, f"fiche_{nom}.png"))
            p["gros_plans"] = [_png(os.path.join(d, f"gros_{nom}.png"))]
        gens.append(p)
    return {"id": "t1163", "moteur": moteur, "format": "16:9", "personnages": gens, "lieux": [], "pas_a_pas": True,
            "dossier": d, "voix": "aucune",
            "plans": [{"action": "Amie sourit", "personnages": ["Amie"], "duree": 6, "image": _png(os.path.join(d, "dep.png"))},
                      {"action": "Maxime serre la main de Amie", "personnages": ["Amie", "Maxime", "Inconnu"], "duree": 8,
                       "visages": ["Amie", "Maxime"], "camera": "Plan moyen, fixe,"}]}


class TestConsigneCourte(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.params = {"clef_xai": "x", "clef_fal": "a:b"}

    def test_grok_court_sans_decrire_qui_a_ses_images(self):
        seq = _seq(self.d)
        c = Q.consigne(seq, seq["plans"][1], self.params, traduire=False)
        self.assertIn("Animate the exact scene of the first frame", c)
        self.assertIn("poivre et sel", c, "1.4.55 : la description reste avec les images (Philippe, 06/12 12h54)")
        self.assertIn("fourrure", c)
        self.assertIn("gilet jaune", c)
        self.assertIn("Character A, Character B face the camera", c)
        for mot in (" no ", "never", "Nobody", "not "):
            self.assertNotIn(mot, c, "tout par l'affirmative")
        self.assertLess(len(c), 900)

    def test_autre_moteur_inchange(self):
        seq = _seq(self.d, "kling-o3-ref")
        c = Q.consigne(seq, seq["plans"][1], self.params, traduire=False)
        self.assertIn("poivre et sel", c)
        self.assertIn("One single simple action", c)

    def test_ceux_qui_entrent_d_abord(self):
        seq = _seq(self.d)
        refs = Q.references_du_plan(seq, seq["plans"][1], sans_objets=True)
        r = Q.references_pour_grok(seq, 1, refs, True)
        self.assertEqual(r[0][0], "Character B", "Maxime entre : il passe d'abord")
        amie = next(im for l, im in r if l == "Character A")
        self.assertEqual(len(amie), 1, "l'amie est déjà sur l'image de départ : une seule image")
        self.assertGreaterEqual(len(r[0][1]), 2)

    def test_images_dites_ensemble_et_instants(self):
        m = GV.modele("grok-15-ref", self.params)
        c = GV.corps_xai(m, "Action: x.", 8, "16:9", "data:d", None,
                         [("Character B", "u1", "gros_plan"), ("Character B", "u2", "fiche"), ("Character A", "u3", "fiche")],
                         False, [("data:k", 5.0)])
        self.assertIn("<IMAGE_0> is the exact first frame. <IMAGE_1> and <IMAGE_2> show Character B", c["prompt"])
        self.assertIn("<IMAGE_3> shows Character A", c["prompt"])
        self.assertEqual(c["keyframes"], [{"image": {"url": "data:k"}, "timestamp_s": 5.0}])

    def test_instant_cle_compose_et_envoye(self):
        from app import ia
        seq = _seq(self.d)
        anc = ia.generer_image_refs
        vus = {}

        def faux(params, consigne, images, **k):
            vus.update(consigne=consigne, images=images)
            return open(seq["plans"][0]["image"], "rb").read()
        ia.generer_image_refs = faux
        Q_d = Q.dossier
        Q.dossier = lambda s: self.d
        try:
            seq["plans"][1]["image"] = seq["plans"][0]["image"]
            img = P.instant_cle(seq, 1, self.params, "Maxime serre la main de Amie", 5)
            with self.assertRaises(ValueError):
                P.instant_cle(seq, 1, self.params, "x", 8)
        finally:
            ia.generer_image_refs, Q.dossier = anc, Q_d
        self.assertTrue(os.path.exists(img))
        self.assertEqual(vus["images"][0], seq["plans"][1]["image"])
        self.assertIn(seq["personnages"][1]["gros_plans"][0], vus["images"][:3], "le visage de Maxime, qui entre, d'abord")
        self.assertIn("character b", vus["consigne"].lower())
        self.assertEqual(seq["plans"][1]["instants"][0]["t"], 5)


class TestEntrees(unittest.TestCase):
    def test_propose_et_compose_le_cadrage(self):
        import sys
        sys.path.insert(0, os.path.dirname(__file__))
        from test_banc_assistant import TestGrokDansLAssistant
        dl = TestGrokDansLAssistant._dl(self, "grok-15-ref")
        seq = dl.seq
        seq["personnages"].append({"nom": "Maxime", "genre": "personne", "description": "pilote"})
        seq["plans"][0]["personnages"] = [seq["personnages"][0]["nom"]]
        seq["plans"][1]["personnages"] = [seq["personnages"][0]["nom"], "Maxime"]
        seq["pas_a_pas"] = True
        anc = P.recadrer
        vus = []
        P.recadrer = lambda s, i, params, c: vus.append(c) or "x.png"
        self.addCleanup(lambda: setattr(P, "recadrer", anc))
        P.etape = (lambda f: (lambda s: {"quoi": "fabriquer", "plan": 1}))(P.etape)
        self.addCleanup(lambda: __import__("importlib").reload(P))
        dl._test_entrees = True
        self.assertFalse(dl._entrees_ok(), "on s'arrête pour regarder l'image")
        TestGrokDansLAssistant._attendre(self, dl)
        self.assertEqual(len(vus), 1)
        self.assertIn("Maxime", vus[0])
        self.assertTrue(dl._entrees_ok(), "une seule proposition par plan")
        dl.close()


if __name__ == "__main__":
    unittest.main()
