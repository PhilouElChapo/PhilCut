"""1.4.6 (Philippe, 29/11) : personne qui disparaît entre deux plans, ordre du temps (entrées dans l'avion), format des
images d'après les rushes, une personne jamais dessinée deux fois."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import assistant_creation as A, sequence_ia as Q

F, C, M, H = "Femme brune", "Femme cheveux longs", "Pilote Maxime", "Hôtesse"


def _seq():
    s = Q.nouvelle("9:16")
    s["mode"], s["montage"] = "scenes", True
    s["plans"] = [
        {"action": "Maxime et l'hôtesse arrivent devant les deux femmes.", "personnages": [F, C, M, H], "duree": 6},
        {"action": "Maxime serre la main des deux femmes.", "personnages": [F, C, M], "duree": 6},
        {"action": "L'hôtesse invite les femmes. Les deux femmes montent les marches et entrent dans l'avion.",
         "personnages": [F, C, M, H], "duree": 7},
        {"action": "Par-dessus l'épaule des deux femmes, Maxime serre la main de la femme brune.",
         "personnages": [F, C, M, H], "duree": 5},
        {"action": "La porte se ferme.", "personnages": [], "coupe": True, "duree": 4}]
    return s


def _image(d, nom, L, H_):
    from PIL import Image
    ch = os.path.join(d, nom)
    Image.new("RGB", (L, H_), (90, 90, 90)).save(ch)
    return ch


class TestPresences(unittest.TestCase):
    def test_disparition(self):
        r = [x for x in A.relire_plans(_seq()) if x["plan"] == 1 and "personnages" in x["correction"]]
        self.assertEqual(len(r), 1)
        self.assertIn(H, r[0]["correction"]["personnages"])

    def test_ordre(self):
        s = _seq()
        r = [x for x in A.relire_plans(s) if x["correction"].get("_avant")]
        self.assertEqual([x["plan"] for x in r], [3])
        A.corriger_plans(s, A.relire_plans(s))
        self.assertIn("Par-dessus", s["plans"][2]["action"])
        self.assertIn("entrent dans l'avion", s["plans"][3]["action"])
        self.assertFalse(s["plans"][2]["enchainer"])
        self.assertIn(H, s["plans"][1]["personnages"])

    def test_consigne(self):
        self.assertIn("PRESENCE CONTINUE", A.CONSIGNE_ANALYSE)
        self.assertIn("ORDRE DU TEMPS", A.CONSIGNE_ANALYSE)
        self.assertIn("reste dans celui du milieu", A.CONSIGNE_MODIFIER)


class TestFormat(unittest.TestCase):
    def test_rushes_et_images(self):
        d = tempfile.mkdtemp()
        s = _seq()
        s["raccord"] = {"image_debut": _image(d, "rush.png", 1920, 1080), "image_fin": ""}
        s["plans"][0]["image"] = s["raccord"]["image_debut"]
        s["plans"][1]["image"] = _image(d, "p2.png", 720, 1280)
        s["plans"][2]["image_fin"] = _image(d, "p3f.png", 720, 1280)
        self.assertEqual(Q.format_des_rushes(s), "16:9")
        self.assertEqual(Q.retirer_hors_format(s), 0)          # tout est au format 9:16 réglé
        s["format"] = "16:9"
        self.assertEqual(Q.retirer_hors_format(s), 2)
        self.assertEqual(s["plans"][0]["image"], s["raccord"]["image_debut"])   # l'image réelle reste
        self.assertEqual(s["plans"][1]["image"], "")
        self.assertTrue(os.path.exists(os.path.join(d, "p2.png")))             # le fichier est gardé

    def test_un_seul_rush(self):
        d = tempfile.mkdtemp()
        s = _seq()
        s["image_rush"] = s["plans"][0]["image"] = _image(d, "rush.png", 1920, 1080)
        s["plans"][1]["image"] = _image(d, "p2.png", 720, 1280)
        self.assertEqual(Q.format_des_rushes(s), "16:9")
        self.assertEqual(Q.retirer_hors_format(s), 0)
        self.assertEqual(s["plans"][0]["image"], s["image_rush"])            # refusé : le rush reste
        s["format"] = "16:9"
        self.assertEqual(Q.retirer_hors_format(s), 1)
        self.assertEqual(s["plans"][0]["image"], s["image_rush"])

    def test_une_seule_fois(self):
        import inspect
        self.assertIn("EXACTLY ONCE", inspect.getsource(Q.image_arrivee))
        self.assertIn("EXACTLY ONCE", inspect.getsource(Q.image_depart))


class TestReprendre(unittest.TestCase):
    def test_derniere_modifiee_en_tete(self):
        import time
        ancienne, recente = Q.nouvelle(), Q.nouvelle()
        ancienne["cree"], recente["cree"] = time.time() - 7 * 86400, time.time() - 3600
        for s, h in ((ancienne, "Tarmac repris ce soir"), (recente, "Autre essai")):
            s.update(assistant=True, histoire=h, plans=[{"action": "x", "duree": 5, "personnages": []}])
        Q.enregistrer(recente)
        time.sleep(0.05)
        ch = Q.enregistrer(ancienne)
        os.utime(ch, None)
        liste = Q.en_cours()
        self.assertEqual(liste[0][1]["histoire"], "Tarmac repris ce soir")
        r = Q.resume_en_cours(liste[0][1])
        self.assertTrue(r.startswith("modifiée le "))
        self.assertIn("créée le ", r)
        Q.enregistrer(liste[0][1])
        self.assertNotIn("_modifiee", liste[0][1])


if __name__ == "__main__":
    unittest.main()


class TestDialogueFormat(unittest.TestCase):
    def test_question_en_reprise(self):
        from app.fenetre import Fenetre
        from app.dialogues_assistant_creation import DialogueAssistant
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("9:16")
        dl = DialogueAssistant(ed, None)
        s = _seq()
        s.update(assistant=True)
        s["plans"][0]["image"] = _image(Q.dossier(s), "depart.png", 1920, 1080)
        s["plans"][1]["image"] = _image(Q.dossier(s), "plan02_depart_1.png", 720, 1280)
        dl.seq, dl.image, dl._test_oui = s, None, True
        dl._verifier_format()
        self.assertEqual(dl.seq["format"], "16:9")
        self.assertEqual(dl.seq["plans"][1]["image"], "")
        self.assertTrue(dl.seq["plans"][0]["image"].endswith("depart.png"))
        dl.hide()


class TestCoupesInventees(unittest.TestCase):
    def test_idee_simple(self):
        s = Q.nouvelle("16:9")
        s["histoire"] = ("Secrétaire Phimax entre dans le bureau et va jusqu'à son bureau. Elle s'assoit et ouvre son ordinateur. "
                         "Puis elle lève les yeux vers la caméra et sourit.")
        s["plans"] = [{"action": "Elle traverse.", "personnages": ["S"], "duree": 7},
                      {"action": "Les escarpins avancent.", "personnages": ["S"], "coupe": True, "duree": 4},
                      {"action": "Elle s'assoit.", "personnages": ["S"], "duree": 6},
                      {"action": "Les mains ouvrent l'ordinateur.", "personnages": ["S"], "coupe": True, "duree": 4},
                      {"action": "Elle sourit.", "personnages": ["S"], "duree": 6}]
        r = [x for x in A.relire_plans(s) if x["correction"].get("_retirer")]
        self.assertEqual([x["plan"] for x in r], [1, 3])
        A.corriger_plans(s, r)
        self.assertEqual(len(s["plans"]), 3)
        self.assertIn("FIDELE A L'IDEE", A.CONSIGNE_ANALYSE)

    def test_coupe_demandee_gardee(self):
        s = Q.nouvelle("16:9")
        s["histoire"] = "Il serre la main. Un gros plan sur les mains."
        s["plans"] = [{"action": "x", "personnages": [], "coupe": True, "duree": 4}]
        self.assertFalse([x for x in A.relire_plans(s) if x["correction"].get("_retirer")])


class TestObjetSansCarte(unittest.TestCase):
    def test_carte_ajoutee(self):
        s = Q.nouvelle("16:9")
        analyse = {"personnages": [{"nom": "Directrice", "description": "femme", "genre": "personne", "sur_image": False}],
                   "plans": [{"action": "Elle ouvre l'ordinateur.", "personnages": ["Directrice", "Ordinateur portable"], "duree": 6},
                             {"action": "Les passagers.", "personnages": ["Passagers"], "duree": 5}]}
        A.appliquer(s, analyse)
        noms = {p["nom"]: p.get("genre") for p in s["personnages"]}
        self.assertEqual(noms.get("Ordinateur portable"), "objet")
        self.assertNotIn("Passagers", noms)


class TestEntreeDansUnePiece(unittest.TestCase):
    def test_bureau_n_est_pas_une_sortie(self):
        s = Q.nouvelle("16:9")
        s["plans"] = [{"action": "Directrice entre dans le bureau Phimax et va jusqu'à son bureau.", "personnages": ["Directrice"], "duree": 5},
                      {"action": "Directrice ouvre son ordinateur.", "personnages": ["Directrice"], "duree": 5}]
        self.assertFalse([x for x in A.relire_plans(s) if x["correction"].get("_avant")])


class TestTenueBibliotheque(unittest.TestCase):
    def test_fiche_gardee_ou_refaite(self):
        from app import bibliotheque_creations as B
        from PIL import Image
        d = tempfile.mkdtemp()
        pl = os.path.join(d, "planche.png")
        Image.new("RGB", (40, 20)).save(pl)
        entree = {"id": "x", "genre": "personnage", "nom": "Directrice", "fichiers": {"planche": pl},
                  "donnees": {"tenue": {"id": "t1", "nom": "Tenue Directrice", "description": "jupe"}}}
        e = {"type": "personne"}
        B.vers_carte(entree, e)
        p = dict(e, images=[pl])
        self.assertTrue(Q._tenue_de_la_fiche(p))                # même tenue : fiche gardée, rien à payer
        p["tenue"] = {"id": "t2"}
        self.assertFalse(Q._tenue_de_la_fiche(p))               # autre tenue : fiche refaite pour cette création


class TestLieuDuPlan(unittest.TestCase):
    def test_lieu_repris(self):
        s = Q.nouvelle("16:9")
        s["lieux"] = [{"nom": "Bureau Phimax"}]
        self.assertEqual(Q.lieu_du_plan(s, {"lieu": "bureau"})["nom"], "Bureau Phimax")
        self.assertEqual(Q.lieu_du_plan(s, {"lieu": ""})["nom"], "Bureau Phimax")
        s["lieux"].append({"nom": "Tarmac"})
        self.assertIsNone(Q.lieu_du_plan(s, {"lieu": ""}))
        self.assertEqual(Q.lieu_du_plan(s, {"lieu": "le tarmac"})["nom"], "Tarmac")
