# Kanion co (K-Premium) → Home Assistant → Apple Home

## Concluzie fezabilitate (verificată pe APK-ul `com.kanion.odm`)

- K-Premium = aplicația **TCL Home rebrănduită** (cod `com.tcl.*`, pachet `com.kpre.premium`), pe un **tenant TCL separat** pe domeniul `hbr-cloud.com`.
- Protocolul e identic cu TCL: `/account/login` → `/v3/global/cloud_url_get` → `/v3/auth/refresh_tokens` → `/v3/user/get_things` → AWS IoT shadow.
- Diferă doar două URL-uri; `appId` e același:

| | TCL Home | K-Premium |
|---|---|---|
| Login | `https://pa.account.tcl.com/account/login?clientId=54148614` | `https://pa.hbr-cloud.com/account/login?clientId=55846917` |
| Cloud URLs | `https://prod-center.aws.tcljd.com/v3/global/cloud_url_get` | `https://prod-kpre.hbr-cloud.com/v3/global/cloud_url_get` |
| App ID | `wx6e1af3fa84fbe523` | `wx6e1af3fa84fbe523` |

Validat live cu un cont inventat: login-ul Kanion acceptă payload-ul TCL („Username is invalid” cu clientId-ul Kanion; „Client id is not registered” cu cel TCL).

**Unde stau datele:** AWS (login: Paris eu-west-3; API central: AWS US; IoT: regiunea dată de `cloud_url_get`, la TCL EU e Frankfurt). Nu servere în China.

**Control local:** aplicația nu are. UDP-ul (porturile 10074/10075) e folosit doar la pairing/descoperire; comenzile merg exclusiv prin AWS IoT. De verificat separat cu nmap pe IP-ul aerului.

## Pași

### 1. Test cont (pe Mac)
```bash
python3 tools/kanion_test.py                     # login + listă device-uri
pip3 install boto3 && python3 tools/kanion_test.py --shadow   # + starea aerului
```
Doar citește, nu trimite comenzi. Folosește contul K-Premium secundar (cu aerul partajat).

### 2. Home Assistant
1. HACS → Custom repositories → `https://github.com/nemesa/ha-tcl-home-unofficial-integration` (Integration) → instalează → restart HA.
2. Settings → Devices & services → Add integration → **TCL Home - Unofficial**.
3. Email/parolă contul K-Premium secundar, și schimbă:
   - App login URL: `https://pa.hbr-cloud.com/account/login?clientId=55846917`
   - Cloud URLs: `https://prod-kpre.hbr-cloud.com/v3/global/cloud_url_get`
   - App Id: lasă `wx6e1af3fa84fbe523`
4. Entitatea `climate.*` apare → HomeKit Bridge → include domeniul `climate` (sau doar entitatea) → apare în Apple Home.

### 3. Fallback
Dacă integrarea nu recunoaște modelul: trimite output-ul de la `kanion_test.py --shadow` și se face mapare/fork.
Plan B fără cloud: Broadlink RM4 mini + SmartIR (fără stare reală).
