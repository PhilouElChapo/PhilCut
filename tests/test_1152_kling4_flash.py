"""1.4.33 : Kling 4.0 Flash (fal.ai), retenu par Philippe le 01/12 et ajouté après le dégel du 02/12. Demandes construites
d'après les pages de fal relevées le 02/12/2026 (kling/v4/flash/text-to-video, image-to-video, reference-to-video) :
durée entière de 3 à 20 s, 720p, 0,094 $/s ; l'image de départ est « start_image_url » ; le moteur « Référence » reçoit
les fiches dans « image_urls », citées @Image1… dans la consigne (pas d'« elements », pas d'image d'arrivée).
Aucune demande ne part : le réseau est remplacé."""
import os
import tempfile
import unittest

import commun  # noqa: F401
from app import generateurs_video as GV


def _png(chemin, l=800, h=600):
    from PIL import Image
    Image.new("RGB", (l, h), (120, 120, 120)).save(chemin)
    return chemin


class TestKling4Flash(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.recus = []
        self.anc = (GV.attendre_fal, GV.televerser)
        GV.attendre_fal = lambda cle, point, corps, sortie, progression=None, arret=None, attente=300.0: (
            self.recus.append((point, corps)), sortie)[1]
        GV.televerser = lambda cle, chemin: "https://fal.media/" + os.path.basename(chemin)
        self.params = {"clef_fal": "essai"}

    def tearDown(self):
        GV.attendre_fal, GV.televerser = self.anc

    def test_les_deux_modeles_existent_avec_leur_prix(self):
        m = GV.modele("kling-4-flash", self.params)
        r = GV.modele("kling-4-flash-ref", self.params)
        self.assertEqual(m["modele"], "kling/v4/flash/text-to-video")
        self.assertEqual(m["modele_image"], "kling/v4/flash/image-to-video")
        self.assertEqual(r["modele"], "kling/v4/flash/reference-to-video")
        self.assertTrue(r["references"])
        for x in (m, r):
            self.assertEqual(x["durees"], list(range(3, 21)))
            self.assertAlmostEqual(GV.prix(x, 10), 0.94)
            self.assertAlmostEqual(GV.prix(x, 25), 1.88, msg="au plus 20 s par plan")

    def test_image_de_depart(self):
        img = _png(os.path.join(self.d, "depart.png"))
        GV.generer(self.params, "kling-4-flash", "She walks to her desk.", os.path.join(self.d, "s.mp4"), duree=7, image=img)
        point, corps = self.recus[-1]
        self.assertEqual(point, "kling/v4/flash/image-to-video")
        self.assertEqual(corps["duration"], 7, "durée entière, pas un texte")
        self.assertTrue(corps["start_image_url"])
        self.assertNotIn("image_url", corps)
        self.assertNotIn("aspect_ratio", corps, "l'image donne la forme : ce paramètre n'existe pas ici")
        self.assertNotIn("generate_audio", corps)
        self.assertEqual(corps["prompt"], "She walks to her desk.")

    def test_texte_seul(self):
        GV.generer(self.params, "kling-4-flash", "A plane takes off.", os.path.join(self.d, "s.mp4"), duree=4, format_="9:16")
        point, corps = self.recus[-1]
        self.assertEqual(point, "kling/v4/flash/text-to-video")
        self.assertEqual((corps["duration"], corps["aspect_ratio"]), (4, "9:16"))

    def test_reference_fiches_en_images(self):
        fiche, photo, depart = (_png(os.path.join(self.d, n)) for n in ("planche.png", "photo.png", "depart.png"))
        GV.generer(self.params, "kling-4-flash-ref", "Character A sits down and smiles.", os.path.join(self.d, "s.mp4"), duree=5,
                   image=depart, references=[("Character A", [fiche, photo])], image_fin=depart, multi=None)
        point, corps = self.recus[-1]
        self.assertEqual(point, "kling/v4/flash/reference-to-video")
        self.assertEqual(corps["duration"], 5)
        self.assertEqual(corps["aspect_ratio"], "16:9")
        self.assertTrue(corps["start_image_url"].endswith("depart.png"))
        self.assertEqual(len(corps["image_urls"]), 2)
        self.assertTrue(corps["image_urls"][0].endswith("planche.png"), "la fiche d'abord")
        self.assertIn("@Image1", corps["prompt"])
        self.assertIn("Character A", corps["prompt"])
        self.assertIn("Character A sits down and smiles.", corps["prompt"])
        for absent in ("elements", "end_image_url", "generate_audio", "multi_prompt"):
            self.assertNotIn(absent, corps)

    def test_au_plus_dix_images_avec_le_depart(self):
        imgs = [_png(os.path.join(self.d, f"p{k}.png")) for k in range(8)]
        refs = [(f"Character {chr(65 + k)}", [imgs[k], imgs[(k + 1) % 8]]) for k in range(7)]
        GV.generer(self.params, "kling-4-flash-ref", "They talk.", os.path.join(self.d, "s.mp4"), duree=5,
                   image=_png(os.path.join(self.d, "depart.png")), references=refs)
        corps = self.recus[-1][1]
        self.assertLessEqual(len(corps["image_urls"]) + 1, 10, "l'image de départ compte dans la limite de 10")
        for k in range(len(corps["image_urls"])):
            self.assertIn(f"@Image{k + 1} is", corps["prompt"], "chaque image envoyée est nommée dans la consigne")
        self.assertNotIn(f"@Image{len(corps['image_urls']) + 1}", corps["prompt"])

    def test_kling_o3_inchange(self):
        fiche, depart = (_png(os.path.join(self.d, n)) for n in ("planche.png", "depart.png"))
        GV.generer(self.params, "kling-o3-ref", "Character A sits.", os.path.join(self.d, "s.mp4"), duree=5, image=depart,
                   references=[("Character A", [fiche])])
        corps = self.recus[-1][1]
        self.assertEqual(corps["duration"], "5")
        self.assertIn("elements", corps)
        self.assertIn("@Element1", corps["prompt"])


if __name__ == "__main__":
    unittest.main()
