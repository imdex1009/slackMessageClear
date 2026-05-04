import os
import requests
import time
from datetime import datetime
import pytz
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("SLACK_TOKEN")
CHANNEL_ID = os.getenv("SLACK_CHANNEL")
BOT_ID = os.getenv("SLACK_BOT_ID")

headers = {"Authorization": f"Bearer {TOKEN}"}

KST = pytz.timezone("Asia/Seoul")
oldest = KST.localize(datetime(2026, 5, 4, 0, 0, 0)).timestamp()
latest = KST.localize(datetime(2026, 5, 5, 23, 59, 59)).timestamp()

def get_bot_messages():
    messages = []
    cursor = None
    page = 1
    while True:
        params = {
            "channel": CHANNEL_ID,
            "limit": 200,
            "oldest": oldest,
            "latest": latest,
        }
        if cursor:
            params["cursor"] = cursor

        res = requests.get(
            "https://slack.com/api/conversations.history",
            headers=headers, params=params
        ).json()

        if not res.get("ok"):
            print("❌ 조회 실패:", res.get("error"))
            break

        fetched = res.get("messages", [])
        for msg in fetched:
            if msg.get("bot_id") == BOT_ID:
                messages.append(("main", msg["ts"]))  # 본문 메시지

            # ✅ 스레드 댓글 조회
            if msg.get("reply_count", 0) > 0:
                replies = get_thread_replies(msg["ts"])
                messages.extend(replies)

        print(f"페이지 {page}: {len(fetched)}개 스캔")
        page += 1

        cursor = res.get("response_metadata", {}).get("next_cursor")
        if not cursor:
            break

    return messages

def get_thread_replies(thread_ts):
    """스레드 댓글 중 봇 메시지만 반환"""
    reply_messages = []
    res = requests.get(
        "https://slack.com/api/conversations.replies",
        headers=headers,
        params={"channel": CHANNEL_ID, "ts": thread_ts}
    ).json()

    if not res.get("ok"):
        return []

    for msg in res.get("messages", []):
        # 부모 메시지 제외(ts == thread_ts), 댓글만
        if msg.get("bot_id") == BOT_ID and msg["ts"] != thread_ts:
            reply_messages.append(("reply", msg["ts"]))

    return reply_messages

def delete_messages(messages):
    for i, (msg_type, ts) in enumerate(messages, 1):
        res = requests.post(
            "https://slack.com/api/chat.delete",
            headers=headers,
            json={"channel": CHANNEL_ID, "ts": ts}
        ).json()

        label = "본문" if msg_type == "main" else "댓글"
        if res.get("ok"):
            print(f"✅ [{i}/{len(messages)}] {label} 삭제 완료")
        else:
            print(f"❌ [{i}/{len(messages)}] {label} 삭제 실패: {res.get('error')}")

        time.sleep(1.2)

messages = get_bot_messages()
print(f"\n총 {len(messages)}개 봇 메시지 발견 (본문 + 댓글 포함)")
if messages:
    input("Enter를 누르면 삭제 시작...")
    delete_messages(messages)
else:
    print("삭제할 메시지가 없습니다.")