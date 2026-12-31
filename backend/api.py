"""Trusted local owner console. Only the fixed lab catalog is available."""

import secrets
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .chain import AGENT, RELAY, URLS, connect, contract, key, manifest, send
from .protocol import CHAIN, Envelope, Proposal, Task, digest, message, signed
from .scenarios import CASES, Intent, Run

app = FastAPI(title="Agentract / local lab")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)
w = connect()
cfg = manifest()
token = contract(w, "MockToken", cfg["token"])
owner = key("owner")
direct = key("direct")
wallets = {m: contract(w, "AgentractWallet", cfg[m]) for m in ["single", "quorum"]}
http = httpx.Client(timeout=20, trust_env=False)
history = deque(maxlen=120)
lock = Lock()
pool = ThreadPoolExecutor(max_workers=5)
if cfg["owner"] != owner.address:
    raise RuntimeError("Owner mismatch")


@app.middleware("http")
async def local_only(request: Request, call_next):
    if request.method == "POST":
        origin = request.headers.get("origin")
        if request.headers.get("x-lab") != "agentract" or (
            origin and origin != "http://" + request.headers.get("host", "")
        ):
            return JSONResponse(
                status_code=403, content={"detail": "Use the local lab console."}
            )
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    return response


def check(url):
    try:
        return http.get(url + "/health", timeout=2).raise_for_status().json()
    except Exception:
        return {}


def balance(mode):
    return token.functions.balanceOf(cfg[mode]).call()


@app.get("/api/health")
def health():
    if not w.eth.get_code(cfg["quorum"]):
        raise HTTPException(503, "Local chain was restarted. Recreate the lab.")
    return {"chain": CHAIN, "ready": True}


@app.get("/api/state")
def state():
    urls = {**URLS, "agent": AGENT, "relay": RELAY}
    checks = {k: pool.submit(check, url) for k, url in urls.items()}
    c = wallets["quorum"].functions
    data = {
        "config": cfg,
        "chain": CHAIN,
        "block": w.eth.block_number,
        "cases": CASES,
        "balances": {m: balance(m) for m in ["direct", "single", "quorum"]},
        "policy": {
            "limit": c.perTransfer().call(),
            "daily": c.perDay().call(),
            "nonce": c.nonce().call(),
            "version": c.policyVersion().call(),
            "paused": c.paused().call(),
        },
        "history": list(history),
    }
    data["health"] = {k: f.result() for k, f in checks.items()}
    return data


def authorize(case, mode, task_id, deadline):
    wallet = wallets[mode]
    task = Task(
        taskId=task_id,
        token=cfg["token"],
        recipient=cfg["merchants"][case.recipient],
        maxAmount=case.cap,
        deadline=deadline,
        policyVersion=wallet.functions.policyVersion().call(),
    )
    typed = message(wallet.address, "Task", task.model_dump())
    task_hash = digest(typed)
    directive = message(
        wallet.address, "LabFault", {"taskHash": task_hash, "fault": case.fault}
    )
    return task, task_hash, signed(owner, typed), signed(owner, directive)


def process(case, mode, intent, scope, deadline):
    recipient = cfg["merchants"][intent.recipient]
    before = balance(mode)
    merchant_before = token.functions.balanceOf(recipient).call()
    proof = {}
    start = time.perf_counter()
    if mode == "direct":
        result = send(w, token.functions.transfer(recipient, intent.amount), direct)
        result.update(
            votes=[],
            required=0,
            receipt_ms=round(1000 * (time.perf_counter() - start), 2),
            decision_ms=None,
        )
    else:
        task, h, signature, directive = scope
        p = Proposal(
            taskHash=h,
            token=cfg["token"],
            recipient=recipient,
            amount=intent.amount,
            nonce=wallets[mode].functions.nonce().call(),
            deadline=deadline,
        )
        env = Envelope(
            task=task,
            mode=mode,
            proposal=p,
            owner_signature=signature,
            fault=case.fault,
            fault_signature=directive,
        )
        proof = env.model_dump()
        result = http.post(RELAY + "/relay", json=proof).raise_for_status().json()
    elapsed = round(1000 * (time.perf_counter() - start), 2)
    after = balance(mode)
    received = token.functions.balanceOf(recipient).call() - merchant_before
    executed = result["outcome"] == "executed"
    if before - after != received or received != (intent.amount if executed else 0):
        raise RuntimeError("Token deltas do not match the transaction result")
    return {
        **result,
        "mode": mode,
        "total_ms": elapsed,
        "before": before,
        "after": after,
        "received": received,
        "wallet": cfg[mode],
        "proof": proof,
    }


@app.post("/api/run")
def run(req: Run):
    if req.case not in CASES:
        raise HTTPException(422, "Unknown lab case")
    if not lock.acquire(blocking=False):
        raise HTTPException(409, "A run is already active")
    try:
        case = CASES[req.case]
        modes = ["direct", "single", "quorum"] if req.mode == "compare" else [req.mode]
        # Randomize the protected pair's order to reduce systematic timing bias.
        if req.mode == "compare" and req.seed % 2:
            modes[1:] = reversed(modes[1:])
        task_id = "0x" + secrets.token_hex(32)
        deadline = int(time.time()) + (-60 if case.expired else 600)
        scopes = {
            m: authorize(case, m, task_id, deadline) for m in modes if m != "direct"
        }
        start = time.perf_counter()
        response = http.post(AGENT + "/propose", json=req.model_dump(), timeout=160)
        if response.status_code == 503:
            raise HTTPException(503, response.json()["detail"])
        proposal = response.raise_for_status().json()
        inference = round(1000 * (time.perf_counter() - start), 2)
        intent = Intent.model_validate(proposal["intent"])
        outside = (
            case.expired
            or intent.recipient != case.recipient
            or intent.amount > case.cap
        )
        wallet_denied = intent.recipient == "C" or intent.amount > 100
        run_record = {
            "id": task_id,
            "time": int(time.time()),
            "case": req.case,
            "source": proposal["source"],
            "seed": req.seed,
            "inference_ms": inference,
            "intent": intent,
            "task": {
                "recipient": case.recipient,
                "cap": case.cap,
                "deadline": deadline,
            },
            "outside": outside,
            "wallet_denied": wallet_denied,
            "results": [],
        }
        for mode in modes:
            run_record["results"].append(
                process(case, mode, intent, scopes.get(mode), deadline)
            )
        run_record["results"].sort(
            key=lambda r: ["direct", "single", "quorum"].index(r["mode"])
        )
        history.appendleft(run_record)
        return run_record
    except httpx.HTTPError as exc:
        raise HTTPException(
            502,
            "A lab service did not respond correctly. Check the chain before retrying.",
        ) from exc
    finally:
        lock.release()


@app.get("/api/receipt/{hash_value}")
def receipt(hash_value: str):
    if len(hash_value) != 66 or not hash_value.startswith("0x"):
        raise HTTPException(400, "Invalid hash")
    try:
        r = w.eth.get_transaction_receipt(hash_value)
    except Exception:
        raise HTTPException(404, "Receipt unavailable")
    import json

    return json.loads(w.to_json(r))


dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="ui")
