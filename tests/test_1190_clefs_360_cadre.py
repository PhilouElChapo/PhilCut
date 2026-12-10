"""1.4.85 : images clefs avec allure (douce, rebond…) et flèche qui suit son trajet ; anti-scintillement ; vidéo 360° ;
cadre agrandi par l'IA (fausse IA ici) ; guides « Comment faire… » des nouveautés."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import cv2
import numpy as np
from app import cles as K, effets as E, atelier_image as AI


class Allure(unittest.TestCase):
    def _goodie(self, courbe=None):
        g = {"genre": "fleche", "debut": 10.0, "fin": 14.0, "x": 0.2, "y": 0.5, "options": {}}
        K.poser(g, 0.0, x=0.2, y=0.5)
        K.poser(g, 2.0, x=0.8, y=0.5)
        if courbe:
            g["cles"][0]["courbe"] = courbe
        return g

    def test_allures(self):
        for c in K.COURBES:
            self.assertAlmostEqual(K.allure(c, 0.0), 0.0, places=6)
            self.assertAlmostEqual(K.allure(c, 1.0), 1.0, places=6)
        self.assertAlmostEqual(K.valeurs(self._goodie(), 1.0)["x"], 0.5, places=4)          # sans allure : comme avant
        self.assertLess(K.valeurs(self._goodie("douce"), 0.4)["x"], K.valeurs(self._goodie(), 0.4)["x"])
        self.assertLess(K.valeurs(self._goodie("accelere"), 1.0)["x"], 0.5)
        self.assertGreater(K.valeurs(self._goodie("freine"), 1.0)["x"], 0.5)
        self.assertGreater(max(K.valeurs(self._goodie("rebond"), t / 10)["x"] for t in range(21)), 0.8)   # dépasse puis revient

    def test_export_suit_l_allure(self):
        g = self._goodie("douce")
        ex = K.expr(g, "x")
        for tm in (10.0, 10.3, 11.0, 11.7, 12.0, 13.0):
            t, gte, lt = tm, (lambda a, b: 1.0 if a >= b else 0.0), (lambda a, b: 1.0 if a < b else 0.0)
            self.assertAlmostEqual(eval(ex, {"t": t, "gte": gte, "lt": lt}), K.valeurs_a(g, tm)["x"], delta=0.004)
        self.assertEqual(K.expr(self._goodie(), "x").count("gte"), 2)                       # régulière : un seul segment

    def test_fleche_regarde_ou_elle_va(self):
        g = self._goodie()
        K.poser(g, 4.0, x=0.8, y=0.9)
        self.assertEqual(K.angle_goodie(g, 11.0), 0.0)
        g["options"]["orienter"] = True
        self.assertAlmostEqual(K.angle_goodie(g, 11.0), 0.0, delta=1)                       # vers la droite
        self.assertAlmostEqual(K.angle_goodie(g, 13.0), 90.0, delta=1)                      # puis vers le bas


class Effets(unittest.TestCase):
    def test_filtres_passent_dans_ffmpeg(self):
        from app import moteur
        d = tempfile.mkdtemp()
        ctx = {"cadence": 10, "largeur": 640, "hauteur": 360, "duree": 1, "debut": 0}
        for eid, p in (("anti_scintillement", {}), ("anti_scintillement", {"genre": "bandes", "force": 1.5}),
                       ("video360", {"lacet": 40, "tangage": -10}), ("video360", {"source": "deux_yeux"})):
            f = E.filtre({"id": eid, "params": dict(E.defauts(eid), **p)}, ctx)
            sortie = os.path.join(d, "o.mp4")
            moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=1280x640:d=1:r=10", "-vf", f, "-frames:v", "4",
                           "-pix_fmt", "yuv420p", sortie])
            self.assertGreater(os.path.getsize(sortie), 500, f)
        self.assertIn("w=640:h=360", E.filtre({"id": "video360", "params": E.defauts("video360")}, ctx))


class Cadre(unittest.TestCase):
    def test_toile(self):
        img = np.zeros((300, 200, 4), np.uint8)
        t, x, y = AI.toile_agrandie(img, 16 / 9, 0.0)
        self.assertAlmostEqual(t.shape[1] / t.shape[0], 16 / 9, delta=0.01)
        self.assertEqual((t.shape[0], y), (300, 0))
        t, x, y = AI.toile_agrandie(img, None, 0.25, (0.0, 0.5))
        self.assertEqual((t.shape[1], t.shape[0], x), (300, 450, 0))

    def test_agrandir_garde_la_photo(self):
        from app import ia
        img = np.full((200, 200, 4), 255, np.uint8)
        img[:, :, :3] = (10, 200, 30)
        vu = {}

        def gem(params, octets, consigne, zones_png=None):
            vu["c"] = consigne
            a = cv2.imdecode(np.frombuffer(octets, np.uint8), cv2.IMREAD_COLOR)
            vu["forme"] = a.shape[:2]
            return cv2.imencode(".png", np.full((a.shape[0] // 2, a.shape[1] // 2, 3), 77, np.uint8))[1].tobytes()
        with mock.patch.object(ia, "retoucher_image", gem):
            r = AI.agrandir_cadre({}, img, 16 / 9, 0.1, demande="un ciel bleu")
            with self.assertRaises(ValueError):
                AI.agrandir_cadre({}, img, 1.0, 0.0)
        self.assertIn("grey bands", vu["c"])
        self.assertIn("un ciel bleu", vu["c"])
        self.assertNotIn("exactly identical", vu["c"])
        self.assertEqual(r.shape[:2], vu["forme"])
        H, W = r.shape[:2]
        self.assertTrue((r[H // 2, W // 2, :3] == (10, 200, 30)).all())                     # la photo d'origine, intacte
        self.assertTrue((r[H // 2, 5, :3] == 77).all())                                     # les bords : ceux de l'IA


class Guides(unittest.TestCase):
    def test_nouveautes_expliquees(self):
        from app import guides as G
        ids = {g["id"] for g in G.guides()}
        for i in ("bouger_element", "scintillement", "video360", "ecran_image", "atelier_image_effacer", "objet_qui_bouge",
                  "effets_ia_style"):
            self.assertIn(i, ids)
        for mots, attendu in (("faire bouger un titre", "bouger_element"), ("ma video scintille", "scintillement"),
                              ("camera 360", "video360"), ("agrandir le cadre d'une photo", "atelier_image_effacer"),
                              ("flouter un visage qui bouge", "objet_qui_bouge")):
            trouves = [g["id"] for g in G.chercher(mots)[:3]]
            self.assertIn(attendu, trouves, mots)

    def test_chaque_effet_a_son_explication(self):
        """Garde-fou de l'aide : tout effet du volet a un nom et une phrase qui dit à quoi il sert (l'aide les lit)."""
        for eid, fiche in E.CATALOGUE.items():
            self.assertTrue(fiche[1] and len(fiche[2] or "") >= 15, eid)


if __name__ == "__main__":
    unittest.main()
