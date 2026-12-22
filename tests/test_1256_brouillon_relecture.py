"""1.4.169 : brouillon 3D — personne en œuf ou en pantin (l'IA propose, on décide), relecture par l'IA qui regarde le rendu."""
import os, shutil, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import brouillon3d as B3, ia, moteur

SCENE = {"duree": 3, "taille": [640, 360], "objets": [
    {"id": "limousine", "forme": "cube", "dims": [5.5, 1.9, 1.4], "cles": [{"t": 0, "pos": [0, 0, 0.7]}]},
    {"id": "laura", "forme": "oeuf", "taille": 1.7, "couleur": "#d04a6a", "fiche": "laura",
     "cles": [{"t": 0, "pos": [1, -2, 0]}, {"t": 3, "pos": [3, -3, 0]}]},
    {"id": "chauffeur", "forme": "mannequin", "gestes": [{"t": 0, "geste": "salut"}], "cles": [{"t": 0, "pos": [-1, -2, 0]}]}],
    "camera": {"cles": [{"t": 0, "pos": [2, -11, 2.2], "vise": [0, 0, 1]}]}}


class BrouillonRelecture(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1256-")
        self.v = os.path.join(self.d, "b.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:d=3:r=24", "-pix_fmt", "yuv420p", self.v])

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_oeuf_deplie_et_replie(self):
        v = B3.valider(SCENE)
        ids = [o["id"] for o in v["objets"]]
        self.assertIn("laura_corps", ids)
        self.assertIn("laura_nez", ids)
        racine = next(o for o in v["objets"] if o["id"] == "laura")
        self.assertEqual(racine["forme"], "pivot")
        self.assertEqual(len(racine["cles"]), 2)                 # le trajet reste sur la personne
        self.assertEqual(racine["fiche"], "laura")
        self.assertEqual(B3.personnes(v), [("laura", "oeuf"), ("chauffeur", "mannequin")])
        plie = B3.replier(v)
        self.assertEqual([o["forme"] for o in plie["objets"]], ["cube", "oeuf", "mannequin"])
        self.assertEqual(B3.personnes(B3.valider(v)), B3.personnes(v))       # valider deux fois ne change rien
        self.assertEqual(len(B3.valider(v)["objets"]), len(v["objets"]))

    def test_on_decide_oeuf_ou_pantin(self):
        v = B3.valider(SCENE)
        n = B3.changer_modelisation(v, "chauffeur", "oeuf")
        self.assertEqual(dict(B3.personnes(n))["chauffeur"], "oeuf")
        self.assertNotIn("chauffeur_tete", [o["id"] for o in n["objets"]])
        retour = B3.changer_modelisation(n, "chauffeur", "mannequin")
        chauffeur = next(o for o in B3.replier(retour)["objets"] if o["id"] == "chauffeur")
        self.assertEqual(chauffeur["gestes"][0]["geste"], "salut")           # ses gestes sont revenus
        l = B3.changer_modelisation(v, "laura", "mannequin")
        self.assertEqual(next(o for o in B3.replier(l)["objets"] if o["id"] == "laura")["gestes"][0]["geste"], "debout")
        self.assertIn('"oeuf"', B3.CONSIGNE_SCENE)

    def test_relecture_regarde_les_images(self):
        v = B3.valider(SCENE)
        vus = {}

        def faux(params, consignes, texte, images=None, json_attendu=False, max_jetons=4000, moteurs_choisis=None):
            vus["images"] = [os.path.isfile(i) for i in images]
            vus["consignes"] = consignes
            corrigee = B3.replier(v)
            corrigee["camera"] = {"cles": [{"t": 0, "pos": [0, -14, 3], "vise": [0, 0, 1]}]}
            return {"ok": False, "defauts": ["A 2 s, Laura sort du cadre à droite."], "scene": corrigee}
        with mock.patch.object(ia, "demander", faux):
            defauts, neuve = B3.relire({}, v, self.v, "Laura sort de la limousine")
        self.assertEqual(vus["images"], [True] * 4)
        self.assertIn("LOOK at the frames", vus["consignes"])
        self.assertEqual(len(defauts), 1)
        self.assertEqual(neuve["camera"]["cles"][0]["pos"], [0, -14, 3])
        self.assertEqual(B3.personnes(neuve), B3.personnes(v))
        with mock.patch.object(ia, "demander", lambda *a, **k: {"ok": True, "defauts": [], "scene": None}):
            self.assertEqual(B3.relire({}, v, self.v, "x"), ([], None))

    def test_trois_tours_au_plus_et_arret_des_que_bon(self):
        v = B3.valider(SCENE)
        tours = []

        def faux_relire(params, scene, video, description, n=4):
            tours.append(1)
            return (["défaut"], scene) if len(tours) < 2 else ([], None)

        def faux_fabriquer(scene, sortie, params=None, progression=None, arret=lambda: False, dessins=None):
            return {"video": self.v, "scene": scene}
        with mock.patch.object(B3, "relire", faux_relire), mock.patch.object(B3, "fabriquer", faux_fabriquer):
            b, journal = B3.relire_et_corriger({}, {"video": self.v, "scene": v}, "x", os.path.join(self.d, "r.mp4"))
        self.assertEqual([k for k, _d in journal], [1, 2])                   # arrêt au deuxième tour : plus de défaut
        tours.clear()
        with mock.patch.object(B3, "relire", lambda *a, **k: (tours.append(1), (["d"], v))[1]), \
                mock.patch.object(B3, "fabriquer", faux_fabriquer):
            b, journal = B3.relire_et_corriger({}, {"video": self.v, "scene": v}, "x", os.path.join(self.d, "r.mp4"))
        self.assertEqual(len(journal), 3)
        self.assertGreater(B3.cout_relecture({}), 0)

    def test_fenetre(self):
        from PySide6.QtWidgets import QMessageBox
        from app.dialogues_brouillon3d import DialogueBrouillon3D
        v = B3.valider(SCENE)
        with mock.patch("app.dialogues_creatif.ApercuCreation.charger", lambda *a, **k: None):
            d = DialogueBrouillon3D(None, {}, {"video": self.v, "scene": v}, "Laura sort de la limousine", {"nom": "Kling"})
            self.assertEqual(sorted(d._choix), ["chauffeur", "laura"])
            self.assertEqual(d._choix["laura"].currentData(), "oeuf")
            self.assertEqual(d._choix["chauffeur"].currentData(), "mannequin")
            self.assertIn("$", d.b_relire.text())
            with mock.patch("app.dialogues_brouillon3d.choisir_clair", return_value=None):
                d.relire()                                        # refusé : rien n'est lancé, rien n'est payé
            self.assertIsNone(d.tache)
            d._relu(({"video": self.v, "scene": B3.changer_modelisation(v, "laura", "mannequin")}, [(1, ["Laura flotte."]), (2, [])]), None)
            self.assertEqual(d._choix["laura"].currentData(), "mannequin")
            self.assertIn("Laura flotte.", d.description())
            d.done(0)


if __name__ == "__main__":
    unittest.main()
