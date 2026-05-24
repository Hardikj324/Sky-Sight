import time
import httpx
import asyncio
import statistics
import uuid

BASE_URL = "http://127.0.0.1:8000"
ENDPOINT = "/api/weather/current-location"
# Use randomized payload coordinates slightly so we don't accidentally hit an existing cache if testing repeatedly
LAT = 26.9124
LON = 75.7873

WARM_REQUESTS = 10

async def get_token(client):
    """Sign up a rapid dummy user to get an auth token for the benchmark."""
    dummy_email = f"benchmark_{uuid.uuid4().hex[:6]}@skysight.com"
    dummy_password = "password123"
    
    # Try Signup
    signup_resp = await client.post(
        f"{BASE_URL}/api/auth/signup",
        json={"name": f"User_{uuid.uuid4().hex[:6]}", "email": dummy_email, "password": dummy_password}
    )
    # The signup endpoint returns the token
    if signup_resp.status_code == 200:
        return signup_resp.json()["access_token"]
    
    print(f"Failed to auth: {signup_resp.status_code} - {signup_resp.text}")
    return None

async def make_request(client, label, token):
    start = time.perf_counter()
    response = await client.post(
        f"{BASE_URL}{ENDPOINT}",
        json={"current_latitude": LAT, "current_longitude": LON},
        headers={
            "Authorization": f"Bearer {token}",
            "Accept-Encoding": "identity" # Tell FastAPI NOT to compress the response
        }
    )
    elapsed_ms = (time.perf_counter() - start) * 1000
    
    # We expect 200. Anything else is a failure
    if response.status_code != 200:
        print(f"  [{label}] Error {response.status_code}: {response.text}")
    else:
        print(f"  [{label}] Status: {response.status_code} | Time: {elapsed_ms:.2f} ms")
        
    return elapsed_ms

async def run_benchmark():
    # Make sure your backend server is running on localhost:8000 before running this!
    async with httpx.AsyncClient(timeout=40.0) as client:
        print("--- AUTHENTICATING ---")
        token = await get_token(client)
        if not token:
            print("Cannot proceed without token.")
            return

        print("\n--- COLD START (Cache Miss) ---")
        # Ensure we slightly offset coordinates to force a fresh cache miss if tested repeatedly
        global LAT
        LAT += 0.0001
        
        cold_time = await make_request(client, "Cold Start", token)

        print("\n--- WARMING UP CACHE (Cache Hits) ---")
        latencies = []
        for i in range(WARM_REQUESTS):
            latencies.append(await make_request(client, f"Warmup {i+1}", token))
        
        avg_warm = statistics.mean(latencies)
        reduction = ((cold_time - avg_warm) / cold_time) * 100 if cold_time > 0 else 0

        print("\n--- RESULTS ---")
        print(f"Cold Start Response Time (Miss): {cold_time:.2f} ms")
        print(f"Average Cache Hit Response Time: {avg_warm:.2f} ms")
        print(f"Median Cache Hit Time: {statistics.median(latencies):.2f} ms")
        print(f"Fastest Hit: {min(latencies):.2f} ms")
        print(f"Slowest Hit: {max(latencies):.2f} ms")
        print(f"--> REDUCED LATENCY BY: {reduction:.2f}%")

if __name__ == "__main__":
    asyncio.run(run_benchmark())