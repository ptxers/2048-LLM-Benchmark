"""A tiny stand-in for llama-server, backed by PyTorch, so runner.py can drive models llama.cpp cannot load.
Implements only what the benchmark uses: /health /props /apply-template /completion."""
import argparse, json, math, os, time, traceback
from http.server import BaseHTTPRequestHandler, HTTPServer


# ------------------------------------------------------------------ HTTP layer (no torch needed here)
def make_handler(backend):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, obj, code=200):
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path == "/health":
                return self.send({"status": "ok"})
            self.send({"chat_template": backend.chat_template or "", "build_info": backend.info, "model_path": backend.info})

        def do_POST(self):
            try:
                d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path == "/apply-template":
                    if not backend.chat_template:
                        return self.send({"error": "no chat template"}, 400)
                    return self.send({"prompt": backend.apply_template(d["messages"], d.get("chat_template_kwargs") or {})})
                self.send(backend.completion(d))
            except Exception as e:
                traceback.print_exc()
                self.send({"error": f"{type(e).__name__}: {e}"}, 500)
    return H


# ------------------------------------------------------------------ generation
def clip_predict(n_prompt, wanted, ctx):
    """A long thought must leave room to append the closing tag and "Best move:" and read the answer."""
    if n_prompt >= ctx - 1:
        raise ValueError(f"prompt of {n_prompt} tokens does not fit context {ctx}")
    if wanted <= 1:
        return wanted
    return max(1, min(wanted, ctx - n_prompt - 64))


class Backend:
    """Subclasses provide step(ids, cache) -> (last-position logits, cache), encode, decode, eos_ids."""
    info = "pytorch"
    chat_template = None
    ctx = 2048

    def sample(self, logits, temperature, top_p, gen):
        # llama-server's defaults, in its order: top_k 40, top_p, min_p 0.05, then temperature
        torch = self.torch
        vals, idx = torch.topk(logits, 40)
        p = torch.softmax(vals, -1)
        keep = (p.cumsum(-1) - p) < top_p
        keep &= p >= 0.05 * p[0]
        keep[0] = True
        vals, idx = vals[keep], idx[keep]
        p = torch.softmax(vals / max(temperature, 1e-5), -1).cpu()
        return int(idx[int(torch.multinomial(p, 1, generator=gen))])

    def completion(self, d):
        torch = self.torch
        ids = self.encode(d["prompt"])
        n_predict = clip_predict(len(ids), int(d.get("n_predict", 1)), self.ctx)
        temperature, top_p = float(d.get("temperature", 0.8)), float(d.get("top_p", 0.95))
        n_probs, stops = int(d.get("n_probs", 0)), [s for s in d.get("stop", []) if s]
        gen = torch.Generator().manual_seed(int(d.get("seed", 0)) & 0x7FFFFFFF)
        out, probs, stop_type, text = [], [], "limit", ""
        with torch.inference_mode():
            t0 = time.time()
            logits, cache = self.step(ids, None)
            self.sync()
            t1 = time.time()
            for i in range(n_predict):
                logits = logits.float()
                if i == 0 and n_probs:
                    lp = torch.log_softmax(logits, -1)
                    v, ix = torch.topk(lp, min(n_probs, lp.numel()))
                    probs = [{"top_logprobs": [{"token": self.decode([int(t)]), "logprob": float(x)}
                                               for x, t in zip(v.tolist(), ix.tolist())]}]
                tok = int(logits.argmax()) if temperature <= 0 else self.sample(logits, temperature, top_p, gen)
                if tok in self.eos_ids and not d.get("ignore_eos"):
                    stop_type = "eos"
                    break
                out.append(tok)
                if stops:
                    tail = self.decode(out[-24:])
                    if any(s in tail for s in stops):
                        stop_type = "word"
                        break
                if i + 1 < n_predict:
                    logits, cache = self.step([tok], cache)
            self.sync()
            t2 = time.time()
        text = self.decode(out)
        for s in stops:
            if s in text:
                text = text[:text.index(s)]
        pms, gms = (t1 - t0) * 1000, max((t2 - t1) * 1000, 1e-3)
        n = max(len(out), 1)
        return {"content": text, "completion_probabilities": probs, "stop_type": stop_type, "tokens_predicted": len(out),
                "timings": {"prompt_n": len(ids), "prompt_ms": pms, "cache_n": 0, "predicted_n": len(out),
                            "predicted_ms": gms, "prompt_per_second": len(ids) / max(pms / 1000, 1e-6),
                            "predicted_per_second": n / (gms / 1000)}}


