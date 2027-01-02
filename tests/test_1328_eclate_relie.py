"""1.4.251 (Philippe, 02/01/2027 : « tout doit être lié et non prévoir cas par cas », « relier et non rajouter ») : un seul moteur d'éclaté pour le motion,
l'Atelier image et la Fabrique ; chaque pièce part dans son sens ; la photo telle quelle ; poussière, coupe et noms ; les anciens brouillons intacts."""
import copy
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import commun                                                   # noqa: E402

app_ = commun.application()
import cv2                                                      # noqa: E402
import numpy as np                                              # noqa: E402
from app import blender_scene as BS, brouillon3d as B3, effets_eclate as EE, eclate_recette as E, film_motion as FM, jonction as J, motion_pro as MP      # noqa: E402

D = tempfile.mkdtemp(prefix="philcut-t1328-")
AVION = {"titre": "Piper", "mode": "autour", "vue": 10, "reglages": {"effets": True}, "pieces": [
    {"id": "fuselage", "nom": "fuselage", "forme": "coque", "dims": [3.6, .6, .7], "pos": [0, 0, .9], "etage": 0, "couleur": "#f2c21a", "matiere": "peinture",
     "detail": {"sections": [[0, .1, .2, 0], [1, .6, .7, 0], [2, .5, .5, 0]]}, "photo": [0, .3, .9, .7]},
    {"id": "aile_g", "nom": "aile", "forme": "aile_profilee", "dims": [.8, 3, .1], "pos": [.4, -1.6, 1.3], "etage": 1, "sens": [0, -1, 0], "couleur": "#f2c21a"},
    {"id": "aile_d", "nom": "aile", "forme": "aile_profilee", "dims": [.8, 3, .1], "pos": [.4, 1.6, 1.3], "etage": 1, "sens": [0, 1, 0], "couleur": "#f2c21a"},
    {"id": "capot", "nom": "capot", "forme": "galette", "dims": [.4, .5, .5], "pos": [1.9, 0, .9], "etage": 1, "sens": [1, 0, 0], "couleur": "#f2c21a"},
    {"id": "helice", "nom": "hélice", "forme": "helice_pales", "dims": [.1, 1.4, 1.4], "pos": [2.2, 0, .9], "etage": 2, "sens": [1, 0, 0], "couleur": "#202020"},
    {"id": "fond_piste", "nom": "roue", "forme": "roue_pneu", "dims": [.4, .2, .4], "pos": [.8, 0, .2], "etage": 1, "sens": [0, 0, -1], "couleur": "#202020"}]}


def png(nom, alpha=True):
    im = np.zeros((120, 200, 4), np.uint8)
    im[20:110, 15:185] = (30, 190, 240, 255)
    if not alpha:
        im[:, :, 3] = 255
    ch = os.path.join(D, nom)
    cv2.imwrite(ch, im if alpha else im[:, :, :3])
    return ch


class Pieces(unittest.TestCase):
    def test_les_formes_et_les_listes_de_points(self):
        self.assertEqual(set(E.FORMES) - set(BS.FORMES_FINES), set(E.SIMPLES))
        self.assertEqual(set(E.MATIERES) | {"mie"}, set(BS.MATIERES))
        d = E.detail_net({"points": [[0, 1], [1e9, "x"], "bidon"], "trous": [[0, 0, -1]], "dents": 9999, "sections": "non", "code": "os.remove"})
        self.assertEqual(d, {"points": [[0, 1], [1000, 0]], "dents": 160})

    def test_chacune_dans_son_sens(self):
        r = E.valider(AVION)
        p = {x["id"]: x["pos"] for x in r["pieces"]}
        fin = E.ecarter(r["pieces"], 1.0, "autour")
        self.assertEqual(fin["fuselage"], p["fuselage"])
        self.assertLess(fin["aile_g"][1], p["aile_g"][1] - 0.05)
        self.assertGreater(fin["aile_d"][1], p["aile_d"][1] + 0.05)
        self.assertLess(fin["fond_piste"][2], p["fond_piste"][2])
        self.assertGreater(fin["helice"][0], fin["capot"][0] + 0.05)       # l'hélice reste devant le capot

    def test_monte_ouvert_remonte(self):
        sc = E.scene(E.valider(AVION), [640, 360])
        for o in sc["objets"][1:]:
            self.assertEqual(o["cles"][0]["pos"], o["cles"][-1]["pos"])
            self.assertEqual(o["partie_de"], "objet")
        self.assertEqual(sc["camera"]["cles"][0]["pos"], sc["camera"]["cles"][-1]["pos"])      # la dernière image est la première

    def test_proportions_de_la_photo(self):
        r = E.accorder(E.valider(AVION), 0.6, 10)
        l, h = E._vu([c for p in r["pieces"] for c in E._coins(p, p["pos"])], 10)
        self.assertAlmostEqual(h / l, 0.6, delta=0.05)


