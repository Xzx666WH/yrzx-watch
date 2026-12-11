#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""异人之下官方资讯监控 —— 云端版（GitHub Actions 每 5 分钟跑一次）

发现新资讯时通过 PushPlus 推送到微信。
环境变量：PUSHPLUS_TOKEN  （必填）
可选：    DRY_RUN=1      只打印，不推送
"""

import json
import os
import sys
import time
import urllib.parse
import urllib.request

TAGS = {
    "最新": 135859,
    "新闻": 135861,
    "公告": 135840,
    "活动": 135862,
    "视频": 135860,
}

API = ("https://apps.game.qq.com/cmc/cross?serviceId=469&filter=tag"
       "&tagids={tag}&typeids=1,2&source=web_pc&page=1&num=20")
DETAIL = "https://yirenzhixia.qq.com/web202409/newsdetail.html?newsid={}"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36")

STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")
MAX_SEEN = 600


def http_get(url, timeout=30):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Referer": "https://yirenzhixia.qq.com/",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_tag(tag):
    raw = http_get(API.format(tag=tag))
    data = json.loads(raw.decode("utf-8"))
    items = (data.get("data") or {}).get("items") or []
    out = []
    for it in items:
        nid = str(it.get("iId") or "").strip()
        title = (it.get("sTitle") or "").strip()
        when = it.get("sIdxTime") or ""
        if not nid or not title:
            continue
        out.append({"id": nid, "title": title, "time": when,
                    "url": DETAIL.format(nid)})
    return out


def fetch_all():
    merged = {}
    failed = []
    for name, tag in TAGS.items():
        try:
            for it in fetch_tag(tag):
                merged.setdefault(it["id"], it)
        except Exception as e:
            failed.append("%s(%s)" % (name, e))
    items = sorted(merged.values(), key=lambda x: x["time"], reverse=True)
    return items, failed


def load_state():
    if os.path.exists(STATE):
        try:
            with open(STATE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {"seen": []}


def save_state(state):
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)


def build_html(items):
    rows = []
    for it in items[:8]:
        rows.append(
            '<p style="margin:0 0 10px">'
            '<a href="%s" style="font-size:15px;color:#0b6cff;text-decoration:none">%s</a>'
            '<br><span style="color:#888;font-size:12px">%s</span></p>'
            % (it["url"], it["title"], it["time"])
        )
    if len(items) > 8:
        rows.append('<p style="color:#888;font-size:12px">其余 %d 条略</p>'
                    % (len(items) - 8))
    return "".join(rows)


def send_ntfy(topic, items, server="https://ntfy.sh"):
    lines = []
    for it in items[:5]:
        lines.append("%s\n%s\n%s" % (it["title"], it["time"], it["url"]))
    if len(items) > 5:
        lines.append("……其余 %d 条略" % (len(items) - 5))

    title = "异人之下 · 新资讯"
    if len(items) > 1:
        title += "（%d 条）" % len(items)

    payload = {
        "topic": topic,
        "title": title,
        "message": "\n\n".join(lines),
        "priority": 4,
        "tags": ["bell"],
    }
    if items:
        payload["click"] = items[0]["url"]

    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        server.rstrip("/") + "/",
        data=data,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "replace")


def send_mail(user, password, to, items, host="smtp.qq.com", port=465):
    import smtplib
    from email.mime.text import MIMEText
    from email.header import Header
    from email.utils import formataddr

    html = build_html(items)
    msg = MIMEText(html, "html", "utf-8")
    msg["Subject"] = Header("异人之下 · 新资讯（%d 条）" % len(items), "utf-8")
    msg["From"] = formataddr(("异人之下监控", user))
    msg["To"] = to

    if port == 465:
        server = smtplib.SMTP_SSL(host, port, timeout=30)
    else:
        server = smtplib.SMTP(host, port, timeout=30)
        server.starttls()
    try:
        server.login(user, password)
        server.sendmail(user, [to], msg.as_string())
    finally:
        try:
            server.quit()
        except Exception:
            pass


def push_plus(token, title, items):
    body = urllib.parse.urlencode({
        "token": token,
        "title": title,
        "content": build_html(items),
        "template": "html",
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://www.pushplus.plus/send",
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "replace")


def main():
    token = os.environ.get("PUSHPLUS_TOKEN", "").strip()
    ntfy_topic = os.environ.get("NTFY_TOPIC", "").strip()
    ntfy_server = os.environ.get("NTFY_SERVER", "https://ntfy.sh").strip() or "https://ntfy.sh"
    mail_user = os.environ.get("MAIL_USER", "").strip()
    mail_pass = os.environ.get("MAIL_PASS", "").strip()
    mail_to = os.environ.get("MAIL_TO", "").strip() or mail_user
    smtp_host = os.environ.get("SMTP_HOST", "smtp.qq.com").strip()
    smtp_port = int(os.environ.get("SMTP_PORT", "465"))
    dry_run = os.environ.get("DRY_RUN") == "1" or "--dry-run" in sys.argv

    started = time.strftime("%Y-%m-%d %H:%M:%S")
    items, failed = fetch_all()

    if not items:
        print("NO ITEMS (fetch failed: %s)" % (failed or "none"))
        return 1

    state = load_state()
    seen = set(state.get("seen") or [])
    new = [x for x in items if x["id"] not in seen]

    print("run at %s | fetched %d | new %d | failed %s"
          % (started, len(items), len(new), failed or "none"))
    for x in new[:10]:
        print("  NEW  %s  %s  %s" % (x["time"], x["title"], x["url"]))

    if new and not dry_run:
        sent = False
        if ntfy_topic:
            try:
                send_ntfy(ntfy_topic, new, ntfy_server)
                print("ntfy sent to topic", ntfy_topic)
                sent = True
            except Exception as e:
                print("ntfy failed:", e)
        if not sent and mail_user and mail_pass:
            try:
                send_mail(mail_user, mail_pass, mail_to, new, smtp_host, smtp_port)
                print("mail sent to", mail_to)
                sent = True
            except Exception as e:
                print("mail failed:", e)
        if not sent and token:
            try:
                r = push_plus(token, "异人之下 · 新资讯", new)
                print("pushplus:", r[:300])
                sent = True
            except Exception as e:
                print("pushplus failed:", e)
        if not sent:
            print("WARN: 没有配置任何推送渠道（NTFY_TOPIC / MAIL_* / PUSHPLUS_TOKEN）")

    # 只有成功取到数据才更新 state，避免接口抖动把记录吃光
    seen |= {x["id"] for x in items}
    state["seen"] = list(seen)[-MAX_SEEN:]
    state["last_run"] = started
    save_state(state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
