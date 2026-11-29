"""驳回再证粉饰治理：双写镜像与活轨同拍，影子归档单列计数。"""
from __future__ import annotations

from app.services import rejpaint as core


def dual_board() -> dict:
    return core.dual_board()


def apply_dualwrite(note: str = "") -> dict:
    return core.apply_dualwrite(note)


def mirror_live_flag(live: str = "") -> dict:
    return core.mirror_live_flag(live)
