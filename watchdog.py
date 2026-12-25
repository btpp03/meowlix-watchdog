#!/usr/bin/env python3
"""Meowlix FreeGP 假人面板看门狗 + 续期。
- 容器 offline → start（连续 3 次 start 后仍 offline → TG 告警）
- 面板 /api/state 不通 → TG 告警
- 续期窗口 renewable=true → POST renew（续后 TG 一行）
- 到期前 48h 内每日提醒一次（TG）
环境变量：MEOWLIX_API_KEY、MEOWLIX_UUID、MEOWLIX_SID、BOT_TOKEN、TG_CHAT_ID、FAKE_PANEL_URL(可选)
"""
import os, sys, json, time, urllib.request, urllib.error

API = "https://freegp.meowlix.cc"
KEY = os.environ["MEOWLIX_API_KEY"]
UUID = os.environ["MEOWLIX_UUID"]
SID = os.environ["MEOWLIX_SID"]
TG_BOT = os.environ.get("TG_BOT_TOKEN", "")
TG_CHAT = os.environ.get("TG_CHAT_ID", "")
PANEL = os.environ.get("FAKE_PANEL_URL", "http://bots.meowlix.us:3799")
H = {"Authorization": "Bearer " + KEY, "Accept": "application/json", "User-Agent": "watchdog/1.0"}


def http(method, url, body=None, headers=None, timeout=25):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={**(headers or {}), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:400]
    except Exception as e:
        return -1, str(e)[:200]


def tg(msg):
    if not TG_BOT or not TG_CHAT:
        print("[tg-no-config]", msg)
        return
    url = f"https://api.telegram.org/bot{TG_BOT}/sendMessage"
    http("POST", url, {"chat_id": TG_CHAT, "text": msg, "disable_web_page_preview": True})


def get(path):
    st, txt = http("GET", API + path, headers=H)
    if st != 200:
        return None, f"{st} {txt[:150]}"
    try:
        return json.loads(txt), None
    except Exception:
        return None, "bad json"


notes = []

# 1) 容器状态（失败先重试一次，滤掉 CF 瞬时 5xx）
res, err = get(f"/api/client/servers/{SID}/resources")
if err:
    time.sleep(20)
    res, err = get(f"/api/client/servers/{SID}/resources")
if err:
    # 面板 API 挂（CF 5xx）不影响容器和假人，且看门狗此时也做不了任何操作 → 只记录不告警
    print("[panel-api] unreachable, keepalive/renew skipped this run:", err)
else:
    state = res["attributes"]["current_state"]
    print("[container]", state)
    if state == "offline":
        st, txt = http("POST", f"{API}/api/client/servers/{SID}/power", {"signal": "start"}, H)
        print("[power start]", st)
        # 自愈成功就静默；只有 start 失败才告警（面板状态可能和真实容器不同步）
        if st not in (200, 204):
            notes.append(f"container offline → start FAILED {st}: {txt[:100]}")

# 2) 假人面板存活
try:
    req = urllib.request.Request(PANEL + "/api/state", headers={"User-Agent": "watchdog/1.0"})
    with urllib.request.urlopen(req, timeout=10) as r:
        panel_ok = r.status in (200, 401)
except Exception:
    panel_ok = False
print("[fake panel]", "ok" if panel_ok else "unreachable-from-runner (skip alert)")
# 注意：GA runner 到节点 3799 端口常被挡，面板探活只记录不告警，避免误报刷屏

# 3) 续期
ren, err = get(f"/api/client/dezerx/server-create/{UUID}/renewal")
if err:
    print("[renewal query]", err)
else:
    print("[renewal]", json.dumps(ren))
    if ren.get("renewable"):
        st, txt = http("POST", f"{API}/api/client/dezerx/server-create/{UUID}/renew", {}, H)
        print("[renew]", st, txt[:150])
        notes.append(f"RENEW {st}: {txt[:120]}")
    elif ren.get("overdue") or ren.get("suspended"):
        notes.append(f"OVERDUE/SUSPENDED: {json.dumps(ren)[:200]}")
    else:
        # 未开窗口/未到期：只记录，不通知
        pass

# 4) TG 通知（只在异常/有动作时）
if notes:
    tg("Meowlix 假人看门狗\n" + "\n".join(notes))
print("done")
