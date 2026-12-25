"""Moteur « Labo sur ce poste » (1.4.73) : lancé par PhilCut avec le Python portable du moteur « levres ».

  python philcut_labo.py --verifier
  python philcut_labo.py voix --source chant.wav --reference ma_voix.wav --sortie sortie.wav
         --modele role=chemin … [--pas 30] [--ressemblance 0.7] [--demi-tons 0]
  python philcut_labo.py masques --images DOSSIER --clics "0.5,0.4,1;0.2,0.2,0" --depart 0 --sortie DOSSIER --modele sam2=…
  python philcut_labo.py effacer --images DOSSIER --masques DOSSIER --sortie DOSSIER --modele … [--pas 6] [--morceau 81]
  python philcut_labo.py instruments --source morceau.wav --sortie DOSSIER --modele role=… [--recouvrement 0.25]
  python philcut_labo.py lumiere --image objet.png --sortie sortie.png --modele role=chemin …
         [--direction gauche|droite|haut|bas|aucune] [--consigne "warm sunset light"] [--pas 25] [--graine 12345]

- voix : conversion de voix chantée (Seed-VC, GPL-3.0, modèle « f0 44 kHz » fait pour le chant). La mélodie et les paroles
  de la source sont gardées, le timbre devient celui de la référence. « ressemblance » = force du guidage vers la voix de
  référence (inference_cfg_rate de Seed-VC, 0 à 1) ; « demi-tons » décale la hauteur (0 ou ±12 pour rester dans la tonalité).
- lumiere --fond decor.png (1.4.75, « harmoniser ») : IC-Light « fbc » : la lumière de l'objet est refaite d'après le décor
  placé derrière lui (même taille que l'objet) ;
- lumiere : IC-Light (lllyasviel, Apache 2.0, modèle « fc ») sur Stable Diffusion 1.5 Realistic Vision 5.1 : refait la
  lumière d'un objet détouré (PNG avec transparence) selon une direction et une phrase ; le contour d'origine est gardé.

- masques (1.4.74) : SAM 2.1 tiny (Meta, Apache 2.0) suit dans tout un plan l'objet désigné d'un ou plusieurs clics ;
- instruments (1.4.205) : DeFormer (Meta, code et poids CC BY-NC 4.0 : usage non commercial) sépare un morceau en 12 familles
  d'instruments ; le code de Meta est téléchargé avec le modèle, il n'est pas livré ici ;
- effacer (1.4.74) : MiniMax-Remover (poids CC BY-NC 4.0 : usage non commercial) remplit la zone des masques sur tout le plan.

Tous les modèles sont des fichiers déjà téléchargés par PhilCut (Préférences › IA locale) : rien n'est téléchargé ici.
Progression sur la sortie : « PHILCUT 0.250 texte » ; erreur : « PHILCUT_ERREUR texte ».
"""
import argparse, importlib.util, json, math, os, sys, time, types

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (os.path.join(ICI, "site"), os.path.join(ICI, "seedvc")):
    if os.path.isdir(d) and d not in sys.path:
        sys.path.insert(0, d)
try:                                                # 1.4.163 : setuptools 81 et plus n'a plus pkg_resources
    import pkg_resources  # noqa: F401
except ImportError:
    _sec = os.path.join(ICI, "pkg_resources_secours.py")
    if os.path.isfile(_sec):
        _spec = importlib.util.spec_from_file_location("pkg_resources", _sec)
        _m = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(_m)
        sys.modules["pkg_resources"] = _m
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")


def dire(f, texte=""):
    print(f"PHILCUT {max(0.0, min(1.0, f)):.3f} {texte}", flush=True)


def erreur(texte):
    print(f"PHILCUT_ERREUR {texte}", flush=True)


def roles(liste):
    r = {}
    for x in liste or []:
        k, _, v = x.partition("=")
        r[k.strip()] = v.strip()
    return r


def _fichier(r, role):
    p = r.get(role, "")
    if not p or not os.path.isfile(p):
        raise FileNotFoundError(f"modèle « {role} » introuvable : {p or '(non donné)'}")
    return p


def _dac_sans_audiotools():
    """Seed-VC n'utilise de descript-audio-codec que VectorQuantize : on charge ces deux fichiers seuls (le paquet complet
    tire audiotools et des dizaines d'autres bibliothèques)."""
    if "dac.nn.quantize" in sys.modules:
        return
    racine = os.path.join(ICI, "site", "dac_min")
    if not os.path.isdir(racine):
        importlib.import_module("dac.nn.quantize")          # paquet complet installé : essai sous Linux
        return
    dac_m = types.ModuleType("dac")
    dac_m.__path__ = []
    nn = types.ModuleType("dac.nn")
    nn.__path__ = []
    sys.modules["dac"], sys.modules["dac.nn"] = dac_m, nn
    for nom in ("layers", "quantize"):
        spec = importlib.util.spec_from_file_location(f"dac.nn.{nom}", os.path.join(racine, f"{nom}.py"))
        m = importlib.util.module_from_spec(spec)
        sys.modules[f"dac.nn.{nom}"] = m
        spec.loader.exec_module(m)
        setattr(nn, nom, m)


