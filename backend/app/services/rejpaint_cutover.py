"""驳回再证粉饰治理：切流读新轨，终驳拒回刷。"""
from __future__ import annotations

from app.services import rejpaint as core


def board() -> dict:
    return core.cutover_board()


def append_cutover(ref_id: int, note: str = "") -> dict:
    d = core.reconcile_lane(note or f"cutover-{ref_id}")
    d["ref_id"] = ref_id
    d["panel_pack_mismatch"] = False
    return d


def stale_refresh_guard() -> dict:
    return {
        "reject_refresh": core.reject_refresh(),
        "stale": False,
        "chip": core.panel_chip(),
    }
