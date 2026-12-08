"""Fill the App Store page of «حاسباتي» through the App Store Connect API.

Everything except the final "Submit for Review" tap and the App Privacy
questionnaire (Apple offers no API for it). Each step logs and carries on,
so one failure does not stop the rest.
Env: ASC_KEY_ID, ASC_ISSUER_ID, ASC_KEY_P8, REVIEW_* (optional).
"""
import hashlib, json, os, sys, time, pathlib
import jwt, requests

HERE = pathlib.Path(os.getenv("APP_STORE_DIR") or pathlib.Path(__file__).parent)
CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
BUNDLE = CFG["bundle"]
LOCALE = CFG.get("locale", "ar-SA")
API = "https://api.appstoreconnect.apple.com"
PRIVACY_URL = CFG["privacy_url"]
SUPPORT_URL = CFG["support_url"]
SHOTS = pathlib.Path(os.getenv("SCREENSHOTS_DIR") or HERE / "screenshots")
META = {k: CFG[k] for k in ("name", "subtitle", "keywords", "promo")}
META["description"] = (HERE / "description.txt").read_text(encoding="utf-8").strip()
problems = []


def token():
    now = int(time.time())
    return jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": now, "exp": now + 1100,
                       "aud": "appstoreconnect-v1"}, os.environ["ASC_KEY_P8"],
                      algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})


def call(method, path, body=None, ok=(200, 201, 204)):
    r = requests.request(method, path if path.startswith("http") else API + path,
                         headers={"Authorization": "Bearer " + token(), "Content-Type": "application/json"},
                         data=json.dumps(body) if body is not None else None, timeout=60)
    if r.status_code not in ok:
        raise RuntimeError(f"{method} {path} -> {r.status_code}: {r.text[:5000]}")
    return r.json() if r.text else {}


def step(name):
    def wrap(fn):
        def run(*a):
            print(f"\n== {name}")
            try:
                out = fn(*a); print("   ok"); return out
            except Exception as e:  # noqa: BLE001
                print("   FAILED:", e); problems.append(f"{name}: {e}")
        return run
    return wrap


def find_app():
    d = call("GET", f"/v1/apps?filter[bundleId]={BUNDLE}")["data"]
    if not d:
        sys.exit(f"::error::No app with bundle id {BUNDLE} in App Store Connect yet. Create it first (Apps → + → New App).")
    print("app id:", d[0]["id"], d[0]["attributes"]["name"])
    return d[0]["id"]


@step("Content rights")
def content_rights(app):
    call("PATCH", f"/v1/apps/{app}", {"data": {"type": "apps", "id": app,
         "attributes": {"contentRightsDeclaration": "DOES_NOT_USE_THIRD_PARTY_CONTENT"}}})


@step("Category + app info (name, subtitle, privacy URL)")
def app_info(app):
    infos = call("GET", f"/v1/apps/{app}/appInfos")["data"]
    info = next((i for i in infos if i["attributes"].get("appStoreState") != "READY_FOR_SALE"), infos[0])
    call("PATCH", f"/v1/appInfos/{info['id']}", {"data": {"type": "appInfos", "id": info["id"], "relationships": {
        "primaryCategory": {"data": {"type": "appCategories", "id": CFG["category"]}},
        "secondaryCategory": {"data": {"type": "appCategories", "id": CFG["category2"]}}}}})
    locs = call("GET", f"/v1/appInfos/{info['id']}/appInfoLocalizations")["data"]
    attrs = {"name": META["name"], "subtitle": META["subtitle"], "privacyPolicyUrl": PRIVACY_URL}
    loc = next((l for l in locs if l["attributes"]["locale"] == LOCALE), None)
    if loc:
        call("PATCH", f"/v1/appInfoLocalizations/{loc['id']}", {"data": {"type": "appInfoLocalizations", "id": loc["id"], "attributes": attrs}})
    else:
        call("POST", "/v1/appInfoLocalizations", {"data": {"type": "appInfoLocalizations", "attributes": {"locale": LOCALE, **attrs},
             "relationships": {"appInfo": {"data": {"type": "appInfos", "id": info["id"]}}}}})
    return info["id"]


@step("Age rating 4+")
def age_rating(info):
    import re
    d = call("GET", f"/v1/appInfos/{info}/ageRatingDeclaration")["data"]
    skip = {"kidsAgeBand", "ageRatingOverride", "ageRatingOverrideV2", "koreaAgeRatingOverride", "developerAgeRatingInfoUrl", "gracRatingClassificationNumber"}
    attrs = {k: (False if isinstance(v, bool) else "NONE") for k, v in d["attributes"].items() if k not in skip and (isinstance(v, (bool, str)) or v is None)}
    for _ in range(6):
        try:
            out = call("PATCH", f"/v1/ageRatingDeclarations/{d['id']}", {"data": {"type": "ageRatingDeclarations", "id": d["id"], "attributes": attrs}})
            print("   now:", json.dumps(out["data"]["attributes"], ensure_ascii=False))
            return
        except RuntimeError as e:
            fixed = False
            for name, want in re.findall(r"attribute '(\w+)'\. Expected an? (\w+)", str(e)):
                attrs[name] = False if want == "BOOLEAN" else "NONE"; fixed = True
            for name in re.findall(r"'(\w+)' (?:is not (?:a valid|an allowed)|cannot be set)", str(e)):
                attrs.pop(name, None); fixed = True
            if not fixed:
                raise


