from unittest.mock import AsyncMock, Mock

import pytest
from solders.keypair import Keypair

from txline import automation as auto


def test_no_mainnet_wallet_access(monkeypatch, tmp_path):
    monkeypatch.setattr(auto, "DEVNET", False)
    with pytest.raises(ValueError, match="devnet"):
        auto.DevnetMaintenance(tmp_path / "absent", tmp_path)


@pytest.fixture
def manager(monkeypatch, tmp_path):
    monkeypatch.setattr(auto, "DEVNET", True)
    wallet = tmp_path / "wallet.json"
    wallet.write_text(Keypair().to_json())
    return auto.DevnetMaintenance(wallet, tmp_path)


@pytest.mark.asyncio
async def test_renewal_survives_restart_and_activation_error(manager, monkeypatch, tmp_path):
    now = 1_800_000_000
    monkeypatch.setattr(auto.time, "time", lambda: now)
    submit = AsyncMock(side_effect=["sig1", "sig2"])
    first = auto.TokenCredentials(jwt="jwt", api_token="first")
    second = auto.TokenCredentials(jwt="jwt", api_token="second")
    activate = AsyncMock(side_effect=[first, TimeoutError(), second])
    monkeypatch.setattr(auto, "_submit_subscription", submit)
    monkeypatch.setattr(auto, "activate_subscription", activate)
    monkeypatch.setattr(auto, "get_guest_jwt", AsyncMock(return_value="jwt"))
    assert await manager.renew() == first
    assert manager.path.stat().st_mode & 0o077 == 0
    assert manager.state["renew_at"] == now + 363 * auto.DAY
    now += 362 * auto.DAY
    assert await manager.renew() == first
    assert submit.await_count == 1
    now += auto.DAY
    with pytest.raises(TimeoutError):
        await manager.renew()
    restarted = auto.DevnetMaintenance(tmp_path / "wallet.json", tmp_path)
    assert restarted.current() == first
    assert await restarted.renew() == second
    assert submit.await_count == 2
    assert activate.await_args.args[-1] == "sig2"


@pytest.mark.parametrize("balance,expected", [(999999, []), (1000000, [2])])
def test_only_missing_upcoming_epl(manager, monkeypatch, balance, expected):
    now = 1_800_000_000
    monkeypatch.setattr(auto.time, "time", lambda: now)
    rows = [dict(FixtureId=i, StartTime=now*1000+offset, CompetitionId=league)
            for i, offset, league in [(1, 1, 8), (2, 2, 8), (2, 2, 8), (3, -1, 8),
                                      (4, 3, 500001), (5, 8*86400000, 8)]]
    monkeypatch.setattr(auto, "booking_api", Mock(return_value=Mock(return_value=rows)))
    monkeypatch.setattr(auto, "rpc", Mock(side_effect=[
        {"value": [{"owner": "program"}, None]}, {"value": balance},
    ]))
    book = Mock()
    monkeypatch.setattr(auto, "book", book)
    manager.book_upcoming(None)
    assert [call.args[3] for call in book.call_args_list] == expected
    assert all(call.args[4] for call in book.call_args_list)
