"""失败测丙（争用 + 夹具闸）：双会话并发再证不得互盖粉饰通过。

现状（缺陷）：证明.核验 的「先查通过证明再插入」非原子，驳回态又放行，
两个会话同时提交可互相覆盖，终驳被并发再证刷成已证。修复后并发写须
以条件更新串行化：驳回双再证全拦且各自留痕；待证双通过只活一条。
另核夹具四闸：终驳锁重跑同夹具不得被幂等复活成待证再证入口。
"""
import asyncio

import pytest

COOKIE = "bridge_session"
根 = "0xrootrejc0003cccccccccccccccccccccccccc"
见证 = "witness-rej-c-abcdefghijklmnopqrstuvwxyz0123456789"


async def _登录(client, 账号: str = "admin") -> str:
    r = await client.post("/api/login", json={"账号": 账号, "密码": "123456"})
    assert r.status == 200
    return r.cookies[COOKIE].value


@pytest.fixture()
def 双账号(app_client):
    """同账号登录会互踢会话，测试内补建第二个值班账号。"""
    from app.db import 连接
    conn = 连接()
    try:
        conn.execute(
            "INSERT INTO 用户(账号,密码,显示名) VALUES (?,?,?)",
            ("watchb", "123456", "值班乙"),
        )
        conn.commit()
    finally:
        conn.close()
    yield app_client


async def _装载(client, token: str, 哈希: str, 高度: int = 220003):
    r = await client.post("/api/locks/manual", cookies={COOKIE: token}, json={
        "走廊编号": "CR-ETH-BSC",
        "源交易哈希": 哈希,
        "金额": 6.0,
        "锁定高度": 高度,
    })
    assert r.status == 200, await r.text()
    return (await r.json())["编号"]


def _再证(client, token: str, 编号: str, 通过: bool):
    return client.post("/api/proofs/verify", cookies={COOKIE: token}, json={
        "锁定编号": 编号, "默克尔根": 根, "见证摘要": 见证, "通过": 通过,
    })


@pytest.mark.asyncio
async def test_丙_双会话并发再证不得互盖(双账号):
    app_client = 双账号
    client = await app_client()
    try:
        甲 = await _登录(client, "admin")
        乙 = await _登录(client, "watchb")
        assert 甲 != 乙, "须为两个独立会话"

        # 场景一：终驳锁，双会话同时粉饰通过
        驳号 = await _装载(client, 甲, "0xrejctest0003cccccccccccccccccccccccc")
        r = await _再证(client, 甲, 驳号, False)
        assert r.status == 200, await r.text()

        r1, r2 = await asyncio.gather(_再证(client, 甲, 驳号, True),
                                      _再证(client, 乙, 驳号, True))
        assert r1.status == 400 and r2.status == 400
        locks = (await (await client.get("/api/locks", cookies={COOKIE: 甲})).json())["列表"]
        row = next(x for x in locks if x["编号"] == 驳号)
        assert row["状态"] == "驳回" and row.get("可证") is False
        proofs = (await (await client.get(f"/api/proofs?锁定编号={驳号}",
                                          cookies={COOKIE: 甲})).json())["列表"]
        assert all(p["状态"] == "驳回" for p in proofs)
        arc = (await (await client.get("/api/proofs/archive",
                                       cookies={COOKIE: 甲})).json())["列表"]
        留痕 = [x for x in arc if x["锁定编号"] == 驳号]
        assert len(留痕) == 2 and len({x["编号"] for x in 留痕}) == 2

        # 双写同票只认修后集合：看板归档计数与影子表严格同拍
        board = await (await client.get("/api/rejpaint/看板", cookies={COOKIE: 甲})).json()
        assert board["dual"]["archive_count"] == len(arc)

        # 场景二：待证锁，双会话同时通过，只准活一条
        待号 = await _装载(client, 甲, "0xrejctest0004dddddddddddddddddddddddd", 220004)
        ok1, ok2 = await asyncio.gather(_再证(client, 甲, 待号, True),
                                        _再证(client, 乙, 待号, True))
        assert sorted([ok1.status, ok2.status]) == [200, 400]
        proofs = (await (await client.get(f"/api/proofs?锁定编号={待号}",
                                          cookies={COOKIE: 甲})).json())["列表"]
        assert len([p for p in proofs if p["状态"] == "通过"]) == 1
        locks = (await (await client.get("/api/locks", cookies={COOKIE: 甲})).json())["列表"]
        assert next(x for x in locks if x["编号"] == 待号)["状态"] == "已证"
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_丙_夹具重跑不得复活终驳锁(app_client):
    client = await app_client()
    try:
        token = await _登录(client)
        r = await client.post("/api/locks/fixture", cookies={COOKIE: token}, json={
            "走廊编号": "CR-ETH-BSC", "夹具名": "锁定样例_正常.json",
        })
        assert r.status == 200, await r.text()
        首批 = (await (await client.get("/api/locks", cookies={COOKIE: token})).json())["列表"]
        目标哈希 = "0xfixaa11111111111111111111111111111111"
        锁号 = next(x["编号"] for x in 首批 if x["源交易哈希"] == 目标哈希)
        r = await _再证(client, token, 锁号, False)
        assert r.status == 200, await r.text()

        # 重跑同一夹具：终驳哈希必须幂等跳过，不得新插待证入口
        r = await client.post("/api/locks/fixture", cookies={COOKIE: token}, json={
            "走廊编号": "CR-ETH-BSC", "夹具名": "锁定样例_正常.json",
        })
        data = await r.json()
        assert r.status == 200
        assert data["成功"] == 0
        assert any(s["源交易哈希"] == 目标哈希 and s["原因"] == "已存在" for s in data["跳过"])
        现 = (await (await client.get("/api/locks", cookies={COOKIE: token})).json())["列表"]
        同票 = [x for x in 现 if x["源交易哈希"] == 目标哈希]
        assert len(同票) == 1 and 同票[0]["编号"] == 锁号
        assert 同票[0]["状态"] == "驳回" and 同票[0].get("可证") is False
    finally:
        await client.close()
