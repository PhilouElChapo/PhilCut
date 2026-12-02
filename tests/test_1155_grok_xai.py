"""1.4.38 : Grok Imagine 1.5 en direct chez xAI (Philippe, 02/12 : « et si on passe en direct API Grok »). Demandes construites
d'après les pages de xAI relevées le 02/12/2026 : POST /v1/videos/generations (image = départ, reference_images = 14 au
plus, last_frame = fin imposée, citées <IMAGE_0>, <IMAGE_1>…), puis GET /v1/videos/{request_id} jusqu'à « done » et
video.url. Aucune demande ne part : le réseau est remplacé."""
import os
import tempfile
import unittest

import commun  # noqa: F401
from app import generateurs_video as GV


def _png(chemin, l=2000, h=1200):
    from PIL import Image
    Image.new("RGB", (l, h), (120, 120, 120)).save(chemin)
    return chemin


class TestGrokXai(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.envois, self.etats = [], [{"status": "pending"}, {"status": "done", "video": {"url": "https://vidgen.x.ai/v.mp4"}}]
        self.anc = (GV._http_xai, GV.telecharger, GV.time.sleep)

        def http(url, cle, corps=None, delai=120):
            if corps is not None:
                self.envois.append((url, corps, cle))
                return {"request_id": "abc"}
            self.assertTrue(url.endswith("/v1/videos/abc"))
            return self.etats.pop(0)
        GV._http_xai = http
        GV.telecharger = lambda url, sortie: (open(sortie, "wb").write(b"x"), sortie)[1]
        GV.time.sleep = lambda s: None
        self.params = {"clef_xai": "xai-essai"}

    def tearDown(self):
        GV._http_xai, GV.telecharger, GV.time.sleep = self.anc

    def test_modeles_et_prix(self):
        r = GV.modele("grok-15-ref", self.params)
        self.assertEqual(r["fournisseur"], "xai")
        self.assertEqual(r["modele"], "grok-imagine-video-1.5")
        self.assertAlmostEqual(GV.prix(r, 10), 1.40)
        self.assertAlmostEqual(GV.prix(r, 10, images=6), 1.46, msg="0,01 $ par image envoyée")
        self.assertAlmostEqual(GV.prix(r, 30), 2.10, msg="15 s au plus")
        self.assertAlmostEqual(GV.prix(GV.modele("grok-15-lite"), 10), 0.30)
        from app import sequence_ia as Q
        self.assertEqual(Q.limite_references(r, avec_image=False), {"genre": "images", "max": 14})
        self.assertIn("xai", GV.POUR_VIDEO)
        self.assertIn(r, GV.disponibles(self.params))

    def test_reference_depart_fin_et_quatorze_images(self):
        dep = _png(os.path.join(self.d, "depart.png"))
        fin = _png(os.path.join(self.d, "fin.png"))
        refs = [("Character A", [_png(os.path.join(self.d, f"a{k}.png")) for k in range(10)]),
                ("Bureau Phimax", [_png(os.path.join(self.d, f"b{k}.png")) for k in range(6)])]
        sortie = os.path.join(self.d, "s.mp4")
        GV.generer(self.params, "grok-15-ref", "She turns to us and smiles.", sortie, duree=6, image=dep, references=refs,
                   image_fin=fin)
        url, corps, cle = self.envois[-1]
        self.assertEqual(url, "https://api.x.ai/v1/videos/generations")
        self.assertEqual(cle, "xai-essai")
        self.assertEqual(corps["model"], "grok-imagine-video-1.5")
        self.assertEqual(corps["duration"], 6)
        self.assertEqual(corps["resolution"], "720p")
        self.assertTrue(corps["image"]["url"].startswith("data:image/jpeg;base64,"))
        self.assertTrue(corps["last_frame"]["url"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(len(corps["reference_images"]), 13, "14 images au plus, l'image de départ comprise")
        p = corps["prompt"]
        self.assertTrue(p.startswith("<IMAGE_0> is the exact first frame. <IMAGE_1> is the main reference of Character A"))
        self.assertIn("main reference of Bureau Phimax", p, "le lieu a sa place malgré les dix images du personnage")
        self.assertIn("She turns to us and smiles.", p)
        self.assertIs(corps["generate_audio"], False, "PhilCut pose sa voix : pas de son fabriqué")
        self.assertTrue(os.path.exists(sortie))
        # les images partent réduites (demande légère)
        import base64
        from PySide6.QtGui import QImage
        img = QImage.fromData(base64.b64decode(corps["image"]["url"].split(",", 1)[1]))
        self.assertLessEqual(max(img.width(), img.height()), GV.XAI_COTE)

    def test_lite_sans_references(self):
        GV.generer(self.params, "grok-15-lite", "A plane takes off.", os.path.join(self.d, "s.mp4"), duree=4, format_="9:16")
        _u, corps, _c = self.envois[-1]
        self.assertEqual(corps["model"], "grok-imagine-video-1.5-lite")
        self.assertEqual(corps["aspect_ratio"], "9:16")
        self.assertNotIn("reference_images", corps)
        self.assertNotIn("image", corps)

    def test_echec_et_moderation(self):
        self.etats = [{"status": "failed", "error": "bad"}]
        with self.assertRaises(GV.ErreurGenerateur):
            GV.generer(self.params, "grok-15", "x", os.path.join(self.d, "s.mp4"))
        self.etats = [{"status": "done", "video": {"url": "u", "respect_moderation": False}}]
        with self.assertRaises(GV.ErreurGenerateur):
            GV.generer(self.params, "grok-15", "x", os.path.join(self.d, "s2.mp4"))

    def test_clef_absente_et_coffre(self):
        with self.assertRaises(GV.ErreurGenerateur):
            GV.generer({}, "grok-15", "x", os.path.join(self.d, "s.mp4"))
        from app import config
        self.assertIn("clef_xai", config.Parametres.CLEFS_COFFRE, "la clef va dans le trousseau, jamais en clair")

    def test_fenetres(self):
        from app import dialogues_connexion_ia as C, dialogues_credits as DC, credit_ia as CI
        self.assertIn("xai", C.FOURNISSEURS_TEXTE)
        self.assertIn("xai", DC.ORDRE)
        self.assertIn("console.x.ai", GV.PAGES_CREDIT["xai"])
        self.assertIn("Recharger", CI.texte_credit("xai", None))


if __name__ == "__main__":
    unittest.main()
