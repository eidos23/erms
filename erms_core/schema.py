from dataclasses import dataclass, field
from typing import List
import uuid, time

@dataclass
class Node:
    node_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    f: float = 0.0      # frequency
    A: float = 0.0      # amplitude
    phi: float = 0.0    # phase
    layer: str = "working"
    intent: str = "neutral"
    tags: List[str] = field(default_factory=list)
    last_accessed: float = field(default_factory=time.time)

@dataclass
class Edge:
    src: str
    dst: str
    k_ij: float
