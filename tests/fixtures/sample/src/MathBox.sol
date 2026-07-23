// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

library MathBox {
    function sum(uint256[] memory values) internal pure returns (uint256 total) {
        for (uint256 i = 0; i < values.length; i++) {
            unchecked { total += values[i]; }
        }
    }
}
