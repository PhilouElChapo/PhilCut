"""1.4.82 (Philippe, 09/12 : « de simple jpg il est devenu un objet 3D que je positionne comme je veux », choix C) : objet 3D
(GLB) lu, rendu sous tous les angles sur ce poste, fabriqué par le cloud (fal.ai, simulé ici), tourné dans l'Atelier image."""
import json, struct
from unittest import mock
import numpy as np
import cv2
def ecrire_glb(chemin, P, idx, uv=None, tex=None, vc=None):
    bins=b""; vues=[]; acc=[]
    def ajout(arr, typ, comp, cible=None):
        nonlocal bins
        while len(bins)%4: bins+=b"\0"
        o=arr.tobytes(); vues.append({"buffer":0,"byteOffset":len(bins),"byteLength":len(o)}); bins+=o
        a={"bufferView":len(vues)-1,"componentType":comp,"count":len(arr),"type":typ}
        if typ=="VEC3" and comp==5126: a["min"]=arr.min(0).tolist(); a["max"]=arr.max(0).tolist()
        acc.append(a); return len(acc)-1
    attr={"POSITION":ajout(P.astype(np.float32),"VEC3",5126)}
    if uv is not None: attr["TEXCOORD_0"]=ajout(uv.astype(np.float32),"VEC2",5126)
    if vc is not None: attr["COLOR_0"]=ajout(vc.astype(np.float32),"VEC3",5126)
    ii=ajout(idx.astype(np.uint32).reshape(-1,1),"SCALAR",5125)
    js={"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"mesh":0}],
        "meshes":[{"primitives":[{"attributes":attr,"indices":ii}]}],"accessors":acc,"bufferViews":vues}
    if tex is not None:
        ok,png=cv2.imencode(".png",tex); o=png.tobytes()
        while len(bins)%4: bins+=b"\0"
        vues.append({"buffer":0,"byteOffset":len(bins),"byteLength":len(o)}); bins+=o
        js["images"]=[{"bufferView":len(vues)-1,"mimeType":"image/png"}]; js["textures"]=[{"source":0}]
        js["materials"]=[{"pbrMetallicRoughness":{"baseColorTexture":{"index":0}}}]; js["meshes"][0]["primitives"][0]["material"]=0
    while len(bins)%4: bins+=b"\0"
    js["buffers"]=[{"byteLength":len(bins)}]
    j=json.dumps(js).encode()
    while len(j)%4: j+=b" "
    with open(chemin,"wb") as f:
        f.write(struct.pack("<4sII",b"glTF",2,12+8+len(j)+8+len(bins)))
        f.write(struct.pack("<I4s",len(j),b"JSON")+j+struct.pack("<I4s",len(bins),b"BIN\0")+bins)
def cube():
    P=[];I=[];C=[]
    faces=[((0,0,1),(1,0,0)),((0,0,-1),(0,1,0)),((1,0,0),(0,0,1)),((-1,0,0),(1,1,0)),((0,1,0),(1,0,1)),((0,-1,0),(0,1,1))]
    for n,c in faces:
        n=np.array(n,float); a=np.array([n[1],n[2],n[0]]); b=np.cross(n,a)
        k=len(P)
        for s,t in ((-1,-1),(1,-1),(1,1),(-1,1)): P.append(n+s*a+t*b); C.append(c)
        I+= [k,k+1,k+2,k,k+2,k+3]
    return np.array(P),np.array(I),np.array(C)


import os
import tempfile
import unittest
from unittest import mock

import commun
commun.application()
from app import objet3d as O

D = tempfile.mkdtemp()


class Rendu(unittest.TestCase):
    def test_cube_et_texture(self):
        P, I, C = cube()
        ch = os.path.join(D, "cube.glb")
        ecrire_glb(ch, P, I, vc=C)
        o = O.Objet3D.depuis_glb(ch, 120000)
        face = O.rendre(o, 0, 0, 0, 256, lumiere=0)
        self.assertEqual(tuple(face[128, 128, :3]), (0, 0, 255))          # face avant (+z) rouge
        dos = O.rendre(o, 180, 0, 0, 256, lumiere=0)
        self.assertEqual(tuple(dos[128, 128, :3]), (0, 255, 0))           # de dos : la face verte
        im = O.rendre(o, 30, 20, 0, 400)
        zone = im[170:300, 200:330, :3].reshape(-1, 3)
        self.assertEqual(int(((zone[:, 1] > 150) & (zone[:, 2] < 100)).sum()), 0)   # rien de l'arrière ne transparaît
        self.assertEqual(im[0, 0, 3], 0)
        rec = O.recadrer_bgra(im)
        self.assertLess(rec.shape[0], 400)
        tex = np.zeros((64, 64, 3), np.uint8)
        tex[:32] = (0, 0, 255)
        tex[32:] = (255, 0, 0)
        q = os.path.join(D, "quad.glb")
        ecrire_glb(q, np.array([[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]], float), np.array([0, 1, 2, 0, 2, 3]),
                   uv=np.array([[0, 1], [1, 1], [1, 0], [0, 0]], float), tex=tex)
        r = O.rendre(O.Objet3D.depuis_glb(q, 60000), 0, 0, 0, 256, lumiere=0)
        self.assertEqual(tuple(r[60, 128, :3]), (0, 0, 255))
        self.assertEqual(tuple(r[200, 128, :3]), (255, 0, 0))

    def test_mauvais_fichier(self):
        ch = os.path.join(D, "x.glb")
        open(ch, "wb").write(b"nope")
        with self.assertRaises(ValueError):
            O.Objet3D.depuis_glb(ch)


