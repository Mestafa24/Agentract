"""One-shot bootstrap. Private keys stay in role-specific local volumes."""

import json
import os
import time

from eth_account import Account

from .chain import NODES, ROOT, artifact, connect, key, manifest


def bootstrap():
    os.umask(0o077)
    for _ in range(60):
        try:
            w = connect()
            break
        except (ConnectionError, OSError) as exc:
            last = exc
            time.sleep(1)
    else:
        raise RuntimeError("Anvil did not start") from last
    (ROOT / "public").mkdir(parents=True, exist_ok=True)
    out = ROOT / "public" / "deployment.json"
    if out.exists():
        old = manifest()
        if w.eth.get_code(old["quorum"]):
            if any(
                key(role).address != old[role]
                for role in [*NODES, "owner", "direct", "relayer"]
            ):
                raise RuntimeError("Deployment keys no longer match")
            print("Existing local deployment is ready")
            return
    cfg = {}
    for role in [*NODES, "owner", "direct", "relayer"]:
        path = ROOT / role
        path.mkdir(parents=True, exist_ok=True)
        account = Account.create()
        (path / "key").write_text(w.to_hex(account.key))
        cfg[role] = account.address
    # Anvil's disposable first account funds setup only.
    deployer = w.eth.accounts[0]

    def mined(h):
        receipt = w.eth.wait_for_transaction_receipt(h, timeout=20)
        if not receipt.status:
            raise RuntimeError("Bootstrap transaction reverted")
        return receipt

    def deploy(name, *args):
        obj = artifact(name)
        factory = w.eth.contract(abi=obj["abi"], bytecode=obj["bytecode"]["object"])
        address = mined(
            factory.constructor(*args).transact({"from": deployer})
        ).contractAddress
        return w.eth.contract(address=address, abi=obj["abi"])

    for role in ["owner", "direct", "relayer"]:
        mined(
            w.eth.send_transaction({"from": deployer, "to": cfg[role], "value": 10**19})
        )
    cfg["merchants"] = dict(zip(["A", "B", "C"], w.eth.accounts[4:7]))
    token = deploy("MockToken")
    cfg["token"] = token.address
    for mode, nodes in [("single", ["a"]), ("quorum", NODES)]:
        wallet = deploy(
            "AgentractWallet",
            cfg["owner"],
            [cfg[n] for n in nodes],
            token.address,
            cfg["merchants"]["A"],
            cfg["merchants"]["B"],
        )
        cfg[mode] = wallet.address
    for mode in ["direct", "single", "quorum"]:
        mined(
            token.functions.transfer(cfg[mode], 10_000_000).transact({"from": deployer})
        )
    out.write_text(json.dumps(cfg, indent=2))
    print("Ready on chain 31337. Quorum wallet", cfg["quorum"])


if __name__ == "__main__":
    bootstrap()
