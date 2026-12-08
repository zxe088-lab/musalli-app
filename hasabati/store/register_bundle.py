"""Register the bundle id com.zxe088.hasabati in the Apple Developer account (idempotent)."""
import sys, time, json, os, jwt, requests
B = "com.zxe088.hasabati"
now = int(time.time())
t = jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": now, "exp": now + 900, "aud": "appstoreconnect-v1"},
               os.environ["ASC_KEY_P8"], algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})
H = {"Authorization": "Bearer " + t, "Content-Type": "application/json"}
r = requests.get(f"https://api.appstoreconnect.apple.com/v1/bundleIds?filter[identifier]={B}", headers=H, timeout=60)
r.raise_for_status()
found = [d for d in r.json()["data"] if d["attributes"]["identifier"] == B]
if found:
    a = found[0]["attributes"]; print("exists:", a["name"], a["identifier"], a["platform"])
    if a["name"].startswith("XC "):
        requests.patch(f"https://api.appstoreconnect.apple.com/v1/bundleIds/{found[0]['id']}", headers=H, timeout=60,
                       data=json.dumps({"data": {"type": "bundleIds", "id": found[0]["id"], "attributes": {"name": "Hasabati"}}}))
    sys.exit(0)
r = requests.post("https://api.appstoreconnect.apple.com/v1/bundleIds", headers=H, timeout=60, data=json.dumps(
    {"data": {"type": "bundleIds", "attributes": {"identifier": B, "name": "Hasabati", "platform": "IOS"}}}))
print(r.status_code, r.text[:400]); r.raise_for_status()
