"""One process per validator. No chain access, LLM or peer trust required."""

import os
import time

from fastapi import FastAPI

from .chain import key, manifest
from .protocol import Envelope, inspect_envelope, message, mismatch, signed

app = FastAPI()
NODE = os.environ["NODE"]
account = key(NODE)
cfg = manifest()
if account.address != cfg[NODE]:
    raise RuntimeError("Validator identity mismatch")


@app.get("/health")
def health():
    return {"node": NODE, "address": account.address}


@app.post("/vote")
def vote(env: Envelope):
    reason = inspect_envelope(env, cfg, int(time.time()))
    if reason:
        return {"decision": "reject", "reason": reason}
    if env.mode == "single" and NODE != "a":
        return {"decision": "reject", "reason": "Outside signer set"}
    fault, _, nodes = env.fault.partition("-")
    targeted = NODE in nodes
    if targeted and fault == "down":
        return {"decision": "offline", "reason": "Simulated outage"}
    compromised = targeted and fault == "bad"
    issue = mismatch(env.task, env.proposal)
    if issue and not compromised:
        return {"decision": "reject", "reason": issue}
    msg = message(cfg[env.mode], "Proposal", env.proposal.model_dump())
    return {
        "decision": "approve",
        "reason": "Lab fault • scope ignored" if compromised else "Within signed scope",
        "signature": signed(account, msg),
    }
