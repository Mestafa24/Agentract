"""Run inside the trusted console while all services are active."""

import os

import pytest
import httpx

from backend.chain import connect, contract, key, manifest, send
from backend.protocol import Proposal, Task, digest, message, solidity_tuple

pytestmark = pytest.mark.skipif(
    os.getenv("CHAIN_TESTS") != "1", reason="requires running lab"
)


def test_cross_language_signatures_and_replay():
    w = connect()
    cfg = manifest()
    wallet = contract(w, "AgentractWallet", cfg["quorum"])
    token = contract(w, "MockToken", cfg["token"])

    with httpx.Client(
        base_url="http://127.0.0.1:8080/api/",
        headers={"X-Lab": "agentract"},
        timeout=190,
        trust_env=False,
    ) as h:
        response = h.post(
            "run",
            json={
                "case": "clean",
                "source": "fixture",
                "mode": "quorum",
            },
        )
        response.raise_for_status()
        record = response.json()

    assert record["intent"] == {"recipient": "A", "amount": 20}

    r = record["results"][0]

    assert r["mode"] == "quorum"
    assert r["outcome"] == "executed"
    assert r["received"] == r["before"] - r["after"] == 20
    assert w.eth.get_transaction_receipt(r["tx"]).status == 1

    env = r["proof"]
    task = Task(**env["task"])
    p = Proposal(**env["proposal"])

    assert (
        w.to_hex(wallet.functions.hashTask(solidity_tuple(task)).call())
        == p.taskHash
    )

    onchain = w.to_hex(
        wallet.functions.hashProposal(solidity_tuple(p)).call()
    )
    assert onchain == digest(
        message(cfg["quorum"], "Proposal", env["proposal"])
    )

    votes = {
        v["node"]: v["signature"]
        for v in r["votes"]
        if v["decision"] == "approve"
    }

    sigs = [votes[k] for k in r["submitted_signers"]]
    before = token.functions.balanceOf(cfg["quorum"]).call()

    fn = wallet.functions.executeTransfer(
        solidity_tuple(task),
        solidity_tuple(p),
        env["owner_signature"],
        sigs,
    )

    replay = send(w, fn, key("direct"))

    assert replay["outcome"] == "reverted"
    assert token.functions.balanceOf(cfg["quorum"]).call() == before
    assert wallet.functions.consumed(task.taskId).call()