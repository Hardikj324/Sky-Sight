"""
WebSocket Load Test for Sky Sight Chat
========================================
Simulates N concurrent users connecting to a chat room,
sending messages, and measuring latency + success rate.

Usage:
    python backend/scripts/load_test_chat.py

Requirements:
    pip install websockets
"""

import asyncio
import json
import time
import statistics
import websockets
from dataclasses import dataclass, field
from typing import List

# ─── CONFIG ────────────────────────────────────────────────────────────────────
WS_URL        = "ws://localhost:8000/api/chat/ws"
CITY          = "TestCity"
AUTH_TOKEN    = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VyX2lkIjozLCJzdWIiOiJoYXJkaWtqYWluLmNzYWkyN0BqZWNyYy5hYy5pbiIsInR5cGUiOiJhY2Nlc3MiLCJleHAiOjE3Nzk5OTU3OTR9.OmtEj9reqfwvarL96fj8yomWKIajiFQfJfve-P2Qqy8"  # Get from browser: DevTools → Application → Local Storage → token
NUM_USERS     = 1000     # Total users to simulate
MESSAGES_PER_USER = 3    # How many messages each simulated user sends
BATCH_SIZE    = 100      # How many users connect at the same time (avoid OS TCP limits)
# ───────────────────────────────────────────────────────────────────────────────


# ─── STARTUP VALIDATION ────────────────────────────────────────────────────────
if AUTH_TOKEN == "PASTE_YOUR_JWT_TOKEN_HERE":
    print("\n❌ ERROR: You must paste your real JWT token into AUTH_TOKEN!")
    print("   How to get it:")
    print("   1. Open Sky Sight in your browser")
    print("   2. Open DevTools (F12) → Application tab → Local Storage")
    print("   3. Find the 'token' key → copy its value")
    print("   4. Paste it into AUTH_TOKEN at the top of this script\n")
    exit(1)


@dataclass
class UserResult:
    user_id: int
    connected: bool = False
    messages_sent: int = 0
    messages_received: int = 0
    latencies_ms: List[float] = field(default_factory=list)
    error: str = None


async def simulate_user(user_id: int) -> UserResult:
    """Simulates a single user connecting, sending messages, and listening."""
    result = UserResult(user_id=user_id)
    url = f"{WS_URL}/{CITY}?token={AUTH_TOKEN}"

    try:
        async with websockets.connect(url, open_timeout=10) as ws:
            result.connected = True

            # Send messages and track latency
            for i in range(MESSAGES_PER_USER):
                # Tag each message with a unique ID so we can identify our own echo
                my_msg_id = f"u{user_id}_m{i}"
                send_time = time.monotonic()
                payload = json.dumps({
                    "content": f"[{my_msg_id}] Load test from user {user_id}",
                    "media_url": None
                })
                await ws.send(payload)
                result.messages_sent += 1

                # Wait until WE receive OUR OWN message back (ignore others' messages)
                try:
                    deadline = asyncio.get_event_loop().time() + 15.0  # 15s for heavy load
                    while True:
                        remaining = deadline - asyncio.get_event_loop().time()
                        if remaining <= 0:
                            raise asyncio.TimeoutError()
                        response_raw = await asyncio.wait_for(ws.recv(), timeout=remaining)
                        response_data = json.loads(response_raw)
                        # Only stop the clock when we see OUR specific message tag
                        if my_msg_id in (response_data.get("content") or ""):
                            recv_time = time.monotonic()
                            latency_ms = (recv_time - send_time) * 1000
                            result.latencies_ms.append(latency_ms)
                            result.messages_received += 1
                            break
                        # Otherwise it was someone else's message — keep waiting
                except asyncio.TimeoutError:
                    result.error = f"Timeout waiting for own echo (msg {i+1})"

                await asyncio.sleep(0.1)  # Small delay between messages

    except websockets.exceptions.InvalidStatus as e:
        result.error = f"Connection rejected: HTTP {e.response.status_code} (bad token or server down?)"
    except ConnectionRefusedError:
        result.error = "Connection refused — is the server running on port 8000?"
    except Exception as e:
        result.error = f"{type(e).__name__}: {e}"

    return result


