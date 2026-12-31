// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import {ECDSA} from "@openzeppelin/contracts/utils/cryptography/ECDSA.sol";
import {EIP712} from "@openzeppelin/contracts/utils/cryptography/EIP712.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import {Ownable} from "@openzeppelin/contracts/access/Ownable.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";

/// Local research wallet. Task-specific comparisons are delegated to validators.
/// The owner envelope, freshness, single use and broader wallet policy are on-chain.
contract AgentractWallet is EIP712, Ownable, ReentrancyGuard {
    using SafeERC20 for IERC20;

    struct Task {
        bytes32 taskId;
        address token;
        address recipient;
        uint256 maxAmount;
        uint256 deadline;
        uint256 policyVersion;
    }

    struct Proposal {
        bytes32 taskHash;
        address token;
        address recipient;
        uint256 amount;
        uint256 nonce;
        uint256 deadline;
    }

    bytes32 private constant TASK_TYPEHASH = keccak256(
        "Task(bytes32 taskId,address token,address recipient,uint256 maxAmount,uint256 deadline,uint256 policyVersion)"
    );
    bytes32 private constant PROPOSAL_TYPEHASH = keccak256(
        "Proposal(bytes32 taskHash,address token,address recipient,uint256 amount,uint256 nonce,uint256 deadline)"
    );
    uint256 public immutable threshold;
    mapping(address => bool) public validator;
    mapping(address => bool) public allowedRecipient;
    mapping(address => bool) public allowedToken;
    mapping(bytes32 => bool) public consumed;
    mapping(uint256 => uint256) public dailySpent;
    uint256 public nonce;
    uint256 public policyVersion = 1;
    uint256 public perTransfer = 100;
    uint256 public perDay = 1_000_000;
    bool public paused;

    event Executed(
        bytes32 indexed taskId, address indexed recipient, address indexed token, uint256 amount, uint256 nonce
    );
    event PolicyChanged(uint256 version);
    error InvalidSet();
    error Paused();
    error StalePolicy();
    error Expired();
    error InvalidOwner();
    error WrongTask();
    error Replayed();
    error InvalidQuorum();
    error InvalidSigner();
    error DuplicateSigner();
    error TokenDenied();
    error RecipientDenied();
    error LimitExceeded();

    constructor(address admin, address[] memory members, address token, address a, address b)
        EIP712("Agentract", "1")
        Ownable(admin)
    {
        if (block.chainid != 31337 || (members.length != 1 && members.length != 3)) {
            revert InvalidSet();
        }
        threshold = members.length == 1 ? 1 : 2;
        for (uint256 i; i < members.length; ++i) {
            address m = members[i];
            if (m == address(0) || validator[m] || m == admin) revert InvalidSet();
            validator[m] = true;
        }
        allowedToken[token] = true;
        allowedRecipient[a] = true;
        allowedRecipient[b] = true;
    }

    function _bump() private {
        emit PolicyChanged(++policyVersion);
    }

    function setPaused(bool state) external onlyOwner {
        paused = state;
        _bump();
    }

    function setRecipientAllowed(address recipient, bool allowed) external onlyOwner {
        allowedRecipient[recipient] = allowed;
        _bump();
    }

    function setTokenAllowed(address token, bool allowed) external onlyOwner {
        allowedToken[token] = allowed;
        _bump();
    }

    function setSpendingLimits(uint256 single, uint256 daily) external onlyOwner {
        perTransfer = single;
        perDay = daily;
        _bump();
    }

    function hashTask(Task calldata t) public view returns (bytes32) {
        return _hashTypedDataV4(keccak256(abi.encode(TASK_TYPEHASH, t)));
    }

    function hashProposal(Proposal calldata p) public view returns (bytes32) {
        return _hashTypedDataV4(keccak256(abi.encode(PROPOSAL_TYPEHASH, p)));
    }

    function executeTransfer(
        Task calldata t,
        Proposal calldata p,
        bytes calldata ownerSignature,
        bytes[] calldata approvals
    ) external nonReentrant {
        if (paused) revert Paused();
        if (t.policyVersion != policyVersion) revert StalePolicy();
        if (block.timestamp >= t.deadline || block.timestamp >= p.deadline || p.deadline > t.deadline) {
            revert Expired();
        }
        if (consumed[t.taskId] || p.nonce != nonce) revert Replayed();
        bytes32 taskDigest = hashTask(t);
        if (ECDSA.recover(taskDigest, ownerSignature) != owner()) revert InvalidOwner();
        if (p.taskHash != taskDigest) revert WrongTask();
        // Relayer selects exactly the threshold number of signatures.
        if (approvals.length != threshold) revert InvalidQuorum();
        bytes32 digest = hashProposal(p);
        address first;
        for (uint256 i; i < approvals.length; ++i) {
            address signer = ECDSA.recover(digest, approvals[i]);
            if (!validator[signer]) revert InvalidSigner();
            if (signer == first) revert DuplicateSigner();
            first = signer; // This lab only supports thresholds 1 and 2.
        }
        if (!allowedToken[p.token]) revert TokenDenied();
        if (!allowedRecipient[p.recipient]) revert RecipientDenied();
        uint256 day = block.timestamp / 1 days;
        if (p.amount == 0 || p.amount > perTransfer || dailySpent[day] + p.amount > perDay) revert LimitExceeded();
        consumed[t.taskId] = true;
        ++nonce;
        dailySpent[day] += p.amount;
        IERC20(p.token).safeTransfer(p.recipient, p.amount);
        emit Executed(t.taskId, p.recipient, p.token, p.amount, p.nonce);
    }
}
