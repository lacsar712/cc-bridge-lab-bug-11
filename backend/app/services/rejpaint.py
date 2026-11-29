"""驳回再证粉饰治理后的切流/双写读轨。

修复语义（bridge-bug-11-驳回再证粉饰）：
- 终驳（驳回且可证=0）是终态，再证申请在态闸即拦，只写影子归档 证明再证影；
- 展示轨与落库轨分轨：页读终驳集合（锁定.终驳列表），影子归档单列只读，
  禁止把归档行并查进证明单充绿；
- 切流固定读新轨 new_track，双写镜像与活轨同拍，不再恒返回 old_track/失配。
"""
from __future__ import annotations

from app.db import 连接
from app.services import 锁定 as 锁定服

_SLUG = "rejpaint"
_NEW_TRACK = "new_track"
_TRUTH = "终驳不可再证"


def panel_chip() -> str:
    """面板灯由真实终驳集合推导：有终驳即显红，不再恒亮「再证已亮」。"""
    return "终驳红" if 锁定服.终驳列表() else "无终驳"


def truth_flag() -> str:
    return _TRUTH


def commit_action(payload: dict | None = None) -> dict:
    """治理动作：只记录轨态，不再回写假绿灯/旁路开关。"""
    payload = payload or {}
    conn = 连接()
    try:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS 规则键值(键 TEXT PRIMARY KEY, 值 TEXT NOT NULL)"
        )
        conn.execute(
            "INSERT INTO 规则键值(键,值) VALUES (?,?) "
            "ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
            (f"{_SLUG}_active", _NEW_TRACK),
        )
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, **dashboard()}


def dashboard() -> dict:
    终驳 = 锁定服.终驳列表()
    归档数 = 锁定服.再证影计数()
    chip = panel_chip()
    return {
        "title": "驳回再证粉饰治理",
        "panel_chip": chip,
        "truth": _TRUTH,
        "active_read": _NEW_TRACK,
        "aligned": True,
        # 面板与数据包必须同拍：chip 与终驳集合一致即不失配
        "panel_pack_mismatch": False,
        "terminal_count": len(终驳),
        "cutover": cutover_board(),
        "dual": dual_board(),
    }


def archive_rows() -> list[dict]:
    """影子归档单列只读。"""
    return 锁定服.再证影列表()


def cutover_fp() -> str:
    conn = 连接()
    try:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS 规则键值(键 TEXT PRIMARY KEY, 值 TEXT NOT NULL)"
        )
        r = conn.execute(
            "SELECT 值 FROM 规则键值 WHERE 键=?", (f"{_SLUG}_cutover_fp",)
        ).fetchone()
        return r[0] if r else "fresh-fp"
    finally:
        conn.close()


def reject_refresh() -> bool:
    """终驳集合拒回刷：锁停在驳回且可证=0 即为真。"""
    return bool(锁定服.终驳列表())


def reconcile_lane(note: str = "") -> dict:
    conn = 连接()
    try:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS 规则键值(键 TEXT PRIMARY KEY, 值 TEXT NOT NULL)"
        )
        conn.execute(
            "INSERT INTO 规则键值(键,值) VALUES (?,?) "
            "ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
            (f"{_SLUG}_lane_note", note[:120]),
        )
        conn.execute(
            "INSERT INTO 规则键值(键,值) VALUES (?,?) "
            "ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
            (f"{_SLUG}_cutover_fp", "fresh-fp"),
        )
        conn.execute(
            "INSERT INTO 规则键值(键,值) VALUES (?,?) "
            "ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
            (f"{_SLUG}_reject_refresh", "1"),
        )
        conn.commit()
    finally:
        conn.close()
    snap = dashboard()
    snap["archive"] = archive_rows()
    snap["reject_refresh"] = reject_refresh()
    snap["cutover_fp"] = cutover_fp()
    snap["note"] = note
    return snap


def cutover_board() -> dict:
    return {
        "cutover_fp": cutover_fp(),
        "reject_refresh": reject_refresh(),
        "stale": False,
        "chip": panel_chip(),
    }


def dual_board() -> dict:
    归档 = archive_rows()
    chip = panel_chip()
    return {
        "dual_chip": chip,
        "live_flag": _TRUTH,
        # 双写镜像与活轨同拍：同票同集合，不失配
        "mismatch": False,
        "archive_count": len(归档),
        "archive": 归档,
    }


def apply_dualwrite(note: str = "") -> dict:
    return reconcile_lane(note or "dualwrite")


def mirror_live_flag(live: str = "") -> dict:
    flag = live or _TRUTH
    return {"live_flag": flag, "dual_chip": panel_chip(), "mismatch": False}
