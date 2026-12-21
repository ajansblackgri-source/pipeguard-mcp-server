import re, socket, httpx
import dns.resolver
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/v1/utils", tags=["Module 4: Global IBAN, VAT, GS1 & IP Risk"])

IBAN_LENGTHS = {
    "AL":28,"AD":24,"AT":20,"AZ":28,"BH":22,"BE":16,"BA":20,"BR":29,"BG":22,"CR":22,
    "HR":21,"CY":28,"CZ":24,"DK":18,"DO":28,"EE":20,"FO":18,"FI":18,"FR":27,"GE":22,
    "DE":22,"GI":23,"GR":27,"GL":18,"GT":28,"HU":28,"IS":26,"IE":22,"IL":23,"IT":27,
    "JO":30,"KZ":20,"KW":30,"LV":21,"LB":28,"LI":21,"LT":20,"LU":20,"MK":19,"MT":31,
    "MR":27,"MU":30,"MC":27,"MD":24,"ME":22,"NL":18,"NO":15,"PK":24,"PS":29,"PL":28,
    "PT":25,"QA":29,"RO":24,"SM":27,"SA":24,"RS":22,"SK":24,"SI":19,"ES":24,"SE":24,
    "CH":21,"TN":24,"TR":26,"AE":23,"GB":22,"VG":24
}

class IbanReq(BaseModel):
    iban: str = Field(..., min_length=10, max_length=42)

class Gs1Req(BaseModel):
    code: str = Field(..., min_length=7, max_length=20)

class VatReq(BaseModel):
    vat_number: str = Field(..., min_length=4, max_length=24)

class IpReq(BaseModel):
    ip: str = Field(..., min_length=3, max_length=64)


def _attach_receipt(result, payload_dict, check_type, verdict="CHECKED"):
    import json
    from receipt_signer import sign_receipt
    canonical = json.dumps(payload_dict, sort_keys=True, separators=(",", ":")).encode("utf-8")
    receipt = sign_receipt(canonical, verdict=verdict, check_type=check_type)
    if isinstance(result, dict):
        result["receipt"] = receipt
    return result

@router.post("/iban")
def validate_iban(req: IbanReq, authorization: str | None = Header(default=None)):
    from app import verify_and_consume, envelope
    acc_id, rem = verify_and_consume(authorization, "utils", 1)
    cleaned = re.sub(r"\s+", "", req.iban).upper()
    cc = cleaned[:2]
    expected_len = IBAN_LENGTHS.get(cc)
    if not expected_len or len(cleaned) != expected_len or not cleaned.isalnum():
        payload = {"iban": cleaned, "valid": False, "country": cc, "reason": "INVALID_LENGTH_OR_COUNTRY"}
        return _attach_receipt(envelope(acc_id, "utils", rem, payload), payload, "iban_check", "FAIL")
    rearranged = cleaned[4:] + cleaned[:4]
    numeric_str = "".join(str(ord(c) - 55) if c.isalpha() else c for c in rearranged)
    is_valid = (int(numeric_str) % 97) == 1
    payload = {
        "iban": cleaned,
        "valid": is_valid,
        "country": cc,
        "check_digits": cleaned[2:4],
        "bban": cleaned[4:],
        "reason": None if is_valid else "MOD97_CHECKSUM_FAILED"
    }
    return _attach_receipt(envelope(acc_id, "utils", rem, payload), payload, "iban_check", "PASS" if is_valid else "FAIL")

@router.post("/gs1-check")
def validate_gs1(req: Gs1Req, authorization: str | None = Header(default=None)):
    from app import verify_and_consume, envelope
    acc_id, rem = verify_and_consume(authorization, "utils", 1)
    digits = re.sub(r"\D", "", req.code)
    if len(digits) not in (8, 12, 13, 14, 18):
        raise HTTPException(status_code=400, detail="Supported lengths: 8, 12, 13, 14, 18 digits (EAN/UPC/GTIN/SSCC)")
    body = digits[:-1]
    given_check = int(digits[-1])
    total = 0
    for idx, ch in enumerate(reversed(body)):
        weight = 3 if idx % 2 == 0 else 1
        total += int(ch) * weight
    expected_check = (10 - (total % 10)) % 10
    fmt_map = {8: "EAN-8", 12: "UPC-A", 13: "EAN-13 / GTIN-13", 14: "GTIN-14", 18: "SSCC-18"}
    is_ok = (given_check == expected_check)
    payload = {
        "code": digits,
        "format": fmt_map[len(digits)],
        "valid": is_ok,
        "given_check_digit": given_check,
        "expected_check_digit": expected_check,
        "corrected_code": f"{body}{expected_check}"
    }
    return _attach_receipt(envelope(acc_id, "utils", rem, payload), payload, "gs1_check", "PASS" if is_ok else "FAIL")

@router.post("/vat")
async def validate_eu_vat(req: VatReq, authorization: str | None = Header(default=None)):
    from app import verify_and_consume, envelope
    acc_id, rem = verify_and_consume(authorization, "utils", 1)
    cleaned = re.sub(r"[^A-Za-z0-9]", "", req.vat_number).upper()
    cc, num = cleaned[:2], cleaned[2:]
    if len(cc) != 2 or not cc.isalpha() or len(num) < 2:
        raise HTTPException(status_code=400, detail="VAT number must start with 2-letter EU country code (e.g. DE123456789)")
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                "https://ec.europa.eu/taxation_customs/vies/rest-api/check-vat-number",
                json={"countryCode": cc, "vatNumber": num}
            )
            vdata = resp.json()
            is_ok = bool(vdata.get("valid", False))
            payload = {
                "vat_number": cleaned,
                "country_code": cc,
                "valid": is_ok,
                "company_name": vdata.get("name"),
                "company_address": vdata.get("address"),
                "source": "EU-VIES"
            }
            return _attach_receipt(envelope(acc_id, "utils", rem, payload), payload, "eu_vat_check", "PASS" if is_ok else "FAIL")
    except Exception as e:
        return envelope(acc_id, "utils", rem, {
            "vat_number": cleaned,
            "country_code": cc,
            "valid": None,
            "error": f"VIES upstream unreachable: {str(e)[:120]}"
        })

@router.post("/ip-risk")
def check_ip_risk(req: IpReq, authorization: str | None = Header(default=None)):
    from app import verify_and_consume, envelope
    acc_id, rem = verify_and_consume(authorization, "utils", 1)
    ip = req.ip.strip()
    try:
        socket.inet_aton(ip)
    except OSError:
        raise HTTPException(status_code=400, detail="Currently supports valid IPv4 addresses")
    ptr = None
    try:
        ptr = socket.gethostbyaddr(ip)[0]
    except Exception:
        ptr = None
    rev = ".".join(reversed(ip.split(".")))
    listed = False
    try:
        dns.resolver.resolve(f"{rev}.zen.spamhaus.org", "A")
        listed = True
    except Exception:
        listed = False
    hosting_hints = ("amazonaws", "vultr", "hetzner", "digitalocean", "linode", "googleusercontent", "azure", "ovh")
    is_datacenter = bool(ptr and any(h in ptr.lower() for h in hosting_hints))
    return envelope(acc_id, "utils", rem, {
        "ip": ip,
        "reverse_dns": ptr,
        "spamhaus_zen_listed": listed,
        "likely_datacenter": is_datacenter,
        "risk_level": "high" if listed else ("medium" if is_datacenter else "low")
    })
