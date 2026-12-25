"""Essai réel du moteur « Labo sur ce poste » (1.4.73) avant de le mettre au catalogue de l'IA locale (garde-fou G4).

  python outils_dev/essai_labo.py MOTEUR labo.json MODELES SORTIE

- voixchant_local (Seed-VC, modèle chant f0 44 kHz) : une phrase d'exemple de Seed-VC (locuteur anonyme) prend le timbre
  d'un autre locuteur anonyme ; le fichier doit durer comme la source et ne pas être muet ;
- lumiere_local en « fbc » (1.4.75, Harmoniser) : la boule sur un décor clair à gauche doit s'éclairer à gauche ;
- suivi_sam2_local et effacer_video_local (1.4.74) : un carré rouge traverse un fond fixe ; un clic sur la première
  image doit le suivre partout, puis la zone effacée doit se rapprocher nettement du vrai fond ;
- lumiere_local (IC-Light fc) : une boule grise détourée, éclairée « de la gauche » puis « de la droite » : son côté
  éclairé doit changer de côté, et le contour (transparence) rester le même.
Sur le processeur (machine de GitHub), en peu de pas : c'est un essai de bon fonctionnement, pas de qualité.
"""
import json, os, subprocess, sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import moteur_labo as ML  # noqa: E402


def roles(labo, cle, dossier):
    m = json.load(open(labo, encoding="utf-8"))[cle]
    if ML.telecharger(labo, cle, dossier) != 0:
        raise SystemExit(1)
    return [x for f in m["fichiers"] for x in ("--modele", f"{f['role']}={os.path.join(dossier, f['nom'])}")]


def lancer(moteur, args):
    cmd = [sys.executable, os.path.join(moteur, "philcut_labo.py")] + args
    print(" ".join(cmd[:4]), "…", flush=True)
    p = subprocess.run(cmd, cwd=moteur, text=True, capture_output=True)
    print(p.stdout[-6000:])
    print(p.stderr[-4000:])
    if p.returncode != 0 or "PHILCUT_ERREUR" in p.stdout:
        raise SystemExit(f"échec : {cmd[2:4]}")


def essai_instruments(moteur, labo, modeles, sortie):
    """DeFormer sur un vrai enregistrement libre de librosa, batterie et basse : ces deux pistes doivent tout porter. Une seule
    fenêtre de 4 s : elle demande 9 minutes sur le processeur du serveur (25/12 : cinq fenêtres, essai coupé avant la fin ; la
    trompette seule y était bien allée aux vents, 200 fois plus fort que les autres pistes). Puis, sur des nombres au hasard, le
    calcul par tranches doit rendre ce que rend le code de Meta."""
    import time
    import librosa
    import numpy as np
    import soundfile as sf
    rr = roles(labo, "instruments_deformer", os.path.join(modeles, "instruments_deformer"))
    y, _sr = librosa.load(librosa.ex("choice"), sr=44100, mono=False, offset=6.0, duration=4.0)
    y = np.vstack([y, y]) if y.ndim == 1 else y[:2]
    src = os.path.join(sortie, "choice.wav")
    sf.write(src, y.T, 44100, subtype="PCM_16")
    d = os.path.join(sortie, "instruments_choice")
    t = time.time()
    lancer(moteur, ["instruments", "--source", src, "--sortie", d] + rr)
    rms = {f[:-4]: float(np.sqrt(np.mean(np.square(sf.read(os.path.join(d, f))[0])))) for f in sorted(os.listdir(d))}
    print(f"::notice title=instruments::{time.time() - t:.0f} s de calcul pour {y.shape[1] / 44100:.0f} s ; "
          + ", ".join(f"{k} {v:.4f}" for k, v in sorted(rms.items(), key=lambda kv: -kv[1])[:5]), flush=True)
    assert len(rms) == 12, "12 pistes attendues"
    juste = rms["drums"] ** 2 + rms["bass"] ** 2
    assert juste > 4 * sum(v ** 2 for k, v in rms.items() if k not in ("drums", "bass")), f"batterie et basse noyées : {rms}"
    sys.path.insert(0, moteur)
    import torch
    import philcut_labo as L
    r = L.roles([rr[k + 1] for k in range(0, len(rr), 2)])
    m = L._charger_deformer(r).load_model(r["deformer"], "cpu")
    _fr, temps = m.cfg.latent_shape()
    f, bloc = m.fusions[-1], m.bottleneck.blocks[0]
    x, saut = torch.randn(3, m.cfg.dims[1], 7, temps), torch.randn(3, m.cfg.dims[1], 7, temps)
    z = torch.randn(1, m.n_slots, 3, 5, m.cfg.slot_width)
    with torch.no_grad():
        meta = f(x, saut), bloc.mlp(z)
        L._par_tranches(m, lignes=14)
        ecart = max(float((f(x, saut) - meta[0]).abs().max()), float((bloc.mlp(z) - meta[1]).abs().max()))
    print(f"::notice title=instruments, tranches::écart au code de Meta {ecart:.2e}", flush=True)
    assert ecart < 1e-3, "le calcul par tranches change le résultat"