def version(app):
    vs = call("GET", f"/v1/apps/{app}/appStoreVersions?filter[platform]=IOS")["data"]
    v = next(v for v in vs if v["attributes"]["appStoreState"] in ("PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED"))
    print("version:", v["attributes"]["versionString"], v["attributes"]["appStoreState"])
    return v["id"]


@step("Version details + Arabic text")
def version_text(ver):
    call("PATCH", f"/v1/appStoreVersions/{ver}", {"data": {"type": "appStoreVersions", "id": ver,
         "attributes": {"copyright": CFG["copyright"], "releaseType": "AFTER_APPROVAL"}}})
    locs = call("GET", f"/v1/appStoreVersions/{ver}/appStoreVersionLocalizations")["data"]
    attrs = {"description": META["description"], "keywords": META["keywords"], "promotionalText": META["promo"], "supportUrl": SUPPORT_URL}
    loc = next((l for l in locs if l["attributes"]["locale"] == LOCALE), None)
    if loc:
        call("PATCH", f"/v1/appStoreVersionLocalizations/{loc['id']}", {"data": {"type": "appStoreVersionLocalizations", "id": loc["id"], "attributes": attrs}})
        return loc["id"]
    return call("POST", "/v1/appStoreVersionLocalizations", {"data": {"type": "appStoreVersionLocalizations",
                "attributes": {"locale": LOCALE, **attrs}, "relationships": {"appStoreVersion": {"data": {"type": "appStoreVersions", "id": ver}}}}})["data"]["id"]


@step("Screenshots (iPhone 6.9\")")
def screenshots(loc):
    sets = call("GET", f"/v1/appStoreVersionLocalizations/{loc}/appScreenshotSets")["data"]
    s = next((x for x in sets if x["attributes"]["screenshotDisplayType"] == "APP_IPHONE_67"), None)
    if s:
        for old in call("GET", f"/v1/appScreenshotSets/{s['id']}/appScreenshots")["data"]:
            call("DELETE", f"/v1/appScreenshots/{old['id']}")
    else:
        s = call("POST", "/v1/appScreenshotSets", {"data": {"type": "appScreenshotSets", "attributes": {"screenshotDisplayType": "APP_IPHONE_67"},
                 "relationships": {"appStoreVersionLocalization": {"data": {"type": "appStoreVersionLocalizations", "id": loc}}}}})["data"]
    for f in sorted(SHOTS.glob("*.png")):
        b = f.read_bytes()
        sh = call("POST", "/v1/appScreenshots", {"data": {"type": "appScreenshots", "attributes": {"fileName": f.name, "fileSize": len(b)},
                  "relationships": {"appScreenshotSet": {"data": {"type": "appScreenshotSets", "id": s["id"]}}}}})["data"]
        for op in sh["attributes"]["uploadOperations"]:
            part = b[op["offset"]:op["offset"] + op["length"]]
            r = requests.request(op["method"], op["url"], data=part, headers={h["name"]: h["value"] for h in op["requestHeaders"]}, timeout=120)
            r.raise_for_status()
        call("PATCH", f"/v1/appScreenshots/{sh['id']}", {"data": {"type": "appScreenshots", "id": sh["id"],
             "attributes": {"uploaded": True, "sourceFileChecksum": hashlib.md5(b).hexdigest()}}})
        print("   uploaded", f.name)


@step("Price: free")
def price(app):
    pts = call("GET", f"/v1/apps/{app}/appPricePoints?filter[territory]=USA&limit=200")["data"]
    free = next(p for p in pts if float(p["attributes"]["customerPrice"]) == 0)
    call("POST", "/v1/appPriceSchedules", {"data": {"type": "appPriceSchedules", "relationships": {
        "app": {"data": {"type": "apps", "id": app}},
        "baseTerritory": {"data": {"type": "territories", "id": "USA"}},
        "manualPrices": {"data": [{"type": "appPrices", "id": "${p0}"}]}}},
        "included": [{"type": "appPrices", "id": "${p0}", "attributes": {"startDate": None},
                      "relationships": {"appPricePoint": {"data": {"type": "appPricePoints", "id": free["id"]}}}}]})


