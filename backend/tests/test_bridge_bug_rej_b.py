"""失败测乙（可证粉饰）：锁定服务不得把驳回影标成可证绿，展示与落库分轨。

现状（缺陷）：锁定.可证粉饰 对「驳回」回 可证灯=绿；前端四个页面注入
renderRejpaintChip 把任意行抹成「再证已亮」假绿；rejpaint 双写/切流空壳
读旧轨 old_track、archive_count=0。修复后须全部读终驳不可再证的真实集合。
"""
from pathlib import Path

import pytest

from app.services import 锁定 as 锁定服
from app.services import 校验 as 校

根 = "0xrootrejb0002bbbbbbbbbbbbbbbbbbbbbbbbbb"
见证 = "witness-rej-b-abcdefghijklmnopqrstuvwxyz0123456789"

ROOT = Path(__file__).resolve().parents[2]
静态树 = [ROOT / "backend" / "app" / "static", ROOT / "static", ROOT / "frontend"]


async def _登录(client):
    r = await client.post("/api/login", json={"账号": "admin", "密码": "123456"})
    assert r.status == 200


async def _驳回一锁(client, 哈希: str) -> str:
    r = await client.post("/api/locks/manual", json={
        "走廊编号": "CR-ETH-BSC",
        "源交易哈希": 哈希,
        "金额": 8.0,
        "锁定高度": 220002,
    })
    assert r.status == 200, await r.text()
    编号 = (await r.json())["编号"]
    r = await client.post("/api/proofs/verify", json={
        "锁定编号": 编号, "默克尔根": 根, "见证摘要": 见证, "通过": False,
    })
    assert r.status == 200, await r.text()
    return 编号


@pytest.mark.asyncio
async def test_乙_驳回不得被粉饰成可证绿(app_client):
    client = await app_client()
    try:
        await _登录(client)
        编号 = await _驳回一锁(client, "0xrejbtest0002bbbbbbbbbbbbbbbbbbbbbbbb")

        # 触发一次被拦的粉饰再证，留再证影后再查双轨
        r = await client.post("/api/proofs/verify", json={
            "锁定编号": 编号, "默克尔根": 根, "见证摘要": 见证, "通过": True,
        })
        assert r.status == 400, await r.text()

        # 落库层：态闸函数对驳回必须拒，不再放行
        with pytest.raises(ValueError):
            校.断言锁定可证("驳回")
        校.断言锁定可证("待证")  # 待证仍可证，勿误伤

        # 锁定服的粉饰口必须改说真话：驳回不可证，灯不得绿
        视图 = 锁定服.可证粉饰("驳回")
        assert 视图.get("可证") is False
        assert 视图.get("可证灯") != "绿"
        assert 视图.get("粉饰") is False
        待证视图 = 锁定服.可证粉饰("待证")
        assert 待证视图.get("可证") is True

        # 列表面板详情都看得出终驳：状态 bad、可证 False、终驳于有值
        locks = (await (await client.get("/api/locks")).json())["列表"]
        row = next(x for x in locks if x["编号"] == 编号)
        assert row["状态"] == "驳回" and row.get("可证") is False and row.get("终驳于")
        详情 = (await (await client.get(f"/api/locks?状态=驳回")).json())["列表"]
        assert any(x["编号"] == 编号 and x.get("可证") is False for x in 详情)

        # 看板双轨不得同列糊弄：展示轨读终驳不可再证集，影子归档单列只读
        board = await (await client.get("/api/rejpaint/看板")).json()
        assert board["active_read"] == "new_track"
        assert board["aligned"] is True
        assert board["panel_pack_mismatch"] is False
        assert board["truth"] != "粉饰可证"
        dual = board["dual"]
        assert dual["mismatch"] is False
        assert dual["archive_count"] >= 1  # 再证影进了影子归档，不再恒为 0
        cut = board["cutover"]
        assert cut["stale"] is False and cut["reject_refresh"] is True

        # 归档只读：归档行只来自影子表，绝不并查证明单充绿
        arc = (await (await client.get("/api/proofs/archive")).json())["列表"]
        assert all(set(x) >= {"编号", "锁定编号", "拦因", "归档于"} for x in arc)
        proofs = (await (await client.get("/api/proofs")).json())["列表"]
        证明号 = {p["编号"] for p in proofs}
        assert all(x["编号"] not in 证明号 for x in arc)
    finally:
        await client.close()


def test_乙_前端四页不得留粉饰芯片():
    命中 = []
    for tree in 静态树:
        for js in (tree / "js" / "pages").glob("*.js"):
            文本 = js.read_text(encoding="utf-8")
            for 痕迹 in ("renderRejpaintChip", "再证已亮", "_bridge_bug_panel", "rejpaint_"):
                if 痕迹 in 文本:
                    命中.append(f"{js}:{痕迹}")
    assert not 命中, 命中
