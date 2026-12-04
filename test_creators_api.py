#!/usr/bin/env python3
"""
Test whether your Amazon Creators API credential works. No pip packages.

Setup (one time): get Credential ID + Credential Secret from
  Associates Central -> Tools -> CreatorsAPI -> Create Application -> Create Credential
(The secret is shown once. If you lost it, generate a new credential.)

Then run, either:
  set CREATORS_ID / CREATORS_SECRET in your shell, or
  create a file creds.env next to this script:
      CREATORS_ID=amzn1.creators.xxxx
      CREATORS_SECRET=xxxxxxxx

  python3 test_creators_api.py

Exit codes:  0 = working   2 = credential rejected   3 = not eligible (10-sales gate)
             4 = network/other
"""
import json, os, sys, urllib.error, urllib.request

TOKEN_URL = "https://api.amazon.com/auth/o2/token"   # NA (v3.1). EU: api.amazon.co.uk, FE: api.amazon.co.jp
API_URL = "https://creatorsapi.amazon/catalog/v1/getItems"
MARKETPLACE = "www.amazon.com"
PARTNER_TAG = os.environ.get("PARTNER_TAG", "binqo72-20")
TEST_ASINS = ["B09B2SBHQK", "B09B8V1LZ3"]           # Amazon's own doc sample ASINs


def load_creds():
    cid = os.environ.get("CREATORS_ID", "").strip()
    sec = os.environ.get("CREATORS_SECRET", "").strip()
    if cid and sec:
        return cid, sec
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "creds.env")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k in ("CREATORS_ID", "CREATOR_ID", "CLIENT_ID"):
                cid = v
            elif k in ("CREATORS_SECRET", "CREATOR_SECRET", "CLIENT_SECRET"):
                sec = v
    return cid, sec


def post(url, payload, headers, timeout=30):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", **headers},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "ignore"), None
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "ignore"), None
    except Exception as e:
        return 0, "", f"{type(e).__name__}: {e}"


def explain_token_failure(status, body):
    b = body.lower()
    if "invalid_client" in b:
        return ("Credential rejected → the Credential ID or Secret is wrong, or the "
                "application was deleted. Re-create the credential in Associates Central.")
    if "unauthorized_client" in b or "access_denied" in b:
        return ("Credential is valid but the account is not authorised for Creators API. "
                "This is the eligibility gate: 10 qualifying sales in the last 30 days.")
    if "invalid_grant" in b:
        return "Scope/grant rejected — wrong token endpoint region for your credential version."
    if status == 0:
        return "No response — network/DNS blocked from this machine."
    return "Unrecognised error; body above is the raw response."


def main():
    print("=== Creators API diagnostic ===")
    cid, sec = load_creds()
    if not cid or not sec:
        print("\nNo credential found.")
        print("Create creds.env with:")
        print("  CREATORS_ID=your_credential_id")
        print("  CREATORS_SECRET=your_credential_secret")
        print("\nGet them at: Associates Central -> Tools -> CreatorsAPI -> Create Application")
        return 2

    print(f"credential id : {cid[:14]}...{cid[-4:] if len(cid) > 18 else ''}")
    print(f"partner tag   : {PARTNER_TAG}")
    print(f"token endpoint: {TOKEN_URL}")

    # --- step 1: token ---
    print("\n[1/2] requesting access token ...")
    st, body, neterr = post(TOKEN_URL, {
        "grant_type": "client_credentials",
        "client_id": cid,
        "client_secret": sec,
        "scope": "creatorsapi::default",
    }, {})
    if neterr:
        print(f"  FAILED ({neterr})")
        return 4
    if st != 200:
        print(f"  HTTP {st}: {body[:400]}")
        print(f"  -> {explain_token_failure(st, body)}")
        return 3 if ("unauthorized_client" in body.lower() or "access_denied" in body.lower()) else 2

    tok = json.loads(body)
    access = tok.get("access_token", "")
    print(f"  OK — token_type={tok.get('token_type')} expires_in={tok.get('expires_in')}s "
          f"scope={tok.get('scope')}")
    if not access:
        print("  no access_token in response")
        return 2

    # --- step 2: getItems ---
    print("\n[2/2] calling getItems for", ", ".join(TEST_ASINS), "...")
    st, body, neterr = post(API_URL, {
        "itemIds": TEST_ASINS,
        "itemIdType": "ASIN",
        "marketplace": MARKETPLACE,
        "partnerTag": PARTNER_TAG,
        "resources": ["itemInfo.title", "images.primary.small", "offersV2.listings.price"],
    }, {"Authorization": f"Bearer {access}", "x-marketplace": MARKETPLACE})

    if neterr:
        print(f"  FAILED ({neterr})")
        return 4
    print(f"  HTTP {st}")

    if st != 200:
        print(f"  body: {body[:500]}")
        if "AccessDenied" in body or "not eligible" in body.lower():
            print("  -> Credential authenticates, but the account is below the Creators API "
                  "eligibility gate (10 qualifying sales in 30 days).")
            return 3
        print("  -> API rejected the call; see body above.")
        return 2

    data = json.loads(body)
    items = (data.get("itemsResult") or {}).get("items") or []
    errors = data.get("errors") or []
    print(f"  items returned: {len(items)}")
    for it in items[:5]:
        title = ((it.get("itemInfo") or {}).get("title") or {}).get("displayValue", "")
        img = (((it.get("images") or {}).get("primary") or {}).get("small") or {}).get("url", "")
        print(f"   - {it.get('asin')}  {title[:60]}")
        print(f"     image: {img[:80]}")
    if errors:
        print(f"  per-item errors: {len(errors)}")
        for e in errors[:3]:
            print("   !", json.dumps(e)[:160])

    if items:
        print("\nRESULT: working. You can enable bulk product data.")
        return 0
    print("\nRESULT: authenticated but no items — check partnerTag is approved for www.amazon.com.")
    return 2


if __name__ == "__main__":
    sys.exit(main())
