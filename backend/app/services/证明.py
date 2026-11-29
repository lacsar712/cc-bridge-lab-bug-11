"""跨链证明核验。"""
from __future__ import annotations

import uuid

from app.db import 连接
from app.services import 锁定 as 锁定服
from app.services import 校验 as 校
from app.services.时间 import 此刻


def 列表(锁定编号: str | None = None) -> list[dict]:
    conn = 连接()
    try:
        if 锁定编号:
            rows = conn.execute(
                "SELECT * FROM 证明单 WHERE 锁定编号=? ORDER BY 核验于 DESC", (锁定编号,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM 证明单 ORDER BY 核验于 DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 取(编号: str) -> dict:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 证明单 WHERE 编号=?", (编号,)).fetchone()
        if not row:
            raise ValueError(f"证明单不存在：{编号}")
        return dict(row)
    finally:
        conn.close()


def 归档列表(锁定编号: str | None = None) -> list[dict]:
    """再证影只读归档，单列读取，绝不与证明单并查。"""
    return 锁定服.再证影列表(锁定编号)


def _归档拦件(lock: dict, 根: str, 见证: str, 核验人: str, 拦因: str) -> None:
    影子 = {
        "编号": "AR-" + uuid.uuid4().hex[:8].upper(),
        "锁定编号": lock["编号"],
        "默克尔根": 根,
        "见证摘要": 见证,
        "核验人": 核验人 or "值班",
        "拦因": 拦因,
        "归档于": 此刻(),
    }
    锁定服.留再证影(影子)


def 核验(payload: dict, 核验人: str) -> dict:
    锁定编号 = str(payload.get("锁定编号", "")).strip()
    lock = 锁定服.取(锁定编号)
    根 = 校.检查哈希(str(payload.get("默克尔根", "")), "默克尔根")
    见证 = 校.检查见证(str(payload.get("见证摘要", "")))
    通过 = bool(payload.get("通过", True))
    备注 = str(payload.get("备注", "")).strip()
    操作人 = 核验人 or "值班"

    # 态闸：只有待证可核验。驳回是终驳，再证（含粉饰通过）一律拦并入影子归档。
    if lock["状态"] != "待证" or not lock.get("可证", True):
        拦因 = f"锁定当前为 {lock['状态']}，终驳不可再证"
        _归档拦件(lock, 根, 见证, 操作人, 拦因)
        raise ValueError(拦因)

    编号 = "PF-" + uuid.uuid4().hex[:8].upper()
    状态 = "通过" if 通过 else "驳回"
    conn = 连接()
    try:
        # IMMEDIATE 取写锁，把「复查态→查重→插单→改锁定态」收成串行临界区
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.execute(
            "SELECT 状态, 可证 FROM 锁定收据 WHERE 编号=?", (锁定编号,)
        ).fetchone()
        if cur is None or cur["状态"] != "待证" or cur["可证"] != 1:
            conn.rollback()
            拦因 = f"锁定态已变为 {cur['状态'] if cur else '不存在'}，本次核验拦回"
            _归档拦件(lock, 根, 见证, 操作人, 拦因)
            raise ValueError(拦因)
        if 通过:
            dup = conn.execute(
                "SELECT 1 FROM 证明单 WHERE 锁定编号=? AND 状态='通过' LIMIT 1",
                (锁定编号,),
            ).fetchone()
            if dup:
                conn.rollback()
                拦因 = "该锁定已有通过证明，勿重复核验"
                _归档拦件(lock, 根, 见证, 操作人, 拦因)
                raise ValueError(拦因)
        conn.execute(
            "INSERT INTO 证明单(编号, 锁定编号, 默克尔根, 见证摘要, 核验人, 状态, 核验于, 备注) VALUES (?,?,?,?,?,?,?,?)",
            (编号, 锁定编号, 根, 见证, 操作人, 状态, 此刻(), 备注),
        )
        if 通过:
            # 条件更新：只有仍待证且可证的行才能翻成已证，并发互盖无效
            changed = conn.execute(
                "UPDATE 锁定收据 SET 状态='已证' WHERE 编号=? AND 状态='待证' AND 可证=1",
                (锁定编号,),
            ).rowcount
            if changed != 1:
                conn.rollback()
                拦因 = "锁定态已被他处改变，本次通过核验作废"
                _归档拦件(lock, 根, 见证, 操作人, 拦因)
                raise ValueError(拦因)
        else:
            # 终驳联动：终驳字段与再证闸同拍落库，可证归 0，页灯转红
            conn.execute(
                "UPDATE 锁定收据 SET 状态='驳回', 可证=0, 终驳于=?, 终驳因=? "
                "WHERE 编号=? AND 状态='待证' AND 可证=1",
                (此刻(), (备注 or "证明核验驳回"), 锁定编号),
            )
        conn.commit()
    finally:
        conn.close()
    return 取(编号)
