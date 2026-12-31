"""Select a complete TxLINE network before starting a process."""
import os
from pathlib import Path

NETWORK = os.environ.get("TXLINE_NETWORK", "mainnet")
if NETWORK not in ("mainnet", "devnet"):
    raise ValueError("TXLINE_NETWORK must be mainnet or devnet")
DEVNET = NETWORK == "devnet"
DATA_DIR = Path(".devnet") if DEVNET else Path(".")
CREDENTIALS = DATA_DIR / ".txline-credentials.json"
BASE_URL = "https://txline-dev.txodds.com" if DEVNET else "https://txline.txodds.com"
SOLANA_RPC = "https://api.devnet.solana.com" if DEVNET else "https://api.mainnet-beta.solana.com"
PROGRAM = ("6pW64gN1s2uqjHkn1unFeEjAwJkPGHoppGvS715wyP2J" if DEVNET else
           "9ExbZjAapQww1vfcisDmrngPinHTEfpjYRWMunJgcKaA")
MINT = ("4Zao8ocPhmMgq7PdsYWyxvqySMGx7xb9cMftPMkEokRG" if DEVNET else
        "Zhw9TVKp68a1QrftncMSd6ELXKDtpVMNuMGr1jNwdeL")
ADMIN_KEY = ("Ah5xwzHxRYBBV3BWHDCHdfzQJfBehzGQcc7A9QX1DLUB" if DEVNET else
             "54Wot8oX53yKTtfoJwMc8RHrsqL1p6WC71devAoB1GGT")
