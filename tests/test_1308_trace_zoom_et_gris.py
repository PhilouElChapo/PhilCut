"""1.4.238 (Philippe, 31/12, 23 h 01) : zoomer pour tracer, voir les points hors de l'image, l'arrivée près du fauteuil derrière le bureau, un gris
recalculé qui se voit, la fenêtre semi pro qui ne bloque plus PhilCut."""
import copy, os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from app import ia, semi_pro as SP, sequence_ia as Q, trace_plan as T
from test_1276_trace_deplacements import TAILLE, image
from test_1305_retours_manager import LU, PHRASE, lue, trace


class Lecture(unittest.TestCase):
    def test_arrivee_pres_du_fauteuil(self):
        r = copy.deepcopy(LU)
        r["sujets"][0]["trajet"] = [{"meuble": "bureau", "cote": "devant"}, {"meuble": "bureau", "cote": "droite"}, {"meuble": "fauteuil", "cote": "devant"}]
        t = lue(r)
        bureau, fauteuil = t["decor"]
        fin = t["sujets"][0]["points"][-1]
        self.assertFalse(T._dans(bureau, fin, 0.0))                                 # pas dans le bureau
        self.assertGreater(fin["y"], bureau["y"])                                    # du côté du fauteuil
        self.assertLess(abs(fin["x"] - fauteuil["x"]) + abs(fin["y"] - fauteuil["y"]), 1.8)

    def test_pied_du_mur(self):
        r = dict(copy.deepcopy(LU), fond=4.0, pied_mur=0.72)
        self.assertGreater(lue(r)["fond"], lue(dict(r, pied_mur=0))["fond"])
        with mock.patch.object(ia, "demander", return_value=r):
            self.assertLess(SP.lire_image({}, trace(), TAILLE, "x", PHRASE)["fond"], 12.1)

    def test_gris_toujours_neuf(self):
        s = {"id": "t1308", "plans": [Q.plan("x", [])], "personnages": []}
        with mock.patch.object(SP, "rendre", side_effect=lambda p, s, i, t, ta, d, sous, *a: os.makedirs(os.path.join(SP.dossier(s, i), sous)) or sous):
            a = SP.rendre_a_voir({}, s, 0, {}, TAILLE, "x")
            QTest.qWait(3)
            b = SP.rendre_a_voir({}, s, 0, {}, TAILLE, "x")
        self.assertNotEqual(a, b)
        self.assertEqual([x for x in os.listdir(SP.dossier(s, 0)) if x.startswith("vue_")], [b])


class Vues(unittest.TestCase):
    def setUp(self):
        from app.dialogues_trace_plan import DialogueTracePlan
        self.t = lue()
        self.d = DialogueTracePlan(None, "Plan 1", image(), [{"nom": "Manager", "genre": "personne", "couleur": "#3b82f6", "boite": [.2, .25, .3, .95]}],
                                   6.0, self.t)
        self.d.show()
        app.processEvents()

    def tearDown(self):
        self.d.hide()

    def test_zoom_garde_le_point_sous_la_souris(self):
        P = self.d.trace["sujets"][0]["points"]
        for v in (self.d.vue, self.d.dessus):
            v.tout_voir()
            q = v.ecran(P[1])
            v.zoomer(2.0, q)
            self.assertLess((v.ecran(P[1]) - q).manhattanLength(), 0.01)
            x, y = v.sol(q)
            self.assertAlmostEqual(x, P[1]["x"], delta=0.05)
            self.assertAlmostEqual(y, P[1]["y"], delta=0.1)
            v.tout_voir()

    def test_tirer_le_fond_deplace_un_clic_ajoute(self):
        v, s = self.d.dessus, self.d.trace["sujets"][0]
        n, a = len(s["points"]), QPointF(30, 60)
        QTest.mousePress(v, Qt.LeftButton, pos=a.toPoint())
        QTest.mouseMove(v, (a + QPointF(40, 20)).toPoint())
        QTest.mouseRelease(v, Qt.LeftButton, pos=(a + QPointF(40, 20)).toPoint())
        self.assertEqual((len(s["points"]), v.dec), (n, QPointF(40, 20)))
        QTest.mouseClick(v, Qt.LeftButton, pos=a.toPoint())
        self.assertEqual(len(s["points"]), n + 1)

    def test_points_hors_de_l_image(self):
        s, v = self.d.trace["sujets"][0], self.d.vue
        s["points"].append(T.point(4.0, 3.0))
        v.tout_voir()
        self.assertLess(v.zoom, 1.0)
        q = v.ecran(s["points"][-1])
        self.assertTrue(0 <= q.x() <= v.width() and 0 <= q.y() <= v.height())
        self.d.b_plus.setChecked(True)
        app.processEvents()
        if os.environ.get("PHILCUT_VUE"):
            self.d.grab().save(os.environ["PHILCUT_VUE"])

    def test_camera_a_la_main_ne_la_perd_pas(self):
        """Philippe, 31/12, 23 h 07 : la caméra part à droite pendant qu'elle passe à gauche du bureau."""
        S = [{"nom": "Manager", "genre": "personne", "couleur": "#3b82f6", "boite": [.2, .25, .3, .95]}]
        t = T.nouveau(S, TAILLE, 7.5)
        t["sujets"][0]["points"] = [T.point(*q) for q in ((-1.2, 5.4), (-0.9, 3.2), (-0.85, 2.2), (1.6, 2.1), (2.1, 3.2), (1.8, 4.0), (1.2, 3.7))]
        t.update(camera="libre", arrivee={"x": 2.8, "y": -0.4, "h": None, "focale": None, "vise": ""})
        self.assertEqual(T.sorties(t, TAILLE), [])
        self.assertTrue(T.sorties(dict(t, arrivee=dict(t["arrivee"], vise="devant")), TAILLE))      # sa direction gardée : c'est ce qu'il voyait
        k = T.scene_camera(t, TAILLE)
        self.assertEqual(k[0]["pos"][:2], [0.0, 0.0])
        self.assertEqual(k[-1]["pos"][:2], [2.8, -0.4])
        self.d.trace = t
        self.d._t = 3.6
        self.d.maj()
        if os.environ.get("PHILCUT_VUE"):
            self.d.grab().save(os.environ["PHILCUT_VUE"] + "2.png")


if __name__ == "__main__":
    unittest.main()