def essai_voix(moteur, labo, modeles, sortie, exemples):
    import numpy as np
    import soundfile as sf
    src, ref = os.path.join(exemples, "source", "source_s1.wav"), os.path.join(exemples, "reference", "s1p1.wav")
    out = os.path.join(sortie, "voixchant_local.wav")
    lancer(moteur, ["voix", "--source", src, "--reference", ref, "--sortie", out, "--pas", "10", "--ressemblance", "0.7"]
           + roles(labo, "voixchant_local", os.path.join(modeles, "voixchant_local")))
    a, sr = sf.read(out)
    d_src = sf.info(src).duration
    d = len(a) / sr
    rms = float(np.sqrt(np.mean(np.square(a))))
    print(f"voix : {d:.2f} s (source {d_src:.2f} s), {sr} Hz, niveau {rms:.4f}")
    assert abs(d - d_src) < 0.6, "durée différente de la source"
    assert rms > 0.005, "voix muette"


def essai_lumiere(moteur, labo, modeles, sortie):
    import numpy as np
    from PIL import Image
    n = 384
    y, x = np.mgrid[0:n, 0:n]
    r = np.hypot(x - n / 2, y - n / 2)
    alpha = (r < n * 0.38).astype(np.uint8) * 255
    gris = np.full((n, n, 3), 150, np.uint8)
    e = os.path.join(sortie, "boule.png")
    Image.fromarray(np.dstack([gris, alpha]), "RGBA").save(e)
    rr = roles(labo, "lumiere_local", os.path.join(modeles, "lumiere_local"))
    cotes = {}
    for d in ("gauche", "droite"):
        out = os.path.join(sortie, f"lumiere_local_{d}.png")
        lancer(moteur, ["lumiere", "--image", e, "--sortie", out, "--direction", d, "--consigne", "warm sunset light",
                        "--pas", "8", "--cote", "384"] + rr)
        im = np.array(Image.open(out).convert("RGBA")).astype(np.float32)
        assert (im[..., 3] == alpha).all(), "contour changé"
        lum = im[..., :3].mean(-1)
        dedans = alpha > 0
        g = lum[:, : n // 2][dedans[:, : n // 2]].mean()
        dr = lum[:, n // 2:][dedans[:, n // 2:]].mean()
        cotes[d] = g - dr
        print(f"lumière {d} : moitié gauche {g:.1f}, moitié droite {dr:.1f}")
    assert cotes["gauche"] > cotes["droite"], "la lumière ne change pas de côté"
    # 1.4.75 : « fbc » (Harmoniser) : un décor éclairé par la gauche (clair à gauche, sombre à droite) ; la boule doit
    # prendre cette lumière (moitié gauche plus claire que la droite) et garder son contour
    fond = np.tile(np.linspace(235, 25, n)[None, :, None], (n, 1, 3)).astype(np.uint8)
    f = os.path.join(sortie, "decor.png")
    Image.fromarray(fond).save(f)
    out = os.path.join(sortie, "lumiere_local_fbc.png")
    lancer(moteur, ["lumiere", "--image", e, "--fond", f, "--sortie", out, "--pas", "8", "--cote", "384"] + rr)
    im = np.array(Image.open(out).convert("RGBA")).astype(np.float32)
    assert (im[..., 3] == alpha).all(), "contour changé (fbc)"
    lum = im[..., :3].mean(-1)
    dedans = alpha > 0
    g, dr = lum[:, : n // 2][dedans[:, : n // 2]].mean(), lum[:, n // 2:][dedans[:, n // 2:]].mean()
    print(f"harmoniser (fbc) : moitié gauche {g:.1f}, moitié droite {dr:.1f}")
    assert g > dr, "l'objet ne prend pas la lumière du décor"


def _plan_synthetique(dossier, n=13, L=320, H=192):
    """Un fond texturé fixe et un carré rouge qui traverse l'image : images JPEG, masques vrais, fond vrai."""
    import numpy as np
    import cv2
    rng = np.random.default_rng(3)
    fond = cv2.resize(rng.integers(40, 200, (12, 20, 3)).astype(np.uint8), (L, H), interpolation=cv2.INTER_CUBIC)
    fond = cv2.GaussianBlur(fond, (0, 0), 2)
    os.makedirs(dossier, exist_ok=True)
    vrais = []
    for i in range(n):
        im = fond.copy()
        x = 40 + 12 * i
        cv2.rectangle(im, (x, 70), (x + 44, 114), (30, 30, 230), -1)
        m = np.zeros((H, L), np.uint8)
        m[70:115, x:x + 45] = 255
        cv2.imwrite(os.path.join(dossier, f"{i:05d}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 97])
        vrais.append(m)
    return fond, vrais


def essai_masques_et_effacer(moteur, labo, modeles, sortie):
    import numpy as np
    import cv2
    im = os.path.join(sortie, "plan_images")
    fond, vrais = _plan_synthetique(im)
    mk = os.path.join(sortie, "plan_masques")
    lancer(moteur, ["masques", "--images", im, "--clics", f"{(40 + 22) / 320:.4f},{92 / 192:.4f},1", "--depart", "0", "--sortie", mk]
           + roles(labo, "suivi_sam2_local", os.path.join(modeles, "suivi_sam2_local")))
    ious = []
    for i, v in enumerate(vrais):
        m = cv2.imread(os.path.join(mk, f"{i:05d}.png"), cv2.IMREAD_GRAYSCALE) > 127
        ious.append((m & (v > 0)).sum() / max(1, (m | (v > 0)).sum()))
    print("suivi SAM 2, recouvrement par image :", " ".join(f"{x:.2f}" for x in ious))
    assert min(ious) > 0.6, "le suivi perd l'objet"
    vm = os.path.join(sortie, "plan_masques_vrais")
    os.makedirs(vm, exist_ok=True)
    for i, v in enumerate(vrais):
        cv2.imwrite(os.path.join(vm, f"{i:05d}.png"), v)
    out = os.path.join(sortie, "plan_efface")
    lancer(moteur, ["effacer", "--images", im, "--masques", vm, "--sortie", out, "--pas", "6", "--cote", "320"]
           + roles(labo, "effacer_video_local", os.path.join(modeles, "effacer_video_local")))
    avant, apres = [], []
    for i, v in enumerate(vrais):
        z = v > 0
        o = cv2.imread(os.path.join(im, f"{i:05d}.jpg")).astype(np.float32)
        e = cv2.imread(os.path.join(out, f"{i:05d}.jpg")).astype(np.float32)
        avant.append(np.abs(o[z] - fond[z]).mean())
        apres.append(np.abs(e[z] - fond[z]).mean())
    print(f"effacement : écart au vrai fond dans la zone {np.mean(avant):.1f} avant, {np.mean(apres):.1f} après")
    assert np.mean(apres) < 0.5 * np.mean(avant), "l'objet n'est pas effacé"
    cv2.imwrite(os.path.join(sortie, "effacer_video_local.jpg"), np.hstack([cv2.imread(os.path.join(im, "00006.jpg")),
                                                                            cv2.imread(os.path.join(out, "00006.jpg"))]))


def main(moteur, labo, modeles, sortie, exemples):
    moteur, labo, modeles, sortie, exemples = (os.path.abspath(x) for x in (moteur, labo, modeles, sortie, exemples))
    os.makedirs(sortie, exist_ok=True)
    lancer(moteur, ["--verifier"])
    essai_instruments(moteur, labo, modeles, sortie)
    essai_voix(moteur, labo, modeles, sortie, exemples)
    essai_lumiere(moteur, labo, modeles, sortie)
    essai_masques_et_effacer(moteur, labo, modeles, sortie)
    print("::notice::essai réel réussi : voixchant_local, lumiere_local, suivi_sam2_local, effacer_video_local, instruments_deformer")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:6]))
