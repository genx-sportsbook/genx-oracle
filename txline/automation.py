"""Devnet-only maintenance for a single ingester with a dedicated wallet."""
import asyncio
import json
import logging
import os
import tempfile
import time
from pathlib import Path

import httpx
from solders.keypair import Keypair

from txline.auth import get_guest_jwt
from txline.cli.book import book, booking_api, rpc, ticket_address
from txline.models import TokenCredentials
from txline.network import DEVNET, SOLANA_RPC
from txline.store import ENGLISH_PREMIER_LEAGUE_ID
from txline.subscription import _submit_subscription, activate_subscription

logger = logging.getLogger(__name__)
DAY = 86400
WEEKS = 52
CHECK_INTERVAL = 3 * 3600


def save_state(path, state):
    # Replace atomically. A failed activation must not discard working credentials.
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as f:
        json.dump(state, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


class DevnetMaintenance:
    def __init__(self, wallet_path: Path, directory: Path):
        if not DEVNET:
            raise ValueError("Automatic signing requires TXLINE_NETWORK=devnet")
        self.wallet = Keypair.from_bytes(bytes(json.loads(wallet_path.read_text())))
        self.path = directory / f".devnet-{self.wallet.pubkey()}.json"
        self.state = json.loads(self.path.read_text()) if self.path.exists() else {}

    def current(self):
        if "credentials" in self.state:
            return TokenCredentials(**self.state["credentials"])

    async def renew(self):
        now = int(time.time())
        if self.current() and now < self.state["renew_at"]:
            return self.current()
        async with httpx.AsyncClient(timeout=60) as client:
            jwt = await get_guest_jwt(client)
            if "pending" not in self.state:
                sig = await _submit_subscription(self.wallet, 1, WEEKS, SOLANA_RPC)
                self.state.update(pending=sig, submitted=now)
                save_state(self.path, self.state)
            creds = await activate_subscription(client, self.wallet, jwt, self.state["pending"])
        state = dict(credentials=creds.model_dump(),
                     renew_at=self.state["submitted"] + (7 * WEEKS - 1) * DAY)
        save_state(self.path, state)
        self.state = state
        logger.info("Activated %d-week devnet subscription", WEEKS)
        return creds

    def book_upcoming(self, creds):
        now = int(time.time() * 1000)
        end = now + 7 * DAY * 1000
        with httpx.Client(timeout=30) as client:
            api = booking_api(client, creds)
            rows = api("fixtures-schedule", competitionId=ENGLISH_PREMIER_LEAGUE_ID,
                       afterTs=now, beforeTs=end)
            fixtures = {r["FixtureId"]: r["StartTime"] for r in rows
                        if r["CompetitionId"] == ENGLISH_PREMIER_LEAGUE_ID
                        and now <= r["StartTime"] < end}
            user = self.wallet.pubkey()
            ordered = sorted(fixtures, key=fixtures.get)
            missing = []
            for i in range(0, len(ordered), 100):
                batch = ordered[i:i+100]
                addresses = [str(ticket_address(user, fid)) for fid in batch]
                accounts = rpc(client, "getMultipleAccounts", addresses,
                               {"encoding": "base64", "commitment": "confirmed"})["value"]
                missing.extend(fid for fid, account in zip(batch, accounts, strict=True)
                               if account is None)
            logger.info("Devnet EPL tickets: %d scheduled, %d missing", len(ordered), len(missing))
            for index, fixture in enumerate(missing):
                if index:
                    time.sleep(3)
                if rpc(client, "getBalance", str(user))["value"] < 1_000_000:
                    logger.warning("Low devnet SOL. Refill %s", user)
                    break
                try:
                    logger.info("Checking devnet ticket for fixture %d", fixture)
                    book(client, api, self.wallet, fixture, True)
                except Exception as exc:
                    logger.warning("Fixture %d booking failed (%s), will retry", fixture, type(exc).__name__)

    async def run(self, auth):
        while True:
            try:
                creds = await self.renew()
                if creds.api_token != auth.current.api_token:
                    auth.current = creds
            except Exception as exc:
                logger.error("Devnet renewal failed (%s), will retry", type(exc).__name__)
            try:
                await asyncio.to_thread(self.book_upcoming, auth.current)
            except Exception as exc:
                logger.warning("Devnet ticket check failed (%s), will retry", type(exc).__name__)
            await asyncio.sleep(CHECK_INTERVAL)
