"""Print what is still missing on the App Store pages of the account's apps (read-only)."""
import os, time, jwt, requests
now = int(time.time())
T = jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": now, "exp": now + 1100, "aud": "appstoreconnect-v1"},
               os.environ["ASC_KEY_P8"], algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})
def g(p):
    r = requests.get("https://api.appstoreconnect.apple.com" + p, headers={"Authorization": "Bearer " + T}, timeout=60)
    return r.json() if r.ok else {"error": r.status_code, "text": r.text[:200]}
for app in g("/v1/apps")["data"]:
    a = app["attributes"]; i = app["id"]
    print(f"\n#### {a['name']} | {a['bundleId']} | {a['primaryLocale']} | rights={a.get('contentRightsDeclaration')}")
    for v in g(f"/v1/apps/{i}/appStoreVersions")["data"]:
        va = v["attributes"]; print(" version", va["versionString"], va["appStoreState"], "copyright=", va.get("copyright"))
        b = g(f"/v1/appStoreVersions/{v['id']}/build").get("data")
        print("  build:", b and b["attributes"]["version"])
        for l in g(f"/v1/appStoreVersions/{v['id']}/appStoreVersionLocalizations")["data"]:
            la = l["attributes"]
            sets = g(f"/v1/appStoreVersionLocalizations/{l['id']}/appScreenshotSets")["data"]
            shots = {s["attributes"]["screenshotDisplayType"]: len(g(f"/v1/appScreenshotSets/{s['id']}/appScreenshots")["data"]) for s in sets}
            print("  loc", la["locale"], "desc", len(la.get("description") or ""), "kw", bool(la.get("keywords")), "support", la.get("supportUrl"), "shots", shots)
        rd = g(f"/v1/appStoreVersions/{v['id']}/appStoreReviewDetail")
        print("  review:", (rd.get("data") or {}).get("attributes"))
    for inf in g(f"/v1/apps/{i}/appInfos")["data"]:
        for l in g(f"/v1/appInfos/{inf['id']}/appInfoLocalizations")["data"]:
            print("  info", l["attributes"]["locale"], l["attributes"].get("name"), "| privacy:", l["attributes"].get("privacyPolicyUrl"))
    bs = g(f"/v1/builds?filter[app]={i}&sort=-uploadedDate&limit=3")["data"]
    print("  builds:", [(b["attributes"]["version"], b["attributes"]["processingState"], b["attributes"]["uploadedDate"][:10]) for b in bs])
