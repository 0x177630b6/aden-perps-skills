#!/usr/bin/env python3
"""
ADEN Account Setup — Generates a wallet, registers on Orderly Network,
creates ed25519 API keys, and writes config.ini.

Run once: ./setup_account.py [--testnet] [--mainnet]
"""

import os
import sys
import math
from datetime import datetime, timezone
from configparser import ConfigParser

VENV_SITE = os.path.join(os.path.dirname(__file__), ".venv", "lib", "python3.12", "site-packages")
if os.path.isdir(VENV_SITE):
    sys.path.insert(0, VENV_SITE)

import base58
import base64
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from eth_account import Account as EthAccount
from orderly_evm_connector.rest import Rest as Client

BROKER_ID = "aden"
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.ini")

# Arbitrum One (mainnet) and Arbitrum Sepolia (testnet)
CHAIN_ID_MAINNET = 42161
CHAIN_ID_TESTNET = 421614


def generate_ed25519_keypair():
    """Generate an ed25519 keypair, return (private_key_obj, orderly_key_str, orderly_secret_str)."""
    private_key = Ed25519PrivateKey.generate()
    pub_bytes = private_key.public_key().public_bytes_raw()
    priv_bytes = private_key.private_bytes_raw()

    orderly_key = "ed25519:" + base58.b58encode(pub_bytes).decode()
    orderly_secret = "ed25519:" + base58.b58encode(priv_bytes + pub_bytes).decode()

    return private_key, orderly_key, orderly_secret


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Set up ADEN/Orderly trading account")
    parser.add_argument("--testnet", action="store_true", default=True, help="Use testnet (default)")
    parser.add_argument("--mainnet", action="store_true", help="Use mainnet")
    args = parser.parse_args()

    use_testnet = not args.mainnet
    chain_id = CHAIN_ID_TESTNET if use_testnet else CHAIN_ID_MAINNET
    network = "TESTNET" if use_testnet else "MAINNET"

    if os.path.exists(CONFIG_PATH):
        print(f"config.ini already exists at {CONFIG_PATH}")
        confirm = input("Overwrite? [y/N]: ").strip().lower()
        if confirm != "y":
            print("Aborted.")
            return

    print(f"\n=== ADEN Account Setup ({network}) ===\n")

    # Step 1: Generate EVM wallet
    print("[1/4] Generating EVM wallet...")
    eth_account = EthAccount.create()
    wallet_address = eth_account.address
    wallet_private_key = eth_account.key.hex()
    # Strip 0x prefix for the connector
    wallet_secret = wallet_private_key[2:] if wallet_private_key.startswith("0x") else wallet_private_key
    print(f"  Wallet address: {wallet_address}")

    # Step 2: Generate ed25519 keypair for Orderly API
    print("[2/4] Generating ed25519 API keypair...")
    _, orderly_key, orderly_secret = generate_ed25519_keypair()
    print(f"  Orderly key: {orderly_key}")

    # Step 3: Register account on Orderly via ADEN broker
    print("[3/4] Registering account on Orderly Network...")
    client = Client(
        orderly_key=orderly_key,
        orderly_secret=orderly_secret,
        wallet_secret=wallet_secret,
        orderly_testnet=use_testnet,
        timeout=30,
    )

    # Get registration nonce
    nonce_resp = client.get_registration_nonce()
    reg_nonce = nonce_resp.get("data", {}).get("registration_nonce")
    if not reg_nonce:
        print(f"  ERROR: Failed to get registration nonce: {nonce_resp}")
        return
    print(f"  Registration nonce: {reg_nonce}")

    # Register the account (nonce must be int for uint256 EIP-712 encoding)
    try:
        reg_resp = client.register_account(
            brokerId=BROKER_ID,
            chainId=chain_id,
            registrationNonce=int(reg_nonce),
            userAddress=wallet_address,
        )
        print(f"  Registration response: {reg_resp}")
    except Exception as e:
        print(f"  ERROR during registration: {e}")
        return

    orderly_account_id = reg_resp.get("data", {}).get("account_id")
    if not orderly_account_id:
        print(f"  ERROR: No account_id in response: {reg_resp}")
        return
    print(f"  Account ID: {orderly_account_id}")

    # Step 4: Add the orderly key to the account
    print("[4/4] Adding Orderly API key to account...")
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    expiration = now_ms + (1000 * 60 * 60 * 24 * 365)  # 1 year

    try:
        key_resp = client.add_orderly_key(
            brokerId=BROKER_ID,
            chainId=chain_id,
            orderlyKey=orderly_key,
            scope="read,trading",
            timestamp=now_ms,
            expiration=expiration,
            userAddress=wallet_address,
        )
        print(f"  Add key response: {key_resp}")
    except Exception as e:
        print(f"  ERROR adding orderly key: {e}")
        return

    if not key_resp.get("success"):
        print(f"  ERROR: Key registration failed: {key_resp}")
        return

    # Write config.ini
    print("\nWriting config.ini...")
    config = ConfigParser()
    config["keys"] = {
        "orderly_key": orderly_key,
        "orderly_secret": orderly_secret,
        "orderly_account_id": orderly_account_id,
        "orderly_testnet": str(use_testnet),
        "wallet_secret": wallet_secret,
        "wss_id": "aden-trading-bot",
    }

    with open(CONFIG_PATH, "w") as f:
        config.write(f)

    print(f"\n=== Setup Complete ===")
    print(f"  Network:    {network}")
    print(f"  Wallet:     {wallet_address}")
    print(f"  Account ID: {orderly_account_id}")
    print(f"  API Key:    {orderly_key}")
    print(f"  Config:     {CONFIG_PATH}")
    print(f"\n  IMPORTANT: Save your wallet address and private key!")
    print(f"  Wallet private key: {wallet_private_key}")
    print(f"\n  You can now use: python trade.py markets")
    if use_testnet:
        print(f"\n  To get testnet USDC, deposit via the ADEN testnet faucet")
        print(f"  or use: python -c \"from orderly_evm_connector.rest import Rest; c = Rest(orderly_key='{orderly_key}', orderly_secret='{orderly_secret}', orderly_account_id='{orderly_account_id}', orderly_testnet=True); print(c.get_faucet_usdc())\"")


if __name__ == "__main__":
    main()
