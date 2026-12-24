"""1.4.192 (Philippe, 24/12 16h48) : mon décor part au plan filmé ; « Motion long, comme un film » : un texte, des plans enchaînés."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import cv2
import numpy as np
from app import film_motion as F, generateurs_video as GV, motion_pro as MP
from test_1266_eclate_blender_lent import film as video


def image(d, nom, coul, alpha=False):
    im = np.full((360, 640, 3), coul, np.uint8)
    if alpha:
        a = np.zeros((360, 640), np.uint8)
        a[100:260, 100:500] = 255
        im = cv2.merge([im, a])
    ch = os.path.join(d, nom + ".png")
    cv2.imwrite(ch, im)
    return ch


REPONSE = {"titre": "Phimax", "absents": ["Copilote"], "remarques": ["cinq personnes"], "plans": [
    {"titre": "Hangar", "genre": "filme", "texte": "La Directrice marche dans le hangar.", "en": "0-8 s: Directrice walks", "duree": 8, "lieu": "hangar",
     "images": ["hangar"], "suite": True, "blender": False},
    {"titre": "Suite", "genre": "filme", "texte": "La Directrice sort, la Secrétaire arrive.", "en": "0-8 s: goes on", "duree": 99, "lieu": "hangar",
     "suite": True, "blender": False},
    {"titre": "Parachutes", "genre": "filme", "texte": "Le Pilote descend.", "en": "0-9 s: descent", "duree": 9, "lieu": "tarmac", "suite": False,
     "blender": True},
    {"titre": "Portraits", "genre": "motion", "texte": "Portrait de la Directrice « La Directrice ».", "en": "x", "duree": 10, "lieu": "inconnu",
     "suite": True}, {"titre": "vide", "texte": " "}]}


class Decor(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1268-")
        self.images = {"hangar": {"chemin": image(self.d, "hangar", 90), "decor": True, "telle": True, "en": "hangar"},
                       "dir": {"chemin": image(self.d, "dir", 200), "fiche": image(self.d, "dir_f", 210), "genre_biblio": "personnage", "en": "woman"}}

    def test_le_lieu_part_en_premier(self):
        plan = {"id": "p", "en": "a woman walks", "refs": ["dir"], "duree": 8}
        for ident, n in (("seedance-guide", 9), ("kling-o3-guide", 4)):
            ch, leg = MP.references_plan(plan, self.images, GV.guide(ident), {"scene": {}})
            self.assertEqual(ch[0], self.images["hangar"]["chemin"])
            self.assertIn("REAL SET", leg[0])
            self.assertEqual((len(ch), len(leg)), (3, 3))
            self.assertLessEqual(len(ch), n)

    def test_l_eclate_ne_change_pas(self):
        """Avec le raccord invisible, la jonction porte déjà le décor : rien de plus, et le décor n'est jamais un sujet."""
        j = {"image": self.images["hangar"]["chemin"]}
        ch, leg = MP.references_plan({"refs": ["dir"], "jonction": j}, self.images, GV.guide("seedance-guide"), {"scene": {"jonction": j}})
        self.assertIn("START AND END FRAME", leg[0])
        self.assertNotIn("REAL SET", " ".join(leg))
        prep = MP.lier_mes_images({"images": [], "plans3d": [{"refs": ["hangar"], "en": "piper explodes"}]},
                                  [{"id": "hangar", "chemin": "x", "role": "telle", "decor": True}, {"id": "piper", "chemin": "y", "role": "telle"}])
        self.assertEqual(prep["plans3d"][0]["refs"], ["piper"])

    def test_l_ia_du_brouillon_voit_le_lieu(self):
        vu = {}

        def ecrire(params, desc, *a, **k):
            vu.update(desc=desc, images=k["images"])
            return {"duree": 8, "objets": [], "camera": {"cles": []}}
        with mock.patch("app.brouillon3d.ecrire", ecrire), mock.patch("app.brouillon3d.rythmer", lambda s, _e: s):
            MP.scene_plan3d({}, {"id": "p", "en": "a woman walks", "refs": ["dir"], "duree": 8}, (1280, 720), self.d, self.images)
        self.assertEqual(vu["images"][0], ("hangar", self.images["hangar"]["chemin"]))
        self.assertIn("THE SET", vu["desc"])


