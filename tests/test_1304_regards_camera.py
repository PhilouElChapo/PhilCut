"""1.4.235 (Philippe, 30/12 : « une liste Regarde à chaque point du trajet… la caméra d'arrivée que tu tires sur la vue de dessus… curseurs repliés…
sinon on laisse ce que génère la machine ») : sans choix, la scène est celle d'avant."""
import copy, math, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from app import brouillon3d as B3, trace_plan as T
from test_1276_trace_deplacements import TAILLE, boite, image

CAM = T.Camera(TAILLE, 0.4, 1.6)
SUJETS = [{"nom": "Anna", "genre": "personne", "couleur": "#2f6fd0", "boite": boite(CAM, -1.4, 5)},
          {"nom": "Paul", "genre": "personne", "couleur": "#d03a3a", "boite": boite(CAM, 1.6, 5)}]


def piece(sc, i):
    return next(o for o in sc["objets"] if o["id"] == i)


class Regards(unittest.TestCase):
    def setUp(self):
        self.t = T.nouveau(copy.deepcopy(SUJETS), TAILLE, 5.0)
        self.a = self.t["sujets"][0]

    def scene(self):
        return B3.valider(T.scene(self.t, TAILLE))

    def test_automatique_rien_ne_change(self):
        s = T.scene(self.t, TAILLE)
        self.assertFalse(any("regards" in o for o in s["objets"]))
        self.assertEqual(len(piece(self.scene(), "anna_nez")["cles"]), 1)

    def test_elle_regarde_paul_puis_la_camera(self):
        self.a["points"][0].update(voit="s:paul", pause=1.5)
        self.a["points"].append(T.point(0.2, 4.5, voit="camera"))
        self.a["forme"] = "mannequin"                              # 1.4.247 : une simple marche est en œuf d'office
        k = piece(self.scene(), "anna_tete")["cles"]
        debut = piece(self.scene(), "anna")["cles"][0]["rot"][2]
        self.assertAlmostEqual(debut + k[0]["rot"][2], 90, delta=8)     # Paul est à droite de l'image, à la même distance
        corps = piece(self.scene(), "anna")["cles"][-1]["rot"][2]
        vers = math.degrees(math.atan2(-0.2, 4.5))
        self.assertAlmostEqual(corps + k[-1]["rot"][2], vers, delta=3)
        for a, b in zip(k, k[1:]):                                # jamais de saut
            self.assertLessEqual(abs(b["rot"][2] - a["rot"][2]), 25.2)
        self.assertIn("looks at Paul", T.en_mots(self.t, TAILLE))
        self.assertIn("looks straight at the camera", T.en_mots(self.t, TAILLE))

    def test_oeuf_nez_et_choix(self):
        self.a["forme"] = "oeuf"
        self.a["points"][0]["voit"] = "s:paul"
        sc = self.scene()
        self.assertEqual(dict(B3.personnes(sc)), {"anna": "oeuf", "paul": "mannequin"})
        self.assertGreater(piece(sc, "anna_nez")["cles"][-1]["pos"][0], 0.3)
        tri = lambda s: sorted(s["objets"], key=lambda o: o["id"])      # noqa: E731
        self.assertEqual(tri(sc), tri(B3.valider(sc)))            # relue telle quelle
        pantin = B3.changer_modelisation(sc, "anna", "mannequin")
        self.assertGreater(piece(pantin, "anna_tete")["cles"][-1]["rot"][2], 50)
        self.a["points"][0]["geste"] = "assis"
        self.assertTrue(any("œuf" in x for x in T.alertes(self.t, TAILLE)))

    def test_curseurs(self):
        self.a["points"][0]["tete"] = [20, 15, 10]
        self.assertEqual(piece(self.scene(), "anna_tete")["cles"][-1]["rot"], [-15, 10, 20])

    def test_pause_comptee(self):
        self.a["points"][0]["pause"] = 1.5
        self.a["points"].append(T.point(0.2, 4.5))
        h = T.horaires(self.a, 5.0)
        self.assertGreater(h[1][0], h[0][1] + 0.5)
        self.assertEqual(T.gestes(self.a, 5.0)[-1]["geste"], "debout")


class Arrivee(unittest.TestCase):
    def test_camera(self):
        t = T.nouveau(copy.deepcopy(SUJETS), TAILLE, 5.0)
        fixe = T.scene(t, TAILLE)["camera"]["cles"][0]
        t.update(camera="libre", arrivee={"x": 1.0, "y": 1.5, "h": 1.2, "focale": 50, "vise": "paul"})
        k = B3.valider(T.scene(t, TAILLE))["camera"]["cles"]
        for a, b in zip(k[0]["pos"] + k[0]["vise"], fixe["pos"] + fixe["vise"]):
            self.assertAlmostEqual(a, b, 2)                       # elle part toujours du cadre de l'image
        self.assertEqual((k[-1]["pos"], k[-1]["focale"]), ([1.0, 1.5, 1.2], 50))
        self.assertAlmostEqual(k[-1]["vise"][0], 1.6, delta=0.1)
        en = T.en_mots(t, TAILLE)
        self.assertIn("1.5 m forward", en)
        self.assertIn("ending framed on Paul", en)
        t["arrivee"].update(x=1.6, y=4.9)
        self.assertTrue(any("caméra arrive sur" in x for x in T.alertes(t, TAILLE)))


class Fenetre(unittest.TestCase):
    def test_tirer_et_choisir(self):
        from app.dialogues_trace_plan import DialogueTracePlan
        d = DialogueTracePlan(None, "Plan 2", image(), copy.deepcopy(SUJETS), 5.0)
        d.show()
        app.processEvents()
        avant = copy.deepcopy(d.trace)
        d._champ()
        self.assertEqual([s["points"] for s in d.trace["sujets"]], [s["points"] for s in avant["sujets"]])
        self.assertNotIn("arrivee", d.trace)
        self.assertFalse(d.w_plus.isVisible())
        v = d.dessus
        q = QPointF(v.width() / 2, v._sol_y())

        def souris(genre, pos, bouton=Qt.LeftButton):
            return QMouseEvent(genre, pos, v.mapToGlobal(pos), bouton, bouton, Qt.NoModifier)
        v.mousePressEvent(souris(QEvent.MouseButtonPress, q))
        for n in range(1, 5):
            v.mouseMoveEvent(souris(QEvent.MouseMove, q + QPointF(10 * n, -10 * n)))
        v.mouseReleaseEvent(souris(QEvent.MouseButtonRelease, q))
        self.assertEqual(d.trace["camera"], "libre")
        self.assertEqual(d.c_cam.currentData(), "libre")
        self.assertGreater(d.trace["arrivee"]["x"], 0.1)
        self.assertGreater(d.trace["arrivee"]["y"], 0.1)
        self.assertTrue(d.c_vise.isVisible())
        d.choisir(0, 0)
        d.voit.setCurrentIndex(d.voit.findData("s:paul"))
        self.assertEqual(d.trace["sujets"][0]["points"][0]["voit"], "s:paul")
        self.assertIsNotNone(d.regard_vu(d.trace["sujets"][0], 1.0))
        d.b_plus.setChecked(True)
        app.processEvents()
        self.assertLessEqual(d.height(), 720)
        d.annuler()
        while d._avant:
            d.annuler()
        self.assertEqual(d.trace["camera"], "fixe")
        d.hide()


if __name__ == "__main__":
    unittest.main()