class TorchBackend(Backend):
    def __init__(self, ctx):
        import torch
        self.torch, self.ctx = torch, ctx
        if not torch.cuda.is_available():
            raise RuntimeError("PyTorch cannot see the GPU - run setup_python.bat again")
        total = torch.cuda.get_device_properties(0).total_memory
        torch.cuda.set_per_process_memory_fraction((total - 1024 ** 3) / total, 0)      # leave 1 GiB free
        self.budget = total - 1024 ** 3
        import hubfix
        hubfix.apply()
        print(f"GPU {torch.cuda.get_device_name(0)}: {total / 2**30:.1f} GiB, using at most {self.budget / 2**30:.1f} GiB", flush=True)

    def sync(self):
        self.torch.cuda.synchronize()

    def tokenizer(self, repo, **kw):
        from transformers import AutoTokenizer
        self.tok = AutoTokenizer.from_pretrained(repo, **kw)
        self.chat_template = self.tok.chat_template
        eos = self.tok.eos_token_id
        self.eos_ids = {eos} if isinstance(eos, int) else set(eos or [])
        for name in ("<|im_end|>", "<|endoftext|>", "<|end_turn|>", "<|end_text|>"):
            t = self.tok.convert_tokens_to_ids(name)
            if isinstance(t, int) and t >= 0 and t != self.tok.unk_token_id:
                self.eos_ids.add(t)

    def apply_template(self, messages, kwargs):
        return self.tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, **kwargs)

    def encode(self, text):
        return self.tok(text, add_special_tokens=False)["input_ids"]

    def decode(self, ids):
        return self.tok.decode(ids, skip_special_tokens=False, clean_up_tokenization_spaces=False)

    def quant(self, skip):
        # 4-bit weights, like the Q4 GGUFs on the board. float32 compute: a GTX 1080 Ti has very slow fp16.
        from transformers import BitsAndBytesConfig
        return BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=self.torch.float32,
                                  llm_int8_skip_modules=skip, llm_int8_enable_fp32_cpu_offload=True)

    QWEN_MAP = {"model.embed_tokens": "cpu", "model.layers": 0, "model.norm": 0, "model.rotary_emb": 0, "lm_head": 0}

    def ids_tensor(self, ids):
        return self.torch.tensor([ids], device="cuda")


class Loopie(TorchBackend):
    REPO, REV = "zitian-gao/Loopie-6B-A0.6B-preview", "5fd7647161dec494e37abe08b698cb13434b2c34"

    def __init__(self, ctx):
        super().__init__(ctx)
        from transformers import AutoConfig, Qwen3MoeForCausalLM
        self.tokenizer(self.REPO, revision=self.REV)
        config = AutoConfig.from_pretrained(self.REPO, revision=self.REV)
        loops = int(config.layer_loop_times)
        config.vocab_size = 152064        # the weights have this many rows; the repo's config.json says 151936
        self.model = Qwen3MoeForCausalLM.from_pretrained(
            self.REPO, revision=self.REV, config=config, torch_dtype=self.torch.float32, device_map=self.QWEN_MAP,
            quantization_config=self.quant(["lm_head", "mlp.gate"])).eval()
        patch_layer_loop(self.model.model.layers, loops)
        self.info = f"pytorch loopie layer_loop_times={loops} nf4"

    def step(self, ids, cache):
        o = self.model(input_ids=self.ids_tensor(ids), past_key_values=cache, use_cache=True)
        return o.logits[0, -1].to("cuda"), o.past_key_values


def patch_layer_loop(layers, loops):
    """Each decoder layer runs `loops` times in a row with the same weights and its own KV slot per pass,
    as the authors' vLLM model does (their transformers snapshot ignores layer_loop_times)."""
    for i, layer in enumerate(layers):
        def forward(hidden_states, *a, _orig=layer.forward, _layer=layer, _i=i, **kw):
            for k in range(loops):
                _layer.self_attn.layer_idx = _i * loops + k
                out = _orig(hidden_states, *a, **kw)
                hidden_states = out[0] if isinstance(out, tuple) else out
            return out
        layer.forward = forward


