"""1.4.158 (Philippe, 19/12 : « on envoie la bande son, on garde la vidéo, on met en muet et on remet notre son » ; « gros plan
sur chanteur : on envoie la voix de la chanson ») : Muse Video 2 fait bouger les lèvres sur NOTRE son (consigne « Copy the
audio … as is »), puis notre son est remis : même voix à chaque prise ; clip : le chanteur chante sur la voix séparée."""
import os, shutil, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import clip_groupe as CG, generateurs_video as GV, moteur, pas_a_pas as PAP, sequence_ia as Q


def video(ch, d=6.0, son=True):
    args = ["-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=s=320x240:d={d}:r=24"]
    if son:
        args += ["-f", "lavfi", "-i", f"sine=f=900:d={d}", "-shortest", "-c:a", "aac"]
    moteur.lancer(args + ["-pix_fmt", "yuv420p", ch])
    return ch


class Muse(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1249-")
        self.wav = os.path.join(self.d, "phrase.wav")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=200:d=2", self.wav])
        self.params = {"clef_fal": "fal-test"}

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_consigne_mimer(self):
        m = GV.modele("muse-2-ref")
        corps = GV.corps_muse("k", m, "A singer on stage.", 8, "16:9", voix=[("Lou", self.wav, "chanter")],
                              envoyer=lambda ch: ch)
        p = corps["prompt"]
        self.assertIn("@Audio1 is the exact recording of what Lou sings", p)
        self.assertTrue(p.rstrip().endswith("Copy the audio from @Audio1 as is."))
        envoye = corps["reference_audio_urls"][0]
        self.assertTrue(envoye.endswith("_mime_muse.wav"))
        self.assertEqual(int((moteur.sonder(envoye) or {}).get("audio", {}).get("frequence") or 48000)
                         if isinstance((moteur.sonder(envoye) or {}).get("audio"), dict) else 48000, 48000)
        # voix en simple référence (1.4.157) : pas de copie du son
        p2 = GV.corps_muse("k", m, "x", 8, "16:9", voix=[("Lou", self.wav)], envoyer=lambda ch: ch)["prompt"]
        self.assertNotIn("Copy the audio", p2)

    def test_remettre_son(self):
        v = video(os.path.join(self.d, "v.mp4"))
        s = GV.remettre_son(v, self.wav, os.path.join(self.d, "s.mp4"))
        info = moteur.sonder(s)
        self.assertAlmostEqual(float(info["duree"]), 6.0, delta=0.15)
        self.assertTrue(info.get("audio"))

    def seq(self):
        seq = {"titre": "t", "dossier": self.d, "format": "16:9", "personnages": [Q.personnage("Hôtesse")],
               "plans": [Q.plan("x", ["Hôtesse"], duree=6)]}
        seq["plans"][0]["dit"] = {"qui": "Hôtesse", "texte": "Bienvenue à bord", "voix": None}
        return seq

    def test_phrase_gardee_et_plan(self):
        seq = self.seq()
        dits = []

        def dire(s, i, params, sortie=None):
            dits.append(i)
            f = os.path.join(self.d, f"dit{len(dits)}.wav")
            shutil.copy(self.wav, f)
            return f, 2.0
        vus = []

        def gen(params, ident, texte, sortie, duree, fmt, image, *a, **k):
            vus.append((ident, texte, k.get("voix")))
            return video(sortie, 6.0)
        with mock.patch.object(PAP, "dire_texte", dire), mock.patch.object(Q, "dossier", lambda s: self.d):
            t, v = Q.parole_muse(seq, seq["plans"][0], "Shot.", self.params, 0)
            self.assertEqual(v[0][0], "Character A")
            self.assertEqual(v[0][2], "mimer")
            self.assertIn('"Bienvenue à bord"', t)
            w1 = v[0][1]
            self.assertEqual(Q.parole_muse(seq, seq["plans"][0], "Shot.", self.params, 0)[1][0][1], w1)   # même son
            self.assertEqual(len(dits), 1)
            seq["plans"][0]["dit"]["texte"] = "Attachez vos ceintures"
            self.assertNotEqual(Q.parole_muse(seq, seq["plans"][0], "Shot.", self.params, 0)[1][0][1], w1)
            # décalage du début de la phrase
            self.assertAlmostEqual(float(moteur.sonder(w1)["duree"]), 2.0 + PAP.DEBUT_PAROLE, delta=0.1)
            # visage d'une personne réelle sans accord : pas de lèvres
            seq["personnages"][0].update(source="photo", accord=False)
            self.assertEqual(Q.parole_muse(seq, seq["plans"][0], "Shot.", self.params, 0)[1], [])
            seq["personnages"][0]["accord"] = True
            with mock.patch.object(GV, "generer", gen):
                f = Q.fabriquer_plan(seq, 0, self.params, "muse-2-ref")
        pl = seq["plans"][0]
        self.assertTrue(pl.get("mime_muse"))
        self.assertEqual(pl["levres"], f)
        self.assertEqual(vus[-1][2][0][2], "mimer")
        self.assertTrue((moteur.sonder(f) or {}).get("audio"))


class Clip(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1249c-")
        self.chanson = os.path.join(self.d, "chanson.wav")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=300:d=30", self.chanson])
        self.voix = os.path.join(self.d, "voix.wav")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=30", self.voix])
        img = os.path.join(self.d, "lou.png")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=512x512", "-frames:v", "1", img])
        self.actuel = video(os.path.join(self.d, "actuel.mp4"), 6.0, son=False)
        self.clip = {"dossier": self.d, "chemin": self.chanson, "moteur": "muse-2-ref", "format": "16:9", "lieu": "concert",
                     "analyse": {"voix": self.voix},
                     "groupe": [{"role": "chant", "nom": "Lou", "image": img, "description": ""},
                                {"role": "guitare", "nom": "Max", "image": "", "description": ""}],
                     "plans": [{"debut": 2.0, "fin": 8.0, "chant": True, "fichier": self.actuel, "qui": ["chant"],
                                "action": "x", "energie": 0.5},
                               {"debut": 8.0, "fin": 10.5, "chant": True, "qui": ["chant"], "action": "x", "energie": 0.5}]}
        self.params = {"clef_fal": "fal-test"}
        self.vus = []

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def gen(self, params, ident, texte, sortie, duree, fmt, image, *a, **k):
        self.vus.append((ident, duree, k.get("voix"), k.get("references")))
        return video(sortie, float(duree))

    def test_comparer_puis_garder(self):
        with mock.patch.object(GV, "generer", self.gen), mock.patch.object(CG, "part_chantee", lambda *a: 0.8):
            self.assertTrue(CG.chant_par_muse(self.clip, 0, self.params))
            self.assertFalse(CG.chant_par_muse(self.clip, 0, {}))
            muse, cote = CG.comparer_muse(self.clip, 0, self.params)
        ident, duree, voix, refs = self.vus[0]
        self.assertEqual(ident, "muse-2-ref")
        self.assertEqual(duree, 6)
        self.assertEqual((voix[0][0], voix[0][2]), ("Lou", "chanter"))
        self.assertAlmostEqual(float(moteur.sonder(voix[0][1])["duree"]), 6.0, delta=0.1)   # le passage du plan
        self.assertEqual(refs[0][0], "Lou")
        self.assertFalse((moteur.sonder(muse) or {}).get("audio"))         # le son du clip reste la chanson
        self.assertTrue((moteur.sonder(cote) or {}).get("audio"))
        self.assertEqual(self.clip["plans"][0]["fichier"], self.actuel)
        self.assertEqual(CG.garder_muse(self.clip, 0), muse)
        self.assertIn(self.actuel, self.clip["plans"][0]["prises_levres"])
        self.assertAlmostEqual(CG.prix_plan(self.clip, 0, self.params), 0.48, places=2)

    def test_fabriquer_court(self):
        with mock.patch.object(GV, "generer", self.gen), mock.patch.object(CG, "part_chantee", lambda *a: 0.8):
            f = CG.fabriquer_plan(self.clip, 1, self.params, avec_images=False)
        self.assertEqual(self.vus[0][1], 4)                               # 4 s au moins pour Muse
        self.assertAlmostEqual(float(moteur.sonder(self.vus[0][2][0][1])["duree"]), 4.05, delta=0.1)
        self.assertAlmostEqual(float(moteur.sonder(f)["duree"]), 2.5, delta=0.15)
        self.assertTrue(self.clip["plans"][1].get("muse_chant"))
        self.assertNotIn("levres", self.clip["plans"][1])


if __name__ == "__main__":
    unittest.main()
