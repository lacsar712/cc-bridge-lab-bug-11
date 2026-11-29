"""驳回锁定仍可再证粉饰审计汇总。"""
from __future__ import annotations

from app.services import rejpaint as core
from app.services import rejpaint_cutover as cut
from app.services import rejpaint_dualwrite as dual


def audit_summary():
    return {
        "core": core.dashboard(),
        "cutover": cut.board(),
        "dual": dual.dual_board(),
        "half": core.half_fix_display(),
    }