class Matilda(TorchBackend):
    """Lower 9 layers of Qwen3-8B-Base -> learned linear bridge -> layers 10-36 of the adapted Qwen3-4B.
    Follows the repo's modeling_platypus.py, rewritten here so both halves can be loaded in 4-bit."""
    REPO, REV = "Maincode/Matilda-Platypus-5B-Base", "7601f5d743f6ea6737ab06f47dea3844bfd3550d"

    def __init__(self, ctx):
        super().__init__(ctx)
        import gc, os
        from huggingface_hub import snapshot_download
        from safetensors.torch import load_file
        from transformers import AutoModelForCausalLM
        torch = self.torch
        path = snapshot_download(self.REPO, revision=self.REV)
        cfg = json.load(open(os.path.join(path, "config.json")))
        self.tokenizer(path)
        k, j, m = cfg["lower_layers"], cfg["upper_start_layer"], cfg["upper_layers"]
        kw = dict(torch_dtype=torch.float32, quantization_config=self.quant(["lm_head"]))
        lower = AutoModelForCausalLM.from_pretrained(cfg["lower_model"], device_map=dict(self.QWEN_MAP, lm_head="cpu"), **kw)
        lower.model.layers = torch.nn.ModuleList(list(lower.model.layers)[:k])
        lower.model.norm = torch.nn.Identity()
        lower.lm_head = torch.nn.Identity()
        lower.config.num_hidden_layers = k
        if getattr(lower.config, "layer_types", None):
            lower.config.layer_types = lower.config.layer_types[:k]
        gc.collect(); torch.cuda.empty_cache()
        upper = AutoModelForCausalLM.from_pretrained(os.path.join(path, cfg["upper_model"]), device_map=self.QWEN_MAP, **kw)
        layers = list(upper.model.layers)[j:j + m]
        for n, layer in enumerate(layers):
            layer.self_attn.layer_idx = n
            if hasattr(layer, "layer_idx"):
                layer.layer_idx = n
        upper.model.layers = torch.nn.ModuleList(layers)
        upper.model.embed_tokens = torch.nn.Identity()
        upper.config.num_hidden_layers = m
        if getattr(upper.config, "layer_types", None):
            upper.config.layer_types = upper.config.layer_types[j:j + m]
        gc.collect(); torch.cuda.empty_cache()
        bridge = torch.nn.Linear(cfg["lower_hidden_size"], cfg["upper_hidden_size"])
        t = load_file(os.path.join(path, cfg["bridge_file"]))
        bridge.weight.data.copy_(t["W"].float()); bridge.bias.data.copy_(t["b"].float())
        self.lower, self.upper, self.bridge = lower.eval(), upper.eval(), bridge.to("cuda").eval()
        self.info = f"pytorch matilda {k}+{m} nf4"

    def step(self, ids, cache):
        from transformers.cache_utils import DynamicCache
        cl, cu = cache or (DynamicCache(), DynamicCache())
        lo = self.lower.model(input_ids=self.ids_tensor(ids), past_key_values=cl, use_cache=True)
        h = self.bridge(lo.last_hidden_state.to("cuda").float())
        up = self.upper.model(inputs_embeds=h, past_key_values=cu, use_cache=True)
        return self.upper.lm_head(up.last_hidden_state[:, -1:])[0, -1], (cl, cu)


