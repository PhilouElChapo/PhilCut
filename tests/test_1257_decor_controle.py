"""1.4.171 : décor réel d'après l'image grise, contrôle qualité par l'IA, planche d'avis, consigne seconde par seconde."""
import os, shutil, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import brouillon3d as B3, controle_rendu as CR, decor_reel as DR, ia, moteur, motion_pro as MP

SCENE = {"duree": 3, "taille": [640, 360], "objets": [
    {"id": "limousine", "forme": "cube", "dims": [5.5, 1.9, 1.4], "cles": [{"t": 0, "pos": [0, 0, 0.7]}]},
    {"id": "laura", "forme": "oeuf", "taille": 1.7, "cles": [{"t": 0, "pos": [1, -2, 0]}]},
    {"id": "chauffeur", "forme": "mannequin", "gestes": [{"t": 0, "geste": "debout"}], "cles": [{"t": 0, "pos": [-1, -2, 0]}]}],
    "camera": {"cles": [{"t": 0, "pos": [2, -11, 2.2], "vise": [0, 0, 1]}]}}


class DecorControle(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1257-")
        self.img = os.path.join(self.d, "i.png")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:d=1:r=1", "-frames:v", "1", self.img])
        self.v = os.path.join(self.d, "b.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:d=3:r=24", "-pix_fmt", "yuv420p", self.v])

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_controle_regarde_les_images(self):
        vus = {}

        def faux(params, consignes, texte, images=None, json_attendu=False, max_jetons=4000, moteurs_choisis=None):
            vus["n"], vus["c"] = len(images), consignes
            return {"ok": False, "note": 5, "defauts": ["La salade est fondue au centre."]}
        with mock.patch.object(ia, "demander", faux):
            ok, defauts, note = CR.controler_image({}, self.img, self.img, "éclaté")
            self.assertEqual((ok, note, len(defauts), vus["n"]), (False, 5, 1, 2))
            ok, defauts, note = CR.controler_video({}, self.v, self.img, "éclaté")
            self.assertEqual(vus["n"], 5)                                  # la photo + 4 images de la vidéo
        self.assertIn("LOOK at the pictures", vus["c"])
        with mock.patch.object(ia, "demander", lambda *a, **k: {"ok": True, "note": 9, "defauts": []}):
            self.assertEqual(CR.controler_image({}, self.img, self.img, "x"), (True, [], 9))
        self.assertIn("rien à reprendre", CR.phrase(True, [], 9))
        self.assertIn("fondue", CR.phrase(False, ["fondue"], 4))

    def test_decor_gris_sans_personnes(self):
        vus = {}

        def faux_fabriquer(scene, sortie, params=None, progression=None, arret=lambda: False, dessins=None):
            vus["formes"] = sorted({o["forme"] for o in scene["objets"]})
            vus["ids"] = [o["id"] for o in scene["objets"]]
            vus["duree"] = scene["duree"]
            p = os.path.splitext(sortie)[0]
            shutil.copy2(self.img, p + "_premiere.png")
            shutil.copy2(self.img, p + "_derniere.png")
            return {"video": sortie, "premiere": p + "_premiere.png", "derniere": p + "_derniere.png", "scene": scene}
        scene = B3.valider(SCENE)
        with mock.patch.object(B3, "fabriquer", faux_fabriquer):
            out = DR.gris({}, scene, os.path.join(self.d, "gris.png"))
        self.assertTrue(os.path.isfile(out))
        self.assertEqual(vus["ids"], ["limousine"])                        # ni œuf, ni pantin, ni pièces
        self.assertEqual(vus["duree"], 1.0)

    def test_decor_reel_part_avec_le_prix_et_la_resolution(self):
        from app import generateurs_video as GV
        corps_vus = {}
        with mock.patch.object(GV, "clef", lambda p, n: "k"), mock.patch.object(GV, "televerser", lambda c, ch: "http://x/i.png"), \
                mock.patch.object(GV, "demande_fal", lambda c, m, corps: (corps_vus.update(corps), {"images": [{"url": "http://x/o.png"}]})[1]), \
                mock.patch.object(GV, "telecharger", lambda u, ch: (shutil.copy2(self.img, ch), ch)[1]):
            out = DR.reel({}, self.img, "Entrée d'un restaurant", os.path.join(self.d, "reel.png"), "2K")
        self.assertTrue(os.path.isfile(out))
        self.assertEqual(corps_vus["resolution"], "2K")
        self.assertIn("NO person", corps_vus["prompt"])
        self.assertIn("restaurant", corps_vus["prompt"])
        self.assertLess(DR.PRIX["1K"], DR.PRIX["2K"])

    def test_planche_et_remarques(self):
        self.assertEqual(B3.remarque_planche([(0.0, True, ""), (1.5, True, "")]), "")
        r = B3.remarque_planche([(0.0, True, ""), (1.5, False, "Laura sort du cadre"), (3.0, True, "plus large")])
        self.assertIn("At 1.5 s: Laura sort du cadre", r)
        self.assertIn("At 3 s: plus large", r)
        self.assertNotIn("At 0 s", r)
        vues = B3.images_relecture(self.v, self.d, 6)
        self.assertEqual(len(vues), 6)

    def test_decor_et_consigne_partent_au_modele(self):
        vus = {}
        brouillon = {"video": self.v, "scene": B3.valider(SCENE), "positions": {}, "decor_reel": self.img, "consigne": "0-3 s: x"}
        modele = {"id": "kling", "max_images": 4}
        with mock.patch.object(MP, "modele_guide", lambda p: modele), \
                mock.patch("app.generateurs_video.generer_guide", lambda params, mid, video, chemins, consigne, sortie, duree, fmt, prog, arret, depart=None, dessine=False: vus.update(chemins=chemins, consigne=consigne)):
            MP.filmer_plan3d({}, {"id": "p1", "en": "x", "duree": 3, "refs": []}, brouillon, {}, self.d)
        self.assertEqual(vus["chemins"][0], self.img)                      # le décor réel est la première référence
        self.assertEqual(vus["consigne"], "0-3 s: x")                      # la consigne relue par Philippe est celle qui part

    def test_fenetre(self):
        from PySide6.QtWidgets import QMessageBox
        from app.dialogues_brouillon3d import DialogueBrouillon3D, DialoguePlanche
        v = B3.valider(SCENE)
        with mock.patch("app.dialogues_creatif.ApercuCreation.charger", lambda *a, **k: None):
            d = DialogueBrouillon3D(None, {}, {"video": self.v, "scene": v}, "Entrée du restaurant", {"nom": "Kling"})
            with mock.patch("app.dialogues_brouillon3d.choisir_clair", return_value=None):
                d.decor()
            self.assertIsNone(d.tache)                                      # refusé : rien n'est lancé
            d._noter_avis("utile", [(1, ["x"])])
            pl = DialoguePlanche(None, B3.images_relecture(self.v, self.d, 6))
            self.assertEqual(len(pl.avis()), 6)
            pl._lignes[2][1].setChecked(True)
            pl._lignes[2][2].setText("trop loin")
            self.assertEqual([a for a in pl.avis() if not a[1]][0][2], "trop loin")
            d.brouillon["decor_reel"] = self.img
            d._adopter({"video": self.v, "scene": v, "consigne": "ancienne"})
            self.assertEqual(d.brouillon["decor_reel"], self.img)
            self.assertNotIn("consigne", d.brouillon)
            d.done(0)


if __name__ == "__main__":
    unittest.main()
