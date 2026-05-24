import requests
import uuid

BASE_URL = "http://127.0.0.1:8000"

def setup_user():
    email = f"bench_{uuid.uuid4().hex[:8]}@example.com"
    password = "password123"
    
    print(f"--- CREATING USER: {email} ---")
    signup_res = requests.post(f"{BASE_URL}/api/auth/signup", json={
        "email": email,
        "password": password,
        "name": "Benchmark User"
    })
    
    if signup_res.status_code != 200:
        print(f"Signup failed: {signup_res.text}")
        return
    
    print("--- LOGGING IN ---")
    login_res = requests.post(f"{BASE_URL}/api/auth/login", data={
        "username": email,
        "password": password
    })
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    print("--- SAVING 4 LOCATIONS ---")
    # We choose geographically diverse cities to avoid accidental local caching if possible
    save_res = requests.patch(f"{BASE_URL}/api/weather/save-locations", headers=headers, json={
        "slot1": "London",
        "slot2": "Mumbai",
        "slot3": "Tokyo",
        "slot4": "New York"
    })
    
    if save_res.status_code == 200:
        print("✅ Successfully set up benchmark user with 4 cities.")
        print(f"TOKEN={token}") # Print for the benchmark script to reuse if needed
    else:
        print(f"Failed to save locations: {save_res.text}")

if __name__ == "__main__":
    setup_user()
