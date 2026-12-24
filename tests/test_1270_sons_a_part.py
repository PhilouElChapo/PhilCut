"""1.4.193 (Philippe, 24/12 22h01) : l'image, les bruitages et la musique d'une animation posés séparément, volumes réglables."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import bruitages, film_motion as F, moteur
from test_1266_eclate_blender_lent import film as video
from test_garde_fous import _fenetre


class SonsAPart(unittest.TestCase):
    def setUp(self):
        self.f, self.ed = _fenetre()
        self.d = tempfile.mkdtemp(prefix="philcut-t1270-")
        self.ident = next((i for i in bruitages.SONS if os.path.exists(bruitages.chemin(i))), None)
        if self.ident is None:
            self.skipTest("sons livrés absents")
        self.muet = video(os.path.join(self.d, "a.mp4"), 3)
        self.anim = {"genre": "libre", "bruitages": True, "libre": {"sons": [(0.5, self.ident), (1.0, self.ident)]}, "duree": 3}
        from app.dialogues_motion_libre import DialogueMotionLibre
        dl = DialogueMotionLibre(self.ed)
        self.mixe = dl._sons_dans_le_film(self.anim, self.muet)
        self.zik = os.path.join(self.d, "z.wav")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=300:d=8", self.zik])

    def tearDown(self):
        self.ed.projet.modifie = False

    def poser(self, a_part, t0=None):
        from app.dialogues_motion import ResultatAnimation
        r = ResultatAnimation(self.ed, self.mixe, self.anim)
        r.sons_a_part.setChecked(a_part)
        r.choisir_musique(self.zik)
        self.assertLess(r.minimumSizeHint().width(), 1000)
        avant = {c["id"] for c in self.ed.projet.clips}
        r.inserer(t0)
        p = self.ed.projet
        neufs = [c for c in p.clips if c["id"] not in avant]
        return [c for c in neufs if c["piste"] == "video"], [c for c in neufs if c["piste"] != "video"]

    def test_separes(self):
        p = self.ed.projet
        self.assertTrue(p.clips_piste("video"))
        t0 = p.clips_piste("video")[0]["debut"] + 0.5                       # au milieu d'un plan : tout part après lui
        (v,), sons = self.poser(True, t0)
        self.assertEqual(p.media(v["media"])["chemin"], self.muet)
        self.assertEqual(len(sons), 3)
        bru = sorted(c["debut"] - v["debut"] for c in sons if c["nom"].startswith("Bruitage"))
        self.assertAlmostEqual(bru[0], 0.5, delta=0.02)
        self.assertAlmostEqual(bru[1], 1.0, delta=0.02)
        z = next(c for c in sons if not c["nom"].startswith("Bruitage"))
        self.assertEqual((z["debut"], z["volume"], z["muet"]), (v["debut"], 0.55, False))
        self.assertAlmostEqual(z["src_fin"], 3, delta=0.1)
        for a in sons:                                                    # jamais deux sons l'un sur l'autre sur une piste
            for b in sons:
                if a is not b and a["piste"] == b["piste"]:
                    self.assertTrue(a["debut"] + a["src_fin"] <= b["debut"] + 0.01 or b["debut"] + b["src_fin"] <= a["debut"] + 0.01)

    def test_pistes_pleines(self):
        """Trois pistes déjà prises : la musique a la dernière, les bruitages ne sont ni décalés ni perdus."""
        p = self.ed.projet
        for _k in range(4):
            bruitages.poser_musique(p, self.zik, 100.0, 8)
        self.assertFalse(bruitages._tiennent(p, [(0.5, self.ident)], 100.0))
        for c in [c for c in p.clips if c["debut"] == 100.0][:1]:
            p.clips.remove(c)
        c, = bruitages.poser_de_l_animation(p, dict(self.anim, libre={"sons": [(0.5, self.ident), (0.52, self.ident)]}), 100.0)
        self.assertAlmostEqual(c["debut"], 100.5, delta=0.01)
        self.assertGreater(moteur.sonder(p.media(c["media"])["chemin"])["duree"], 0.05)

    def test_un_seul_clip(self):
        (v,), sons = self.poser(False)
        self.assertEqual(sons, [])
        self.assertTrue(moteur.sonder(self.ed.projet.media(v["media"])["chemin"])["audio"])

    def test_plan_d_un_film(self):
        film = {"plans": [{"titre": "Un", "genre": "filme", "duree": 2, "chemin": video(os.path.join(self.d, "u.mp4"), 2)},
                          {"titre": "Deux", "genre": "motion", "duree": 3, "chemin": self.mixe, "anim": self.anim},
                          {"titre": "Trois", "genre": "filme", "duree": 2, "chemin": video(os.path.join(self.d, "t.mp4"), 2)}]}
        p = self.ed.projet
        avant = {c["id"] for c in p.clips}
        clips = F.poser(p, film, 0.0)
        self.assertEqual(p.media(clips[1]["media"])["chemin"], self.muet)
        sons = [c for c in p.clips if c["id"] not in avant and c["piste"] != "video"]
        self.assertAlmostEqual(min(c["debut"] for c in sons), clips[1]["debut"] + 0.5, delta=0.02)
        self.assertEqual(len(sons), 2)


if __name__ == "__main__":
    unittest.main()
