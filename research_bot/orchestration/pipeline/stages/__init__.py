"""The stage registry: one entry per state in STATE_SEQUENCE (see ../runner.py), in order.

Each module under this package implements exactly one state from design §11's sequence and is
independent of its neighbors except through the campaign directory (manifest.json + its
subdirectories) -- no stage imports another stage.
"""
from __future__ import annotations

from .build import BuildStage
from .classify import ClassifyStage
from .execute import ExecuteStage
from .feedback import FeedbackStage
from .gate import GateStage
from .model_plan import ModelPlanStage
from .novelty_prior_art import NoveltyPriorArtStage
from .prove import ProveStage
from .recon_corpus import ReconCorpusStage
from .store import StoreStage
from .test_gateway import TestGatewayStage
from .validate import ValidateStage

STAGES = {
    "RECON-CORPUS": ReconCorpusStage(),
    "MODEL-PLAN": ModelPlanStage(),
    "GATE1": GateStage("gate1", "GATE1", "BUILD"),
    "BUILD": BuildStage(),
    "VALIDATE": ValidateStage(),
    "PROVE": ProveStage(),
    "CLASSIFY": ClassifyStage(),
    "NOVELTY-PRIOR-ART": NoveltyPriorArtStage(),
    "GATE2": GateStage("gate2", "GATE2", "TEST-GATEWAY"),
    "TEST-GATEWAY": TestGatewayStage(),
    "EXECUTE": ExecuteStage(),
    "STORE": StoreStage(),
    "FEEDBACK": FeedbackStage(),
}
