// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
}

/// @title Sample Vault
contract Vault {
    mapping(address => uint256) public balances;
    IERC20 public immutable token;

    constructor(IERC20 token_) {
        token = token_;
    }

    /// @notice Adds value to the sender balance.
    function deposit(uint256 amount) external payable {
        require(amount > 0, "zero");
        if (msg.value > 0) {
            balances[msg.sender] += msg.value;
        } else {
            balances[msg.sender] += amount;
        }
    }

    function distribute(address[] calldata users, uint256 amount) external {
        for (uint256 i = 0; i < users.length; i++) {
            require(token.transfer(users[i], amount), "transfer");
        }
    }
}
