import shutil
from pathlib import Path

import pytest
from mcp import Client

from contract_diff.server import home, mcp

EXAMPLES = Path(__file__).parent.parent / "examples"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(tmp_path):
    shutil.copytree(EXAMPLES, tmp_path / "lease")
    (tmp_path / "secret.key").write_text("x")
    home[0] = tmp_path
    async with Client(mcp) as c:
        yield c


async def ask(client, tool, **given):
    said = await client.call_tool(tool, given)
    return said.content[0].text if said.is_error else said.structured_content


PAIR = {"old": "lease/lease_v1.txt", "new": "lease/lease_v2.txt"}


@pytest.mark.anyio
async def test_the_important_changes_come_first_with_both_texts(client):
    said = await ask(client, "compare_contracts", **PAIR, at_least="high")
    assert said["changes"] and {c["severity"] for c in said["changes"]} == {"high"}
    assert sum(said["counts"].values()) >= len(said["changes"])
    changed = next(c for c in said["changes"] if c["kind"] == "modified")
    assert changed["before"] != changed["after"] and changed["notes"]


@pytest.mark.anyio
async def test_reads_one_clause_and_lists_them_when_it_is_not_clear(client):
    first = (await ask(client, "compare_contracts", **PAIR))["changes"][0]["clause"].split()[0]
    said = await ask(client, "read_clause", contract=PAIR["new"], clause=first)
    assert said["text"] and said["clause"].startswith(first)
    assert "These are the options" in await ask(client, "read_clause", contract=PAIR["new"], clause="zzz")


@pytest.mark.anyio
async def test_only_contracts_of_its_folder(client):
    assert (await ask(client, "list_contracts"))["result"] == ["lease/lease_v1.txt", "lease/lease_v2.txt"]
    for name, why in (("../../etc/passwd.txt", "outside"), ("secret.key", "is not a contract"), ("no.txt", "read")):
        assert why in await ask(client, "read_clause", contract=name, clause="1")


@pytest.mark.anyio
async def test_the_report_never_replaces_a_file(client, tmp_path):
    names = [(await ask(client, "write_report", **PAIR))["result"] for _ in range(2)]
    assert names == ["lease/lease_v2-cambios.html", "lease/lease_v2-cambios-2.html"]
    assert "Cláusula" in (tmp_path / names[0]).read_text("utf-8")