class Motion(unittest.TestCase):
    def setUp(self):
        self.decor = os.path.join(D, "decor.png")
        cv2.imwrite(self.decor, np.full((360, 640, 3), 120, np.uint8))
        self.plan = {"id": "p", "en": "The Piper comes apart into many pieces, then it is whole again", "duree": 7, "refs": ["piper"]}
        self.images = {"piper": {"chemin": png("piper.png"), "telle": True, "en": "the Piper"}, "decor": {"chemin": self.decor, "decor": True, "en": "tarmac"}}
        self.demandes = []

        def ia(p, c, t, **k):
            self.demandes.append((c, t, k))
            if c == J.CONSIGNE_PLACE:
                return {"cx": .5, "sol": .8, "largeur": .36}
            return copy.deepcopy(AVION)
        m = mock.patch("app.ia.demander", ia)
        m.start()
        self.addCleanup(m.stop)

    def test_le_motion_prend_le_moteur_commun(self):
        sc = MP.scene_plan3d({"motion_pro_details": "extreme"}, self.plan, (1280, 720), D, self.images)
        self.assertIn("About 75", self.demandes[0][0])
        self.assertIn("photo", self.demandes[0][1].lower())
        self.assertEqual(sum(1 for o in sc["objets"] if o.get("partie_de")), 6)
        self.assertEqual(sc["photo"], self.images["piper"]["chemin"])
        self.assertTrue(sc["effets"])                               # demandé par la phrase
        MP.scene_plan3d({}, self.plan, (1280, 720), D, self.images)
        self.assertEqual(len(self.demandes), 1)                     # refaire le brouillon ne repaie pas les pièces
        self.assertTrue(B3.en_pieces(sc))                           # « Garder le rendu de Blender » est proposé

    def test_le_reglage_du_piper_reste(self):
        avant = {"motion_pro_eclate": "avant"}
        self.assertFalse(E.par_blender(avant, self.plan))
        self.assertFalse(E.par_blender({}, self.plan, {"piper": "x.glb"}))
        self.assertFalse(E.par_blender({}, {"en": "A woman walks in the hangar"}))
        with mock.patch.object(B3, "ecrire", lambda *a, **k: B3.exemple_montre()):
            sc = MP.scene_plan3d(avant, self.plan, (1280, 720), D, self.images)
        self.assertNotIn("recette", sc)

    def test_part_de_l_image_du_film_et_y_revient(self):
        self.plan["jonction"] = J.creer({}, self.plan, self.images, (1280, 720), D)
        sc = J.preparer_scene(MP.scene_plan3d({}, self.plan, (1280, 720), D, self.images))
        self.assertIn("fond_piste", {o["id"] for o in sc["objets"]})          # une pièce nommée « fond » n'est pas un décor
        self.assertTrue(sc["camera_fixe"] and sc["fond_transparent"])
        self.assertEqual(sc["objets"][0]["cles"][0]["rot"], [0, 0, 0])

    def test_une_photo_sans_decor_a_son_fond(self):
        images = {"burger": {"chemin": png("b.png", False), "telle": True, "en": "burger"}}
        plan = dict(self.plan, refs=["burger"])
        with mock.patch.object(E, "detourer", lambda p, d: png("b2.png")):
            E.preparer_sujet({}, plan, images, (640, 360), D)
        self.assertTrue(J.possible({}, plan, images))

    def test_l_ia_voit_un_seul_objet(self):
        sc = MP.scene_plan3d({}, self.plan, (1280, 720), D, self.images)
        plie = B3.replier(sc)
        self.assertEqual([o["forme"] for o in plie["objets"]], ["eclate"])
        again = B3.valider(B3._avec_recette({k: plie[k] for k in ("duree", "taille", "camera", "objets")}, sc))
        self.assertEqual(len(again["objets"]), len(sc["objets"]))
        self.assertEqual(again["objets"][1]["cles"][0]["pos"], sc["objets"][1]["cles"][0]["pos"])
        self.assertNotIn("recette", json.dumps(B3._pour_la_consigne(sc)))
        lent = B3.etirer(sc, 12)
        self.assertAlmostEqual(lent["objets"][0]["eclate"]["eclatement"][-1]["t"], 12)

    def test_corriger_change_les_pieces(self):
        sc = MP.scene_plan3d({}, self.plan, (1280, 720), D, self.images)
        neuf = copy.deepcopy(AVION)
        neuf["pieces"].append({"id": "pilote", "nom": "siège", "forme": "boite", "dims": [.3, .3, .3], "pos": [0, 0, 1], "etage": 3, "couleur": "#333333"})
        neuf["reglages"] = {"ecart": 1.5}
        with mock.patch("app.ia.demander", lambda p, c, t, **k: self.demandes.append(t) or neuf):
            r = B3.corriger({}, sc, "ajoute un siège")
        self.assertIn("ajoute un siège", self.demandes[-1])
        self.assertEqual(len(r["objets"]), len(sc["objets"]) + 1)
        self.assertEqual(max(c["ecart"] for c in r["objets"][0]["eclate"]["eclatement"]), 1.5)

    def test_avec_une_personne(self):
        images = dict(self.images, maxime={"chemin": png("m.png"), "fiche": png("m.png"), "nom_biblio": "Maxime", "genre_biblio": "personnage", "en": "pilot"})
        scene = {"duree": 7, "camera": {"cles": [{"t": 0, "pos": [0, -9, 2], "vise": [0, 0, 1]}]},
                 "objets": [{"id": "maxime", "forme": "oeuf", "fiche": "maxime", "cles": [{"t": 0, "pos": [-3, 0, 0]}]},
                            {"id": "avion", "forme": "eclate", "dims": [7, 7, 7], "cles": [{"t": 0, "pos": [1, 0, 0]}], "eclatement": [{"t": 1, "ecart": 0}, {"t": 3, "ecart": 1}]}]}
        with mock.patch("app.ia.demander", lambda p, c, t, **k: copy.deepcopy(AVION) if "EXPLODED VIEW of an object" in c else copy.deepcopy(scene)):
            sc = MP.scene_plan3d({}, dict(self.plan, refs=["piper", "maxime"]), (1280, 720), D, images)
        ids = {o["id"] for o in sc["objets"]}
        self.assertTrue({"maxime", "avion", "fuselage", "helice"} <= ids)
        self.assertAlmostEqual(next(o for o in sc["objets"] if o["id"] == "avion")["cles"][0]["echelle"], 5)

    def test_mots_qui_declenchent(self):
        for t in ("its ingredients rise one after the other", "the burger splits into its layers", "the watch is taken apart", "il part en plusieurs morceaux"):
            self.assertTrue(B3.est_eclate(t), t)
        for t in ("confetti explosion behind the title", "a woman walks to her desk and sits", "pieces of music"):
            self.assertFalse(B3.est_eclate(t), t)
        prep = MP.lire_preparation({"plans3d": [{"id": "a", "en": "The burger opens upward and closes again slowly", "duree": 5, "eclate": True}]}, set(), avec_3d=True)
        self.assertTrue(B3.est_eclate(prep["plans3d"][0]["en"]))
        self.assertEqual(prep["plans3d"][0]["duree"], 7)

    def test_le_film_motion_aussi(self):
        import inspect
        self.assertIn("MP.scene_plan3d", inspect.getsource(FM.brouillon))


