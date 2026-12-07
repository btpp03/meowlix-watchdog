# meowlix-watchdog

Meowlix FreeGP（freegp.meowlix.cc）免费 bot 实例的保活 + 续期看门狗。

实例：`Free python generic`（Bots-USA 节点，1G/10G/150% CPU），跑 MC 假人面板
`http://bots.meowlix.us:3799`（mineflayer）。

## 干什么

每 10 分钟（cron-job.org 外部 dispatch + GA schedule 双保险）：
1. 容器 `offline` → 自动 `start`
2. 假人面板 `/api/state` 不通 → 记一条异常
3. 续期接口 `renewable=true` → 自动 `POST …/renew`（窗口只在到期前不久开）
4. 有异常/有动作才推 TG（@btppnode_bot → 用户 DM），正常静默

## secrets

| 名称 | 说明 |
| --- | --- |
| `MEOWLIX_API_KEY` | 面板 API key（`ptlc_…`） |
| `MEOWLIX_UUID` | 实例完整 uuid |
| `MEOWLIX_SID` | 实例短 id（8 位） |
| `TG_BOT_TOKEN` | @btppnode_bot |
| `TG_CHAT_ID` | 用户 DM id |

## 外部触发

cron-job.org job → `POST /repos/btpp03/meowlix-watchdog/actions/workflows/watch.yml/dispatches`，
body `{"ref":"main"}`，每 10 分钟。
