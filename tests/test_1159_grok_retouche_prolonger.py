"""1.4.45 (Philippe, 03/12 23h58, après la console xAI) : « il faut générer, et comme ça on essaiera le tarmac avec nos
dernières inventions » : la retouche d'un plan (Precision edits), la prolongation pour le pas à pas, « Grok fait parler »,
les consignes rangées en rubriques ; « Proposer une correction » reste pour les autres moteurs."""
import json
import os
import tempfile
import unittest

import commun  # noqa: F401
from app import generateurs_video as GV, moteur


def _video(chemin, duree, son=False):
    args = ["-y", "-f", "lavfi", "-i", f"testsrc=size=320x180:rate=24:duration={duree}"]
    if son:
        args += ["-f", "lavfi", "-i", f"sine=duration={duree}", "-c:a", "aac", "-shortest"]
    moteur.lancer(args + ["-c:v", "libx264", chemin])
    return chemin


class TestRetouchePrologation(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.envois = []
        self.anc = (GV._http_xai, GV.telecharger, GV.time.sleep)
        self.sortie_de = {}

        def http(url, cle, corps=None, delai=120):
            if corps is not None:
                self.envois.append((url, corps))
                return {"request_id": f"r{len(self.envois)}"}
            return {"status": "done", "video": {"url": url.rsplit("/", 1)[-1]}}

        def tele(url, sortie):
            k = int(url[1:]) - 1
            url_, corps = self.envois[k]
            if url_.endswith("/extensions"):
                _video(sortie, 4 + corps["duration"])
            else:
                _video(sortie, self.duree_morceau)
            return sortie
        GV._http_xai, GV.telecharger, GV.time.sleep = http, tele, (lambda s: None)
        self.params = {"clef_xai": "xai-essai"}
        self.duree_morceau = 4

    def tearDown(self):
        GV._http_xai, GV.telecharger, GV.time.sleep = self.anc

    def test_retouche_courte(self):
        src = _video(os.path.join(self.d, "p.mp4"), 4)
        vus = []
        r = GV.retoucher_xai(self.params, src, "The armchair is brown leather", os.path.join(self.d, "r.mp4"),
                             progression=lambda f: vus.append(f))
        url, corps = self.envois[-1]
        self.assertTrue(url.endswith("/v1/videos/edits"))
        self.assertEqual(corps["model"], "grok-imagine-video")
        self.assertTrue(corps["video"]["url"].startswith("data:video/mp4;base64,"))
        self.assertIn("The armchair is brown leather.", corps["prompt"])
        self.assertIn("Everything else is exactly as in the original video", corps["prompt"])
        self.assertTrue(os.path.exists(r))

    def test_retouche_longue_en_morceaux(self):
        src = _video(os.path.join(self.d, "p.mp4"), 12)
        self.duree_morceau = 6
        r = GV.retoucher_xai(self.params, src, "The armchair is brown leather", os.path.join(self.d, "r.mp4"))
        self.assertEqual(len(self.envois), 2, "12 s : deux morceaux de 6 s (8,7 s au plus chez xAI)")
        self.assertAlmostEqual(float(moteur.sonder(r)["duree"]), 12, delta=0.3)
        self.assertEqual(GV.prix_retouche(12), 0.6)

    def test_prolongation_garde_la_suite(self):
        from app import pas_a_pas as P, sequence_ia as Q
        seq = Q.nouvelle("16:9")
        seq["plans"] = [{"action": "Les deux femmes sourient", "personnages": [], "duree": 5},
                        {"action": "Elles montent dans l'avion", "personnages": [], "duree": 5}]
        seq["plans"][0]["fichier"] = _video(os.path.join(Q.dossier(seq), "plan01.mp4"), 4)
        suite = P.prolonger(seq, 1, self.params)
        url, corps = self.envois[-1]
        self.assertTrue(url.endswith("/v1/videos/extensions"))
        self.assertEqual(corps["duration"], 5)
        self.assertNotIn("image", corps, "le modèle de prolongation ne prend ni image de départ ni images jointes")
        self.assertIn("Action:", corps["prompt"])
        self.assertAlmostEqual(float(moteur.sonder(suite)["duree"]), 5, delta=0.3, msg="le plan 2 ne garde que la suite")
        self.assertTrue(seq["plans"][1]["prolonge"])
        self.assertFalse(seq["plans"][1]["image_enchainee"])

    def test_consigne_rangee(self):
        t = GV.ranger("Cinematic shot. Setting: an office. Character A: wearing a skirt. Action: she sits. Camera: fixed. "
                      "Same characters, same clothes and same light.")
        lignes = t.splitlines()
        self.assertEqual(lignes[1], "Scene: an office.")
        self.assertTrue(lignes[2].startswith("Character A: "))
        self.assertTrue(any(x.startswith("Action: ") for x in lignes))
        self.assertTrue(any(x.startswith("Camera: ") for x in lignes))
        self.assertTrue(lignes[-1].startswith("Style: "))

    def test_grok_fait_parler(self):
        from app import sequence_ia as Q
        seq = Q.nouvelle("16:9")
        seq["personnages"] = [{"nom": "Directrice", "description": "", "images": []}]
        pl = {"action": "Elle se tourne vers nous", "personnages": ["Directrice"], "duree": 6,
              "dit": {"qui": "Directrice", "texte": "Bienvenue chez Phimax.", "par_grok": True}}
        t, son = Q.parole_grok(seq, pl, "consigne", "grok-15-ref", self.params)
        self.assertTrue(son)
        self.assertIn('Script: Character A speaks to the camera in French', t)
        self.assertIn("Bienvenue chez Phimax.", t)
        t2, son2 = Q.parole_grok(seq, pl, "consigne", "kling-o3-ref", self.params)
        self.assertEqual((t2, son2), ("consigne", False), "les autres moteurs : la voix passe par « Elle dit… »")
        # posé dans le film, un plan parlé par Grok garde son son
        pl["fichier"] = _video(os.path.join(Q.dossier(seq), "p.mp4"), 3, son=True)
        seq["plans"] = [pl]
        from app.projet import Projet
        projet = Projet()
        Q.monter(projet, seq, 0.0)
        self.assertFalse(projet.clips[0].get("muet"))



class TestVoixSurLevresDeGrok(unittest.TestCase):
    """1.4.46 (Philippe, 04/12 00h14 : « laisser faire Grok pour les lèvres, le mettre en muet, et nous on met notre voix ;
    choix à proposer comme expérimental »)."""

    def test_caler(self):
        from app import pas_a_pas as P, sequence_ia as Q
        seq = Q.nouvelle("16:9")
        seq["personnages"] = [{"nom": "Directrice", "description": "", "images": [], "source": "inventer"}]
        d = Q.dossier(seq)
        video = os.path.join(d, "plan01_grok.mp4")
        # 1 s de silence, 2 s de parole (un son), 1 s de silence
        moteur.lancer(["-y", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=24:duration=4", "-f", "lavfi", "-i",
                       "aevalsrc='if(between(t,1,3),0.5*sin(2*PI*300*t),0)':d=4:s=48000", "-c:v", "libx264", "-c:a", "aac",
                       "-shortest", video])
        zone = P.parole_de_grok(video)
        self.assertAlmostEqual(zone[0], 1.0, delta=0.15)
        self.assertAlmostEqual(zone[1], 3.0, delta=0.15)
        pl = {"action": "x", "personnages": ["Directrice"], "duree": 4, "fichier": video,
              "dit": {"qui": "Directrice", "texte": "Bienvenue.", "par_grok": True, "voix_dessus": True}}
        seq["plans"] = [pl]
        anc = P.dire_texte

        def dire(seq_, i, params, sortie=None):
            w = os.path.join(d, "voix.wav")
            moteur.lancer(["-y", "-f", "lavfi", "-i", "sine=frequency=200:duration=2.4", w])
            return w, 2.4
        P.dire_texte = dire
        try:
            cale, tempo = P.caler_voix_sur_grok(seq, 0, {})
        finally:
            P.dire_texte = anc
        self.assertAlmostEqual(tempo, 1.2, delta=0.1, msg="2,4 s de voix resserrées dans les 2 s où Grok parle")
        self.assertAlmostEqual(float(moteur.sonder(cale)["duree"]), 3.0, delta=0.2, msg="1 s d'attente puis 2 s de voix")
        from app.projet import Projet
        projet = Projet()
        Q.monter(projet, seq, 0.0)
        video_clip = next(c for c in projet.clips if c.get("piste") == "video" or c.get("type") == "video") \
            if any(c.get("piste") == "video" for c in projet.clips) else projet.clips[0]
        self.assertTrue(video_clip.get("muet"), "le son de Grok est coupé")
        self.assertTrue(any(c is not video_clip for c in projet.clips), "votre voix est posée")
        P.ranger(pl)
        self.assertEqual(pl["voix"], [], "une autre prise : la voix calée n'est plus valable")


if __name__ == "__main__":
    unittest.main()
