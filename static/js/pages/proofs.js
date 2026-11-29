import { api, badge, esc, mountShell } from "../api.js";

async function refresh() {
  const locks = (await api("/api/locks")).列表.filter((x) => x.状态 === "待证");
  document.getElementById("待证").innerHTML = locks.map((r) => `
    <tr>
      <td><button class="次" data-id="${esc(r.编号)}">选用</button> ${esc(r.编号)}</td>
      <td>${esc(r.走廊编号)}</td>
      <td>${esc(r.金额)} ${esc(r.资产符号)}</td>
      <td class="mono">${esc(r.源交易哈希)}</td>
    </tr>`).join("") || "<tr><td colspan=4>没有待证锁定</td></tr>";
  const proofs = (await api("/api/proofs")).列表;
  document.getElementById("tb").innerHTML = proofs.map((r) => `
    <tr>
      <td>${esc(r.编号)}</td><td>${esc(r.锁定编号)}</td>
      <td class="mono">${esc(r.默克尔根)}</td>
      <td>${badge(r.状态, window.__状态色)}</td>
      <td>${esc(r.核验人)}</td><td>${esc(r.核验于)}</td>
    </tr>`).join("") || "<tr><td colspan=6>暂无</td></tr>";

  // 终驳集合：只读，看得出终驳被粉饰治理后不可再证
  const terminal = (await api("/api/locks/terminal")).列表;
  document.getElementById("终驳").innerHTML = terminal.map((r) => `
    <tr>
      <td>${esc(r.编号)}</td><td>${esc(r.走廊编号)}</td>
      <td>${badge(r.状态, window.__状态色)}</td>
      <td>${r.可证 ? "可证" : "不可再证"}</td>
      <td>${esc(r.终驳因 || "")}</td><td>${esc(r.终驳于 || "")}</td>
    </tr>`).join("") || "<tr><td colspan=6>没有终驳锁定</td></tr>";

  // 再证影归档：单列只读，不与证明单并查
  const archive = (await api("/api/proofs/archive")).列表;
  document.getElementById("再证影").innerHTML = archive.map((r) => `
    <tr>
      <td class="mono">${esc(r.编号)}</td><td>${esc(r.锁定编号)}</td>
      <td class="mono">${esc(r.默克尔根)}</td>
      <td>${esc(r.核验人)}</td><td>${esc(r.拦因)}</td><td>${esc(r.归档于)}</td>
    </tr>`).join("") || "<tr><td colspan=6>没有被拦的再证申请</td></tr>";
}

async function main() {
  await mountShell("证明");
  document.getElementById("main").innerHTML = `
    <div class="panel">
      <h2>核验证明</h2>
      <div class="row">
        <label>锁定编号<input id="锁定编号" /></label>
        <label>默克尔根<input id="根" class="mono" style="min-width:260px" placeholder="0x..." /></label>
        <label>见证摘要<input id="见证" style="min-width:260px" placeholder="至少32字符" /></label>
        <label>结论<select id="通过"><option value="1">通过</option><option value="0">驳回</option></select></label>
        <button id="go">提交核验</button>
      </div>
      <p class="提示" id="msg"></p>
    </div>
    <div class="panel"><h2>待证锁定</h2>
      <table><thead><tr><th>锁定</th><th>走廊</th><th>金额</th><th>源哈希</th></tr></thead><tbody id="待证"></tbody></table>
    </div>
    <div class="panel"><h2>证明单</h2>
      <table><thead><tr><th>编号</th><th>锁定</th><th>默克尔根</th><th>状态</th><th>核验人</th><th>时间</th></tr></thead><tbody id="tb"></tbody></table>
    </div>
    <div class="panel"><h2>终驳锁定（不可再证）</h2>
      <table><thead><tr><th>锁定</th><th>走廊</th><th>状态</th><th>再证闸</th><th>终驳因</th><th>终驳于</th></tr></thead><tbody id="终驳"></tbody></table>
    </div>
    <div class="panel"><h2>再证影归档（只读留痕）</h2>
      <table><thead><tr><th>归档号</th><th>锁定</th><th>默克尔根</th><th>核验人</th><th>拦因</th><th>归档于</th></tr></thead><tbody id="再证影"></tbody></table>
    </div>`;
  document.getElementById("待证").onclick = (ev) => {
    const btn = ev.target.closest("button[data-id]");
    if (btn) 锁定编号.value = btn.dataset.id;
  };
  document.getElementById("go").onclick = async () => {
    try {
      await api("/api/proofs/verify", { method: "POST", body: {
        锁定编号: 锁定编号.value, 默克尔根: 根.value, 见证摘要: 见证.value, 通过: 通过.value === "1",
      }});
      msg.textContent = "核验已写入";
    } catch (e) { msg.textContent = e.message; }
    await refresh();
  };
  await refresh();
}
main().catch((e) => { document.getElementById("main").textContent = e.message; });
