"""1.4.246 (Philippe, 01/01 : « elle passe à travers la table », « mélange d'ordres », « tu as oublié l'ascenseur ») : un meuble coupé par le bord
de l'image est prolongé et s'étire à la main ; la phrase et le tracé ne se contredisent plus ; les deux vues ont leurs barres de défilement."""
import os
import sys
import unittest
from unittest import mock

sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import commun                                                   # noqa: E402

app_ = commun.application()
from PySide6.QtCore import QEvent, QPointF, Qt                  # noqa: E402
from PySide6.QtGui import QImage, QMouseEvent                   # noqa: E402

from app import dialogues_trace_plan as D, ia, semi_pro as SP, trace_plan as T      # noqa: E402

Z = (1280, 720)
MOI = [{"nom": "Manager", "genre": "personne", "couleur": "#3b82f6", "boite": [.17, .2, .39, .97]}]
LU = {"horizon": 0.44, "fond": 5.6, "pied_mur": .77, "meubles": [
    {"nom": "bureau", "en": "wooden desk", "boite": [0.375, 0.67, 1.0, 1.0], "l": 2.0, "p": 1.0, "h": 0.76, "dessus": .83, "au_sol": False},
    {"nom": "fauteuil", "en": "chair", "boite": [0.58, 0.47, 0.82, 1.0], "derriere": "bureau", "l": 0.7, "p": 0.7, "h": 1.2, "au_sol": False}],
    "sujets": [{"nom": "Manager", "boite": [0.17, 0.2, 0.39, 0.97], "assise": True, "geste": "", "trajet": [
        {"meuble": "bureau", "cote": "devant"}, {"meuble": "bureau", "cote": "droite"}, {"meuble": "fauteuil", "cote": "droite"}]}]}
TEXTE = "La Manager se lève et fait le tour du bureau par la droite. Elle s'arrête face à la caméra."


def lue():
    with mock.patch.object(ia, "demander", return_value=LU):
        return SP.lire_image({}, T.nouveau(MOI, Z, 6), Z, "x.png", TEXTE)


class Meubles(unittest.TestCase):
    def test_coupe_par_le_bord(self):
        t = lue()
        b = t["decor"][0]
        self.assertEqual(b["coupe"], "droite")
        self.assertGreater(b["dims"][0], 2.5)                                   # 2 m visibles : il continue hors de l'image
        cam, avant = T.camera(t, Z), b["y"] - b["dims"][1] / 2
        self.assertAlmostEqual(cam.ecran(b["x"] - b["dims"][0] / 2, avant, 0.76)[0], 0.375, 1)      # son bord visible reste à sa place
        self.assertAlmostEqual(cam.ecran(b["x"], avant, 0.76)[1], 0.83, 1)       # le plateau tombe sur celui de la photo
        P = [q for m in T.courbe(t["sujets"][0]["points"]) for q in m]
        self.assertFalse([q for q in P if T._dans(b, {"x": q[0], "y": q[1]}, 0.1)])
        self.assertEqual([a for a in T.alertes(t, Z) if "coupé par le bord" not in a], [])

    def test_entier(self):
        m = dict(LU["meubles"][0], boite=[0.3, 0.6, 0.7, 0.9], au_sol=True)
        b = SP._meubles([m], T.Camera(Z), 0)[0]
        self.assertNotIn("coupe", b)
        self.assertEqual(b["dims"][0], 2.0)

    def test_trace_d_avant(self):
        t = lue()
        t["decor"][0].update(x=0.61, y=3.64, dims=[2.0, 1.0, 0.75])
        t["decor"][0].pop("coupe")
        self.assertEqual([m["nom"] for m in T.coupes(t, Z)], ["bureau"])
        t["decor"][0]["regle"] = True
        self.assertEqual(T.coupes(t, Z), [])


