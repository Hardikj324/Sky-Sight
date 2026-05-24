import requests
import time
from colorama import Fore, Style, init

init(autoreset=True)

BASE_URL = "http://127.0.0.1:8000"
USER_EMAIL = "benchmark_test@example.com"
USER_PASSWORD = "password123"

def get_token():
    import uuid
    u_id = uuid.uuid4().hex[:8]
    unique_email = f"bench_{u_id}@example.com"
    password = "password123"
    
    # 1. Signup
    signup_res = requests.post(f"{BASE_URL}/api/auth/signup", json={
        "email": unique_email,
        "password": password,
        "name": f"Bench User {u_id}"
    })
    
    if signup_res.status_code != 200:
        print(f"Signup failed: {signup_res.text}")
        return None

    # 2. Login
    login_res = requests.post(f"{BASE_URL}/api/auth/login", json={
        "email": unique_email,
        "password": password
    })
    
    if login_res.status_code != 200:
        print(f"Login failed: {login_res.text}")
        return None
        
    token = login_res.json()["access_token"]
    
    # 3. Save 4 locations
    requests.patch(f"{BASE_URL}/api/weather/save-locations", 
                  headers={"Authorization": f"Bearer {token}"}, 
                  json={"slot1": "London", "slot2": "Mumbai", "slot3": "Tokyo", "slot4": "New York"})
    
    return token

def benchmark_saved():
    print(f"\n{Fore.CYAN}--- STARTING MULTI-CITY BENCHMARK (BASELINE) ---{Style.RESET_ALL}")
    token = get_token()
    headers = {"Authorization": f"Bearer {token}"}
    
    # Warm up call (to ensure geocoding etc might have some base cache if applicable)
    # But since we want to measure the UNOPTIMIZED state, we just go for it.
    
    print(f"Requesting weather for 4 cities sequentially...")
    
    start_time = time.perf_counter()
    res = requests.get(f"{BASE_URL}/api/weather/saved-locations", headers=headers)
    end_time = time.perf_counter()
    
    latency_ms = (end_time - start_time) * 1000
    
    if res.status_code == 200:
        data = res.json()
        city_count = len(data.get('locations', []))
        print(f"✅ Status: 200 | Locations Found: {city_count}")
        print(f"{Fore.YELLOW}Total Latency: {latency_ms:.2f} ms{Style.RESET_ALL}")
        
        if city_count > 0:
            avg = latency_ms / city_count
            print(f"Roughly {avg:.2f} ms per city (Sequential processing bottleneck)")
    else:
        print(f"❌ Error: {res.status_code} | {res.text}")

if __name__ == "__main__":
    benchmark_saved()
