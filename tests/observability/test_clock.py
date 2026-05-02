import pytest

from bth.observability.clock import Clock, FakeClock, RealClock


def test_real_clock_now_increases():
    c = RealClock()
    a = c.now_ms()
    b = c.now_ms()
    assert b >= a


def test_fake_clock_starts_at_zero():
    c = FakeClock()
    assert c.now_ms() == 0


def test_fake_clock_advance():
    c = FakeClock()
    c.advance(50)
    assert c.now_ms() == 50
    c.advance(25)
    assert c.now_ms() == 75


def test_fake_clock_set_to():
    c = FakeClock()
    c.set_to(1000)
    assert c.now_ms() == 1000


@pytest.mark.asyncio
async def test_fake_clock_sleep_advances_only_when_awaited_count_is_recorded():
    c = FakeClock()
    sleeps: list[int] = []
    c.on_sleep(lambda ms: sleeps.append(ms))
    await c.sleep(100)
    assert sleeps == [100]
    assert c.now_ms() == 100


def test_clock_is_protocol():
    rc: Clock = RealClock()
    fc: Clock = FakeClock()
    assert callable(rc.now_ms)
    assert callable(fc.now_ms)