class AnciensBrouillons(unittest.TestCase):
    def test_personnages_et_objets_inchanges(self):
        sc = B3.valider({"duree": 5, "objets": [{"id": "manager", "forme": "mannequin", "gestes": [{"t": 0, "geste": "debout"}], "cles": [{"t": 0, "pos": [0, 0, 0]}]},
                                               {"id": "bureau", "forme": "cube", "dims": [2, 1, .8], "cles": [{"t": 0, "pos": [2, 0, .4]}]}],
                         "camera": {"cles": [{"t": 0, "pos": [0, -6, 2], "vise": [0, 0, 1]}]}})
        for k in ("recette", "photo", "effets", "noms", "coupe", "beau"):
            self.assertNotIn(k, sc)
        self.assertEqual(B3.personnes(sc), [("manager", "mannequin")])
        self.assertFalse(B3.en_pieces(sc))


class SurLesImages(unittest.TestCase):
    def test_noms_sans_se_toucher(self):
        from PySide6.QtGui import QImage
        r = E.valider(AVION)
        img = QImage(600, 900, QImage.Format_RGB32)
        img.fill(0)
        pos = {p["id"]: [0.5, 0.2 + 0.1 * k, 0.4, 0.15 + 0.1 * k, 0.6, 0.25 + 0.1 * k] for k, p in enumerate(r["pieces"])}
        self.assertEqual(EE.etiquettes(img, pos, r), 5)              # deux ailes, un seul nom
        self.assertTrue(any(img.pixelColor(x, y).lightness() > 120 for x in range(10, 150, 2) for y in range(100, 700, 3)))

    def test_poussiere_au_bon_moment(self):
        sc = E.scene(E.valider(AVION), [320, 180], effets=True)
        ims = []
        for k in range(30):
            ch = os.path.join(D, f"p{k:03d}.png")
            cv2.imwrite(ch, np.zeros((180, 320, 3), np.uint8))
            ims.append(ch)
        EE.poussieres(ims, {"cadence": 24, "images": [{"objet": [.5, .5, .3, .3, .7, .8]}] * 168}, sc)
        self.assertEqual(cv2.imread(ims[5]).max(), 0)
        self.assertGreater(cv2.imread(ims[24]).max(), 60)

    def test_photo_telle_quelle(self):
        rendu = np.zeros((300, 300, 3), np.uint8)
        rendu[100:250, 80:220] = 90
        out = E.poser_photo(rendu, png("q.png"), "#000000")
        self.assertTrue(np.allclose(out[200, 150], (30, 190, 240), atol=3))
        self.assertEqual(out[20, 20].max(), 0)
        sc = {"photo": png("q.png"), "objets": [{"id": "a", "couleur": "#f0be1e", "photo": [.1, .2, .9, .9]}, {"id": "b", "couleur": "#111111"}]}
        self.assertEqual(E.plaquettes(sc, D), 1)
        self.assertEqual(E.plaquettes(dict(sc, coupe=True), D), 0)


if __name__ == "__main__":
    unittest.main()
