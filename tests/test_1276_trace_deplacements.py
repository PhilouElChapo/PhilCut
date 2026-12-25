"""1.4.199 (Philippe, 25/12 : « faire des tracés pour indiquer à Blender que faire » ; choix 3, image et vue de dessus) : le trait devient
le trajet exact, sans IA ; le plan complexe est proposé ; la prise actuelle est gardée."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtTest import QTest
from app import brouillon3d as B3, mannequin as MQ, sequence_ia as Q, trace_plan as T

TAILLE = (1280, 720)


def image():
    ch = os.path.join(tempfile.mkdtemp(), "depart.png")
    px = QPixmap(*TAILLE)
    px.fill(QColor("#556677"))
    px.save(ch)
    return ch


def boite(cam, x, y, h=1.72):
    u, v = cam.ecran(x, y)[:2]
    v2 = cam.ecran(x, y, h)[1]
    return [u - 0.04, v2, u + 0.04, v]


class Sol(unittest.TestCase):
    def test_aller_retour(self):
        for t in (TAILLE, (720, 1280)):
            c = T.Camera(t, 0.38, 1.7)
            for u, v in ((0.2, 0.8), (0.7, 0.55), (0.5, 0.95)):
                a, b, _p = c.ecran(*c.sol(u, v))
                self.assertAlmostEqual(a, u, 4)
                self.assertAlmostEqual(b, v, 4)

    def test_camera_devinee(self):
        c = T.Camera(TAILLE, 0.4, 2.4)
        yh, hc = T.deviner_camera([boite(c, -2, 9), boite(c, 2, 18)])
        self.assertAlmostEqual(yh, 0.4, delta=0.03)
        self.assertAlmostEqual(hc, 2.4, delta=0.25)
        self.assertEqual(T.deviner_camera([]), (0.42, 1.6))

    def test_meme_cadre_que_l_image(self):
        """La scène grise part exactement du cadre de l'image (raccord), et la caméra n'est jamais recadrée."""
        c = T.Camera(TAILLE, 0.4, 1.7)
        tr = T.nouveau([{"nom": "Pilote", "genre": "personne", "couleur": "#3b82f6", "boite": boite(c, -1, 6)}], TAILLE)
        sc = B3.valider(T.scene(tr, TAILLE))
        self.assertTrue(sc["camera_exacte"])
        x, y, _z = next(o for o in sc["objets"] if o["id"] == "pilote")["cles"][0]["pos"]
        u, v, _p = T.camera(tr, TAILLE).ecran(x, y)
        b = boite(c, -1, 6)
        self.assertAlmostEqual(u, (b[0] + b[2]) / 2, 2)
        self.assertAlmostEqual(v, b[3], 2)


class Trajet(unittest.TestCase):
    def _s(self, pts, genre="personne"):
        return {"id": "p", "nom": "Pilote", "genre": genre, "couleur": "#3b82f6", "taille": 1.72, "dims": [2, 1, 1], "regard": "dos",
                "forme": "", "points": [T.point(*p[:2], **(p[2] if len(p) > 2 else {})) for p in pts]}

    def test_horaires(self):
        s = self._s([(0, 5), (0, 7.4), (0, 9.8)])
        self.assertAlmostEqual(T.horaires(s, 8)[1][0], 2.0, delta=0.1)                 # 1,2 m/s
        s["points"][2]["t"] = 6.0                                                       # heure fixée : tenue, l'étape d'avant répartie
        h = T.horaires(s, 8)
        self.assertEqual(h[2][0], 6.0)
        self.assertAlmostEqual(h[1][0], 3.0, delta=0.1)
        s["points"][1]["pause"] = 2.0
        h = T.horaires(s, 8)
        self.assertAlmostEqual(h[1][1] - h[1][0], 2.0, 2)
        self.assertEqual(h[2][0], 6.0)

    def test_cles_et_gestes(self):
        s = self._s([(0, 5), (2, 5, {"pause": 1.0, "geste": "salut"}), (2, 9, {"z": 1.2})])
        k = T.cles(s, 8)
        self.assertLessEqual(len(k), 40)
        self.assertEqual(k[0]["pos"], [0, 5, 0])
        self.assertEqual(k[-1]["pos"], [2, 9, 1.2])
        self.assertEqual(k[-1]["rot"][2] % 360, 180)                                    # finit dos à la caméra
        g = [x["geste"] for x in T.gestes(s, 8)]
        self.assertEqual(g, ["marche", "salut", "marche", "monte", "debout"])            # au sol jusqu'au pied de l'escalier
        self.assertTrue(set(g) <= set(MQ.GESTES))
        self.assertTrue({k for k, _l in T.GESTES if k} <= set(MQ.GESTES))
        for x in MQ.GESTES:                                                             # chaque geste a bien sa pose
            if x != "debout":
                self.assertTrue(any(MQ._pose(x, f) != MQ._pose("debout") for f in (0, 1)), x)

    def test_trait_simplifie(self):
        t = [(i, 0) for i in range(50)] + [(49, i) for i in range(50)]
        self.assertEqual(T.trait(t, 2), [(0, 0), (49, 0), (49, 49)])

    def test_alertes(self):
        tr = {"duree": 4.0, "horizon": 0.4, "hauteur": 1.6, "focale": 35, "camera": "fixe",
              "sujets": [self._s([(-3, 6), (3, 6)]), dict(self._s([(0, 6)]), id="q", nom="Hôtesse")]}
        a = " ".join(T.alertes(tr, TAILLE))
        self.assertIn("se touchent", a)
        tr["sujets"][0]["points"][1]["x"] = 12
        self.assertIn("court", " ".join(T.alertes(tr, TAILLE)))
        tr["sujets"] = tr["sujets"][1:]
        self.assertEqual(T.alertes(tr, TAILLE), [])

    def test_mots(self):
        tr = {"duree": 6.0, "camera": "suit:p", "sujets": [self._s([(-2, 5), (0, 8, {"geste": "tend_main", "expression": "sourit"})])]}
        m = T.en_mots(tr, TAILLE)
        for x in ("Pilote starts left", "arriving at", "smiles", "hand", "follow Pilote"):
            self.assertIn(x, m)

    def test_complexe(self):
        self.assertTrue(T.complexe("Le pilote monte l'escalier, l'hôtesse s'avance vers lui", ["Pilote", "Hôtesse"]))
        self.assertTrue(T.complexe("Elle traverse le hall", ["A", "B"]))
        self.assertFalse(T.complexe("Elle sourit à la caméra", ["A", "B"]))
        self.assertFalse(T.complexe("Elle entre", ["A"]))


class Fenetre(unittest.TestCase):
    def _d(self):
        from app.dialogues_trace_plan import DialogueTracePlan
        c = T.Camera(TAILLE, 0.4, 1.7)
        d = DialogueTracePlan(None, "t", image(), [{"nom": "Pilote", "genre": "personne", "couleur": "#3b82f6", "boite": boite(c, -2, 6)},
                                                   {"nom": "Caisse", "genre": "objet", "couleur": "#2fa36b", "boite": [0.7, 0.5, 0.8, 0.6]}])
        d.resize(1000, 690)
        d.show()
        app.processEvents()
        return d

    def _tirer(self, w, a, b):
        QTest.mousePress(w, Qt.LeftButton, pos=a.toPoint())
        for k in range(1, 11):
            QTest.mouseMove(w, (a + (b - a) * k / 10).toPoint())
        QTest.mouseRelease(w, Qt.LeftButton, pos=b.toPoint())

    def test_tracer_sur_l_image_puis_corriger_de_dessus(self):
        d = self._d()
        self.assertLessEqual(d.width(), 1024)
        s = d.trace["sujets"][0]
        a = d.vue.ecran(s["points"][0])
        b = a + QPointF(180, -30)
        self._tirer(d.vue, a, b)
        self.assertEqual(len(s["points"]), 2)
        q = d.vue.ecran(s["points"][1])
        self.assertLess((q - b).manhattanLength(), 4)                                  # le trait finit où la souris l'a laissé
        x = s["points"][1]["x"]
        a = d.dessus.ecran(s["points"][1])
        self._tirer(d.dessus, a, a + QPointF(30, 0))
        self.assertGreater(s["points"][1]["x"], x)                                     # corrigé vu de dessus : la même donnée
        d.geste.setCurrentIndex(d.geste.findData("salut"))
        self.assertEqual(s["points"][1]["geste"], "salut")
        d.a_t.setChecked(True)
        d.t.setValue(4.0)
        self.assertEqual(s["points"][1]["t"], 4.0)
        q = d.vue.ecran(s["points"][1])
        QTest.mouseClick(d.vue, Qt.RightButton, pos=q.toPoint())
        self.assertEqual(len(d.trace["sujets"][0]["points"]), 1)
        d.annuler()
        self.assertEqual(len(d.trace["sujets"][0]["points"]), 2)
        d.close()

    def test_horizon_et_lecture(self):
        d = self._d()
        s = d.trace["sujets"][0]
        a = d.vue.ecran(s["points"][0])
        d.changer_horizon(0.3)
        self.assertLess((d.vue.ecran(s["points"][0]) - a).manhattanLength(), 2)        # sa place à l'écran ne bouge pas
        d.jouer()
        self.assertTrue(d.minuterie.isActive())
        d.close()
        self.assertFalse(d.minuterie.isActive())


class Assistant(unittest.TestCase):
    def test_du_trace_a_la_prise(self):
        from app import generateurs_video as GV, motion_pro as MP
        from app.dialogues_assistant_creation import DialogueAssistant
        from app.fenetre import Fenetre as F
        f = F()
        f.bienvenue = lambda *a, **k: None
        dl = DialogueAssistant(f.nouveau_projet("16:9"), None)
        dl._test_oui = True
        img = image()
        dos = Q.dossier(dl.seq)
        vieux = os.path.join(dos, "vieux.mp4")
        open(vieux, "wb").write(b"v")
        dl.seq["personnages"] = [dict(Q.personnage("Pilote", "x"), genre="personne", source="image", boite=[0.1, 0.2, 0.25, 0.9], images=[img]),
                                 dict(Q.personnage("Caisse", "x"), genre="objet", source="image", boite=[0.6, 0.5, 0.8, 0.7], planche=vieux)]
        dl.seq["plans"] = [dict(Q.plan("Le Pilote traverse et passe derrière la Caisse.", ["Pilote", "Caisse"]), image=img, fichier=vieux)]
        dl.image = img
        dl._remplir_video()
        self.assertIn("complexe", dl.l_tracer.text())
        vu = {}

        def trace(d):
            self.assertEqual([s["nom"] for s in d.trace["sujets"]], ["Pilote", "Caisse"])
            d.tracer([(0, 0), (1.0, 7.0)])
            return True

        def gris(d):
            vu["en"] = d.description()
            return True

        def fabriquer(sc, sortie, *a, **k):
            vu["scene"] = B3.valider(sc)
            open(sortie, "wb").write(b"g")
            return {"video": sortie, "scene": vu["scene"], "positions": {}}

        dl.apercu.charger = lambda *a, **k: None

        def filmer(params, plan, b, images, dossier, *a, **k):
            vu.update(plan=plan, images=images, depart=b["depart"])
            ch = os.path.join(dossier, "vid.mp4")
            open(ch, "wb").write(b"n")
            return {"chemin": ch}
        dl._test_trace, dl._test_gris = trace, gris

        class Direct:
            arret = False
            avancer = staticmethod(lambda *a, **k: None)
        dl._lancer = lambda travail, _t, fin: fin(travail(Direct()), None)
        with mock.patch.object(B3, "fabriquer", fabriquer), mock.patch.object(MP, "filmer_plan3d", filmer), \
                mock.patch("app.blender.trouver", lambda p=None: "blender"), mock.patch.object(GV, "guides", lambda p=None: [GV.guide("muse-guide")]
                                                                                          if p is not None else GV.GUIDES):
            dl.regler_deplacements(0)
        pl = dl.seq["plans"][0]
        self.assertNotEqual(pl["fichier"], vieux)
        self.assertTrue(os.path.exists(pl["fichier"]))
        self.assertIn(vieux, pl["prises"])                                             # l'ancienne prise reste
        self.assertEqual(len(pl["trace"]["sujets"][0]["points"]), 2)                  # le tracé est gardé
        self.assertEqual(vu["depart"], img)
        self.assertEqual(vu["images"]["set"]["chemin"], img)
        self.assertIn("caisse", vu["plan"]["refs"])
        self.assertIn("EXACT BLOCKING", vu["plan"]["en"])
        self.assertIn("tracés", dl.l_tracer.text())
        dl.hide()


if __name__ == "__main__":
    unittest.main()