class Ordres(unittest.TestCase):
    def test_contradictions(self):
        t = lue()
        self.assertEqual(SP.contradictions(t, TEXTE), [])
        s = t["sujets"][0]
        s["regard"] = "dos"
        self.assertEqual(len(SP.contradictions(t, TEXTE)), 1)
        self.assertIn("gauche", SP.contradictions(t, "Elle fait le tour par la gauche, la caméra recule.")[0] + "gauche")
        self.assertEqual(len(SP.contradictions(t, "La caméra recule.")), 1)
        self.assertEqual(len(SP.contradictions(t, "Elle marche et s'assoit.")), 1)

    def test_texte(self):
        t = lue()
        mots = T.en_mots(t, Z, True)
        self.assertIn("ends with the body facing the camera", mots)
        self.assertIn("solid", mots)
        pl = {"action": TEXTE, "qui": ["Manager"]}
        with mock.patch("app.sequence_ia.lieu_du_plan", return_value=None):
            plan, _i = T.preparer({"plans": [pl], "personnages": []}, 0, t, "x.png", Z, "She is calm.")
        self.assertTrue(plan["chemin_en"].endswith(T.UNE_PRISE))
        self.assertTrue(plan["en"].startswith("WHO, MOOD AND ACTING"))
        self.assertNotIn("another side", T.LEGENDE_DECOR)

    def test_jeu(self):
        t = lue()
        with mock.patch.dict(os.environ, {"PHILCUT_TRADUIRE_IA": "1"}), mock.patch.object(ia, "moteurs", return_value=["x"]), \
                mock.patch.object(ia, "demander", return_value="A calm manager in her office.") as q:
            self.assertEqual(T.jeu_en({}, TEXTE, t), ("A calm manager in her office.", True))
            self.assertEqual(q.call_count, 1)
        with mock.patch.object(ia, "moteurs", return_value=[]), mock.patch("app.sequence_ia._anglais", return_value="whole"):
            self.assertEqual(T.jeu_en({}, TEXTE, t), ("whole", False))

    def test_sans_lieu(self):
        self.assertEqual(T.decors({"plans": [{"_sans_lieu": True}]}, 0, ""), [])
        s = SP._copie({"plans": [{"action": "x", "semi_pro": {"sans_lieu": True}}]}, 0)
        self.assertTrue(s["plans"][0]["_sans_lieu"])


class Vues(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.ch = os.path.join(tempfile.mkdtemp(), "i.png")
        QImage(1280, 720, QImage.Format_RGB32).save(self.ch)
        self.d = D.DialogueTracePlan(None, "x", self.ch, MOI, 9, lue())
        self.d.show()
        app_.processEvents()

    def tearDown(self):
        self.d.hide()
        self.d.deleteLater()

    def souris(self, a, b):
        v = self.d.dessus
        for quoi, q, bt, bts in ((QEvent.MouseButtonPress, a, Qt.LeftButton, Qt.LeftButton), (QEvent.MouseMove, b, Qt.NoButton, Qt.LeftButton),
                                 (QEvent.MouseButtonRelease, b, Qt.LeftButton, Qt.NoButton)):
            e = QMouseEvent(quoi, q, v.mapToGlobal(q), bt, bts, Qt.NoModifier)
            {QEvent.MouseButtonPress: v.mousePressEvent, QEvent.MouseMove: v.mouseMoveEvent, QEvent.MouseButtonRelease: v.mouseReleaseEvent}[quoi](e)

    def test_etirer_et_annuler(self):
        v, avant = self.d.dessus, dict(self.d.trace["decor"][0])
        q, k, n = v._poignees(avant)[(1, 0)], v._k(), len(self.d.trace["sujets"][0]["points"])
        self.souris(q, q + QPointF(k, 0))
        m = self.d.trace["decor"][0]
        self.assertAlmostEqual(m["dims"][0], avant["dims"][0] + 1, 1)
        self.assertAlmostEqual(m["x"] - m["dims"][0] / 2, avant["x"] - avant["dims"][0] / 2, 1)      # le bord d'en face ne bouge pas
        self.assertTrue(m["regle"])
        self.assertNotIn("coupe", m)
        self.assertEqual(len(self.d.trace["sujets"][0]["points"]), n)
        self.d.annuler()
        self.assertEqual(self.d.trace["decor"][0], avant)

    def test_barres(self):
        v = self.d.dessus
        self.assertTrue(v.barres[Qt.Horizontal].isHidden())
        v.zoomer(4)
        app_.processEvents()
        b = v.barres[Qt.Horizontal]
        self.assertFalse(b.isHidden())
        x = v.dec.x()
        b.setValue(b.value() + 40)
        self.assertEqual(v.dec.x(), x - 40)
        v.tout_voir()
        app_.processEvents()
        self.assertTrue(b.isHidden())


if __name__ == "__main__":
    unittest.main()
