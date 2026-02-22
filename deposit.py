#!/usr/bin/env python3
"""
ADEN Deposit/Withdraw — On-chain USDC operations for Orderly Network.

Usage:
    ./deposit.py balance                           — Show wallet ETH & USDC balance
    ./deposit.py deposit <amount>                  — Deposit USDC into Orderly Network
    ./deposit.py withdraw <amount>                 — Withdraw USDC from Orderly to wallet
    ./deposit.py status                            — Show Orderly account USDC balance
"""

import argparse
import os
import sys
from configparser import ConfigParser

VENV_SITE = os.path.join(os.path.dirname(__file__), ".venv", "lib", "python3.12", "site-packages")
if os.path.isdir(VENV_SITE):
    sys.path.insert(0, VENV_SITE)

from web3 import Web3
from eth_abi import encode
from orderly_evm_connector.rest import Rest as Client

# ── Constants ──

ARBITRUM_RPC = "https://arb1.arbitrum.io/rpc"
ARBITRUM_SEPOLIA_RPC = "https://sepolia-rollup.arbitrum.io/rpc"

# Vault contract (same address on all chains)
VAULT_MAINNET = "0x816f722424B49Cf1275cc86DA9840Fbd5a6167e9"
VAULT_TESTNET = "0x0EaC556c0C2321BA25b9DC01e4e3c95c62a0F150"

# Native USDC on Arbitrum One
USDC_MAINNET = "0xaf88d065e77c8cC2239327C5EDb3A432268e5831"
USDC_TESTNET = "0x75faf114eafb1BDbe2F0316DF893fd58CE46AA4d"

CHAIN_ID_MAINNET = 42161
CHAIN_ID_TESTNET = 421614

BROKER_ID = "aden"
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.ini")

# ── ABIs ──

