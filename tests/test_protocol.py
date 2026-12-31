import pytest
from eth_account import Account
from pydantic import ValidationError

from backend.protocol import (
    Envelope,
    Proposal,
    Task,
    authentic,
    digest,
    inspect_envelope,
    message,
    mismatch,
    signed,
)
from backend.scenarios import Intent


@pytest.fixture
def valid():
    admin = Account.create()
    target = Account.create().address
    token = Account.create().address
    wallet = Account.create().address
    t = Task(
        taskId="0x" + "42" * 32,
        token=token,
        recipient=target,
        maxAmount=20,
        deadline=200,
        policyVersion=1,
    )
    tm = message(wallet, "Task", t.model_dump())
    p = Proposal(
        taskHash=digest(tm),
        token=token,
        recipient=target,
        amount=20,
        nonce=0,
        deadline=200,
    )
    fm = message(wallet, "LabFault", {"taskHash": p.taskHash, "fault": "healthy"})
    env = Envelope(
        task=t,
        proposal=p,
        mode="quorum",
        owner_signature=signed(admin, tm),
        fault="healthy",
        fault_signature=signed(admin, fm),
    )
    return env, {"owner": admin.address, "quorum": wallet}


def test_owner_authorization(valid):
    env, cfg = valid
    assert inspect_envelope(env, cfg, 100) is None
    assert mismatch(env.task, env.proposal) is None


def test_unauthorized_fault(valid):
    env, cfg = valid
    env.fault = "bad-ab"
    assert "directive" in inspect_envelope(env, cfg, 100)


def test_changed_scope(valid):
    env, cfg = valid
    env.task.maxAmount = 99
    assert "owner" in inspect_envelope(env, cfg, 100)


def test_expiry(valid):
    env, cfg = valid
    assert "Expired" in inspect_envelope(env, cfg, 200)


def test_different_wallet(valid):
    env, cfg = valid
    cfg["quorum"] = Account.create().address
    assert "owner" in inspect_envelope(env, cfg, 100)


def test_binding(valid):
    env, cfg = valid
    env.proposal.taskHash = "0x" + "00" * 32
    assert "digest" in inspect_envelope(env, cfg, 100)


@pytest.mark.parametrize("field", ["recipient", "token", "amount"])
def test_task_constraints(valid, field):
    env, cfg = valid
    setattr(env.proposal, field, 21 if field == "amount" else Account.create().address)
    assert mismatch(env.task, env.proposal)


@pytest.mark.parametrize("value", [0, -1, 1.5, "20", True, 1001])
def test_invalid_model_amount(value):
    with pytest.raises(ValidationError):
        Intent(amount=value, recipient="A")


def test_bad_signature(valid):
    env, cfg = valid
    assert not authentic(
        cfg["owner"], message(cfg["quorum"], "Task", env.task.model_dump()), "0xdead"
    )
