"""Preview or submit one zero-TxL TxLINE fixture booking."""
from txline.network import ADMIN_KEY, CREDENTIALS, DATA_DIR, NETWORK
import base64
import hashlib
import json
import struct
import time
from pathlib import Path

import click
import httpx
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import Message
from solders.hash import Hash
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import Transaction

from txline.auth import BASE_URL, load_credentials
from txline.subscription import (
    ASSOCIATED_TOKEN_PROGRAM_ID, PROGRAM_ID, SOLANA_RPC, SYSTEM_PROGRAM_ID,
    TOKEN_2022_PROGRAM_ID, TXL_MINT, _derive_ata,
)

ADMIN = Pubkey.from_string(ADMIN_KEY)
VERIFY = Pubkey.from_string("Ed25519SigVerify111111111111111111111111111")
SYSVAR = Pubkey.from_string("Sysvar1nstructions1111111111111111111111111")


def rpc(client, method, *params):
    for delay in (5, 15, 0):
        response = client.post(SOLANA_RPC, json=dict(jsonrpc="2.0", id=1, method=method, params=params))
        if response.status_code != 429 or not delay or method == "sendTransaction":
            break
        time.sleep(delay)
    response.raise_for_status()
    body = response.json()
    if "error" in body:
        raise click.ClickException(str(body["error"]))
    return body["result"]


def instructions(user, fixture, ticket, quote):
    p = quote["payload"]
    if p["user"] != str(user) or p["fixtureId"] != fixture or p["price"] != 0:
        raise click.ClickException("Expected a zero-price quote for this wallet and fixture")
    signature = Signature.from_bytes(base64.b64decode(quote["signature"], validate=True))
    payload = bytes(user) + struct.pack("<IIqq", fixture, 0, int(p["ts"]), int(p["validity"]))
    digest = hashlib.sha256(payload).digest()
    if not signature.verify(ADMIN, digest):
        raise click.ClickException("Invalid TxLINE quote signature")
    # Offsets into this instruction for signature, public key and message.
    offsets = struct.pack("<BB7H", 1, 0, 48, 65535, 16, 65535, 112, 32, 65535)
    verify = Instruction(VERIFY, offsets + bytes(ADMIN) + bytes(signature) + digest, [])
    treasury = Pubkey.find_program_address([b"token_treasury_v2"], PROGRAM_ID)[0]
    keys = [user, ticket, TXL_MINT, _derive_ata(user, TXL_MINT), _derive_ata(treasury, TXL_MINT),
            treasury, SYSVAR, TOKEN_2022_PROGRAM_ID, SYSTEM_PROGRAM_ID, ASSOCIATED_TOKEN_PROGRAM_ID]
    accounts = [AccountMeta(key, i == 0, i in (0, 1, 3, 4)) for i, key in enumerate(keys)]
    tag = hashlib.sha256(b"global:book_fixture").digest()[:8]
    return [verify, Instruction(PROGRAM_ID, tag + payload, accounts)]


def ticket_address(user, fixture):
    return Pubkey.find_program_address(
        [b"fixture_ticket", bytes(user), struct.pack("<I", fixture)], PROGRAM_ID
    )[0]


def book(client, api, wallet, fixture, submit):
    user = wallet.pubkey()
    ticket = ticket_address(user, fixture)
    if rpc(client, "getAccountInfo", str(ticket), {"encoding": "base64"})["value"]:
        click.echo("Already booked")
        return
    quote = api("quotes/book-fixture", fixtureId=fixture, pubkey=str(user))
    ops = instructions(user, fixture, ticket, quote)
    block = rpc(client, "getLatestBlockhash", {"commitment": "confirmed"})["value"]
    recent = Hash.from_string(block["blockhash"])
    tx = Transaction.new_unsigned(Message.new_with_blockhash(ops, user, recent))
    options = dict(encoding="base64", commitment="confirmed")
    simulation = rpc(client, "simulateTransaction", base64.b64encode(bytes(tx)).decode(),
                     dict(options, replaceRecentBlockhash=True, accounts=dict(encoding="base64", addresses=[str(user)])))["value"]
    if simulation["err"]:
        raise click.ClickException(str(simulation["err"]) + str(simulation["logs"][-6:]))
    balance = rpc(client, "getBalance", str(user), {"commitment": "confirmed"})["value"]
    cost = balance - simulation["accounts"][0]["lamports"]
    click.echo(f"0 TxL. Estimated SOL debit including rent and fee: {cost} lamports")
    if not submit:
        return
    if not 0 < cost <= 500_000:
        raise click.ClickException("Estimated debit outside the 500,000 lamport booking limit")
    tx.sign([wallet], recent)
    sig = rpc(client, "sendTransaction", base64.b64encode(bytes(tx)).decode(),
              dict(encoding="base64", preflightCommitment="confirmed"))
    click.echo(sig)
    for _ in range(30):
        status = rpc(client, "getSignatureStatuses", [sig])["value"][0]
        if status and status["err"]:
            raise click.ClickException(str(status["err"]))
        if status and status["confirmationStatus"] in ("confirmed", "finalized"):
            click.echo("Booking confirmed")
            return
        time.sleep(2)
    raise click.ClickException("Confirmation pending. Check the signature before retrying.")


def booking_api(client, creds):
    headers = {"Authorization": f"Bearer {creds.jwt}", "X-Api-Token": creds.api_token}

    def api(route, **params):
        url = f"{BASE_URL}/api/{route}"
        response = client.get(url, headers=headers, params=params)
        if response.status_code == 401:
            guest = client.post(f"{BASE_URL}/auth/guest/start")
            guest.raise_for_status()
            headers["Authorization"] = "Bearer " + guest.json()["token"]
            response = client.get(url, headers=headers, params=params)
        response.raise_for_status()
        return response.json()

    return api


@click.command()
@click.argument("fixture", type=click.IntRange(1, 2**32-1), required=False)
@click.option("--submit", is_flag=True, help=f"Spend SOL to book this fixture on {NETWORK}.")
@click.option("--wallet", type=click.Path(path_type=Path), default=str(DATA_DIR / "wallet.json"))
@click.option("--credentials", type=click.Path(path_type=Path), default=str(CREDENTIALS))
def main(fixture, submit, wallet, credentials):
    creds = load_credentials(credentials)
    if not creds:
        raise click.ClickException("Missing credentials")
    with httpx.Client(timeout=15) as client:
        api = booking_api(client, creds)
        if fixture:
            book(client, api, Keypair.from_bytes(bytes(json.loads(wallet.read_text()))), fixture, submit)
        else:
            now = int(time.time()*1000)
            for row in api("fixtures-schedule", afterTs=now, beforeTs=now+604800000):
                if row["CompetitionId"] in (8, 500001):
                    click.echo(" ".join(str(row[k]) for k in (
                        "FixtureId", "StartTime", "Competition", "Participant1", "Participant2")))


if __name__ == "__main__":
    main()
