"""Fixture-derived experiment adapters for ordinary governed calls."""
import ast
from copy import deepcopy
from dataclasses import asdict, is_dataclass
import hashlib
import json
import math
from pathlib import Path
import runpy

UPSTREAM = "0e0c5e1ec57477ead771fadbec80eebbeaf145e1"
RUNTIME = "5bd16a2a0bd9b45795005d2fce34c34e5b5d8d7c64057347ef5b5f4edb9ac779"


def encoded(x):
    return json.dumps(x, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(x):
    return hashlib.sha256(encoded(x)).hexdigest()


def plain(x):
    if is_dataclass(x):
        x = asdict(x)
    if isinstance(x, dict):
        return {k: plain(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)):
        return [plain(v) for v in x]
    if isinstance(x, float) and not math.isfinite(x):
        return {"event_time": "+infinity"} if x == math.inf else {"invalid": str(x)}
    return x


def call(module, operation, inputs):
    args, kw = inputs["args"], inputs["kwargs"]
    if operation == "SamplingReachabilitySearch":
        return module[operation](module[args[0]](seed=7)).run().status
    if operation == "compute_failure_probability":
        return module[operation](args[0], lambda state: state < 5, campaign_type="MC").failure_probability
    return plain(module[operation](*args, **kw))


def fixture_call(packet, label):
    f = ast.parse(packet["input_fixture"]["definition"])
    if label == "SamplingReachabilitySearch":
        return label, {"args": ["demo_clear_path_config"], "kwargs": {}}
    if label == "failure_probability":
        return "compute_failure_probability", {"args": [[[0,1,2],[0,3,9],[1,2]]], "kwargs": {}}
    if label == "compute_received_power_db":
        return label, {"args": [10*math.log10(v) for v in (4,2,8,5,1.25,1)], "kwargs": {}}
    node = next(n for n in ast.walk(f) if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute) and n.func.attr == label)
    return label, {"args": [ast.literal_eval(n) for n in node.args],
                   "kwargs": {k.arg: ast.literal_eval(k.value) for k in node.keywords}}


def variants(x):
    if isinstance(x, bool):
        yield not x
    elif type(x) in (float, int):
        for v in (x*0.5, x+1, x*2, 0, 1, 10, 100):
            if type(x)(v) != x:
                yield type(x)(v)
    elif isinstance(x, list):
        for i, value in enumerate(x):
            for changed in variants(value):
                yield [*x[:i], changed, *x[i+1:]]
        if x:
            yield x[:-1]
    elif isinstance(x, dict):
        for k, value in x.items():
            for changed in variants(value):
                yield {**x, k: changed}
            yield {i: v for i, v in x.items() if i != k}


def distances(a, b, path=()):
    if type(a) in (int, float) and type(b) in (int, float):
        yield (abs(a-b), path, "absolute")
    elif isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys():
        for k in sorted(a):
            yield from distances(a[k], b[k], (*path, k))
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, v in enumerate(a):
            yield from distances(v, b[i], (*path, i))
    else:
        yield (int(a != b), path, "discrete")


def measure(spec, value):
    mon = spec["tracking"]
    original = spec["nominal_output"]
    for key in mon["field"]:
        value, original = value[key], original[key]
    error = abs(value - original) if mon["metric"] == "absolute" else int(value != original)
    return float(1 - error / mon["allowed_excursion"])


def perturbations(op, nominal):
    if op == "compute_vertex_connectivity":
        yield {"args": [{"a":["b"], "b":["a","c"], "c":["b"]}], "kwargs": {}}
        return
    if op == "geospatial_status_ceiling_gate":
        yield {"args": list(reversed(nominal["args"])), "kwargs": {}}
        return
    if op == "SamplingReachabilitySearch":
        yield {"args": ["demo_blocked_path_config"], "kwargs": {}}
        return
    for key in ("args","kwargs"):
        for varied in variants(nominal[key]):
            if len(varied) == len(nominal[key]):
                yield {**nominal,key:varied}


def prepare(upstream, entries):
    import tomllib
    from model_policy_engine import store
    bindings = tomllib.loads((upstream/"evidence/adapters.toml").read_text())
    specs = {}
    for row in entries:
        model = row["model_id"]
        if model == "base":
            continue
        packet = json.loads((upstream/"evidence"/row["directory"]/"telemetry.json").read_bytes())
        eligible = bindings[model]
        obs = next(o for o in packet["observations"] if o["label"] in eligible)
        label = obs["label"]
        module = runpy.run_path(str(upstream/packet["source"]["path"]))
        op, nominal = fixture_call(packet, label)
        initial = call(module, op, nominal)
        if digest(initial) != digest(obs["observed"]):
            raise ValueError((model, initial, obs["observed"]))
        for changed in perturbations(op, nominal):
            try:
                new = call(module, op, changed)
                delta, field, metric = max(distances(initial,new), key=lambda x:x[0], default=(0,(),None))
            except (ValueError, TypeError, IndexError, KeyError, ArithmeticError):
                continue
            if delta > 1e-8:
                break
        else:
            raise ValueError(f"no changing native observation for {model}")
        specs[model] = {"directory":row["directory"],"operation":op,"label":label,"nominal":nominal,
                        "disturbance":changed,"nominal_output":initial,"disturbed_output":new,
                        "tracking":{"field":list(field),"metric":metric,"allowed_excursion":delta/2},
                        "native_binding":eligible[label],"source":packet["source"],"policy":packet["policy"],
                        "parent_telemetry_sha256":row["telemetry_sha256"],
                        "period_ms":80 + 10*(int(digest(model)[:4],16)%5)}
        if store.load_model(model).version != packet["policy"]["revision"]:
            raise ValueError(model)
    return specs


def drive(spec, disturbed, previous):
    inputs = deepcopy(spec["disturbance"] if disturbed else spec["nominal"])
    op = spec["operation"]
    if previous is not None:
        a = inputs["args"]
        if op == "compute_two_layer_temperature_step":
            a[0:2] = previous
        elif op == "kalman_predict_update":
            a[3:5] = previous
        elif op == "compute_consensus_update":
            a[0] = previous
        elif op == "update_volley_successor":
            a[0] = previous
    return inputs
