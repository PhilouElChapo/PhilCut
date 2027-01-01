"""1.4.236 : les retours de Philippe sur la Manager (30/12, 23 h 23) : tenue perdue en composant, « bureau » pris pour un lieu, fiche pas reprise,
départ au milieu de l'image, meubles absents, elle s'en va trop loin et sort du cadre, trois quarts."""
import copy, json, os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import assistant_creation as A, bibliotheque_creations as B, brouillon3d as B3, ia, semi_pro as SP, sequence_ia as Q, tenue_composee as TC, \
    trace_plan as T
from test_1276_trace_deplacements import TAILLE, image

PHRASE = "La Manager, assise sur le meuble à gauche, se lève et fait le tour du bureau. Elle s'arrête debout près du fauteuil."
LU = {"horizon": 0.44, "fond": 5.6, "meubles": [
    {"nom": "bureau", "en": "wooden desk", "derriere": "", "boite": [0.29, 0.7, 1.0, 1.0], "l": 2.6, "p": 1.1, "h": 0.76, "au_sol": False},
    {"nom": "fauteuil", "en": "office chair", "derriere": "bureau", "boite": [0.59, 0.48, 0.79, 0.72], "l": 0.7, "p": 0.7, "h": 1.2, "au_sol": False}, "x"],
    "sujets": [{"nom": "Manager", "boite": [0.15, 0.25, 0.32, 0.95], "assise": True, "geste": "vole", "trajet": [
        {"meuble": "bureau", "cote": "devant"}, {"meuble": "bureau", "cote": "droite"}, {"meuble": "fauteuil", "cote": "derriere"}, {"meuble": "lune"}]}]}


def trace(duree=6.0):
    return T.nouveau([{"nom": "Manager", "genre": "personne", "couleur": "#3b82f6", "boite": [.2, .25, .3, .95]}], TAILLE, duree)


def lue(r=LU):
    with mock.patch.object(ia, "demander", return_value=copy.deepcopy(r)):
        return SP.lire_image({}, trace(), TAILLE, "x.png", PHRASE)


class Lecture(unittest.TestCase):
    def test_meubles_et_trajet(self):
        t = lue()
        json.dumps(t)
        bureau, fauteuil = t["decor"]
        self.assertGreaterEqual(fauteuil["y"], bureau["y"] + bureau["dims"][1] / 2)              # derrière le bureau
        P = t["sujets"][0]["points"]
        self.assertEqual((P[0]["geste"], P[0]["pause"]), ("assis", 1.5))
        self.assertLess(P[0]["x"], -0.8)                                                        # sa vraie place, à gauche
        self.assertLessEqual(max(p["y"] for p in P), t["fond"])
        self.assertEqual(P[-1]["geste"], "")
        chemin = [q for m in T.courbe(P) for q in m]
        self.assertFalse([q for q in chemin if T._dans(bureau, {"x": q[0], "y": q[1]}, -0.12)])  # elle fait le tour
        # 1.4.246 : ce bureau va jusqu'au bord de l'image : sa longueur est à vérifier, et c'est la seule remarque
        self.assertEqual([a for a in T.alertes(dict(t, camera="cadre"), TAILLE) if "coupé par le bord" not in a], [])
        sc = B3.valider(T.scene(t, TAILLE))
        self.assertEqual(sum(o["id"].startswith("meuble_") for o in sc["objets"]), 2)
        en = T.en_mots(t, TAILLE)
        self.assertIn("wooden desk", en)
        self.assertIn("only then starts walking", en)
        self.assertGreater(t["duree"], 6)

    def test_illisible(self):
        for r in ([], {"sujets": "?", "meubles": None}, {}):
            with self.assertRaises((ValueError, )):
                lue(r)

    def test_mur_du_fond(self):
        c = T.camera(lue(), TAILLE)
        self.assertGreater(c.sol(0.8, 0.5)[1], 6)
        x, y = c.sol_piece(0.8, 0.5, 0.0, 5.0)
        self.assertEqual(y, 5.0)
        self.assertAlmostEqual(x / y, c.sol(0.8, 0.5)[0] / c.sol(0.8, 0.5)[1], 5)