async def run_load_test():
    print(f"\n{'='*60}")
    print(f"  SKY SIGHT CHAT LOAD TEST")
    print(f"{'='*60}")
    print(f"  Users:          {NUM_USERS}")
    print(f"  Messages/user:  {MESSAGES_PER_USER}")
    print(f"  Total messages: {NUM_USERS * MESSAGES_PER_USER}")
    print(f"  City room:      {CITY}")
    print(f"  Target:         {WS_URL}")
    print(f"{'='*60}\n")

    print(f"[...] Connecting {NUM_USERS} users in batches of {BATCH_SIZE}...")
    start_time = time.monotonic()
    results = []
    for i in range(0, NUM_USERS, BATCH_SIZE):
        batch = [simulate_user(uid) for uid in range(i, min(i + BATCH_SIZE, NUM_USERS))]
        batch_results = await asyncio.gather(*batch)
        results.extend(batch_results)
        if i + BATCH_SIZE < NUM_USERS:
            await asyncio.sleep(0.3)  # Brief pause between batches to avoid OS TCP flooding

    total_time = time.monotonic() - start_time

    # ── Analyse Results ──────────────────────────────────────────────────────
    connected       = sum(1 for r in results if r.connected)
    failed          = NUM_USERS - connected
    total_sent      = sum(r.messages_sent for r in results)
    total_received  = sum(r.messages_received for r in results)
    errors          = [r for r in results if r.error]

    all_latencies = []
    for r in results:
        all_latencies.extend(r.latencies_ms)

    print(f"\n{'='*60}")
    print(f"  RESULTS")
    print(f"{'='*60}")
    print(f"  Total time:         {total_time:.2f}s")
    print(f"  Connected:          {connected}/{NUM_USERS}  ({'✅' if failed == 0 else '⚠️'})")
    print(f"  Failed connections: {failed}")
    print(f"  Messages sent:      {total_sent}")
    print(f"  Messages received:  {total_received}")
    success_rate_str = f"{total_received/total_sent*100:.1f}%" if total_sent > 0 else "N/A (0 messages sent)"
    print(f"  Message success:    {success_rate_str}  ({'✅' if total_received == total_sent and total_sent > 0 else '❌'})")

    if all_latencies:
        print(f"\n  LATENCY (send → receive echo)")
        print(f"  ─────────────────────────────")
        print(f"  Min:    {min(all_latencies):.1f}ms")
        print(f"  Avg:    {statistics.mean(all_latencies):.1f}ms")
        print(f"  Median: {statistics.median(all_latencies):.1f}ms")
        print(f"  P95:    {sorted(all_latencies)[int(len(all_latencies)*0.95)]:.1f}ms")
        print(f"  Max:    {max(all_latencies):.1f}ms")

    if errors:
        print(f"\n  ERRORS ({len(errors)} users had issues)")
        print(f"  ─────────────────────────────")
        # Print unique errors only
        unique_errors = list({e.error for e in errors})[:5]
        for err in unique_errors:
            count = sum(1 for e in errors if e.error == err)
            print(f"  [{count}x] {err}")

    print(f"\n{'='*60}")
    print(f"  VERDICT")
    print(f"{'='*60}")
    if failed == 0 and total_received == total_sent:
        avg = statistics.mean(all_latencies) if all_latencies else 0
        if avg < 50:
            print(f"  ✅ EXCELLENT — {NUM_USERS} users, {avg:.0f}ms avg latency")
        elif avg < 200:
            print(f"  ✅ GOOD — {NUM_USERS} users, {avg:.0f}ms avg latency")
        else:
            print(f"  ⚠️  SLOW — {NUM_USERS} users but {avg:.0f}ms avg latency")
    else:
        print(f"  ❌ ISSUES — {failed} failed connections, {total_sent - total_received} lost messages")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    asyncio.run(run_load_test())
