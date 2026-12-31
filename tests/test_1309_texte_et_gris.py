"""1.4.239 (Philippe, 31/12, 23 h 18) : « la vidéo n'a pas respecté le nouveau chemin Blender » : le texte envoyé contredisait le gris."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
commun.application()
from app import brouillon3d as B3, generateurs_video as GV, moteur, motion_pro as MP, semi_pro as SP, sequence_ia as Q, trace_plan as T
from test_1276_trace_deplacements import TAILLE

S = [{"nom": "Manager", "genre": "personne", "couleur": "#3b82f6", "boite": [.2, .25, .3, .95]}]


def trace():
    t = T.nouveau(S, TAILLE, 7.5)
    t["sujets"][0]["points"] = [T.point(*q) for q in ((-1.2, 5.4), (-1.1, 2.9), (2.2, 2.9), (2.3, 4.1), (1.6, 5.1))]
    t["decor"] = [{"nom": "bureau", "en": "wooden desk with a laptop", "x": .5, "y": 4.1, "dims": [2.6, 1.1, .76]}]
    t.update(camera="libre", arrivee={"x": 2.8, "y": -0.4, "h": None, "focale": None, "vise": ""})
    return t


class Texte(unittest.TestCase):
    def test_dit_ce_que_le_gris_montre(self):
        t = trace()
        self.assertEqual(T.sorties(t, TAILLE), [])
        en = T.en_mots(t, TAILLE)
        self.assertNotIn("off screen", en)                    # il disait « hors de l'image » pour des points que le gris montre
        for x in ("front left corner of the wooden desk", "front right corner of the wooden desk", "right end of the wooden desk", "behind the wooden desk",
                  "seen from behind", "from left to right", "keep Manager in the picture"):
            self.assertIn(x, en)
        court = T.en_mots(t, TAILLE, True)
        for x in ("draft", "grey"):                           # ces mots en font un mannequin
            self.assertNotIn(x, court)

    def test_le_trajet_part_mot_pour_mot(self):
        d, vu, t = tempfile.mkdtemp(), {}, trace()
        img, gris = os.path.join(d, "i.png"), os.path.join(d, "g.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=320x180", "-frames:v", "1", img])
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:d=1", gris])
        s = {"id": "t1309", "plans": [Q.plan("Elle marche", [])], "personnages": [], "format": "16:9"}

        def rendu(p, ident, video, images, consigne, sortie, *a, **k):
            vu.update(consigne=consigne, video=video)
            with open(video, "rb") as f, open(sortie, "wb") as g:
                g.write(f.read())
        b = {"scene": B3.valider(T.scene(t, TAILLE)), "video": gris, "positions": {}, "depart": img, "action_en": "She walks"}
        with mock.patch.object(GV, "generer_guide", side_effect=rendu), mock.patch.object(B3, "consigne_video", return_value="RESUME"), \
                mock.patch.object(MP, "modele_guide", return_value=dict(GV.guide("muse-guide"))):
            e = SP.fabriquer({}, s, 0, "muse-guide", t, TAILLE, img, False, b)
            self.assertIn("RESUME", vu["consigne"])
            self.assertIn(T.en_mots(t, TAILLE, True), vu["consigne"])
            self.assertEqual(vu["video"], gris)
            self.assertTrue(os.path.isfile(e["gris"]) and os.path.isfile(SP.comparer(s, 0, e)))
            seq = SP.donnees(s["plans"][0])["essais"]
            seq.append(dict(e, consigne="ANCIENNE", v=None))   # une consigne d'avant, qui contredisait le gris
            SP.fabriquer({}, s, 0, "muse-guide", t, TAILLE, img, True, b)
            self.assertNotIn("ANCIENNE", vu["consigne"])


if __name__ == "__main__":
    unittest.main()
