"""1.4.159 (Philippe, 19/12, d'après KAAMOS, Kent Dhani et Okihiro) : consigne Muse courte, minutée, sans négation ;
images à 2560 px ; images intermédiaires (moments, arrivée, plan suivant) ; fiches au format Muse ; clip : plans larges de
groupe chez un autre moteur."""
import os, re, shutil, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import clip_groupe as CG, generateurs_video as GV, ia, moteur, sequence_ia as Q

# 1.4.160 (Philippe : « garde le no speech ») : seule négation voulue, « no speech » / « no singing »
NEGATION = re.compile(r"(?i)\b(no(?! speech| singing)|not|never|nobody|without|don't|doesn't|none)\b")


def image(ch, w=640, h=640, c="red"):
    moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={c}:s={w}x{h}", "-frames:v", "1", ch])
    return ch


class Consignes(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1250-")
        self.params = {"clef_fal": "f", "clef_xai": "x"}

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def seq(self):
        seq = {"titre": "t", "dossier": self.d, "format": "16:9", "moteur": "muse-2-ref",
               "personnages": [Q.personnage("Maxime"), Q.personnage("Hôtesse")],
               "plans": [Q.plan("Maxime climbs the stairs. Then he turns to the hostess.", ["Maxime", "Hôtesse"], duree=8),
                         Q.plan("x", ["Maxime"], duree=5)]}
        seq["plans"][0]["dit"] = {"qui": "Hôtesse", "texte": "Bienvenue à bord"}
        return seq

    def test_consigne_courte_minutee_positive(self):
        seq = self.seq()
        with mock.patch.object(Q, "_anglais", lambda t, tr=True: t):
            c = Q.consigne(seq, seq["plans"][0], self.params, traduire=False)
        self.assertTrue(c.startswith("Scène de film"))               # 1.4.164 : courte, dans la langue de l'utilisateur
        self.assertNotRegex(c, r"0-\d")                              # plus de minutage
        self.assertIn('Hôtesse dit, en français : "Bienvenue à bord"', c)
        self.assertIn("Maxime climbs the stairs. Then he turns to the hostess.", c)
        self.assertNotIn("Character", c)
        self.assertIn("plusieurs plans", c)
        self.assertNotRegex(c, NEGATION)
        self.assertLess(len(c), 500)
        seq["plans"][0].pop("dit")
        with mock.patch.object(Q, "_anglais", lambda t, tr=True: t):
            c2 = Q.consigne(seq, seq["plans"][0], self.params, traduire=False)
        self.assertIn("Sound: no speech", c2)
        self.assertNotIn("mouth closed", c2)                 # les expressions restent libres (sourires)
        self.assertNotRegex(c2, NEGATION)
        # la consigne suit le moteur demandé, pas celui de la création
        with mock.patch.object(Q, "_anglais", lambda t, tr=True: t):
            self.assertFalse(Q.consigne_pour(seq, seq["plans"][0], self.params, "grok-15-ref").startswith("Scène de film"))

    def test_moments(self):
        m = Q.moments_muse("A walks in. A sits down.", 10, 'A says: "Hi"')
        self.assertEqual(len(m), 3)
        self.assertTrue(m[0].startswith("0-"))
        self.assertTrue(m[-1].split(":")[0].endswith("10s"))
        self.assertIn('"Hi"', m[1])

    def test_texte_muse_positif_et_etapes(self):
        m = GV.modele("muse-2-ref")
        fin = image(os.path.join(self.d, "fin.png"))
        grande = image(os.path.join(self.d, "g.png"), 5504, 3072)
        envoyes = []
        corps = GV.corps_muse("k", m, "Shot.", 8, "16:9", image=grande, references=[("Character A", [grande]),
                              ("The place", [fin])], etapes=GV.etapes_muse(8, fin, [(fin, 3.0)]),
                              envoyer=lambda ch: envoyes.append(ch) or ch)
        p = corps["prompt"]
        self.assertIn("@Image2 is the exact moment at 3.0 s", p)
        self.assertIn("@Image3 is how this shot ends", p)
        self.assertIn("Toute la scène se passe dans le lieu de @Image5", p)
        self.assertIn("@Image4 est Character A.", p)
        self.assertNotRegex(p, NEGATION)
        from PIL import Image
        for ch in envoyes:
            with Image.open(ch) as im:
                self.assertLessEqual(max(im.size), 2560)

    def test_fabriquer_envoie_le_plan_suivant(self):
        seq = self.seq()
        seq["plans"][1]["image"] = image(os.path.join(self.d, "suivant.png"))
        seq["plans"][0]["sans_fin"] = False
        vus = {}

        def gen(params, ident, texte, sortie, *a, **k):
            vus.update(k, texte=texte)
            shutil.copy(os.path.join(self.d, "suivant.png"), sortie)
            return sortie
        seq["plans"][0].pop("dit")
        seq["image_fin_auto"] = False
        seq["image_auto"] = False
        with mock.patch.object(GV, "generer", gen), mock.patch.object(Q, "_anglais", lambda t, tr=True: t):
            Q.fabriquer_plan(seq, 0, self.params, "muse-2-ref")
        self.assertIsNone(vus["image_fin"])                  # 1.4.164 : plus d'image du plan suivant imposée à Muse
        self.assertTrue(vus["texte"].startswith("Scène de film"))

    def test_fiche_format_muse(self):
        seq = self.seq()
        p = seq["personnages"][0]
        p["description"] = "a pilot in a navy uniform"
        vus = []
        png = open(image(os.path.join(self.d, "x.png")), "rb").read()
        with mock.patch.object(ia, "generer_image", lambda params, c: vus.append(c) or png), \
                mock.patch.object(Q, "dossier", lambda s: self.d), mock.patch.object(Q, "_anglais", lambda t, tr=True: t):
            Q.planche_personnage(seq, p, self.params)
            self.assertNotIn("three-panel", vus[-1])           # 1.4.164 : visage et corps, pour tous les moteurs
            p["format_fiche"] = "muse"                         # le format 3 cases ne sert plus que s'il est demandé
            Q.planche_personnage(seq, p, self.params)
            self.assertIn("three-panel character reference sheet", vus[-1])
            self.assertNotRegex(vus[-1], NEGATION)
            self.assertEqual(p["planche_format"], "muse")
            # ancienne fiche : refaite à la demande, l'ancienne gardée
            p["planche_format"] = ""
            self.assertEqual([x["nom"] for x in Q.fiches_a_refaire_muse(seq)], ["Maxime"])
            self.assertEqual(Q.refaire_fiches_muse(seq, self.params), 1)
            self.assertTrue(os.path.exists(p["planches_avant"][0]))
            o = Q.personnage("Falcon")
            o.update(genre="objet", description="a white business jet")
            seq["personnages"].append(o)
            o["format_fiche"] = "muse"
            Q.planche_personnage(seq, o, self.params)
            self.assertIn("prop reference sheet", vus[-1])
            self.assertNotRegex(vus[-1], NEGATION)
            seq["moteur"] = "grok-15-ref"
            Q.planche_personnage(seq, seq["personnages"][1] | {"description": "a hostess"}, self.params)
            self.assertNotIn("three-panel", vus[-1])                      # autres moteurs : la fiche d'avant

    def test_clip_plan_large(self):
        clip = {"moteur": "muse-2-ref", "analyse": {}, "lieu": "concert", "groupe": [
            {"role": r, "nom": r, "description": ""} for r in ("chant", "guitare", "basse", "batterie")],
            "plans": [{"debut": 0, "fin": 6, "chant": False, "qui": ["guitare", "basse", "batterie"], "action": "x",
                       "energie": 0.8},
                      {"debut": 6, "fin": 10, "chant": False, "qui": ["guitare"], "action": "x", "energie": 0.5}]}
        self.assertEqual(CG.moteur_plan(clip, 0, self.params), "grok-15-ref")
        self.assertEqual(CG.moteur_plan(clip, 1, self.params), "muse-2-ref")
        self.assertEqual(CG.moteur_plan(clip, 0, {"clef_fal": "f"}), "muse-2-ref")    # sans clef xAI : Muse
        c = CG.consigne(clip, 1, traduire=False, muse=True)
        self.assertTrue(c.startswith("A film scene"))
        self.assertNotRegex(c, NEGATION)


if __name__ == "__main__":
    unittest.main()
