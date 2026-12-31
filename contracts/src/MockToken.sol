// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";

/// Whole units keep the signed cap and the dashboard in exactly the same units.
contract MockToken is ERC20 {
    constructor() ERC20("Agentract Lab Credit", "LAB") {
        require(block.chainid == 31337, "Local experiment only");
        _mint(msg.sender, 30_000_000);
    }

    function decimals() public pure override returns (uint8) {
        return 0;
    }
}
