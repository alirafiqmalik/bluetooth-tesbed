from bth.link.attacker_link import AttackerLink
from bth.observability.snapshot import take_snapshot


def test_snapshot_includes_link_state():
    link = AttackerLink()
    link.protection.on_pairing_complete(("A", "B"), authenticated=True)
    link.protection.on_encryption_enabled(("A", "B"))
    snap = take_snapshot(link=link, nodes=[], event_log=None)
    assert "link" in snap
    assert ("A", "B") in snap["link"]["protection"] or ("B", "A") in snap["link"]["protection"]


def test_snapshot_lists_nodes():
    from bth.nodes.node import Node, NodeRole
    nodes = [Node(name="laptop1", address="F0:F0:F0:F0:F0:10", role=NodeRole.CENTRAL)]
    snap = take_snapshot(link=AttackerLink(), nodes=nodes, event_log=None)
    assert snap["nodes"] == [{"name": "laptop1", "role": "central",
                              "address": "F0:F0:F0:F0:F0:10"}]
