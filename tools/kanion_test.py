#!/usr/bin/env python3
"""Test standalone pentru cloud-ul K-Premium (Kanion) - doar citire.

Pași: login -> cloud_url_get -> refresh_tokens -> get_things -> (opțional) shadow.
Nu trimite nicio comandă către aer.

Rulare:
    python3 kanion_test.py                 # cere email + parolă
    pip3 install boto3 && python3 kanion_test.py --shadow   # citește și starea

Parola nu e salvată nicăieri; tokenurile sunt afișate trunchiat.
"""
import argparse
import base64
import getpass
import hashlib
import json
import random
import string
import sys
import time
import urllib.request

# Valori extrase din APK-ul K-Premium (com.kanion.odm, assets/host_odm.json + IotInitialize)
LOGIN_URL = "https://pa.hbr-cloud.com/account/login?clientId=55846917"  # server EU (include RO)
CLOUD_URL_GET = "https://prod-kpre.hbr-cloud.com/v3/global/cloud_url_get"
APP_ID = "wx6e1af3fa84fbe523"


def post(url, payload, headers=None):
    h = {"user-agent": "Android", "content-type": "application/json; charset=UTF-8"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def short(s):
    s = str(s or "")
    return s[:8] + "..." if len(s) > 12 else s


def jwt_sub(token):
    part = token.split(".")[1]
    part += "=" * (-len(part) % 4)
    return json.loads(base64.urlsafe_b64decode(part))["sub"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user")
    ap.add_argument("--shadow", action="store_true", help="citește starea prin AWS IoT (necesită boto3)")
    a = ap.parse_args()
    user = a.user or input("Email K-Premium: ").strip()
    pw = getpass.getpass("Parolă: ")

    print("\n[1] login", LOGIN_URL)
    r = post(LOGIN_URL, {
        "equipment": 2, "password": hashlib.md5(pw.encode()).hexdigest(), "osType": 1,
        "username": user, "clientVersion": "4.8.1", "osVersion": "6.0",
        "deviceModel": "Android", "captchaRule": 2, "channel": "app",
    }, {"th_platform": "android", "th_version": "4.8.1", "th_appbulid": "830"})
    if r.get("status") != 1:
        sys.exit(f"  login eșuat: {r}")
    token = r["token"]
    username = r["user"]["username"]
    print("  OK, user intern:", username, "| țară:", r["user"].get("countryAbbr") or r["user"].get("country_abbr"))

    print("[2] cloud_url_get", CLOUD_URL_GET)
    c = post(CLOUD_URL_GET, {"ssoId": username, "ssoToken": token})
    if not c.get("data"):
        sys.exit(f"  eșuat: {c}")
    d = c["data"]
    for k in ("cloud_region", "cloud_url", "device_url", "sso_url", "cloud_url_emq"):
        print(f"  {k}: {d.get(k)}")

    print("[3] refresh_tokens")
    t = post(d["cloud_url"] + "/v3/auth/refresh_tokens", {"userId": username, "ssoToken": token, "appId": APP_ID})
    if not t.get("data"):
        sys.exit(f"  eșuat: {t}")
    td = t["data"]
    saas = td.get("saasToken") or td.get("saas_token")
    cognito = td.get("cognitoToken") or td.get("cognito_token")
    print("  saasToken:", short(saas), "| cognitoToken:", short(cognito), "| mqtt:", td.get("mqttEndpoint") or td.get("mqtt_endpoint"))

    print("[4] get_things")
    ts, nonce = str(int(time.time() * 1000)), "".join(random.choices(string.ascii_lowercase + string.digits, k=16))
    sign = hashlib.md5((ts + nonce + saas).encode()).hexdigest()
    g = post(d["device_url"] + "/v3/user/get_things", {}, {
        "platform": "android", "appversion": "5.4.1", "thomeversion": "4.8.1", "accesstoken": saas,
        "accept-language": "en", "timestamp": ts, "nonce": nonce, "sign": sign,
    })
    things = g.get("data") or []
    if not things:
        sys.exit(f"  niciun device: {g}")
    for th in things:
        print("  -", json.dumps({k: th.get(k) for k in (
            "deviceId", "nickName", "deviceName", "platform", "category", "productKey",
            "firmwareVersion", "isOnline", "room", "type")}, ensure_ascii=False))

    if not a.shadow:
        print("\nGata. Rulează cu --shadow ca să citești și starea aerului.")
        return

    print("[5] AWS credentials + shadow")
    import boto3  # noqa: E402
    region = d["cloud_region"]
    ci = boto3.client("cognito-identity", region_name=region)
    cr = ci.get_credentials_for_identity(
        IdentityId=jwt_sub(cognito), Logins={"cognito-identity.amazonaws.com": cognito})["Credentials"]
    iot = boto3.client("iot-data", region_name=region, aws_access_key_id=cr["AccessKeyId"],
                       aws_secret_access_key=cr["SecretKey"], aws_session_token=cr["SessionToken"])
    for th in things:
        if th.get("platform") != "TCLIOT":
            continue
        s = json.loads(iot.get_thing_shadow(thingName=th["deviceId"])["payload"].read())
        print(f"\n  shadow {th['deviceId']} (reported):")
        print(json.dumps(s.get("state", {}).get("reported", {}), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
