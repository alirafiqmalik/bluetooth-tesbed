import pytest

from bth.scenarios.defaults import build_default_testbed


@pytest.fixture
async def testbed(tmp_path):
    tb = await build_default_testbed(work_dir=tmp_path)
    yield tb
    await tb.shutdown()
