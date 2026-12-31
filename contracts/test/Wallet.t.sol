// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import {AgentractWallet as Wallet} from "../src/AgentractWallet.sol";
import {MockToken} from "../src/MockToken.sol";

interface Vm {
    function addr(uint256) external returns (address);
    function sign(uint256, bytes32) external returns (uint8, bytes32, bytes32);
    function expectRevert(bytes4) external;
    function expectRevert() external;
    function prank(address) external;
    function warp(uint256) external;
}

contract WalletTest {
    Vm constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
    Wallet w;
    MockToken token;
    Wallet.Task t;
    Wallet.Proposal p;
    address constant a = address(0x111);
    address constant b = address(0x222);
    address admin;
    bytes ownerSig;
    bytes[] sigs;

    function setUp() public {
        token = new MockToken();
        address[] memory members = new address[](3);
        for (uint256 i; i < 3; ++i) {
            members[i] = vm.addr(100 + i);
        }
        admin = vm.addr(99);
        w = new Wallet(admin, members, address(token), a, b);
        token.transfer(address(w), 1000);
        t = Wallet.Task(bytes32(uint256(1)), address(token), a, 20, block.timestamp + 600, 1);
        p = Wallet.Proposal(w.hashTask(t), address(token), a, 20, 0, t.deadline);
        authorize();
    }

    function sign(uint256 key, bytes32 digest) private returns (bytes memory) {
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(key, digest);
        return abi.encodePacked(r, s, v);
    }

    function authorize() private {
        p.taskHash = w.hashTask(t);
        ownerSig = sign(99, p.taskHash);
        delete sigs;
        sigs.push(sign(100, w.hashProposal(p)));
        sigs.push(sign(101, w.hashProposal(p)));
    }

    function go() private {
        w.executeTransfer(t, p, ownerSig, sigs);
    }

    function testTransferAndReplay() public {
        go();
        require(token.balanceOf(a) == 20 && w.nonce() == 1 && w.consumed(t.taskId));
        vm.expectRevert(Wallet.Replayed.selector);
        go();
        p.nonce = 1;
        authorize();
        vm.expectRevert(Wallet.Replayed.selector);
        go();
    }

    function testStaleNonceForOtherTask() public {
        go();
        t.taskId = bytes32(uint256(2));
        authorize();
        vm.expectRevert(Wallet.Replayed.selector);
        go();
    }

    function testOneSignature() public {
        sigs.pop();
        vm.expectRevert(Wallet.InvalidQuorum.selector);
        go();
    }

    function testDuplicateSigner() public {
        sigs[1] = sigs[0];
        vm.expectRevert(Wallet.DuplicateSigner.selector);
        go();
    }

    function testUnregisteredSigner() public {
        sigs[1] = sign(200, w.hashProposal(p));
        vm.expectRevert(Wallet.InvalidSigner.selector);
        go();
    }

    function testAlteredRecipient() public {
        p.recipient = b;
        vm.expectRevert();
        go();
    }

    function testOwnerForgery() public {
        ownerSig = sign(102, p.taskHash);
        vm.expectRevert(Wallet.InvalidOwner.selector);
        go();
    }

    function testExpired() public {
        vm.warp(t.deadline);
        vm.expectRevert(Wallet.Expired.selector);
        go();
    }

    function testMismatchedTask() public {
        p.taskHash = bytes32(0);
        vm.expectRevert(Wallet.WrongTask.selector);
        go();
    }

    function testTokenDenied() public {
        p.token = address(123);
        authorize();
        vm.expectRevert(Wallet.TokenDenied.selector);
        go();
    }

    function testRecipientDenied() public {
        p.recipient = address(123);
        authorize();
        vm.expectRevert(Wallet.RecipientDenied.selector);
        go();
    }

    function testPolicyInvalidation() public {
        vm.prank(admin);
        w.setSpendingLimits(90, 100);
        vm.expectRevert(Wallet.StalePolicy.selector);
        go();
    }

    function testPause() public {
        vm.prank(admin);
        w.setPaused(true);
        vm.expectRevert(Wallet.Paused.selector);
        go();
    }

    function testUnauthorizedAdmin() public {
        vm.expectRevert();
        w.setPaused(true);
    }

    function testDailySpend() public {
        vm.prank(admin);
        w.setSpendingLimits(100, 30);
        t.policyVersion = 2;
        authorize();
        go();
        p.nonce++;
        t.taskId = bytes32(uint256(2));
        authorize();
        vm.expectRevert(Wallet.LimitExceeded.selector);
        go();
        require(!w.consumed(t.taskId) && w.nonce() == 1);
    }

    function testTwoApproversCanViolateTaskWithinWalletPolicy() public {
        p.recipient = b;
        p.amount = 50;
        authorize();
        go();
        require(token.balanceOf(b) == 50);
    }

    function testFuzzWalletCap(uint96 value) public {
        p.amount = uint256(value) + 101;
        authorize();
        vm.expectRevert(Wallet.LimitExceeded.selector);
        go();
        require(w.nonce() == 0 && !w.consumed(t.taskId));
    }

    function testFuzzPostSignatureChange(uint96 value) public {
        if (value == 20) return;
        p.amount = value;
        vm.expectRevert();
        go();
    }
}
