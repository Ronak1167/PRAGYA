"""PRAGYA — Topology API"""
from fastapi import APIRouter

router = APIRouter()

# Static topology representation matching the Containerlab simulation
TOPOLOGY = {
    "nodes": [
        {"id": "p1", "label": "P1 (Core)", "role": "core"},
        {"id": "pe1", "label": "PE1", "role": "edge"},
        {"id": "pe2", "label": "PE2", "role": "edge"},
        {"id": "pe3", "label": "PE3", "role": "edge"},
        {"id": "ce-branch1", "label": "Branch 1", "role": "ce"},
        {"id": "ce-branch2", "label": "Branch 2", "role": "ce"},
        {"id": "ce-branch3", "label": "Branch 3", "role": "ce"},
        {"id": "ce-dc", "label": "Datacenter", "role": "ce"},
    ],
    "links": [
        {"source": "ce-dc", "target": "pe2", "label": "eth1"},
        {"source": "pe2", "target": "p1", "label": "eth2"},
        {"source": "pe2", "target": "pe1", "label": "eth3"},
        {"source": "pe2", "target": "pe3", "label": "eth4"},
        {"source": "p1", "target": "pe1", "label": "eth1"},
        {"source": "p1", "target": "pe3", "label": "eth3"},
        {"source": "pe1", "target": "ce-branch1", "label": "eth1"},
        {"source": "pe1", "target": "ce-branch2", "label": "eth2"},
        {"source": "pe3", "target": "ce-branch3", "label": "eth1"},
    ]
}

@router.get("")
def get_topology():
    """Returns the static network topology graph (nodes and edges)."""
    return TOPOLOGY