class Huginn(TorchBackend):
    """Recurrent-depth model: 4 core layers run 32 times per token, so it keeps 132 sets of keys/values.
    Those are stored in fp16 (as llama.cpp does) on the GPU while they fit, then in system RAM."""
    REPO, REV = "tomg-group-umd/huginn-0125", "bb6621b65e90b6a4b9b29ef88dc83866d450470c"

    def __init__(self, ctx):
        super().__init__(min(ctx, 4096))                      # the model's own positional limit
        from transformers import AutoModelForCausalLM
        torch = self.torch
        self.tokenizer(self.REPO, revision=self.REV)
        # Every weight is loaded straight onto the GPU, but this transformers version then tries to "move" the
        # finished model there, which 4-bit models refuse. Skip that step and move only the buffers ourselves.
        import transformers.modeling_utils as modeling_utils
        dispatch = modeling_utils.dispatch_model
        modeling_utils.dispatch_model = lambda model, **kw: model
        try:
            self.model = AutoModelForCausalLM.from_pretrained(
                self.REPO, revision=self.REV, trust_remote_code=True, torch_dtype=torch.float32,
                device_map={"": 0}, quantization_config=self.quant(["lm_head"])).eval()
        finally:
            modeling_utils.dispatch_model = dispatch
        for module in self.model.modules():
            for name, buf in list(module._buffers.items()):
                if buf is not None:
                    module._buffers[name] = buf.to("cuda")
        stray = [n for n, t in self.model.named_parameters() if t.device.type != "cuda"]
        if stray:
            raise RuntimeError(f"weights not on the GPU: {stray[:5]}")
        self.cache = make_spill_cache(torch, self.ctx, self.budget)
        self.info = "pytorch huginn recurrence=32 nf4"

    def step(self, ids, cache):
        if cache is None:
            cache = self.cache
            cache.reset()
        start = cache.get_seq_length()
        o = self.model(input_ids=self.ids_tensor(ids), past_key_values=cache, use_cache=True,
                       cache_position=self.torch.arange(start, start + len(ids), device="cuda"),
                       output_details={"return_logits": True, "return_latents": False, "return_head": False,
                                       "return_stats": False})
        return o.logits[0, -1], cache


def make_spill_cache(torch, capacity, budget, device="cuda", reserve=1.5 * 1024 ** 3):
    """Same contract as HuginnDynamicCache with the default 'full' lookup, but preallocated."""

    class SpillCache:
        lookup_strategy = "full"

        def __init__(self):
            self.slots, self.seen, self.in_ram = {}, 0, 0

        def reset(self):
            self.seen = 0

        def get_seq_length(self, step_idx=0):
            return self.seen

        def update(self, k, v, step_idx_tensor, lookup_strategy=None):
            step, n = int(step_idx_tensor), k.shape[-2]
            if step == 0:                                    # the first prelude layer is always visited first
                self.seen += n
            if step not in self.slots:
                shape = (k.shape[0], k.shape[1], capacity, k.shape[3])
                need = 4 * k.shape[0] * k.shape[1] * capacity * k.shape[3]
                gpu = device != "cpu" and torch.cuda.memory_allocated() + need + reserve < budget
                dev = device if gpu else "cpu"
                self.in_ram += 0 if gpu else 1
                self.slots[step] = (torch.empty(shape, dtype=torch.float16, device=dev),
                                    torch.empty(shape, dtype=torch.float16, device=dev))
                if self.in_ram == 1 and not gpu:
                    print("KV cache: GPU budget reached, the rest lives in system RAM (slower)", flush=True)
            kb, vb = self.slots[step]
            kb[:, :, self.seen - n:self.seen] = k.to(kb.dtype)
            vb[:, :, self.seen - n:self.seen] = v.to(vb.dtype)
            return (kb[:, :, :self.seen].to(k.device, k.dtype), vb[:, :, :self.seen].to(v.device, v.dtype))

    return SpillCache()


class Embla(TorchBackend):
    """Embla 1.1, unofficial reconstruction (see embla11.py)."""

    def __init__(self, ctx):
        super().__init__(ctx)
        import embla11
        if not os.path.exists(embla11.VARIANT_FILE):
            raise RuntimeError("no wiring chosen yet - run: python embla11.py --select")
        variant = json.load(open(embla11.VARIANT_FILE))["variant"]
        self.model, path = embla11.load_model()
        self.model.variant = variant
        self.tok = embla11.load_tokenizer(path)
        self.chat_template = self.tok.chat_template
        self.eos_ids = {self.tok.eos_token_id, self.tok.bos_token_id}
        self.info = "pytorch embla-1.1 UNOFFICIAL reconstruction " + "/".join(variant.values())

    def step(self, ids, cache):
        o = self.model(input_ids=self.ids_tensor(ids), past_key_values=cache, use_cache=True, logits_to_keep=1)
        return o.logits[0, -1], o.past_key_values


BACKENDS = {"loopie": Loopie, "matilda": Matilda, "huginn": Huginn, "embla": Embla}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", required=True, choices=BACKENDS)
    ap.add_argument("--port", type=int, default=8199)
    ap.add_argument("--ctx", type=int, default=2048)
    a = ap.parse_args()
    backend = BACKENDS[a.backend](a.ctx)
    print("loaded:", backend.info, flush=True)
    HTTPServer(("127.0.0.1", a.port), make_handler(backend)).serve_forever()
