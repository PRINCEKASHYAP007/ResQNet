"""Live API integration verification against PostgreSQL."""

import json
import time
import urllib.request


def request(method, path, data=None, token=None):
    url = f"http://localhost:8000{path}"
    body = json.dumps(data).encode() if data else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req) as resp:
        return resp.status, json.loads(resp.read().decode())


def run_live_verification():
    print("1. Testing Citizen Registration...")
    email = f"live_citizen_{int(time.time())}@example.com"
    status, user = request(
        "POST",
        "/api/v1/auth/register",
        {"name": "Live Citizen", "email": email, "password": "Password123!"},
    )
    print(f"   Registered: {user['email']} with role: {user['role']} (status: {status})")
    assert status == 201
    assert user["role"] == "citizen"

    print("2. Testing Citizen Login...")
    status, token_data = request(
        "POST",
        "/api/v1/auth/login",
        {"email": email, "password": "Password123!"},
    )
    citizen_token = token_data["access_token"]
    print(f"   Login successful, token received. (status: {status})")

    print("3. Testing /me endpoint...")
    status, me = request("GET", "/api/v1/auth/me", token=citizen_token)
    print(f"   Current user: {me['name']} ({me['role']})")
    assert me["email"] == email

    print("4. Testing Coordinator Login with Seeded User...")
    status, coord_token_data = request(
        "POST",
        "/api/v1/auth/login",
        {"email": "coordinator@disaster.local", "password": "CoordPass@123"},
    )
    coord_token = coord_token_data["access_token"]
    print(f"   Coordinator logged in. (status: {status})")

    print("5. Testing Disaster Event Creation by Coordinator...")
    status, disaster = request(
        "POST",
        "/api/v1/disasters",
        {
            "name": "Monsoon Flash Flood Alpha",
            "hazard_type": "flood",
            "severity": "high",
            "latitude": 19.0760,
            "longitude": 72.8777,
            "location_name": "Mumbai Coast",
            "radius_km": 15.0,
        },
        token=coord_token,
    )
    disaster_id = disaster["id"]
    print(f"   Disaster created: #{disaster_id} {disaster['name']} (status: {status})")
    assert status == 201

    print("6. Testing Citizen Submitting Hazard Report...")
    status, hazard = request(
        "POST",
        "/api/v1/hazards",
        {
            "disaster_id": disaster_id,
            "title": "Bridge Submerged on Link Road",
            "hazard_type": "flood",
            "severity": "critical",
            "latitude": 19.0800,
            "longitude": 72.8800,
            "location_name": "Link Road Bridge",
        },
        token=citizen_token,
    )
    hazard_id = hazard["id"]
    print(f"   Hazard reported: #{hazard_id} {hazard['title']} (status: {status})")
    assert status == 201

    print("7. Testing Coordinator Safe Location Creation...")
    status, shelter = request(
        "POST",
        "/api/v1/safe-locations",
        {
            "disaster_id": disaster_id,
            "name": "Central High School Evacuation Shelter",
            "type": "shelter",
            "latitude": 19.0900,
            "longitude": 72.8700,
            "address": "42 Station Road",
            "capacity": 500,
            "current_occupancy": 45,
        },
        token=coord_token,
    )
    print(f"   Safe location created: #{shelter['id']} {shelter['name']} (status: {status})")
    assert status == 201

    print("8. Testing Citizen Listing Active Safe Locations...")
    status, locations = request(
        "GET",
        f"/api/v1/safe-locations?disaster_id={disaster_id}",
        token=citizen_token,
    )
    print(f"   Listed {len(locations)} safe locations for disaster #{disaster_id}")
    assert len(locations) >= 1

    print("\nALL LIVE END-TO-END POSTGRESQL API TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    run_live_verification()
