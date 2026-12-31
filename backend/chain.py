"""Local lab I/O. Each running service mounts only the keys it needs."""

import json
import os
from functools import lru_cache
from pathlib import Path

from eth_account import Account
from web3 import Web3

from .protocol import CHAIN

ROOT = Path(os.getenv("LAB_ROOT", "/lab"))
OUT = Path(__file__).resolve().parent.parent / "contracts" / "out"
RPC = os.getenv("RPC", "http://127.0.0.1:8545")
NODES = ["a", "b", "c"]
URLS = {
    i: os.getenv("NODE_" + i.upper(), f"http://127.0.0.1:810{n}")
    for n, i in enumerate(NODES, 1)
}
RELAY = os.getenv("RELAY", "http://127.0.0.1:8110")
AGENT = os.getenv("AGENT", "http://127.0.0.1:8120")


def manifest():
    return json.loads((ROOT / "public" / "deployment.json").read_text())


def key(name):
    return Account.from_key((ROOT / name / "key").read_text().strip())


def connect():
    w = Web3(Web3.HTTPProvider(RPC, request_kwargs={"timeout": 6}))
    if w.eth.chain_id != CHAIN or "anvil" not in w.client_version.lower():
        raise RuntimeError("Only a local Anvil lab on chain 31337 is supported")
    return w


@lru_cache
def artifact(name):
    return json.loads((OUT / (name + ".sol") / (name + ".json")).read_text())


def contract(web3, name, address):
    return web3.eth.contract(address=address, abi=artifact(name)["abi"])


def send(w, fn, account):
    tx = fn.build_transaction(
        {
            "from": account.address,
            "gas": 500000,
            "gasPrice": w.eth.gas_price,
            "nonce": w.eth.get_transaction_count(account.address, "pending"),
            "chainId": CHAIN,
        }
    )
    h = w.eth.send_raw_transaction(account.sign_transaction(tx).raw_transaction)
    receipt = w.eth.wait_for_transaction_receipt(h, timeout=15, poll_latency=0.08)
    return {
        "tx": w.to_hex(h),
        "block": receipt.blockNumber,
        "gas": receipt.gasUsed,
        "outcome": "executed" if receipt.status else "reverted",
    }
