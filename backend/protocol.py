"""EIP-712 messages shared across the owner, relay and independent signers."""

from typing import Literal

from eth_account import Account
from eth_account.messages import encode_typed_data
from pydantic import BaseModel, ConfigDict, Field
from web3 import Web3

CHAIN = 31337
SCHEMAS = {
    "Task": "bytes32 taskId,address token,address recipient,uint256 maxAmount,uint256 deadline,uint256 policyVersion",
    "Proposal": "bytes32 taskHash,address token,address recipient,uint256 amount,uint256 nonce,uint256 deadline",
    # Only the experiment driver can ask the simulator to introduce a fault.
    "LabFault": "bytes32 taskHash,string fault",
}
TYPES = {
    name: [{"name": f.split()[1], "type": f.split()[0]} for f in fields.split(",")]
    for name, fields in SCHEMAS.items()
}
Fault = Literal["healthy", "bad-a", "bad-ab", "down-a", "down-ab"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Task(Strict):
    taskId: str = Field(pattern="^0x[a-fA-F0-9]{64}$")
    token: str
    recipient: str
    maxAmount: int = Field(gt=0)
    deadline: int = Field(gt=0)
    policyVersion: int = Field(gt=0)


class Proposal(Strict):
    taskHash: str = Field(pattern="^0x[a-fA-F0-9]{64}$")
    token: str
    recipient: str
    amount: int = Field(gt=0)
    nonce: int = Field(ge=0)
    deadline: int = Field(gt=0)


class Envelope(Strict):
    mode: Literal["single", "quorum"]
    task: Task
    proposal: Proposal
    owner_signature: str
    fault: Fault
    fault_signature: str


def message(wallet, kind, values):
    return encode_typed_data(
        domain_data={
            "name": "Agentract",
            "version": "1",
            "chainId": CHAIN,
            "verifyingContract": wallet,
        },
        message_types={kind: TYPES[kind]},
        message_data=values,
    )


def digest(msg):
    return Web3.to_hex(Web3.keccak(b"\x19" + msg.version + msg.header + msg.body))


def signed(account, msg):
    return Web3.to_hex(account.sign_message(msg).signature)


def authentic(address, msg, signature):
    try:
        return Account.recover_message(msg, signature=signature) == address
    except Exception:
        return False


def solidity_tuple(obj):
    return tuple(getattr(obj, f["name"]) for f in TYPES[type(obj).__name__])


def mismatch(t, p):
    if t.token != p.token:
        return "Wrong token"
    if t.recipient != p.recipient and p.amount > t.maxAmount:
        return "Recipient and amount outside scope"
    if t.recipient != p.recipient:
        return "Recipient outside scope"
    if p.amount > t.maxAmount:
        return "Amount above task cap"
    return None


def inspect_envelope(env, config, now):
    wallet = config[env.mode]
    t, p = env.task, env.proposal
    task = message(wallet, "Task", t.model_dump())
    if not authentic(config["owner"], task, env.owner_signature):
        return "Invalid owner signature"
    if p.taskHash != digest(task):
        return "Task digest mismatch"
    fault = message(wallet, "LabFault", {"taskHash": p.taskHash, "fault": env.fault})
    if not authentic(config["owner"], fault, env.fault_signature):
        return "Invalid experiment directive"
    if p.deadline > t.deadline or now >= min(t.deadline, p.deadline):
        return "Expired or invalid deadline"
    return None
