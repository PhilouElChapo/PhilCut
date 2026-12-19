"""1.4.161 (Philippe, 19/12 17h56 : « toutes les IA ont des problèmes avec la négation ; la tourner ne doit rien enlever : ne
change pas le visage devient garder le même visage, yeux, cheveux… ») : ce qui part vers un générateur d'images ou de vidéos
est dit par l'affirmative ; seules « no speech / no music / no singing » (et « do not continue it », formule de Meta) restent."""
import os, shutil, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import clip_groupe as CG, generateurs_video as GV, ia, moteur, narration as N, sequence_ia as Q


def image(ch):
    moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=640x640", "-frames:v", "1", ch])
    return ch


class Positif(unittest.TestCase):
    def test_filet(self):
        cas = {
            "A cat, no text, no logo, no shadow.": "A cat, clean picture, plain unbranded surfaces, evenly lit.",
            "Do not change the faces, expressions or colours.": "Keep exactly the same faces, expressions and colours.",
            "Flat design without gradients, no outlines.": "Flat design flat even colours, clean borderless shapes.",
        }
        for avant, apres in cas.items():
            self.assertEqual(GV.positiver(avant), apres)
            self.assertEqual(GV.negations(GV.positiver(avant)), [])
        # les répliques et les formules admises restent
        t = 'Sound: no speech, no music. She says: "No, not now".'
        self.assertEqual(GV.positiver(t), t)
        self.assertEqual(GV.negations(t), [])
        p, neg = GV.separer_negatif("A castle at dusk, no text, no people.")
        self.assertEqual((p, neg), ("A castle at dusk.", ["text", "people"]))

    def test_generer_passe_par_le_filet(self):
        vus = []
        with mock.patch.object(GV, "generer_fal", lambda k, m, c, *a, **kw: vus.append(c)):
            GV._generer_sans_compte({"clef_fal": "f"}, "kling-3-pro", "A street, no subtitles, no text.", "/tmp/x.mp4")
        self.assertEqual(GV.negations(vus[0]), [])
        # un mot inconnu n'est pas effacé (rien ne doit se perdre) : il reste, et il est noté au journal
        self.assertIn("no cars", GV.positiver("A street, no cars."))


class Consignes(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1251-")
        self.params = {"clef_gemini": "g", "clef_fal": "f", "clef_xai": "x"}

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def seq(self, moteur_video="kling-3-pro"):
        seq = {"titre": "t", "dossier": self.d, "format": "16:9", "moteur": moteur_video, "montage": True, "mode": "scenes",
               "pas_a_pas": True, "voix": "aucune",
               "personnages": [Q.personnage("Maxime"), Q.personnage("Hôtesse"), Q.personnage("Chauffeur")],
               "lieux": [{"nom": "Tarmac", "description": "an airport apron", "images": []}],
               "plans": [Q.plan("Maxime climbs the stairs.", ["Maxime", "Hôtesse"], duree=6),
                         Q.plan("Maxime sits down.", ["Maxime"], duree=5)]}
        seq["personnages"][0]["description"] = "a pilot"
        seq["personnages"][1]["description"] = "a hostess"
        seq["plans"][1]["coupe"] = True
        seq["plans"][0]["visages"] = ["Maxime"]
        return seq

    def verifier(self, texte, quoi):
        self.assertEqual(GV.negations(GV.positiver(texte)), [], f"{quoi} : {texte}")

    def test_consignes_video(self):
        with mock.patch.object(Q, "_anglais", lambda t, tr=True: t):
            for mv in ("kling-3-pro", "grok-15-ref", "muse-2-ref"):
                seq = self.seq(mv)
                for pl in seq["plans"]:
                    self.verifier(Q.consigne(seq, pl, self.params, traduire=False), mv)
                    self.verifier(Q.consigne(seq, pl, self.params, traduire=False, courte=False), "détaillée")
                    self.verifier(Q.consigne_courte(seq, pl, self.params, traduire=False), "courte")
                    self.verifier(Q.consigne_grok(seq, pl, self.params, traduire=False), "grok")
            # rien n'est perdu : la personne absente est dite ailleurs, celles présentes sont nommées
            seq = self.seq()
            c = Q.consigne(seq, seq["plans"][0], self.params, traduire=False, courte=False)
            self.assertIn("The people in this shot are exactly: Character A, Character B", c)
            self.assertIn("Character C is elsewhere", c)
            self.assertIn("same facial features (face shape, eyes, nose, mouth), hair, clothes and accessories", c)

    def test_images(self):
        vus = []
        png = open(image(os.path.join(self.d, "x.png")), "rb").read()
        seq = self.seq()
        for p in seq["personnages"]:
            p["images"] = [image(os.path.join(self.d, p["nom"] + ".png"))]
        with mock.patch.object(ia, "generer_image", lambda prm, c, **k: vus.append(c) or png), \
                mock.patch.object(ia, "generer_image_refs", lambda prm, c, refs, **k: vus.append(c) or png), \
                mock.patch.object(Q, "_anglais", lambda t, tr=True: t):
            Q.image_depart(seq, 0, self.params)
            Q.image_arrivee(seq, 0, self.params, None)
            Q.planche_personnage(seq, seq["personnages"][0], self.params)
            o = Q.personnage("Falcon")
            o.update(genre="objet", description="a jet")
            seq["personnages"].append(o)
            Q.planche_personnage(seq, o, self.params)
            Q.planche_lieu(seq, seq["lieux"][0], self.params)
        self.assertGreaterEqual(len(vus), 5)
        for c in vus:
            self.verifier(c, "image")

    def test_clip_et_narration(self):
        clip = {"moteur": "kling-3-pro", "lieu": "concert", "analyse": {}, "groupe": [
            {"role": r, "nom": r, "description": ""} for r in ("chant", "guitare")],
            "plans": [{"debut": 0, "fin": 6, "chant": False, "qui": ["guitare"], "action": "x", "energie": 0.5},
                      {"debut": 6, "fin": 10, "chant": True, "qui": ["chant"], "action": "x", "energie": 0.5}]}
        for i in range(2):
            self.verifier(CG.consigne(clip, i, traduire=False), "clip")
            self.verifier(CG.consigne(clip, i, traduire=False, muse=True), "clip muse")
        narr = {"rendu": "cinema", "presentateur": {}, "plans": [{"action": "a city at night", "texte": "x"},
                                                                  {"presentateur": True, "texte": "y"}]}
        with mock.patch.object(N, "_en", lambda t, *a, **k: t):
            for i in range(2):
                self.verifier(N.consigne(narr, i), "narration")


if __name__ == "__main__":
    unittest.main()
