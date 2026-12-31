import base64
import hashlib
import struct

import click
import pytest
from solders.keypair import Keypair

from txline.cli import book


def test_signed_free_quote(monkeypatch):
    admin = Keypair()
    monkeypatch.setattr(book, "ADMIN", admin.pubkey())
    user = Keypair().pubkey()
    data = bytes(user) + struct.pack("<IIqq", 99, 0, 123, 60)
    sig = admin.sign_message(hashlib.sha256(data).digest())
    quote = dict(payload=dict(user=str(user), fixtureId=99, price=0, ts=123, validity=60),
                 signature=base64.b64encode(bytes(sig)))
    ticket = Keypair().pubkey()
    verify, ix = book.instructions(user, 99, ticket, quote)
    assert verify.data[112:] == hashlib.sha256(data).digest()
    assert ix.data[8:] == data
    assert ix.accounts[1].pubkey == ticket
    for field, value in (("price", 10), ("fixtureId", 98), ("user", str(ticket)), ("ts", 999)):
        with pytest.raises(click.ClickException):
            book.instructions(user, 99, ticket, dict(quote, payload={**quote["payload"], field: value}))


def test_already_booked_skips_quote(monkeypatch):
    monkeypatch.setattr(book, "rpc", lambda *args: {"value": {"lamports": 1}})
    book.book(None, None, Keypair(), 99, True)


def test_devnet_isolation(monkeypatch):
    import subprocess
    import sys

    monkeypatch.setenv("TXLINE_NETWORK", "devnet")
    subprocess.run([sys.executable, "-c", """
from txline.cli.book import main, SOLANA_RPC, BASE_URL, PROGRAM_ID
from txline.ingest import DEFAULT_DATABASE, DEFAULT_CREDS
from txline.streams.odds import STREAM_URL
from txline.streams.scores import STREAM_URL as scores
from txline.rest.fixtures import FIXTURES_URL
from txline.rest.odds import ODDS_HISTORY_URL
assert BASE_URL == 'https://txline-dev.txodds.com'
assert SOLANA_RPC == 'https://api.devnet.solana.com'
assert str(PROGRAM_ID).startswith('6pW64g')
assert all(url.startswith(BASE_URL + '/') for url in
           [STREAM_URL, scores, FIXTURES_URL, ODDS_HISTORY_URL])
assert str(DEFAULT_DATABASE) == '.devnet/txline.sqlite3'
assert str(DEFAULT_CREDS) == '.devnet/.txline-credentials.json'
assert next(p.default for p in main.params if p.name == 'wallet') == '.devnet/wallet.json'
"""], check=True)
