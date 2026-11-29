"""失败测甲（驳回闸）：锁定被终驳后，再点核验必须被态闸拦住。

骨签 bridge-bug-11-驳回再证粉饰。
现状（缺陷）：证明.核验 把「驳回」与「待证」并列放行，终驳锁定可再证并写成通过，
锁定态被回刷成已证，页灯仍绿。本测试先红，修复后须绿。
"""
import pytest

根 = "0xrootreja0001aaaaaaaaaaaaaaaaaaaaaaaaaa"
见证 = "witness-rej-a-abcdefghijklmnopqrstuvwxyz0123456789"


async def _登录(client):
    r = await client.post("/api/login", json={"账号": "admin", "密码": "123456"})
    assert r.status == 200


async def _装载(client, 哈希: str):
    r = await client.post("/api/locks/manual", json={
        "走廊编号": "CR-ETH-BSC",
        "源交易哈希": 哈希,
        "金额": 12.0,
        "锁定高度": 220001,
    })
    assert r.status == 200, await r.text()
    return await r.json()


async def _核验(client, 锁定编号: str, 通过: bool):
    return await client.post("/api/proofs/verify", json={
        "锁定编号": 锁定编号,
        "默克尔根": 根,
        "见证摘要": 见证,
        "通过": 通过,
    })


@pytest.mark.asyncio
async def test_甲_驳回终局后再证必须闸住且影入归档(app_client):
    client = await app_client()
    try:
        await _登录(client)
        lock = await _装载(client, "0xrejatest0001aaaaaaaaaaaaaaaaaaaaaaaa")
        编号 = lock["编号"]

        # 先驳回，锁定进入终驳
        r = await _核验(client, 编号, False)
        assert r.status == 200, await r.text()

        # 复现点（夹具键：驳回后再点核验）：终驳后粉饰成通过必须被态闸拦住
        r = await _核验(client, 编号, True)
        assert r.status == 400, await r.text()

        # 联动条：终驳字段与再证闸同拍落库，锁定态不被回刷，自报不可再证
        locks = (await (await client.get("/api/locks")).json())["列表"]
        驳回单 = next(x for x in locks if x["编号"] == 编号)
        assert 驳回单["状态"] == "驳回"
        assert 驳回单.get("终驳于"), "终驳字段须随驳回闸同拍落库"
        assert 驳回单.get("可证") is False

        # 证明单轨不得出现通过凭证
        proofs = (await (await client.get(f"/api/proofs?锁定编号={编号}")).json())["列表"]
        assert proofs and all(p["状态"] == "驳回" for p in proofs)

        # 再证影只进只读影子归档，单轨单列，不并查
        arc = await (await client.get("/api/proofs/archive")).json()
        影子 = [x for x in arc["列表"] if x["锁定编号"] == 编号]
        assert 影子, "被拒的再证申请须留痕到影子归档"
        assert all(x.get("拦因") for x in 影子)
        assert all(x["编号"] not in {p["编号"] for p in proofs} for x in 影子)

        # 页读终驳集合：终驳锁在不可再证集里
        终驳 = (await (await client.get("/api/locks/terminal")).json())["列表"]
        assert any(x["编号"] == 编号 and x.get("可证") is False for x in 终驳)
    finally:
        await client.close()