class Film(unittest.TestCase):
    def setUp(self):
        from test_garde_fous import _fenetre
        self.f, self.ed = _fenetre()
        self.d = tempfile.mkdtemp(prefix="philcut-t1268-")
        self.params = self.ed.params
        self.params["clef_fal"] = "a:b"
        self.mes = [{"id": "hangar", "chemin": image(self.d, "hangar", 90), "role": "telle", "decor": True},
                    {"id": "tarmac", "chemin": image(self.d, "tarmac", 140), "role": "telle", "decor": True}]
        fiches = [{"id": i, "nom": n, "genre": "personnage", "description": "", "fiche": image(self.d, i, c)}
                  for i, n, c in (("directrice", "Directrice", 30), ("secretaire", "Secrétaire", 60), ("pilote", "Pilote", 220))]
        self.p = [mock.patch.object(MP, "bibliotheque_citee", lambda _p, t: [b for b in fiches if b["nom"] in (t or "")]),
                  mock.patch("app.ia.demander", return_value=REPONSE), mock.patch.object(F, "dossier_film", lambda: self.d)]
        for x in self.p:
            x.start()
        self.film = F.decouper(self.params, "La Directrice…", self.mes, 40)
        self.envois = []

    def tearDown(self):
        for x in self.p:
            x.stop()
        self.ed.projet.modifie = False

    def generer(self, params, ident, consigne, sortie, duree, format_, dep, *a, references=None, **k):
        self.envois.append({"ident": ident, "consigne": consigne, "duree": duree, "depart": dep, "refs": dict(references)})
        return video(sortie, 2)

    def test_decoupe_bornee(self):
        p = self.film["plans"]
        self.assertEqual([x["genre"] for x in p], ["filme", "filme", "filme", "motion"])
        self.assertEqual([x["suite"] for x in p], [False, True, False, False])        # le 1er ne suit rien ; un motion non plus
        self.assertEqual((p[1]["duree"], p[3]["lieu"], p[3]["en"]), (15, "", ""))
        self.assertEqual(self.film["absents"], ["Copilote"])

    def test_comme_le_tarmac_et_suite(self):
        with mock.patch.object(GV, "generer", self.generer):
            with self.assertRaises(ValueError):
                F.filmer(self.params, self.film, 1)                                    # pas sans le plan d'avant
            self.assertIn("plan 1", F.manque(self.params, self.film, 1))
            F.fait(self.film, 0, F.filmer(self.params, self.film, 0))
            F.fait(self.film, 1, F.filmer(self.params, self.film, 1))
        a, b = self.envois
        self.assertEqual((a["ident"], a["depart"], list(a["refs"])), ("muse-2-ref", self.mes[0]["chemin"], ["Directrice"]))
        self.assertTrue(b["depart"].endswith("_fin.jpg"))                               # la dernière image du plan 1
        self.assertEqual(set(b["refs"]), {"Directrice", "Secrétaire", "The place"})
        F.fait(self.film, 0, video(os.path.join(self.d, "neuf.mp4"), 2))
        self.assertTrue(self.film["plans"][1]["perime"])
        self.assertTrue(os.path.isfile(self.film["plans"][1]["chemin"]))                 # signalé, jamais effacé

    def test_brouillon_blender(self):
        vus = {}

        def guide(params, plan, b, images, dossier, fmt, *a):
            vus.update(plan=plan, images=images, b=b)
            return {"chemin": video(os.path.join(self.d, "g.mp4"), 2)}
        with mock.patch("app.blender.trouver", return_value="b"), mock.patch.object(MP, "scene_plan3d", return_value={"duree": 9}), \
                mock.patch.object(MP, "brouillon_plan3d", return_value={"video": "x", "scene": {"duree": 9}, "positions": {}}), \
                mock.patch.object(MP, "filmer_plan3d", guide):
            plan, images, b = F.brouillon(self.params, self.film, 2)
            ch = F.filmer_guide(self.params, self.film, 2, plan, images, b)
        self.assertTrue(os.path.isfile(ch))
        self.assertEqual((vus["b"]["modele_guide"], vus["images"]["set"]["chemin"]), ("muse-guide", self.mes[1]["chemin"]))
        self.assertEqual(plan["refs"], ["pilote"])
        ref, leg = MP.references_plan(plan, images, GV.guide("muse-guide"), b)
        self.assertEqual(ref, [self.mes[1]["chemin"], images["pilote"]["chemin"]])       # la fiche une seule fois

    def test_fenetres(self):
        from app.dialogues_motion_libre import DialogueMotionLibre
        m = DialogueMotionLibre(self.ed)
        m._test_oui = True
        m.description.setPlainText("La Directrice marche, puis son portrait.")
        m._mes_images = [dict(x) for x in self.mes]
        m.film_long.setChecked(True)
        self.assertIn("plans", m.b_creer.text())
        with mock.patch.object(m, "_lancer", lambda travail, titre, fin: fin(travail(mock.Mock()), None)):
            m.creer()
        d = m._film_ouvert
        d._test_oui = True
        self.assertEqual(d.liste.count(), 4)
        self.assertLess(d.minimumSizeHint().width(), 1000)
        self.assertIn("Copilote", d.avis.text())
        self.assertIn("plan 1", d.b_faire.text())
        d.genre.setCurrentIndex(0)

        def lancer(travail, titre, fin):
            fin(travail(mock.Mock(arret_demande=lambda: False)))
        with mock.patch.object(GV, "generer", self.generer), mock.patch.object(d, "_lancer", lancer):
            d.b_faire.click()
            self.assertIn("plan 2", d.b_faire.text())                                   # « C'est bon : fabriquer le plan 2 »
            d.b_faire.click()
            self.assertEqual(len(self.envois), 2)
            d.film["plans"].pop(2)
            d._remplir(1)
            d.b_faire.click()                                                          # le plan motion : la fenêtre habituelle
        c = d._motion
        self.assertEqual(c.description.toPlainText(), REPONSE["plans"][3]["texte"])
        self.assertEqual([x["id"] for x in c._mes_images], ["directrice"])
        self.assertTrue(c.film_long.isHidden())
        c._rendre_au_film(video(os.path.join(self.d, "mo.mp4"), 2), {"titre": "x", "charte": 1})
        self.assertIsNone(F.suivant(d.film))
        self.assertEqual(d.film["plans"][2]["anim"], {"titre": "x"})
        avant = len(self.ed.projet.clips_piste("video"))
        clips = d.poser()
        self.assertEqual(len(self.ed.projet.clips_piste("video")), avant + 3)
        self.assertEqual([x["nom"][:2] for x in clips], ["1.", "2.", "3."])
        self.assertAlmostEqual(clips[1]["debut"], clips[0]["debut"] + 2, delta=0.1)      # à la suite, jamais mêlés aux clips d'avant
        self.assertAlmostEqual(clips[2]["debut"], clips[0]["debut"] + 4, delta=0.1)
        d.texte.setPlainText("Autre chose avec la Secrétaire")
        self.assertEqual(d.film["plans"][d.rang()]["en"], "")
        # gardé et repris
        from app import en_cours as EC
        d._suivi_en_cours._dernier = None
        d._suivi_en_cours.maintenant()
        self.assertTrue(any(x["genre"] == "film_motion" for x in EC.lister()))
        for x in (d, m):
            x._suivi_en_cours.oublier()

    def test_portrait(self):
        ch = image(self.d, "fiche", 120)
        from app import visages
        self.assertEqual(visages.trouver(cv2.imread(ch)), [])                              # le détecteur livré se charge
        with mock.patch.object(visages, "trouver", return_value=[(300, 80, 60, 80)]):
            p = F.portrait(ch, self.d)
        self.assertNotEqual(p, ch)
        im = cv2.imread(p)
        self.assertGreater(im.shape[0], im.shape[1])                                     # un portrait en hauteur
        self.assertTrue(os.path.isfile(F.portrait(ch, self.d)))                          # sans visage : la fiche entière


if __name__ == "__main__":
    unittest.main()