ERC20_ABI = [
    {"type": "function", "name": "approve", "inputs": [{"name": "spender", "type": "address"}, {"name": "amount", "type": "uint256"}], "outputs": [{"name": "", "type": "bool"}], "stateMutability": "nonpayable"},
    {"type": "function", "name": "balanceOf", "inputs": [{"name": "account", "type": "address"}], "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "view"},
    {"type": "function", "name": "decimals", "inputs": [], "outputs": [{"name": "", "type": "uint8"}], "stateMutability": "view"},
    {"type": "function", "name": "allowance", "inputs": [{"name": "owner", "type": "address"}, {"name": "spender", "type": "address"}], "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "view"},
]

VAULT_ABI = [
    {"type": "function", "name": "deposit", "inputs": [{"name": "data", "type": "tuple", "components": [{"name": "accountId", "type": "bytes32"}, {"name": "brokerHash", "type": "bytes32"}, {"name": "tokenHash", "type": "bytes32"}, {"name": "tokenAmount", "type": "uint128"}]}], "outputs": [], "stateMutability": "payable"},
    {"type": "function", "name": "getDepositFee", "inputs": [{"name": "receiver", "type": "address"}, {"name": "data", "type": "tuple", "components": [{"name": "accountId", "type": "bytes32"}, {"name": "brokerHash", "type": "bytes32"}, {"name": "tokenHash", "type": "bytes32"}, {"name": "tokenAmount", "type": "uint128"}]}], "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "view"},
]


def load_config():
    if not os.path.exists(CONFIG_PATH):
        print("ERROR: config.ini not found. Run setup_account.py first.")
        sys.exit(1)
    cfg = ConfigParser()
    cfg.read(CONFIG_PATH)
    return cfg["keys"]


def get_network_config(cfg):
    is_testnet = cfg.getboolean("orderly_testnet", fallback=True)
    if is_testnet:
        return {
            "rpc": ARBITRUM_SEPOLIA_RPC,
            "vault": VAULT_TESTNET,
            "usdc": USDC_TESTNET,
            "chain_id": CHAIN_ID_TESTNET,
            "network": "TESTNET",
        }
    return {
        "rpc": ARBITRUM_RPC,
        "vault": VAULT_MAINNET,
        "usdc": USDC_MAINNET,
        "chain_id": CHAIN_ID_MAINNET,
        "network": "MAINNET",
    }


def get_wallet_address(private_key_hex):
    from eth_account import Account
    acct = Account.from_key("0x" + private_key_hex if not private_key_hex.startswith("0x") else private_key_hex)
    return acct.address


def compute_account_id(wallet_address):
    """Compute Orderly account ID: keccak256(abi.encode(address, keccak256(brokerId)))"""
    broker_hash = Web3.solidity_keccak(["string"], [BROKER_ID])
    return Web3.keccak(encode(["address", "bytes32"], [Web3.to_checksum_address(wallet_address), broker_hash]))


def cmd_balance(args):
    cfg = load_config()
    net = get_network_config(cfg)
    wallet = get_wallet_address(cfg["wallet_secret"])

    w3 = Web3(Web3.HTTPProvider(net["rpc"]))
    usdc = w3.eth.contract(address=Web3.to_checksum_address(net["usdc"]), abi=ERC20_ABI)

    eth_bal = w3.eth.get_balance(Web3.to_checksum_address(wallet))
    usdc_bal = usdc.functions.balanceOf(Web3.to_checksum_address(wallet)).call()
    decimals = usdc.functions.decimals().call()

    print(f"\n  Wallet Balance ({net['network']})")
    print(f"  ─────────────────────────")
    print(f"  Address:  {wallet}")
    print(f"  ETH:      {w3.from_wei(eth_bal, 'ether'):.6f} ETH")
    print(f"  USDC:     {usdc_bal / 10**decimals:.2f} USDC")

    # Also show Orderly balance
    try:
        client = Client(
            orderly_key=cfg["orderly_key"],
            orderly_secret=cfg["orderly_secret"],
            orderly_account_id=cfg["orderly_account_id"],
            orderly_testnet=cfg.getboolean("orderly_testnet", fallback=True),
            timeout=10,
        )
        holdings = client.get_current_holdings(all=False)
        rows = holdings.get("data", {}).get("holding", [])
        usdc_holding = next((h for h in rows if h.get("token") == "USDC"), None)
        orderly_bal = float(usdc_holding["holding"]) if usdc_holding else 0.0
        print(f"\n  Orderly Balance")
        print(f"  ─────────────────────────")
        print(f"  USDC:     {orderly_bal:.2f} USDC (available for trading)")
    except Exception as e:
        print(f"\n  (Could not fetch Orderly balance: {e})")

    print()


def cmd_deposit(args):
    cfg = load_config()
    net = get_network_config(cfg)
    wallet_secret = cfg["wallet_secret"]
    private_key = "0x" + wallet_secret if not wallet_secret.startswith("0x") else wallet_secret
    wallet = get_wallet_address(wallet_secret)

    amount = float(args.amount)
    if amount <= 0:
        print("ERROR: Amount must be positive.")
        sys.exit(1)

    w3 = Web3(Web3.HTTPProvider(net["rpc"]))
    usdc = w3.eth.contract(address=Web3.to_checksum_address(net["usdc"]), abi=ERC20_ABI)
    vault = w3.eth.contract(address=Web3.to_checksum_address(net["vault"]), abi=VAULT_ABI)

    decimals = usdc.functions.decimals().call()
    amount_raw = int(amount * 10**decimals)

    # Check balance
    usdc_bal = usdc.functions.balanceOf(Web3.to_checksum_address(wallet)).call()
    if usdc_bal < amount_raw:
        print(f"ERROR: Insufficient USDC. Have {usdc_bal / 10**decimals:.2f}, need {amount:.2f}")
        sys.exit(1)

    # Compute hashes
    broker_hash = Web3.keccak(text=BROKER_ID)
    token_hash = Web3.keccak(text="USDC")
    account_id = compute_account_id(wallet)

    deposit_data = (account_id, broker_hash, token_hash, amount_raw)

    print(f"\n  Depositing {amount:.2f} USDC into Orderly Network ({net['network']})")
    print(f"  Wallet: {wallet}")
    print(f"  Vault:  {net['vault']}")

    # Step 1: Check allowance and approve if needed
    allowance = usdc.functions.allowance(
        Web3.to_checksum_address(wallet),
        Web3.to_checksum_address(net["vault"])
    ).call()

    if allowance < amount_raw:
        print(f"\n  [1/3] Approving USDC spend...")
        nonce = w3.eth.get_transaction_count(Web3.to_checksum_address(wallet))
        approve_tx = usdc.functions.approve(
            Web3.to_checksum_address(net["vault"]), amount_raw
        ).build_transaction({
            "from": Web3.to_checksum_address(wallet),
            "nonce": nonce,
            "gas": 100000,
            "maxFeePerGas": w3.eth.gas_price * 2,
            "maxPriorityFeePerGas": w3.to_wei(0.1, "gwei"),
            "chainId": net["chain_id"],
        })
        signed = w3.eth.account.sign_transaction(approve_tx, private_key)
        tx_hash = w3.eth.send_raw_transaction(signed.rawTransaction)
        print(f"         Approve tx: {tx_hash.hex()}")
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
        if receipt["status"] != 1:
            print("  ERROR: Approve transaction failed!")
            sys.exit(1)
        print(f"         Approved!")
    else:
        print(f"\n  [1/3] USDC already approved")

    # Step 2: Get deposit fee
    print(f"  [2/3] Getting deposit fee...")
    deposit_fee = vault.functions.getDepositFee(
        Web3.to_checksum_address(wallet), deposit_data
    ).call()
    print(f"         Fee: {w3.from_wei(deposit_fee, 'ether'):.6f} ETH ({deposit_fee} wei)")

    # Step 3: Deposit
    print(f"  [3/3] Depositing {amount:.2f} USDC...")
    nonce = w3.eth.get_transaction_count(Web3.to_checksum_address(wallet))
    deposit_tx = vault.functions.deposit(deposit_data).build_transaction({
        "from": Web3.to_checksum_address(wallet),
        "nonce": nonce,
        "value": deposit_fee,
        "gas": 500000,
        "maxFeePerGas": w3.eth.gas_price * 2,
        "maxPriorityFeePerGas": w3.to_wei(0.1, "gwei"),
        "chainId": net["chain_id"],
    })
    signed = w3.eth.account.sign_transaction(deposit_tx, private_key)
    tx_hash = w3.eth.send_raw_transaction(signed.rawTransaction)
    print(f"         Deposit tx: {tx_hash.hex()}")
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)

    if receipt["status"] == 1:
        print(f"\n  Deposit successful! Block: {receipt['blockNumber']}")
        print(f"  {amount:.2f} USDC is being processed by Orderly Network.")
        print(f"  It may take 1-2 minutes to appear in your trading balance.")
    else:
        print(f"\n  ERROR: Deposit transaction failed!")
        sys.exit(1)

    print()


def cmd_withdraw(args):
    cfg = load_config()
    net = get_network_config(cfg)
    wallet = get_wallet_address(cfg["wallet_secret"])
    amount = float(args.amount)

    if amount <= 0:
        print("ERROR: Amount must be positive.")
        sys.exit(1)

    client = Client(
        orderly_key=cfg["orderly_key"],
        orderly_secret=cfg["orderly_secret"],
        orderly_account_id=cfg["orderly_account_id"],
        wallet_secret=cfg["wallet_secret"],
        orderly_testnet=cfg.getboolean("orderly_testnet", fallback=True),
        timeout=30,
    )

    # Get withdraw nonce
    nonce_resp = client.get_withdraw_nonce()
    withdraw_nonce = nonce_resp.get("data", {}).get("withdraw_nonce")
    if not withdraw_nonce:
        print(f"ERROR: Failed to get withdraw nonce: {nonce_resp}")
        sys.exit(1)

    # Convert amount to integer (Orderly expects raw amount without decimals for USDC)
    # Orderly API uses the token's native unit
    amount_raw = int(amount * 10**6)

    print(f"\n  Withdrawing {amount:.2f} USDC from Orderly Network ({net['network']})")
    print(f"  To wallet: {wallet}")

    try:
        resp = client.withdraw_request(
            brokerId=BROKER_ID,
            chainId=net["chain_id"],
            receiver=wallet,
            token="USDC",
            amount=amount_raw,
            withdrawNonce=int(withdraw_nonce),
            userAddress=wallet,
        )

        if resp.get("success"):
            print(f"\n  Withdrawal request submitted!")
            print(f"  Amount: {amount:.2f} USDC")
            print(f"  Withdrawals typically take 1-24 hours to process.")
        else:
            print(f"\n  ERROR: Withdrawal failed: {resp}")
    except Exception as e:
        print(f"\n  ERROR: {e}")

    print()


def cmd_status(args):
    cfg = load_config()
    net = get_network_config(cfg)

    client = Client(
        orderly_key=cfg["orderly_key"],
        orderly_secret=cfg["orderly_secret"],
        orderly_account_id=cfg["orderly_account_id"],
        orderly_testnet=cfg.getboolean("orderly_testnet", fallback=True),
        timeout=10,
    )

    # Get holdings
    holdings = client.get_current_holdings(all=False)
    rows = holdings.get("data", {}).get("holding", [])

    print(f"\n  Orderly Account Balance ({net['network']})")
    print(f"  ─────────────────────────")
    if rows:
        for h in rows:
            token = h.get("token", "")
            holding = float(h.get("holding", 0))
            frozen = float(h.get("frozen", 0))
            print(f"  {token}: {holding:.4f} (frozen: {frozen:.4f})")
    else:
        print("  No holdings found")

    # Get asset history (recent deposits/withdrawals)
    try:
        history = client.get_asset_history(size=5)
        hist_rows = history.get("data", {}).get("rows", [])
        if hist_rows:
            print(f"\n  Recent Transactions")
            print(f"  ─────────────────────────")
            for h in hist_rows:
                side = h.get("side", "")
                token = h.get("token", "")
                amount = h.get("amount", 0)
                status = h.get("trans_status", "")
                print(f"  {side} {amount} {token} — {status}")
    except Exception:
        pass

    print()


def main():
    parser = argparse.ArgumentParser(
        prog="deposit",
        description="ADEN Deposit/Withdraw — On-chain USDC operations for Orderly Network",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("balance", help="Show wallet ETH & USDC balance + Orderly balance")
    sub.add_parser("status", help="Show Orderly account balance and recent transactions")

    p = sub.add_parser("deposit", help="Deposit USDC into Orderly Network")
    p.add_argument("amount", help="Amount of USDC to deposit")

    p = sub.add_parser("withdraw", help="Withdraw USDC from Orderly to wallet")
    p.add_argument("amount", help="Amount of USDC to withdraw")

    args = parser.parse_args()

    commands = {
        "balance": cmd_balance,
        "deposit": cmd_deposit,
        "withdraw": cmd_withdraw,
        "status": cmd_status,
    }

    try:
        commands[args.command](args)
    except KeyboardInterrupt:
        print("\nAborted.")
    except Exception as e:
        print(f"\nERROR: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
