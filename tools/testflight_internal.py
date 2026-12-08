"""Make the newest «حاسباتي» build appear in the TestFlight app: internal group + same testers as المؤذّن."""
import json, os, time, jwt, requests
API = "https://api.appstoreconnect.apple.com"
now = int(time.time())
T = jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": now, "exp": now + 1100, "aud": "appstoreconnect-v1"},
               os.environ["ASC_KEY_P8"], algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})
H = {"Authorization": "Bearer " + T, "Content-Type": "application/json"}
def call(m, p, b=None):
    r = requests.request(m, API + p, headers=H, data=json.dumps(b) if b else None, timeout=60)
    print(m, p, r.status_code, "" if r.ok else r.text[:800]); return r.json() if r.text else {}
app = lambda bid: call("GET", f"/v1/apps?filter[bundleId]={bid}")["data"][0]["id"]
has, mu = app("com.zxe088.hasabati"), app("com.zxe088.almuadhin")
testers = set()
for g in call("GET", f"/v1/apps/{mu}/betaGroups")["data"]:
    testers |= {t["id"] for t in call("GET", f"/v1/betaGroups/{g['id']}/betaTesters")["data"]}
print("testers copied from Muadhin:", len(testers))
groups = [g for g in call("GET", f"/v1/apps/{has}/betaGroups")["data"] if g["attributes"]["isInternalGroup"]]
gid = groups[0]["id"] if groups else call("POST", "/v1/betaGroups", {"data": {"type": "betaGroups",
      "attributes": {"name": "Internal", "isInternalGroup": True, "hasAccessToAllBuilds": True},
      "relationships": {"app": {"data": {"type": "apps", "id": has}}}}})["data"]["id"]
if testers:
    call("POST", f"/v1/betaGroups/{gid}/relationships/betaTesters", {"data": [{"type": "betaTesters", "id": i} for i in testers]})
b = call("GET", f"/v1/builds?filter[app]={has}&sort=-uploadedDate&limit=1")["data"][0]
print("build", b["attributes"]["version"], b["attributes"]["processingState"], "expired:", b["attributes"]["expired"])
call("POST", f"/v1/betaGroups/{gid}/relationships/builds", {"data": [{"type": "builds", "id": b["id"]}]})
print("group testers now:", len(call("GET", f"/v1/betaGroups/{gid}/betaTesters")["data"]))