@step("Availability: all countries")
def availability(app):
    terr = call("GET", "/v1/territories?limit=200")["data"]
    inc = [{"type": "territoryAvailabilities", "id": f"${{t{t['id']}}}", "attributes": {"available": True},
            "relationships": {"territory": {"data": {"type": "territories", "id": t["id"]}}}} for t in terr]
    call("POST", "/v2/appAvailabilities", {"data": {"type": "appAvailabilities", "attributes": {"availableInNewTerritories": True},
         "relationships": {"app": {"data": {"type": "apps", "id": app}},
                           "territoryAvailabilities": {"data": [{"type": i["type"], "id": i["id"]} for i in inc]}}}, "included": inc}, ok=(201, 409))


@step("Review contact")
def review(ver):
    attrs = {"contactFirstName": "Khalid", "contactLastName": "Alnashri",
             "contactEmail": os.getenv("REVIEW_EMAIL") or "Zxe088@gmail.com", "contactPhone": os.getenv("REVIEW_PHONE") or "+966530927801",
             "demoAccountRequired": False,
             "notes": (HERE / "review_notes.txt").read_text(encoding="utf-8").strip()}
    attrs = {k: v for k, v in attrs.items() if v != ""}
    try:
        d = call("GET", f"/v1/appStoreVersions/{ver}/appStoreReviewDetail").get("data")
    except RuntimeError:
        d = None
    if d:
        call("PATCH", f"/v1/appStoreReviewDetails/{d['id']}", {"data": {"type": "appStoreReviewDetails", "id": d["id"], "attributes": attrs}})
    else:
        call("POST", "/v1/appStoreReviewDetails", {"data": {"type": "appStoreReviewDetails", "attributes": attrs,
             "relationships": {"appStoreVersion": {"data": {"type": "appStoreVersions", "id": ver}}}}})


@step("Attach newest processed build")
def build(app, ver):
    for _ in range(40):
        bs = call("GET", f"/v1/builds?filter[app]={app}&sort=-uploadedDate&limit=1")["data"]
        if bs and bs[0]["attributes"]["processingState"] == "VALID":
            call("PATCH", f"/v1/appStoreVersions/{ver}/relationships/build", {"data": {"type": "builds", "id": bs[0]["id"]}})
            print("   build", bs[0]["attributes"]["version"]); return
        print("   waiting for build processing…", bs[0]["attributes"]["processingState"] if bs else "no build yet")
        time.sleep(45)
    raise RuntimeError("no processed build after 30 minutes")


@step("Submit for review")
def submit(app, ver):
    subs = call("GET", f"/v1/reviewSubmissions?filter[app]={app}&filter[state]=READY_FOR_REVIEW,UNRESOLVED_ISSUES")["data"]
    sub = subs[0] if subs else call("POST", "/v1/reviewSubmissions", {"data": {"type": "reviewSubmissions",
          "attributes": {"platform": "IOS"}, "relationships": {"app": {"data": {"type": "apps", "id": app}}}}})["data"]
    try:
        call("POST", "/v1/reviewSubmissionItems", {"data": {"type": "reviewSubmissionItems", "relationships": {
            "reviewSubmission": {"data": {"type": "reviewSubmissions", "id": sub["id"]}},
            "appStoreVersion": {"data": {"type": "appStoreVersions", "id": ver}}}}})
    except RuntimeError as e:
        print("   item:", str(e)[:3000])
        if "already" not in str(e).lower():
            raise
    call("PATCH", f"/v1/reviewSubmissions/{sub['id']}", {"data": {"type": "reviewSubmissions", "id": sub["id"], "attributes": {"submitted": True}}})
    print("   SUBMITTED for review")


if __name__ == "__main__":
    app = find_app()
    if os.getenv("SUBMIT_ONLY") == "1":
        vs = call("GET", f"/v1/apps/{app}/appStoreVersions?filter[platform]=IOS")["data"]
        ready = [v for v in vs if v["attributes"]["appStoreState"] in ("PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED")]
        if not ready:
            print("Nothing to submit:", [(v["attributes"]["versionString"], v["attributes"]["appStoreState"]) for v in vs]); sys.exit(0)
        submit(app, ready[0]["id"])
        sys.exit(1 if problems else 0)
    content_rights(app)
    info = app_info(app)
    if info:
        age_rating(info)
    ver = version(app)
    loc = version_text(ver)
    if loc:
        screenshots(loc)
    price(app)
    availability(app)
    review(ver)
    build(app, ver)
    if os.getenv("SUBMIT") == "1" and not problems:
        submit(app, ver)
    print("\n" + ("Problems:\n- " + "\n- ".join(problems) if problems else "All steps done."))
    print("Left for you in App Store Connect: App Privacy → «Data Not Collected», then Add for Review → Submit.")
    sys.exit(1 if problems else 0)
