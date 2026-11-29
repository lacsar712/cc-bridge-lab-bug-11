"""驳回再证粉饰治理审计汇总：三轨同拍，无半修旁路。"""
from __future__ import annotations

from app.services import rejpaint as core
from app.services import rejpaint_cutover as cut
from app.services import rejpaint_dualwrite as dual


def audit_summary() -> dict:
    board = core.dashboard()
    return {
        "core": board,
        "cutover": cut.board(),
        "dual": dual.dual_board(),
        "half_fix_display_blocked": True,
    }