class Cloud(unittest.TestCase):
    def test_fabriquer(self):
        P, I, C = cube()
        src = os.path.join(D, "src.glb")
        ecrire_glb(src, P, I, vc=C)
        vu = {}

        def demande(cle, point, corps, *a, **k):
            vu["point"], vu["corps"] = point, corps
            return {"model_mesh": {"url": "https://x/obj.glb"}}
        bgra = np.zeros((80, 60, 4), np.uint8)
        bgra[10:70, 10:50] = (0, 0, 255, 255)
        with mock.patch("app.generateurs_video.clef", return_value="k"), mock.patch("app.generateurs_video.demande_fal", demande), \
                mock.patch("app.generateurs_video.telecharger", lambda u, s: __import__("shutil").copy(src, s)):
            out = O.fabriquer_cloud({}, bgra, os.path.join(D, "o.glb"), "trellis")
        self.assertEqual(vu["point"], "fal-ai/trellis")
        self.assertTrue(vu["corps"]["image_url"].startswith("data:image/png"))
        self.assertTrue(os.path.exists(out))
        self.assertEqual(O._url_glb({"a": {"b": [{"url": "https://h/m.GLB"}]}}), "https://h/m.GLB")
        self.assertEqual(O._url_glb({"model_glb": {"url": "u"}}), "u")
        with mock.patch("app.generateurs_video.clef", return_value=""):
            with self.assertRaises(RuntimeError):
                O.fabriquer_cloud({}, bgra, os.path.join(D, "p.glb"))
        self.assertGreater(O.prix("hunyuan"), O.prix("trellis"))


class Atelier(unittest.TestCase):
    def test_tourner(self):
        import cv2
        from app.dialogues_atelier_image import DialogueAtelierImage
        from app import dialogues_objet3d as DO
        src = os.path.join(D, "i.png")
        cv2.imwrite(src, np.full((300, 400, 3), 120, np.uint8))
        P, I, C = cube()
        glb = os.path.join(D, "c2.glb")
        ecrire_glb(glb, P, I, vc=C)
        a = DialogueAtelierImage(None, src, None, {})
        obj = np.zeros((60, 60, 4), np.uint8)
        obj[...] = (0, 0, 255, 255)
        c = a._nouveau_calque(obj, src)
        c.glb = glb
        with mock.patch.object(DO.DialogueTournerObjet, "exec", lambda self: (self._angle(90, 0), 1)[1]):
            a.tourner_3d()
        n = a._calque()
        self.assertEqual(n.angles3d[0], 90.0)
        self.assertEqual(n.glb, glb)
        self.assertEqual(n.img.shape[2], 4)
        d = DO.DialogueTournerObjet(None, O.Objet3D.depuis_glb(glb, 50000))
        d.c_roulis.setValue(30)
        self.assertEqual(d.angles()[2], 30.0)
        a.close()


class Local(unittest.TestCase):
    """TripoSR sur ce poste : de fausses sessions ONNX (une boule de rayon 0,5, rouge du côté x < 0) ; le vrai modèle est
    essayé par outils_dev/essai_objet3d.py."""

    class Faux:
        def __init__(self, entrees, sorties, f):
            self.e, self.s, self.f = entrees, sorties, f

        def get_inputs(self):
            return [type("I", (), {"name": n, "shape": sh}) for n, sh in self.e]

        def get_outputs(self):
            return [type("O", (), {"name": n}) for n in self.s]

        def run(self, _noms, d):
            return self.f(d)

    def test_fabriquer_local(self):
        from app import objet3d as O3
        vu = {}

        def enc(d):
            x = d["image"]
            vu["forme"], vu["fond"] = x.shape, float(x[0, :, 2, 2].mean())
            return [np.zeros((1, 3, 40, 64, 64), np.float32)]

        def dec(d):
            p = d["points"][0]
            r = np.linalg.norm(p, axis=1)
            den = np.where(r < 0.5, 60.0, 0.0).astype(np.float32)
            col = np.where((p[:, 0] < 0)[:, None], [1.0, 0, 0], [0, 0, 1.0]).astype(np.float32)
            return [den[None, :, None], col[None]]
        s = {"encodeur": self.Faux([("image", [1, 3, 512, 512])], ["scene_codes"], enc),
             "decodeur": self.Faux([("scene_codes", [1, 3, 40, 64, 64]), ("points", [1, "P", 3])], ["density", "color"], dec)}
        img = np.zeros((100, 60, 4), np.uint8)
        img[20:80, 10:50] = (0, 200, 0, 255)
        with mock.patch.object(O3, "_session_locale", lambda role, params=None: s[role]):
            obj = O3.fabriquer_local(img, None, res=48)
        self.assertEqual(vu["forme"], (1, 3, 512, 512))
        self.assertAlmostEqual(vu["fond"], 0.5, delta=0.01)          # fond gris moyen
        self.assertGreater(len(obj.p), 1000)
        dehors = (obj.p * obj.n).sum(1)
        self.assertGreater((dehors > 0).mean(), 0.95)               # normales vers l'extérieur
        self.assertTrue(((obj.c[:, 2] > 200) | (obj.c[:, 0] > 200)).all())   # BGR : rouge ou bleu
        rendu = O3.rendre(obj, 0, 0, 0, 256)
        self.assertGreater((rendu[:, :, 3] > 100).mean(), 0.3)
        with mock.patch.object(O3, "modele_local", lambda p=None: None):
            self.assertIn("TripoSR", O3.manque_local())


if __name__ == "__main__":
    unittest.main()