def _appareil():
    import torch
    return torch.device("cuda") if torch.cuda.is_available() else torch.device("cpu")


# ---------------------------------------------------------------------------------------------------------------- voix

def voix(a):
    import torch
    _dac_sans_audiotools()
    r = roles(a.modele)
    dire(0.02, "Chargement de la conversion de voix…")
    cwd = os.getcwd()
    os.chdir(os.path.join(ICI, "seedvc"))           # Seed-VC lit quelques fichiers par chemin relatif
    try:
        import inference as I
    finally:
        os.chdir(cwd)
    import yaml
    from modules.commons import recursive_munch, build_model, load_checkpoint

    def charger(args):
        I.fp16 = bool(args.fp16) and I.device.type == "cuda"
        config = yaml.safe_load(open(_fichier(r, "dit_config"), encoding="utf-8"))
        mp = recursive_munch(config["model_params"])
        mp.dit_type = "DiT"
        model = build_model(mp, stage="DiT")
        model, _, _, _ = load_checkpoint(model, None, _fichier(r, "dit"), load_only_params=True, ignore_modules=[],
                                         is_distributed=False)
        for k in model:
            model[k].eval()
            model[k].to(I.device)
        model.cfm.estimator.setup_caches(max_batch_size=1, max_seq_length=8192)
        dire(0.12, "Hauteur des notes…")
        from modules.rmvpe import RMVPE
        f0 = RMVPE(_fichier(r, "rmvpe"), is_half=False, device=I.device)
        from modules.campplus.DTDNN import CAMPPlus
        camp = CAMPPlus(feat_dim=80, embedding_size=192)
        camp.load_state_dict(torch.load(_fichier(r, "campplus"), map_location="cpu"))
        camp.eval().to(I.device)
        dire(0.18, "Voix de synthèse (BigVGAN)…")
        from modules.bigvgan import bigvgan
        from modules.bigvgan.env import AttrDict
        h = AttrDict(json.load(open(_fichier(r, "bigvgan_config"), encoding="utf-8")))
        voc = bigvgan.BigVGAN(h, use_cuda_kernel=False)
        etat = torch.load(_fichier(r, "bigvgan"), map_location="cpu")
        voc.load_state_dict(etat.get("generator", etat))
        voc.remove_weight_norm()
        voc = voc.eval().to(I.device)
        dire(0.24, "Ecoute des paroles (Whisper)…")
        from transformers import WhisperConfig, WhisperModel, WhisperFeatureExtractor
        from safetensors.torch import load_file
        wm = WhisperModel(WhisperConfig.from_json_file(_fichier(r, "whisper_config")))
        sd = load_file(_fichier(r, "whisper"))
        sd = {(k[6:] if k.startswith("model.") else k): v for k, v in sd.items() if not k.startswith("proj_out")}
        manque = [k for k in wm.load_state_dict(sd, strict=False).missing_keys if k.startswith("encoder.")]
        if manque:
            raise RuntimeError(f"Whisper : poids manquants ({', '.join(manque[:3])}…)")
        wm = wm.to(I.device, dtype=torch.float16 if I.device.type == "cuda" else torch.float32)
        del wm.decoder
        fe = WhisperFeatureExtractor.from_json_file(_fichier(r, "whisper_pre"))

        def semantic_fn(w16):
            e = fe([w16.squeeze(0).cpu().numpy()], return_tensors="pt", return_attention_mask=True)
            x = wm._mask_input_features(e.input_features, attention_mask=e.attention_mask).to(I.device)
            with torch.no_grad():
                o = wm.encoder(x.to(wm.encoder.dtype), head_mask=None, output_attentions=False, output_hidden_states=False,
                               return_dict=True)
            s = o.last_hidden_state.to(torch.float32)
            return s[:, :w16.size(-1) // 320 + 1]

        sp = config["preprocess_params"]["spect_params"]
        sr = config["preprocess_params"]["sr"]
        mel_args = {"n_fft": sp["n_fft"], "win_size": sp["win_length"], "hop_size": sp["hop_length"], "num_mels": sp["n_mels"],
                    "sampling_rate": sr, "fmin": sp.get("fmin", 0),
                    "fmax": None if sp.get("fmax", "None") == "None" else 8000, "center": False}
        from modules.audio import mel_spectrogram
        # progression : un pas par morceau calculé (Seed-VC découpe la source en fenêtres de quelques secondes)
        import librosa
        duree = librosa.get_duration(path=a.source)
        dref = min(25.0, librosa.get_duration(path=a.reference))
        fen = max(1, int(sr // 512 * 30 - dref * sr / 512) - 16)
        total = max(1, math.ceil(duree * sr / 512 / fen))
        compte = [0]
        inf = model.cfm.inference

        def suivi(*x, **k):
            compte[0] += 1
            dire(0.3 + 0.65 * min(1.0, (compte[0] - 0.5) / total), f"Voix : morceau {compte[0]} sur {total}…")
            return inf(*x, **k)
        model.cfm.inference = suivi
        dire(0.3, "Conversion…")
        return model, semantic_fn, f0.infer_from_audio, voc, camp, (lambda x: mel_spectrogram(x, **mel_args)), mel_args

    I.load_models = charger
    sortie_dir = os.path.join(os.path.dirname(os.path.abspath(a.sortie)) or ".", f"labo_{os.getpid()}")
    args = argparse.Namespace(source=a.source, target=a.reference, output=sortie_dir, diffusion_steps=int(a.pas),
                              length_adjust=1.0, inference_cfg_rate=float(a.ressemblance), f0_condition=True,
                              auto_f0_adjust=False, semi_tone_shift=int(a.demi_tons), checkpoint=None, config=None, fp16=True)
    I.main(args)
    faits = [os.path.join(sortie_dir, f) for f in os.listdir(sortie_dir) if f.endswith(".wav")]
    if not faits:
        raise RuntimeError("aucun fichier produit")
    os.replace(faits[0], a.sortie)
    for f in os.listdir(sortie_dir):
        os.remove(os.path.join(sortie_dir, f))
    os.rmdir(sortie_dir)
    dire(1.0, "Voix convertie")
    return True


# ------------------------------------------------------------------------------------------------------------- lumière

DIRECTIONS = {"gauche": "LEFT", "droite": "RIGHT", "haut": "TOP", "bas": "BOTTOM", "aucune": "NONE"}


def lumiere(a):
    import numpy as np
    import torch
    from PIL import Image
    import safetensors.torch as sf
    from diffusers import (AutoencoderKL, UNet2DConditionModel, DPMSolverMultistepScheduler, StableDiffusionPipeline,
                           StableDiffusionImg2ImgPipeline)
    from transformers import CLIPTextModel, CLIPTokenizer
    r = roles(a.modele)
    dev = _appareil()
    gpu = dev.type == "cuda"
    dire(0.02, "Chargement de Stable Diffusion…")

    def dossier(nom, role_cfg, role_poids, canon):
        """Dossier au format diffusers / transformers (liens vers les fichiers téléchargés, faits une fois) : from_pretrained
        y convertit au besoin les anciens noms de poids, ce qu'un simple load_state_dict ne fait pas."""
        poids = _fichier(r, role_poids)
        d = os.path.join(os.path.dirname(poids), "_dossiers", nom)
        os.makedirs(d, exist_ok=True)
        ext = ".safetensors" if poids.endswith(".safetensors") else ".bin"
        for src, dst in ((_fichier(r, role_cfg), "config.json"), (poids, canon + ext)):
            cible = os.path.join(d, dst)
            if not (os.path.exists(cible) and os.path.getsize(cible) == os.path.getsize(src)):
                if os.path.exists(cible):
                    os.remove(cible)
                try:
                    os.link(src, cible)
                except OSError:
                    import shutil
                    shutil.copyfile(src, cible)
        return d
    tok = CLIPTokenizer(vocab_file=_fichier(r, "vocab"), merges_file=_fichier(r, "merges"), model_max_length=77)
    te = CLIPTextModel.from_pretrained(dossier("text_encoder", "te_config", "te",
                                               "model" if _fichier(r, "te").endswith(".safetensors") else "pytorch_model"))
    vae = AutoencoderKL.from_pretrained(dossier("vae", "vae_config", "vae", "diffusion_pytorch_model"))
    unet = UNet2DConditionModel.from_pretrained(dossier("unet", "unet_config", "unet", "diffusion_pytorch_model"))
    dire(0.15, "Chargement d'IC-Light…")
    with torch.no_grad():
        canaux = 12 if a.fond else 8          # « fbc » (1.4.75) : l'objet ET le décor derrière lui guident la lumière
        c = torch.nn.Conv2d(canaux, unet.conv_in.out_channels, unet.conv_in.kernel_size, unet.conv_in.stride, unet.conv_in.padding)
        c.weight.zero_()
        c.weight[:, :4, :, :].copy_(unet.conv_in.weight)
        c.bias = unet.conv_in.bias
        unet.conv_in = c
    origine = unet.forward

    def accroche(sample, timestep, encoder_hidden_states, **kw):
        cc = kw["cross_attention_kwargs"]["concat_conds"].to(sample)
        cc = torch.cat([cc] * (sample.shape[0] // cc.shape[0]), dim=0)
        kw["cross_attention_kwargs"] = {}
        return origine(torch.cat([sample, cc], dim=1), timestep, encoder_hidden_states, **kw)
    unet.forward = accroche
    dec = sf.load_file(_fichier(r, "iclight_fbc" if a.fond else "iclight"))
    base = unet.state_dict()
    unet.load_state_dict({k: base[k] + dec[k] for k in base}, strict=True)
    del dec, base
    t16 = torch.float16 if gpu else torch.float32
    te = te.to(dev, dtype=t16)
    vae = vae.to(dev, dtype=torch.bfloat16 if gpu else torch.float32)
    unet = unet.to(dev, dtype=t16)
    try:
        from diffusers.models.attention_processor import AttnProcessor2_0
        unet.set_attn_processor(AttnProcessor2_0())
        vae.set_attn_processor(AttnProcessor2_0())
    except Exception:       # noqa: BLE001
        pass
    sched = DPMSolverMultistepScheduler(num_train_timesteps=1000, beta_start=0.00085, beta_end=0.012,
                                        algorithm_type="sde-dpmsolver++", use_karras_sigmas=True, steps_offset=1)
    kw = dict(vae=vae, text_encoder=te, tokenizer=tok, unet=unet, scheduler=sched, safety_checker=None,
              requires_safety_checker=False, feature_extractor=None, image_encoder=None)
    t2i, i2i = StableDiffusionPipeline(**kw), StableDiffusionImg2ImgPipeline(**kw)

    @torch.inference_mode()
    def coder(txt):
        n, morceau = tok.model_max_length, tok.model_max_length - 2
        ids = tok(txt, truncation=False, add_special_tokens=False)["input_ids"]
        blocs = [[tok.bos_token_id] + ids[i:i + morceau] + [tok.eos_token_id] for i in range(0, len(ids), morceau)] or \
                [[tok.bos_token_id, tok.eos_token_id]]
        blocs = [b[:n] if len(b) >= n else b + [tok.eos_token_id] * (n - len(b)) for b in blocs]
        return te(torch.tensor(blocs).to(dev, dtype=torch.int64)).last_hidden_state

    @torch.inference_mode()
    def paire(p, n):
        c, u = coder(p), coder(n)
        m = max(len(c), len(u))
        c = torch.cat([c] * int(math.ceil(m / len(c))), 0)[:m]
        u = torch.cat([u] * int(math.ceil(m / len(u))), 0)[:m]
        return torch.cat([x[None] for x in c], 1), torch.cat([x[None] for x in u], 1)

    def vers_t(imgs):
        return torch.from_numpy(np.stack(imgs, 0)).float().div(127.0).sub(1.0).movedim(-1, 1)

    def vers_np(x):
        return [(y.movedim(0, -1) * 127.5 + 127.5).detach().float().cpu().numpy().clip(0, 255).astype(np.uint8) for y in x]

    def taille(img, w, h):
        return np.array(Image.fromarray(img).resize((w, h), Image.LANCZOS))

    src = Image.open(a.image).convert("RGBA")
    W0, H0 = src.size
    rgba = np.array(src).astype(np.float32)
    alpha = rgba[..., 3:4] / 255.0
    fg_plein = (127 + (rgba[..., :3] - 127) * alpha).clip(0, 255).astype(np.uint8)   # l'objet sur gris neutre, comme IC-Light
    k = math.sqrt(float(a.cote) ** 2 / float(W0 * H0))
    W, H = max(256, int(round(W0 * k / 64)) * 64), max(256, int(round(H0 * k / 64)) * 64)
    decor = None
    if a.fond:
        decor = np.array(Image.open(a.fond).convert("RGB").resize((W0, H0), Image.LANCZOS))
    pas = int(a.pas)
    fait = [0]
    total = [1]

    def etape(pipe, i, t, cb):
        fait[0] += 1
        dire(0.25 + 0.7 * min(1.0, fait[0] / total[0]), "Lumière : calcul…")
        return cb
    lo, hi_den, hi_ech = 0.9, 0.5, 1.5
    d = DIRECTIONS.get(a.direction, "LEFT")
    total[0] = (pas if d == "NONE" else int(round(pas / lo * lo))) + int(round(pas / hi_den * hi_den))
    gen = torch.Generator(device=dev).manual_seed(int(a.graine))
    if decor is not None:
        d = "NONE"
        total[0] = pas + int(round(pas / hi_den * hi_den))

    def conds(w, h):
        imgs = [taille(fg_plein, w, h)] + ([taille(decor, w, h)] if decor is not None else [])
        z = vae.encode(vers_t(imgs).to(vae.device, dtype=vae.dtype)).latent_dist.mode() * vae.config.scaling_factor
        return torch.cat([x[None] for x in z], dim=1)
    with torch.inference_mode():
        cc = conds(W, H)
        c, u = paire((a.consigne or "natural lighting") + ", best quality",
                     "lowres, bad anatomy, bad hands, cropped, worst quality")
        commun = dict(prompt_embeds=c, negative_prompt_embeds=u, width=W, height=H, generator=gen, output_type="latent",
                      guidance_scale=7.0 if decor is not None else 2.0, cross_attention_kwargs={"concat_conds": cc},
                      callback_on_step_end=etape)
        if d == "NONE":
            lat = t2i(num_inference_steps=pas, **commun).images
        else:
            g = np.linspace(255, 0, W) if d == "LEFT" else np.linspace(0, 255, W) if d == "RIGHT" else None
            if g is not None:
                fond = np.tile(g, (H, 1))
            else:
                g = np.linspace(255, 0, H) if d == "TOP" else np.linspace(0, 255, H)
                fond = np.tile(g[:, None], (1, W))
            fond = np.stack((fond,) * 3, -1).astype(np.uint8)
            bl = vae.encode(vers_t([fond]).to(vae.device, dtype=vae.dtype)).latent_dist.mode() * vae.config.scaling_factor
            lat = i2i(image=bl, strength=lo, num_inference_steps=int(round(pas / lo)), **commun).images
        lat = lat.to(vae.dtype) / vae.config.scaling_factor
        px = vers_np(vae.decode(lat).sample)
        W2, H2 = int(round(W * hi_ech / 64.0) * 64), int(round(H * hi_ech / 64.0) * 64)
        px = [taille(p, W2, H2) for p in px]
        lat = vae.encode(vers_t(px).to(vae.device, dtype=vae.dtype)).latent_dist.mode() * vae.config.scaling_factor
        lat = lat.to(unet.device, dtype=unet.dtype)
        cc2 = conds(W2, H2)
        commun.update(width=W2, height=H2, cross_attention_kwargs={"concat_conds": cc2})
        lat = i2i(image=lat, strength=hi_den, num_inference_steps=int(round(pas / hi_den)), **commun).images
        lat = lat.to(vae.dtype) / vae.config.scaling_factor
        res = vers_np(vae.decode(lat).sample)[0]
    res = taille(res, W0, H0)
    sortie = np.concatenate([res, rgba[..., 3:4].astype(np.uint8)], -1)     # le contour d'origine est gardé
    Image.fromarray(sortie, "RGBA").save(a.sortie)
    dire(1.0, "Lumière refaite")
    return True


# -------------------------------------------------------------------------------------- 1.4.74 : vidéo (SAM 2, MiniMax)

def _iopath_minimal():
    """SAM 2 importe iopath pour ouvrir un fichier de poids qu'on ne lui donne jamais : un remplaçant d'une ligne évite
    iopath et portalocker (qui demande pywin32 sous Windows)."""
    if "iopath.common.file_io" in sys.modules:
        return
    try:
        import iopath.common.file_io  # noqa: F401
        return
    except ImportError:
        pass
    io_ = types.ModuleType("iopath.common.file_io")
    io_.g_pathmgr = types.SimpleNamespace(open=open, exists=os.path.exists)
    for nom in ("iopath", "iopath.common"):
        m = types.ModuleType(nom)
        m.__path__ = []
        sys.modules[nom] = m
    sys.modules["iopath.common.file_io"] = io_


def _images(dossier):
    return sorted(f for f in os.listdir(dossier) if f.lower().endswith((".jpg", ".jpeg")))


def masques(a):
    """Suit l'objet désigné par des clics (sur l'image --image) dans toutes les images du dossier, en avant et en arrière.
    Ecrit un masque PNG (0 / 255) par image, et boites.json : [cx, cy, l, h] normalisés par image (null si absent)."""
    import numpy as np
    import torch
    import cv2
    _iopath_minimal()
    r = roles(a.modele)
    dev = _appareil()
    noms = _images(a.images)
    if not noms:
        raise RuntimeError("aucune image")
    h0, w0 = cv2.imread(os.path.join(a.images, noms[0])).shape[:2]
    pts, lab = [], []
    for x in (a.clics or "").split(";"):
        if x.strip():
            px, py, l = (x.split(",") + ["1"])[:3]
            pts.append([float(px) * w0, float(py) * h0])
            lab.append(int(float(l)))
    if not pts:
        raise RuntimeError("aucun clic")
    dire(0.02, "Chargement de SAM 2…")
    from sam2.build_sam import build_sam2_video_predictor
    pred = build_sam2_video_predictor("configs/sam2.1/sam2.1_hiera_t.yaml", _fichier(r, "sam2"), device=dev)
    os.makedirs(a.sortie, exist_ok=True)
    n = len(noms)
    k = max(0, min(n - 1, int(a.depart)))
    fait = set()
    boites = [None] * n
    ctx = torch.autocast("cuda", dtype=torch.bfloat16) if dev.type == "cuda" else torch.autocast("cpu", enabled=False)
    with torch.inference_mode(), ctx:
        etat = pred.init_state(a.images, offload_video_to_cpu=True, offload_state_to_cpu=dev.type != "cuda")
        pred.add_new_points_or_box(etat, frame_idx=k, obj_id=1, points=np.array(pts, np.float32), labels=np.array(lab, np.int32))
        for sens in (False, True):
            for idx, _ids, logits in pred.propagate_in_video(etat, start_frame_idx=k, reverse=sens):
                if idx in fait:
                    continue
                m = (logits[0, 0] > 0).cpu().numpy().astype(np.uint8) * 255
                cv2.imwrite(os.path.join(a.sortie, os.path.splitext(noms[idx])[0] + ".png"), m)
                ys, xs = np.nonzero(m)
                if len(xs):
                    boites[idx] = [round((xs.min() + xs.max()) / 2 / w0, 4), round((ys.min() + ys.max()) / 2 / h0, 4),
                                   round((xs.max() - xs.min() + 1) / w0, 4), round((ys.max() - ys.min() + 1) / h0, 4)]
                fait.add(idx)
                dire(0.1 + 0.88 * len(fait) / n, f"Suivi : image {len(fait)} sur {n}…")
    json.dump(boites, open(os.path.join(a.sortie, "boites.json"), "w"))
    dire(1.0, "Objet suivi")
    return True


def _dossier_hf(r, nom, fichiers):
    """Dossier au format diffusers fait de liens vers les fichiers téléchargés : [(role, nom canonique)]."""
    d = os.path.join(os.path.dirname(_fichier(r, fichiers[0][0])), "_dossiers", nom)
    os.makedirs(d, exist_ok=True)
    for role, canon in fichiers:
        src = _fichier(r, role)
        cible = os.path.join(d, canon)
        if not (os.path.exists(cible) and os.path.getsize(cible) == os.path.getsize(src)):
            if os.path.exists(cible):
                os.remove(cible)
            try:
                os.link(src, cible)
            except OSError:
                import shutil
                shutil.copyfile(src, cible)
    return d


def effacer(a):
    """Efface l'objet des masques dans les images (MiniMax-Remover, par morceaux de 81 images au plus), puis recolle la zone
    refaite dans les images d'origine (le reste de l'image n'est pas retouché)."""
    import numpy as np
    import torch
    import cv2
    r = roles(a.modele)
    dev = _appareil()
    gpu = dev.type == "cuda"
    dt = torch.float16 if gpu else torch.float32
    dire(0.02, "Chargement de MiniMax-Remover…")
    spec = importlib.util.spec_from_file_location("transformer_minimax_remover", _fichier(r, "code"))
    tm = importlib.util.module_from_spec(spec)
    sys.modules["transformer_minimax_remover"] = tm
    spec.loader.exec_module(tm)
    from diffusers.models import AutoencoderKLWan
    from diffusers.schedulers import UniPCMultistepScheduler
    tr = tm.Transformer3DModel.from_pretrained(_dossier_hf(r, "mm_transformer", [("transformer", "diffusion_pytorch_model.safetensors"),
                                                                                  ("transformer_config", "config.json")]), torch_dtype=dt).to(dev)
    vae = AutoencoderKLWan.from_pretrained(_dossier_hf(r, "mm_vae", [("vae", "diffusion_pytorch_model.safetensors"),
                                                                     ("vae_config", "config.json")]), torch_dtype=dt).to(dev)
    sched = UniPCMultistepScheduler.from_config(UniPCMultistepScheduler.load_config(_fichier(r, "scheduler")))
    noms = _images(a.images)
    n = len(noms)
    if not n:
        raise RuntimeError("aucune image")
    h0, w0 = cv2.imread(os.path.join(a.images, noms[0])).shape[:2]
    cote = int(a.cote)
    k = math.sqrt(cote * cote * 480 / 832 / float(w0 * h0))
    W, H = max(64, int(round(w0 * k / 16)) * 16), max(64, int(round(h0 * k / 16)) * 16)
    st = 2 ** len(vae.temperal_downsample)
    tt = 2 ** sum(vae.temperal_downsample)
    moy = torch.tensor(vae.config.latents_mean).view(1, vae.config.z_dim, 1, 1, 1).to(dev, dt)
    inv = 1.0 / torch.tensor(vae.config.latents_std).view(1, vae.config.z_dim, 1, 1, 1).to(dev, dt)
    noyau = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    os.makedirs(a.sortie, exist_ok=True)
    morceau = int(a.morceau)
    debuts = list(range(0, n, morceau))
    for ci, d0 in enumerate(debuts):
        lot = noms[d0:d0 + morceau]
        m_ = len(lot)
        m4 = ((m_ - 1 + tt - 1) // tt) * tt + 1             # 4n + 1 images : la dernière est répétée
        imgs, msks, origs, mo = [], [], [], []
        for nm in lot:
            im = cv2.imread(os.path.join(a.images, nm))
            mk = cv2.imread(os.path.join(a.masques, os.path.splitext(nm)[0] + ".png"), cv2.IMREAD_GRAYSCALE)
            mk = np.zeros(im.shape[:2], np.uint8) if mk is None else mk
            origs.append(im)
            mo.append(mk)
            imgs.append(cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2RGB), (W, H), interpolation=cv2.INTER_AREA))
            md = cv2.dilate((cv2.resize(mk, (W, H)) > 20).astype(np.uint8), noyau, iterations=int(a.dilatation))
            msks.append(md)
        while len(imgs) < m4:
            imgs.append(imgs[-1])
            msks.append(msks[-1])
        x = torch.from_numpy(np.stack(imgs)).float().div(127.5).sub(1.0)           # f h w c
        mm = torch.from_numpy(np.stack(msks)).float()[..., None].repeat(1, 1, 1, 3)
        x = x.permute(3, 0, 1, 2)[None].to(dev, dt)
        mm = mm.permute(3, 0, 1, 2)[None].to(dev, dt)
        base = 0.04 + 0.94 * ci / len(debuts)
        part = 0.94 / len(debuts)
        dire(base, f"Morceau {ci + 1} sur {len(debuts)} : préparation…")
        with torch.no_grad():
            ml = (vae.encode(x * (1 - mm)).latent_dist.mode() - moy) * inv
            kl = (vae.encode(2 * mm - 1.0).latent_dist.mode() - moy) * inv
            g = torch.Generator(device="cpu").manual_seed(int(a.graine))
            lat = torch.randn((1, 16, (m4 - 1) // tt + 1, H // st, W // st), generator=g, dtype=torch.float32).to(dev, dt)
            sched.set_timesteps(int(a.pas), device=dev)
            ts = sched.timesteps
            for i, t in enumerate(ts):
                entree = torch.cat([lat, ml, kl], dim=1).to(dt)
                bruit = tr(hidden_states=entree, timestep=t.expand(1).to(dev))[0]
                lat = sched.step(bruit, t, lat, return_dict=False)[0]
                dire(base + part * 0.1 + part * 0.75 * (i + 1) / len(ts), f"Morceau {ci + 1} sur {len(debuts)} : étape {i + 1} sur {len(ts)}")
            vid = vae.decode((lat.to(dt) / inv + moy), return_dict=False)[0]
        vid = ((vid[0].float().clamp(-1, 1) + 1) * 127.5).permute(1, 2, 3, 0).cpu().numpy().astype(np.uint8)   # f h w c
        for j, nm in enumerate(lot):
            o, mk = origs[j], mo[j]
            refait = cv2.resize(cv2.cvtColor(vid[j], cv2.COLOR_RGB2BGR), (w0, h0), interpolation=cv2.INTER_CUBIC)
            r_ = max(3, int(round(int(a.dilatation) * w0 / float(W))))
            zone = cv2.dilate((mk > 20).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r_ + 1, 2 * r_ + 1)))
            alpha = cv2.GaussianBlur(zone.astype(np.float32), (0, 0), max(1.0, r_ / 2.0))[..., None]
            sortie = (o.astype(np.float32) * (1 - alpha) + refait.astype(np.float32) * alpha).clip(0, 255).astype(np.uint8)
            cv2.imwrite(os.path.join(a.sortie, nm), sortie, [cv2.IMWRITE_JPEG_QUALITY, 95])
        dire(base + part, f"Morceau {ci + 1} sur {len(debuts)} fait")
    dire(1.0, "Objet effacé")
    return True


# ------------------------------------------------------------------------------------------------------- instruments
CODE_DEFORMER = (("deformer.model.layers", "code_couches"), ("deformer.model.sparse", "code_bandes"),
                 ("deformer.model.blocks", "code_blocs"), ("deformer.model.deformer", "code_modele"),
                 ("deformer.inference", "code_calcul"))


def _charger_deformer(r):
    """Les cinq fichiers de Meta, posés à plat par PhilCut, remis sous leurs noms de modules."""
    for nom in ("deformer", "deformer.model"):
        m = types.ModuleType(nom)
        m.__path__ = []
        sys.modules[nom] = m
    for nom, role in CODE_DEFORMER:
        spec = importlib.util.spec_from_file_location(nom, _fichier(r, role))
        m = importlib.util.module_from_spec(spec)
        sys.modules[nom] = m
        spec.loader.exec_module(m)
        if nom == "deformer.model.deformer":
            for x in ("DeFormer", "DeFormerConfig", "SLOT_NAMES"):
                setattr(sys.modules["deformer.model"], x, getattr(m, x))
    return sys.modules["deformer.inference"]


def _par_tranches(modele, lignes=512):
    """Une carte de 8 Go ne tient pas les 12 instruments d'un coup dans le décodeur. Chaque ligne y est calculée à part des autres
    (l'attention ne court que le long du temps) : on les passe par tranches, le résultat est le même."""
    import torch
    for f in modele.fusions:
        entier = f._fuse

        def fusion(x, skip, entier=entier):
            pas = max(1, lignes // max(1, x.shape[2]))
            return torch.cat([entier(x[i:i + pas], skip[i:i + pas]) for i in range(0, x.shape[0], pas)])
        f._fuse = fusion
    for b in modele.bottleneck.blocks:
        tout = b.mlp.forward
        b.mlp.forward = lambda x, tout=tout: torch.cat([tout(x[:, k:k + 1]) for k in range(x.shape[1])], dim=1)


def _lire_wav(chemin):
    import wave
    import numpy as np
    with wave.open(chemin, "rb") as w:
        if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (2, 2, 44100):
            raise ValueError("WAV stéréo 16 bits à 44,1 kHz attendu")
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
    return (x.reshape(-1, 2).T / 32768.0).astype("float32")


def instruments(a):
    import wave
    import numpy as np
    import torch
    r = roles(a.modele)
    dire(0.02, "Chargement de la séparation des instruments…")
    inf = _charger_deformer(r)
    app = _appareil()
    modele = inf.load_model(_fichier(r, "deformer"), app)
    _par_tranches(modele)
    son = torch.from_numpy(_lire_wav(a.source))
    n, seg = son.shape[1], modele.cfg.segment_samples
    noms = list(modele.cfg.sources)
    sep = inf.Separator(modele, overlap=a.recouvrement)
    debuts = sep._window_starts(max(n, seg))
    # la fenêtre est celle de Meta ; l'addition se fait ici, en 16 bits sur le disque à la fin, pour montrer la progression
    plein = torch.nn.functional.pad(son, (0, max(0, seg - n)))
    poids = torch.hann_window(seg, periodic=True).clamp_min(1e-2)
    somme = np.zeros((len(noms), 2, plein.shape[1]), dtype=np.float32)
    norme = np.zeros(plein.shape[1], dtype=np.float32)
    p = poids.numpy()
    t0 = time.time()
    with torch.no_grad():
        for k, d in enumerate(debuts):
            y = modele(plein[None, :, d:d + seg].to(app))[0].float().cpu().numpy()
            somme[..., d:d + seg] += y * p
            norme[d:d + seg] += p
            reste = (time.time() - t0) / (k + 1) * (len(debuts) - k - 1)
            dire(0.08 + 0.86 * (k + 1) / len(debuts), f"Instruments : morceau {k + 1} sur {len(debuts)}, encore {int(reste)} s")
    os.makedirs(a.sortie, exist_ok=True)
    for k, nom in enumerate(noms):
        x = np.clip(somme[k, :, :n] / np.maximum(norme[:n], 1e-8), -1, 1)
        with wave.open(os.path.join(a.sortie, nom + ".wav"), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes((x.T * 32767.0).astype("<i2").tobytes())
    if app.type == "cuda":
        print(f"mémoire de la carte : {torch.cuda.max_memory_allocated() / 1e9:.2f} Go", flush=True)
    dire(1.0, "Terminé")


def verifier():
    import torch, torchaudio, librosa, yaml, munch, einops, diffusers, transformers, safetensors  # noqa: F401
    _dac_sans_audiotools()
    sys.path.insert(0, os.path.join(ICI, "seedvc"))
    from modules.commons import build_model  # noqa: F401
    from modules.rmvpe import RMVPE  # noqa: F401
    from modules.bigvgan import bigvgan  # noqa: F401
    from modules.campplus.DTDNN import CAMPPlus  # noqa: F401
    from modules.length_regulator import InterpolateRegulator  # noqa: F401
    _iopath_minimal()
    from sam2.build_sam import build_sam2_video_predictor  # noqa: F401
    from diffusers.models import AutoencoderKLWan  # noqa: F401
    print("torch", torch.__version__, "torchaudio", torchaudio.__version__, "diffusers", diffusers.__version__,
          "transformers", transformers.__version__, "cuda", torch.cuda.is_available())
    print("PHILCUT 1.000 vérifié", flush=True)
    return True


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("quoi", nargs="?", default="")
    p.add_argument("--verifier", action="store_true")
    p.add_argument("--modele", action="append", default=[])
    p.add_argument("--source")
    p.add_argument("--reference")
    p.add_argument("--image")
    p.add_argument("--sortie")
    p.add_argument("--pas", type=int, default=0)
    p.add_argument("--ressemblance", type=float, default=0.7)
    p.add_argument("--demi-tons", dest="demi_tons", type=int, default=0)
    p.add_argument("--direction", default="gauche")
    p.add_argument("--consigne", default="")
    p.add_argument("--graine", type=int, default=12345)
    p.add_argument("--cote", type=int, default=640)
    p.add_argument("--fond", default="")
    p.add_argument("--images")
    p.add_argument("--masques")
    p.add_argument("--clics", default="")
    p.add_argument("--depart", type=int, default=0)
    p.add_argument("--recouvrement", type=float, default=0.25)
    p.add_argument("--dilatation", type=int, default=6)
    p.add_argument("--morceau", type=int, default=81)
    a = p.parse_args(argv)
    t = time.time()
    try:
        if a.verifier:
            verifier()
        elif a.quoi == "voix":
            a.pas = a.pas or 30
            voix(a)
        elif a.quoi == "lumiere":
            a.pas = a.pas or 25
            lumiere(a)
        elif a.quoi == "masques":
            masques(a)
        elif a.quoi == "instruments":
            instruments(a)
        elif a.quoi == "effacer":
            a.pas = a.pas or 6
            a.cote = a.cote if a.cote != 640 else 832
            effacer(a)
        else:
            erreur("commande inconnue")
            return 2
    except Exception as e:      # noqa: BLE001
        import traceback
        traceback.print_exc()
        erreur(f"{type(e).__name__} : {e}")
        return 1
    print(f"durée {time.time() - t:.1f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
