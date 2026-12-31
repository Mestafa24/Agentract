"""Fan out in parallel, verify recovered identities, submit as soon as quorum forms."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
from time import perf_counter

import httpx
from fastapi import FastAPI

from .chain import NODES, URLS, connect, contract, key, manifest, send
from .protocol import Envelope, authentic, message, solidity_tuple

app = FastAPI()
w = connect()
cfg = manifest()
payer = key("relayer")
clients = {i: httpx.Client(timeout=1.5, trust_env=False) for i in NODES}
pool = ThreadPoolExecutor(max_workers=6)
send_lock = Lock()


@app.get("/health")
def health():
    return {"gasAccount": payer.address}


def request_vote(node, env, msg):
    start = perf_counter()
    try:
        response = clients[node].post(URLS[node] + "/vote", json=env.model_dump())
        response.raise_for_status()
        data = response.json()
        if data["decision"] == "approve":
            if not authentic(cfg[node], msg, data["signature"]):
                data = {"decision": "reject", "reason": "Signer mismatch"}
        else:
            data = {"decision": data["decision"], "reason": data["reason"]}
    except (KeyError, TypeError, ValueError, httpx.HTTPError):
        data = {"decision": "offline", "reason": "No usable service response"}
    return dict(
        data, node=node, address=cfg[node], ms=round((perf_counter() - start) * 1000, 2)
    )


@app.post("/relay")
def relay(env: Envelope):
    wallet = contract(w, "AgentractWallet", cfg[env.mode])
    need = 1 if env.mode == "single" else 2
    members = ["a"] if env.mode == "single" else NODES
    msg = message(wallet.address, "Proposal", env.proposal.model_dump())
    votes = []
    sigs = []
    t0 = perf_counter()
    pending = [pool.submit(request_vote, i, env, msg) for i in members]
    result = None
    for f in as_completed(pending):
        vote = f.result()
        votes.append(vote)
        if result is not None:
            continue  # Late responses are retained only for the trace.
        if vote["decision"] == "approve":
            sigs.append(vote["signature"])
        remaining = len(members) - len(votes)
        if len(sigs) < need and len(sigs) + remaining >= need:
            continue
        decision = round((perf_counter() - t0) * 1000, 2)
        if len(sigs) < need:
            result = {
                "outcome": "blocked",
                "decision_ms": decision,
                "receipt_ms": None,
                "gas": None,
                "tx": None,
            }
            continue
        fn = wallet.functions.executeTransfer(
            solidity_tuple(env.task),
            solidity_tuple(env.proposal),
            env.owner_signature,
            sigs,
        )
        with send_lock:
            sent = perf_counter()
            result = send(w, fn, payer)
            result.update(
                decision_ms=decision,
                receipt_ms=round((perf_counter() - sent) * 1000, 2),
            )
        result["submitted_signers"] = [
            v["node"] for v in votes if v["decision"] == "approve"
        ]
    return dict(result, votes=sorted(votes, key=lambda v: v["node"]), required=need)