class Trajet(unittest.TestCase):
    def test_postures(self):
        self.assertEqual(T.postures(PHRASE), (True, False))
        self.assertEqual(T.postures("Déjà debout, elle s'assoit."), (False, True))
        self.assertEqual(T.postures("La Manager, déjà assise à son bureau, sourit"), (True, False))

    def test_garder_dans_le_cadre(self):
        t = trace(8.0)
        t["sujets"][0]["points"] += [T.point(1.5, 3.2), T.point(4.5, 4.5), T.point(3.0, 7.0)]
        self.assertTrue(any("cadre" in a or "image" in a for a in T.alertes(dict(t, camera="recule"), TAILLE)))
        u = dict(t, camera="cadre")
        self.assertEqual(T.sorties(u, TAILLE), [])
        k = B3.valider(T.scene(u, TAILLE))["camera"]["cles"]
        self.assertEqual([round(a, 2) for a in k[0]["pos"][:2]], [0, 0])                       # part du cadre de l'image
        self.assertTrue(all(b["pos"][1] <= a["pos"][1] + 1e-6 for a, b in zip(k, k[1:])))         # pas de va-et-vient
        self.assertEqual(SP.mises(t, TAILLE)[0][3]["camera"] in ("cadre", "recule_large"), True)
        self.assertNotIn("locked-off", T.en_mots(u, TAILLE))

    def test_trop_loin(self):
        t = trace(13.0)
        t["sujets"][0]["points"].append(T.point(3, 21))
        self.assertTrue(any("trop loin" in a for a in T.alertes(t, TAILLE)))

    def test_trois_quarts(self):
        t = trace()
        s = t["sujets"][0]
        s["points"] += [T.point(1.5, 4), T.point(3, 4)]
        s["points"][1]["tourne"] = "tq_droite"
        k, h = T.cles(s, 6.0), T.horaires(s, 6.0)
        c = next(x for x in k if x["t"] > h[1][0] + 0.3)
        vers = __import__("math").degrees(__import__("math").atan2(-c["pos"][0], c["pos"][1]))
        self.assertAlmostEqual((c["rot"][2] - vers) % 360, 45, delta=1)
        self.assertIn("three-quarter", T.en_mots(t, TAILLE))

    def test_place_trouvee(self):
        seq = {"personnages": [dict(Q.personnage("Manager", "x"), genre="personne")], "plans": [Q.plan("La Manager marche.", ["Manager"])], "lieux": []}
        with mock.patch.object(T, "gens_sur_l_image", return_value=[[.1, .2, .3, .9]]):
            s, a_dire = T.sujets_du_plan(seq, 0, "x.png")
        self.assertEqual((s[0]["boite"], a_dire), ([.1, .2, .3, .9], False))
        s, a_dire = T.sujets_du_plan(seq, 0, image())                                           # personne sur l'image : comme avant
        self.assertTrue(a_dire)


class Fenetres(unittest.TestCase):
    def test_tenue_gardee(self):
        from app.dialogues_tenues import DialogueNouvelleTenue
        d = DialogueNouvelleTenue(None, {})
        d.desc.setPlainText("Mini-jupe en cuir noir, chemise blanche")

        def composer(x):
            x.compo = TC.nettoyer(dict(x.compo, pieces=[{"piece": next(k for k in TC.PIECES if "collier" in k)}]))
            x.resultat = TC.en_tenue(x.compo, "")
            return True
        d._test_composer = composer
        d.composer()
        self.assertIn("Mini-jupe en cuir noir, chemise blanche", d.desc.toPlainText())
        self.assertIn("ollier", d.desc.toPlainText())

    def _assistant(self):
        from app.dialogues_assistant_creation import DialogueAssistant
        from app.fenetre import Fenetre as F
        f = self.f = F()
        f.bienvenue = lambda *a, **k: None
        dl = DialogueAssistant(f.nouveau_projet("16:9"), None)
        dl.params["dossier_bibliotheque_creations"] = tempfile.mkdtemp()
        return dl

    def test_le_bureau_n_est_pas_le_lieu(self):
        dl = self._assistant()
        dl.seq["personnages"] = [dict(Q.personnage("Manager Phimax", "x"), genre="personne")]
        dl.seq["lieux"] = [Q.lieu("Bureau Phimax", "x")]
        noms = {n[0]: n[1] for n in dl._noms_des_cartes()}
        self.assertNotIn("bureau", noms["Bureau Phimax"])
        self.assertIn("manager", noms["Manager Phimax"])

    def test_fiche_du_meme_nom(self):
        dl = self._assistant()
        with mock.patch.object(B, "dossier", return_value=tempfile.mkdtemp()):
            e = B.garder(dl.params, "personnage", "Manager", "neuve", {"planche": image(), "gros_plan_video1": image()})
            B.garder(dl.params, "lieu", "Bureau Phimax", "vue mer", {"planche": image()})
            dl.seq["personnages"] = [dict(Q.personnage("Manager", "ancienne"), genre="personne", planche=image())]
            dl.seq["lieux"] = [Q.lieu("Bureau Phimax", "x")]
            dl._test_suivre = True
            dl._suivre_bibliotheque(False)
            p = dl.seq["personnages"][0]
            self.assertEqual((p["biblio"], p["planche"]), (e["id"], e["fichiers"]["planche"]))
            self.assertTrue(p["gros_plans"])
            self.assertTrue(os.path.exists(dl.seq["lieux"][0]["planche"]))
            self.assertEqual(A.change_dans_bibliotheque(dl.params, p), [])

    def test_trace_vue(self):
        from app.dialogues_trace_plan import DialogueTracePlan
        d = DialogueTracePlan(None, "Plan 1", image(), [{"nom": "Manager", "genre": "personne", "couleur": "#3b82f6", "boite": [.2, .25, .3, .95]}], 6.0, lue())
        d.show()
        app.processEvents()
        d.choisir(0, 1)
        self.assertEqual(d.l_regard.text(), "Tourné")
        d.regard.setCurrentIndex(d.regard.findData("tq_gauche"))
        self.assertEqual(d.trace["sujets"][0]["points"][1]["tourne"], "tq_gauche")
        self.assertEqual(d.trace["sujets"][0]["regard"], "camera")
        d.placer_arrivee(0, -6)
        self.assertEqual(d.trace["arrivee"]["y"], -6)
        self.assertEqual(len(d.trace["decor"]), 2)
        if os.environ.get("PHILCUT_VUE"):
            d.grab().save(os.environ["PHILCUT_VUE"])
        d.hide()


if __name__ == "__main__":
    unittest.main()
