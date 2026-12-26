#!/usr/bin/env python3
"""Candy Simply-Fi & Hoover Wizard Appliance Manager.

Authoritative CLI and library tool to provision, re-provision, and manage
the lifecycle of Candy and Hoover smart appliances without the official app.

Confirmed against decompiled APK bytecode:
- ConnectionManager.java (configureAppliance, createNewApplianceWithSerial)
- CandySecurityUtility.java (calculateEncriptionKeyForConf, xorEncrypt/Decrypt)
- EnrollApplianceBLECommand.java (BLE GATT enrollment framing)
- BLEManager.java (GATT service, MAC read 0xC300, config write 0xC302)
- NFCUtility.java (CRC16 ISO 13239 implementation)
- APIAccessor.java (deleteAppliance, cloud endpoints)
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import getpass
import hashlib
import http.client
import importlib.util
import json
import logging
from pathlib import Path
import re
import secrets
import socket
import string
import subprocess
import sys
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

LOGGER = logging.getLogger("appliance_manager")

# Protocol Constants
CIAM_BASE_URL: str = "https://api-iot.he.services"
SIMPLY_FI_BASE_URL: str = "https://simply-fi.herokuapp.com"
DEFAULT_USER_AGENT: str = "hOn/3 CFNetwork/1240.0.4 Darwin/20.6.0"

# Default SoftAP endpoint values
DEFAULT_SOFTAP_IP: str = "192.168.0.1"
DEFAULT_SOFTAP_PORT: int = 80

# BLE GATT UUIDs (Confirmed in EnrollApplianceBLECommand / BLEManager.java)
BLE_SERVICE_UUID: str = "0000a002-0000-1000-8000-00805f9b34fb"
BLE_CHAR_READ_MAC: str = "0000c300-0000-1000-8000-00805f9b34fb"
BLE_CHAR_NOTIFY_STATUS: str = "0000c301-0000-1000-8000-00805f9b34fb"
BLE_CHAR_WRITE_CONFIG: str = "0000c302-0000-1000-8000-00805f9b34fb"

# BLE Manufacturer IDs (Espressif 0x02E5, Candy 0x0545, Hoover 0xCA00)
BLE_MANUFACTURER_IDS: tuple[int, int, int] = (741, 1349, 51712)

# BLE Packet Magic Byte and Action Code
BLE_MAGIC_BYTE: int = 0xA5
BLE_ACTION_ENROLL: int = 0x16

# Security Modes for NTW_MODE
SECURITY_MODE_OPEN: int = 0
SECURITY_MODE_WEP: int = 2
SECURITY_MODE_WPA_WPA2: int = 3

# Authoritative SoftAP SSID prefixes confirmed via CandyNetworkUtility.getRootNetworkName
# and model classes (CandyWasher, CandyTumbleDryerDualTech, CandyDishWasher, CandyOven,
# CandyCooktop, CandyHood, CandyFridge, CandyWineCooler, CandyVacuumCleaner).
# Note: Bianca/AXI and DualTech/Standard washers share the same WIFIWASH/CANDYWASH prefix,
# so model family cannot be inferred from the SSID prefix alone.
SOFTAP_SSID_PREFIXES: tuple[str, ...] = (
    "WIFIWASH",
    "CANDYWASH",
    "WIFITD",
    "WIFIDISHWAS",
    "CANDYDISHWAS",
    "WIFIOVEN",
    "CANDYOVEN",
    "WIFIHOB",
    "CANDYHOB",
    "WIFIHOOD",
    "CANDYHOOD",
    "WIFIREFRIGERATOR",
    "CANDYREFRIGERATOR",
    "WIFIWINECOOL",
    "CANDYWINECOOL",
    "WIFIVACUUMCLEANER",
    "CANDYVACUUMCLEANER",
)

SOFTAP_PROBE_TIMEOUT_SECONDS: float = 2.0


# ---------------------------------------------------------------------------
# Specific Error Classes
# ---------------------------------------------------------------------------


class ProvisioningError(Exception):
    """Base exception for provisioning failures."""


class CloudAuthError(ProvisioningError):
    """Raised when authentication against CIAM fails."""


class CloudApiError(ProvisioningError):
    """Raised when a Simply-Fi cloud API request fails."""


class SoftAPConfigError(ProvisioningError):
    """Raised when SoftAP HTTP Wi-Fi provisioning fails."""


class BLEConfigError(ProvisioningError):
    """Raised when Bluetooth Low Energy provisioning fails."""


# ---------------------------------------------------------------------------
# Cryptography & Packet Utilities
# ---------------------------------------------------------------------------


def xor_with_key(data: bytes, key: bytes) -> bytes:
    """XOR bytes with repeated key bytes."""
    key_len = len(key)
    if key_len == 0:
        raise ValueError("Encryption key cannot be empty")
    return bytes(b ^ key[i % key_len] for i, b in enumerate(data))


def xor_encrypt_hex(message: str, key: str) -> str:
    """Encrypt plaintext string with repeated XOR key and return uppercase hex."""
    msg_bytes = message.encode("utf-8")
    key_bytes = key.encode("utf-8")
    cipher_bytes = xor_with_key(msg_bytes, key_bytes)
    return cipher_bytes.hex().upper()


def xor_decrypt_hex(hex_str: str, key: str) -> str:
    """Decrypt uppercase hex string with repeated XOR key and return decoded string."""
    clean_hex = hex_str.strip().strip("\x00")
    raw_bytes = bytes.fromhex(clean_hex)
    key_bytes = key.encode("utf-8")
    decrypted_bytes = xor_with_key(raw_bytes, key_bytes)
    return decrypted_bytes.decode("utf-8", errors="replace")


def clean_ssid(ssid_input: str, replace_spaces: bool) -> str:
    """Sanitize SSID by stripping quotes and optionally replacing spaces with '$'.

    Confirmed via CandyStringUtility.cleanSSID in decompiled APK.
    """
    stripped = ssid_input.strip().replace('"', "")
    if replace_spaces:
        return stripped.replace(" ", "$")
    return stripped


def validate_encryption_key(key: str) -> str:
    """Validate that the encryption key is exactly 16 alphanumeric characters.

    Confirmed via CandySecurityUtility.calculateEncriptionKey.
    """
    cleaned = key.strip()
    if len(cleaned) != 16 or not cleaned.isalnum():
        raise ValueError(
            f"Encryption key must be exactly 16 alphanumeric characters, got: '{cleaned}' ({len(cleaned)} chars)"
        )
    return cleaned


def validate_serial(serial: str) -> str:
    """Validate that the appliance serial code is exactly 16 digits.

    Confirmed via ConnectionManager.createNewApplianceWithSerial (sixteen_digits_code).
    """
    cleaned = serial.strip().replace("-", "").replace(" ", "")
    if len(cleaned) != 16 or not cleaned.isdigit():
        raise ValueError(
            f"Appliance serial must be exactly 16 numeric digits, got: '{cleaned}' ({len(cleaned)} digits)"
        )
    return cleaned


def validate_mac(mac: str) -> str:
    """Validate that the appliance MAC address is a valid 6-byte hex sequence.

    Returns the cleaned 12-character lowercase hex string.
    """
    cleaned = mac.strip().replace(":", "").replace("-", "").lower()
    if len(cleaned) != 12 or not all(c in string.hexdigits for c in cleaned):
        raise ValueError(
            f"Appliance MAC address must be 12 hexadecimal characters, got: '{mac}'"
        )
    return cleaned


def validate_security_mode(mode: int) -> int:
    """Validate the Wi-Fi security mode is one of the supported values."""
    if mode not in (SECURITY_MODE_OPEN, SECURITY_MODE_WEP, SECURITY_MODE_WPA_WPA2):
        raise ValueError(
            f"Security mode must be 0 (Open), 2 (WEP), or 3 (WPA/WPA2), got: {mode}"
        )
    return mode


def derive_softap_key_for_bianca_axi(clean_ssid_str: str) -> str:
    """Derive 16-character SoftAP XOR key for Bianca / AXI models.

    Confirmed via CandySecurityUtility.getStartupKey / calculateEncriptionKeyForConf:
    First 8 characters repeated twice.
    """
    if len(clean_ssid_str) < 8:
        raise ValueError(
            f"SoftAP SSID '{clean_ssid_str}' is too short (minimum 8 characters required)"
        )
    sub = clean_ssid_str[:8]
    return sub + sub


def derive_softap_key_for_standard(clean_ssid_str: str) -> str:
    """Derive 16-character SoftAP XOR key for standard (DualTech and other) models.

    Confirmed via CandySecurityUtility.calculateEncriptionKeyForConf:
    Last 8 characters repeated twice.
    """
    if len(clean_ssid_str) < 8:
        raise ValueError(
            f"SoftAP SSID '{clean_ssid_str}' is too short (minimum 8 characters required)"
        )
    sub = clean_ssid_str[-8:]
    return sub + sub


def generate_random_key(length: int) -> str:
    """Generate a random alphanumeric encryption key.

    Confirmed via CandySecurityUtility.calculateEncriptionKey (16 alphanumeric characters).
    """
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def calculate_crc16_iso13239(data: bytes) -> int:
    """Calculate ISO 13239 CRC-16 with polynomial 0x6363 and inverted output.

    Confirmed via NFCUtility.crc16 in decompiled APK bytecode:
    POLYNOMIAL = 25443 (0x6363), initial value 0xFFFF.
    """
    crc = 0xFFFF
    polynomial = 25443
    for byte in data:
        crc ^= byte & 0xFF
        for _ in range(8):
            if (crc & 1) != 0:
                crc = (crc >> 1) ^ polynomial
            else:
                crc = crc >> 1
    return (~crc) & 0xFFFF


def build_ble_enrollment_packet(
    ssid: str, password: str, security_mode: int, encryption_key: str
) -> bytes:
    """Construct framed BLE enrollment packet with header and ISO 13239 CRC-16.

    Confirmed via EnrollApplianceBLECommand.java:
    Byte 0: 0xA5 (Magic code)
    Byte 1: Total length (payload length + 5)
    Byte 2: 0x16 (Action code 22)
    Bytes 3..N+2: UTF-8 payload "NTW_MODE=%s&SSID=%s&PASSWORD=%s&ENCRYPT_KEY=%s"
    Bytes N+3..N+4: CRC16 big-endian
    """
    payload_str = (
        f"NTW_MODE={security_mode}&SSID={ssid}&PASSWORD={password}&ENCRYPT_KEY={encryption_key}"
    )
    payload_bytes = payload_str.encode("utf-8")
    total_len = len(payload_bytes) + 5
    if total_len > 255:
        raise ValueError(
            f"BLE payload total length {total_len} exceeds single-byte capacity (255)"
        )

    packet = bytearray()
    packet.append(BLE_MAGIC_BYTE)
    packet.append(total_len)
    packet.append(BLE_ACTION_ENROLL)
    packet.extend(payload_bytes)

    # Compute CRC over the packet bytes before appending CRC
    crc = calculate_crc16_iso13239(bytes(packet))
    packet.append((crc >> 8) & 0xFF)
    packet.append(crc & 0xFF)

    return bytes(packet)


def extract_json_from_response(raw_text: str) -> dict[str, Any]:
    """Isolate and parse JSON object from raw or decrypted text, handling nulls and padding."""
    clean_text = raw_text.strip().strip("\x00").strip()
    start = clean_text.find("{")
    end = clean_text.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = clean_text[start : end + 1]
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    try:
        parsed = json.loads(clean_text)
        if isinstance(parsed, dict):
            return parsed
        raise SoftAPConfigError(
            f"Expected JSON object in response, got: {type(parsed).__name__}"
        )
    except Exception as exc:
        raise SoftAPConfigError(
            f"Failed to parse JSON response '{clean_text[:120]}': {exc}"
        ) from exc


# ---------------------------------------------------------------------------
# Cloud API Client
# ---------------------------------------------------------------------------


def base64url(data: bytes) -> str:
    """Encode bytes using URL-safe base64 without padding."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def generate_pkce_pair() -> tuple[str, str]:
    """Generate PKCE verifier and SHA-256 challenge pair."""
    verifier = base64url(secrets.token_bytes(64))
    challenge = base64url(hashlib.sha256(verifier.encode("utf-8")).digest())
    return verifier, challenge


def cloud_http_request(
    url: str,
    method: str,
    headers: dict[str, str] | None,
    data: bytes | None,
    timeout_seconds: float,
) -> Any:
    """Execute HTTP request against cloud APIs with explicit parameters and error handling."""
    req_headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "application/json",
    }
    if headers is not None:
        req_headers.update(headers)

    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            body = resp.read().decode("utf-8", errors="replace").strip()
            if not body:
                return {}
            try:
                return json.loads(body)
            except json.JSONDecodeError:
                return {"raw": body}
    except urllib.error.HTTPError as err:
        err_body = err.read().decode("utf-8", errors="replace")
        raise CloudApiError(
            f"HTTP {err.code} from {url}: {err_body[:300]}"
        ) from err
    except Exception as exc:
        raise CloudApiError(f"Network error requesting {url}: {exc}") from exc


def cloud_authenticate(email: str, password: str, timeout_seconds: float) -> dict[str, str]:
    """Authenticate against CIAM using PKCE flow and return token dictionary."""
    verifier, challenge = generate_pkce_pair()

    # Step 1: GET /ciam/authorize
    query_params = urllib.parse.urlencode({
        "username": email,
        "password": password,
        "code_challenge": challenge,
    })
    auth_url = f"{CIAM_BASE_URL}/ciam/authorize?{query_params}"
    auth_resp = cloud_http_request(auth_url, "GET", None, None, timeout_seconds)
    session_id = auth_resp.get("session_id") if isinstance(auth_resp, dict) else None
    if not session_id:
        raise CloudAuthError(f"CIAM authorize failed, response missing session_id: {auth_resp}")

    # Step 2: POST /ciam/token
    token_url = f"{CIAM_BASE_URL}/ciam/token"
    token_payload = json.dumps({"session_id": session_id, "code_verifier": verifier}).encode("utf-8")
    token_resp = cloud_http_request(
        token_url,
        "POST",
        {"Content-Type": "application/json"},
        token_payload,
        timeout_seconds,
    )
    tokens = token_resp.get("tokens") if isinstance(token_resp, dict) else None
    if not tokens or "id_token" not in tokens:
        raise CloudAuthError(f"CIAM token exchange failed: {token_resp}")

    return {
        "id_token": str(tokens["id_token"]),
        "cognito-token": str(tokens.get("cognito_token", "")),
        "cognito_token": str(tokens.get("cognito_token", "")),
    }


def cloud_build_headers(tokens: dict[str, str]) -> dict[str, str]:
    """Build standard authorization headers for Simply-Fi API."""
    cognito_token = tokens.get("cognito_token") or tokens.get("cognito-token", "")
    return {
        "id-token": tokens["id_token"],
        "cognito-token": cognito_token,
        "Authorization": f"Bearer {tokens['id_token']}",
        "Salesforce-Auth": "1",
        "Content-Type": "application/json;charset=UTF-8",
        "Accept": "application/json",
        "User-Agent": DEFAULT_USER_AGENT,
    }


def cloud_list_appliances(tokens: dict[str, str], timeout_seconds: float) -> list[dict[str, Any]]:
    """Fetch user appliances registered on the Simply-Fi cloud account."""
    url = f"{SIMPLY_FI_BASE_URL}/api/v1/appliances.json?with_hidden_programs=1"
    headers = cloud_build_headers(tokens)
    data = cloud_http_request(url, "GET", headers, None, timeout_seconds)
    if isinstance(data, list):
        return data
    raise CloudApiError(f"Unexpected response format from list appliances: {data}")


def cloud_add_appliance(
    tokens: dict[str, str],
    serial: str,
    encryption_key: str,
    ssid: str,
    mac_address: str,
    security_mode: int,
    purchase_date: str | None,
    timeout_seconds: float,
) -> dict[str, Any]:
    """Register a new appliance on the Simply-Fi cloud account.

    Confirmed via ConnectionManager.createNewApplianceWithSerial.
    """
    clean_serial = validate_serial(serial)
    clean_key = validate_encryption_key(encryption_key)
    clean_mac = validate_mac(mac_address)
    validate_security_mode(security_mode)

    url = f"{SIMPLY_FI_BASE_URL}/api/v1/appliances.json"
    headers = cloud_build_headers(tokens)

    appliance_data: dict[str, Any] = {
        "sixteen_digits_code": clean_serial,
        "encryption_key": clean_key,
        "ssid_name": ssid,
        "mac_address": clean_mac,
        "ssid_security": str(security_mode),
    }
    if purchase_date is not None:
        appliance_data["purchase_date"] = purchase_date.strip()

    payload = json.dumps({"appliance": appliance_data}).encode("utf-8")
    resp = cloud_http_request(url, "POST", headers, payload, timeout_seconds)
    if isinstance(resp, dict):
        return resp
    raise CloudApiError(f"Unexpected response format from add appliance: {resp}")


def cloud_delete_appliance(
    tokens: dict[str, str], appliance_id: str, timeout_seconds: float
) -> bool:
    """Delete an appliance from the Simply-Fi cloud account.

    Confirmed via APIAccessor.deleteAppliance (/api/v1/appliances/{id}).
    """
    clean_id = str(appliance_id).strip()
    url = f"{SIMPLY_FI_BASE_URL}/api/v1/appliances/{clean_id}"
    headers = cloud_build_headers(tokens)
    cloud_http_request(url, "DELETE", headers, None, timeout_seconds)
    return True


# ---------------------------------------------------------------------------
# Network Detection & Pre-flight Helpers
# ---------------------------------------------------------------------------


def _parse_windows_ssid(output: str) -> str | None:
    """Extract the connected Wi-Fi SSID from `netsh wlan show interfaces` output."""
    for line in output.splitlines():
        stripped = line.strip()
        # Match "SSID : <name>" while excluding "BSSID : <mac>"
        match = re.match(r"^SSID\s*:\s*(.+)$", stripped, flags=re.IGNORECASE)
        if match:
            ssid = match.group(1).strip()
            return ssid or None
    return None


def _parse_macos_ssid(output: str) -> str | None:
    """Extract the connected Wi-Fi SSID from `networksetup -getairportnetwork` output."""
    match = re.search(r"Current Wi-Fi Network:\s*(.+)", output, flags=re.IGNORECASE)
    if match:
        ssid = match.group(1).strip()
        return ssid or None
    return None


def _parse_nmcli_ssid(output: str) -> str | None:
    """Extract the active Wi-Fi SSID from `nmcli -t -f active,ssid dev wifi` output."""
    for line in output.splitlines():
        if line.startswith("yes:"):
            ssid = line[4:].replace("\\:", ":").strip()
            return ssid or None
    return None


def _run_ssid_command(command: list[str]) -> str | None:
    """Run an OS network inspection command and return stdout on success."""
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5.0,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        LOGGER.debug("SSID probe command %s failed: %s", command, exc)
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout


def detect_current_wifi_ssid() -> str | None:
    """Detect the currently connected Wi-Fi SSID using built-in OS tools.

    Returns None when no Wi-Fi network is connected (e.g. wired Ethernet)
    or when the platform tool is unavailable.
    """
    if sys.platform == "win32":
        out = _run_ssid_command(["netsh", "wlan", "show", "interfaces"])
        return _parse_windows_ssid(out) if out else None

    if sys.platform == "darwin":
        out = _run_ssid_command(["networksetup", "-getairportnetwork", "en0"])
        return _parse_macos_ssid(out) if out else None

    nmcli_out = _run_ssid_command(["nmcli", "-t", "-f", "active,ssid", "dev", "wifi"])
    if nmcli_out:
        parsed = _parse_nmcli_ssid(nmcli_out)
        if parsed:
            return parsed

    iwgetid_out = _run_ssid_command(["iwgetid", "-r"])
    if iwgetid_out:
        ssid = iwgetid_out.strip()
        return ssid or None

    return None


def probe_softap_endpoint(host: str, port: int, timeout_seconds: float) -> bool:
    """Check whether the SoftAP HTTP gateway accepts TCP connections."""
    try:
        with socket.create_connection((host, port), timeout=timeout_seconds):
            return True
    except OSError as exc:
        LOGGER.debug("SoftAP TCP probe to %s:%d failed: %s", host, port, exc)
        return False


def looks_like_softap_ssid(ssid: str) -> bool:
    """Return True if an SSID starts with a known Candy/Hoover SoftAP prefix.

    Prefixes are confirmed via CandyNetworkUtility.getRootNetworkName() in the APK.
    """
    normalized = ssid.strip().strip('"').upper()
    return normalized.startswith(SOFTAP_SSID_PREFIXES)


def check_bleak_available() -> bool:
    """Return True if the optional 'bleak' package is importable."""
    return importlib.util.find_spec("bleak") is not None


def prompt_softap_ready(
    host: str, port: int, probe_timeout_seconds: float
) -> str | None:
    """Verify SoftAP connectivity interactively and return the SoftAP SSID.

    Returns None if the user chooses to abort.
    """
    while True:
        detected_ssid = detect_current_wifi_ssid()
        if detected_ssid is None:
            print(
                "\n[!] No active Wi-Fi connection detected (you may be on wired Ethernet)."
            )
            print(
                "    SoftAP provisioning requires joining the appliance's temporary Wi-Fi hotspot directly."
            )
        else:
            print(f"\nDetected current Wi-Fi network: '{detected_ssid}'")
            if not looks_like_softap_ssid(detected_ssid):
                print(
                    "    [!] This does not look like a typical Candy/Hoover setup hotspot."
                )
                print(
                    "        Make sure you joined the appliance's own Wi-Fi, NOT your home network."
                )

        print(f"Checking reachability of SoftAP gateway {host}:{port}...")
        reachable = probe_softap_endpoint(host, port, probe_timeout_seconds)
        if reachable:
            print(f"  [OK] SoftAP gateway {host}:{port} is reachable.")
            break

        print(f"  [!] Could not reach {host}:{port}.")
        print("      - Ensure the appliance is physically in pairing mode.")
        print(
            "      - Disconnect Ethernet / leave your home Wi-Fi and join the appliance's temporary hotspot."
        )
        print(
            "      - If no temporary Wi-Fi appears, your model may use BLE (restart wizard and pick [2])."
        )
        action = (
            input("Press Enter to re-check, 'c' to continue anyway, or 'q' to cancel: ")
            .strip()
            .lower()
        )
        if action == "q":
            return None
        if action == "c":
            break

    while True:
        if detected_ssid:
            entered = input(
                f"Enter the appliance SoftAP SSID [{detected_ssid}]: "
            ).strip()
            softap_ssid = entered or detected_ssid
        else:
            softap_ssid = input(
                "Enter the appliance SoftAP SSID (e.g. WIFIWASHMACHINE-1234 or CANDYWASHMACHINE-1234): "
            ).strip()

        if not softap_ssid:
            print("SoftAP SSID cannot be empty.")
            continue

        if not looks_like_softap_ssid(softap_ssid):
            confirm = (
                input(
                    f"[!] '{softap_ssid}' does not look like a Candy/Hoover SoftAP SSID. "
                    "Continue with it? [y/N]: "
                )
                .strip()
                .lower()
            )
            if confirm != "y":
                continue

        return softap_ssid


# ---------------------------------------------------------------------------
# SoftAP Provisioning Engine
# ---------------------------------------------------------------------------


def provision_softap(
    softap_ip: str,
    port: int,
    softap_ssid: str,
    is_bianca_axi: bool,
    use_encryption: bool,
    target_ssid: str,
    target_password: str,
    security_mode: int,
    encryption_key: str,
    timeout_seconds: float,
) -> dict[str, Any]:
    """Push target Wi-Fi credentials to an appliance connected in SoftAP mode.

    Confirmed via ConnectionManager.configureAppliance / configureApplianceEncrypted.
    """
    clean_key = validate_encryption_key(encryption_key)
    validate_security_mode(security_mode)

    params_dict = {
        "NTW_MODE": str(security_mode),
        "SSID": target_ssid,
        "PASSWORD": target_password,
        "ENCRYPT_KEY": clean_key,
    }
    params_str = (
        f"NTW_MODE={security_mode}&SSID={target_ssid}&PASSWORD={target_password}&ENCRYPT_KEY={clean_key}"
    )

    if use_encryption:
        cleaned_softap_ssid = clean_ssid(softap_ssid, not is_bianca_axi)
        if is_bianca_axi:
            softap_xor_key = derive_softap_key_for_bianca_axi(cleaned_softap_ssid)
        else:
            softap_xor_key = derive_softap_key_for_standard(cleaned_softap_ssid)

        encrypted_data = xor_encrypt_hex(params_str, softap_xor_key)
        request_url = (
            f"http://{softap_ip}:{port}/http-config.json?encrypted=1&data={encrypted_data}"
        )
    else:
        query_string = urllib.parse.urlencode(params_dict, quote_via=urllib.parse.quote)
        request_url = f"http://{softap_ip}:{port}/http-config.json?encrypted=0&{query_string}"

    req = urllib.request.Request(
        request_url,
        headers={"User-Agent": DEFAULT_USER_AGENT},
        method="GET",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            raw_response = resp.read().decode("utf-8", errors="replace").strip()
    except (http.client.RemoteDisconnected, ConnectionResetError) as exc:
        LOGGER.warning(
            "Appliance closed socket immediately (%s). "
            "This indicates the Wi-Fi module accepted configuration and is restarting in Station Mode.",
            exc,
        )
        return {
            "response": "SUCCESS",
            "rebooted": True,
            "note": "Appliance terminated connection to associate with home Wi-Fi",
        }
    except urllib.error.HTTPError as err:
        err_body = err.read().decode("utf-8", errors="replace")
        raise SoftAPConfigError(
            f"SoftAP provisioning failed (HTTP {err.code}): {err_body[:300]}"
        ) from err
    except urllib.error.URLError as err:
        reason = getattr(err, "reason", None)
        err_str = str(err).lower()
        if (
            isinstance(
                reason,
                (ConnectionResetError, http.client.RemoteDisconnected, http.client.BadStatusLine),
            )
            or "connection reset" in err_str
            or "remote end closed" in err_str
        ):
            LOGGER.warning(
                "Appliance closed connection during reboot (%s). "
                "This indicates the Wi-Fi module accepted configuration and is restarting in Station Mode.",
                err,
            )
            return {
                "response": "SUCCESS",
                "rebooted": True,
                "note": "Appliance terminated connection to associate with home Wi-Fi",
            }
        raise SoftAPConfigError(f"SoftAP network communication error: {err}") from err
    except Exception as exc:
        raise SoftAPConfigError(f"SoftAP network communication error: {exc}") from exc

    # Parse response (encrypted or plaintext)
    if use_encryption:
        try:
            decrypted_response = xor_decrypt_hex(raw_response, clean_key)
            parsed_json = extract_json_from_response(decrypted_response)
        except Exception:
            parsed_json = extract_json_from_response(raw_response)
    else:
        parsed_json = extract_json_from_response(raw_response)

    status_response = parsed_json.get("response", "")
    if str(status_response).lower() != "success":
        raise SoftAPConfigError(
            f"Appliance rejected configuration with response: {parsed_json}"
        )

    return parsed_json


# ---------------------------------------------------------------------------
# BLE Provisioning Engine (Async with Bleak)
# ---------------------------------------------------------------------------


async def scan_for_candy_ble_devices(timeout_seconds: float) -> list[tuple[str, str]]:
    """Scan for nearby Candy/Hoover appliances in BLE pairing mode."""
    try:
        import bleak
    except ImportError as err:
        raise BLEConfigError(
            "The 'bleak' package is required for Bluetooth Low Energy scanning. "
            "Install it via: pip install bleak"
        ) from err

    devices = await bleak.BleakScanner.discover(timeout=timeout_seconds, return_adv=True)
    results: list[tuple[str, str]] = []
    for dev, adv in devices.values():
        name = adv.local_name or dev.name or ""
        service_uuids = [str(u).lower() for u in adv.service_uuids]
        is_candy = (
            BLE_SERVICE_UUID.lower() in service_uuids
            or name.lower().startswith(("candy", "hoover"))
            or any(mfg in adv.manufacturer_data for mfg in BLE_MANUFACTURER_IDS)
        )
        if is_candy:
            results.append((dev.address, name or "Candy Appliance"))

    return results


async def provision_ble(
    device_address: str,
    target_ssid: str,
    target_password: str,
    security_mode: int,
    encryption_key: str,
    timeout_seconds: float,
) -> dict[str, Any]:
    """Push target Wi-Fi credentials to a BLE-enabled appliance (RapidÓ, Bianca, AXI).

    Confirmed via EnrollApplianceBLECommand.java, BLEManager.java, and wire_protocol.md.
    """
    clean_key = validate_encryption_key(encryption_key)
    validate_security_mode(security_mode)

    try:
        import bleak
    except ImportError as err:
        raise BLEConfigError(
            "The 'bleak' package is required for Bluetooth Low Energy provisioning. "
            "Install it via: pip install bleak"
        ) from err

    packet = build_ble_enrollment_packet(
        target_ssid, target_password, security_mode, clean_key
    )

    LOGGER.info("Connecting to BLE appliance at %s...", device_address)
    async with bleak.BleakClient(device_address, timeout=timeout_seconds) as client:
        if not client.is_connected:
            raise BLEConfigError(f"Failed to connect to BLE device at {device_address}")

        # Read MAC address from 0xC300 if characteristic exists
        mac_address_str = ""
        try:
            raw_mac = await client.read_gatt_char(BLE_CHAR_READ_MAC)
            if len(raw_mac) == 6:
                mac_address_str = ":".join(f"{b:02x}" for b in raw_mac)
        except Exception as exc:
            LOGGER.debug("Could not read MAC address via BLE 0xC300: %s", exc)

        LOGGER.info(
            "Connected. Writing Wi-Fi credentials to characteristic %s...",
            BLE_CHAR_WRITE_CONFIG,
        )
        await client.write_gatt_char(BLE_CHAR_WRITE_CONFIG, packet, response=True)
        LOGGER.info("BLE configuration packet written successfully.")

    return {
        "response": "SUCCESS",
        "device_address": device_address,
        "mac_address": mac_address_str,
    }


# ---------------------------------------------------------------------------
# CLI Command Handlers
# ---------------------------------------------------------------------------


def handle_cloud_list(args: argparse.Namespace) -> None:
    """Handle 'cloud-list' CLI command."""
    email = args.email or input("Simply-Fi Email: ").strip()
    password = args.password or getpass.getpass("Simply-Fi Password: ").strip()

    print("Authenticating against Simply-Fi CIAM...")
    tokens = cloud_authenticate(email, password, args.timeout)
    print("Fetching appliances...")
    appliances = cloud_list_appliances(tokens, args.timeout)

    print(f"\nFound {len(appliances)} appliance(s):")
    print(f"{'ID':<8} | {'MAC':<18} | {'Type':<14} | {'Key':<18} | {'InterfaceType':<22} | {'Model'}")
    print("-" * 95)
    for entry in appliances:
        app = entry.get("appliance", entry)
        app_id = str(app.get("id", ""))
        mac = str(app.get("mac_address", ""))
        atype = str(app.get("appliance_type", ""))
        itype = str(
            app.get("interface_type")
            or app.get("additional_info", {}).get("interface_type")
            or ""
        )
        key = str(app.get("encryption_key", ""))
        model = str(app.get("appliance_model", ""))
        print(f"{app_id:<8} | {mac:<18} | {atype:<14} | {key:<18} | {itype:<22} | {model}")


def handle_cloud_add(args: argparse.Namespace) -> None:
    """Handle 'cloud-add' CLI command."""
    validate_serial(args.serial)
    validate_encryption_key(args.key)
    validate_mac(args.mac)
    validate_security_mode(args.security)

    email = args.email or input("Simply-Fi Email: ").strip()
    password = args.password or getpass.getpass("Simply-Fi Password: ").strip()

    tokens = cloud_authenticate(email, password, args.timeout)
    print(f"Registering appliance (Serial: {args.serial}, MAC: {args.mac})...")
    resp = cloud_add_appliance(
        tokens,
        args.serial,
        args.key,
        args.ssid,
        args.mac,
        args.security,
        args.purchase_date,
        args.timeout,
    )
    print("Appliance successfully registered on cloud account!")
    print(json.dumps(resp, indent=2))


def handle_cloud_remove(args: argparse.Namespace) -> None:
    """Handle 'cloud-remove' CLI command."""
    if not getattr(args, "yes", False):
        confirm = (
            input(
                f"Are you sure you want to delete appliance ID {args.id} from Simply-Fi cloud? [y/N]: "
            )
            .strip()
            .lower()
        )
        if confirm != "y":
            print("Deletion cancelled.")
            return

    email = args.email or input("Simply-Fi Email: ").strip()
    password = args.password or getpass.getpass("Simply-Fi Password: ").strip()

    tokens = cloud_authenticate(email, password, args.timeout)
    print(f"Deleting appliance ID {args.id} from cloud account...")
    success = cloud_delete_appliance(tokens, args.id, args.timeout)
    if success:
        print(f"Appliance {args.id} removed successfully.")
    else:
        print(f"Failed to remove appliance {args.id}.")


def handle_provision_softap(args: argparse.Namespace) -> None:
    """Handle 'provision-softap' CLI command."""
    target_password = args.target_password or getpass.getpass("Target Wi-Fi Password: ").strip()
    raw_key = args.key or generate_random_key(16)
    key = validate_encryption_key(raw_key)
    validate_security_mode(args.security)
    use_encryption = not args.unencrypted

    if args.softap_ssid.strip().lower() == args.target_ssid.strip().lower():
        print(
            f"WARNING: --softap-ssid and --target-ssid are both '{args.target_ssid}'. "
            "Make sure --softap-ssid is the appliance's temporary hotspot name, "
            "not your home Wi-Fi network.",
            file=sys.stderr,
        )

    print("=" * 60)
    print("Candy Simply-Fi SoftAP Wi-Fi Provisioning")
    print("=" * 60)
    print(f"SoftAP Gateway IP:   {args.softap_ip}:{args.port}")
    print(f"SoftAP SSID:         {args.softap_ssid}")
    print(f"Target Wi-Fi SSID:   {args.target_ssid}")
    print(f"Encrypted Mode:      {'Yes' if use_encryption else 'No (Plaintext)'}")
    print(f"Security Mode:       {args.security}")
    print(f"New Encryption Key:  {key}")
    print("=" * 60)

    print("Sending configuration to appliance...")
    resp = provision_softap(
        args.softap_ip,
        args.port,
        args.softap_ssid,
        args.bianca_axi,
        use_encryption,
        args.target_ssid,
        target_password,
        args.security,
        key,
        args.timeout,
    )
    print("\nSUCCESS! Appliance acknowledged Wi-Fi configuration.")
    print("Response payload:", resp)
    print("\nNext steps:")
    print("1. Reconnect your computer/phone to your home Wi-Fi network.")
    print(f"2. Add or update the appliance in Home Assistant using key: {key}")


def handle_provision_ble(args: argparse.Namespace) -> None:
    """Handle 'provision-ble' CLI command."""
    target_password = args.target_password or getpass.getpass("Target Wi-Fi Password: ").strip()
    raw_key = args.key or generate_random_key(16)
    key = validate_encryption_key(raw_key)
    validate_security_mode(args.security)

    device_address = args.device_address
    if not device_address:
        print("No device address specified. Scanning for nearby Candy/Hoover appliances...")
        try:
            discovered = asyncio.run(scan_for_candy_ble_devices(args.timeout))
        except BLEConfigError as err:
            print(f"BLE Scan error: {err}", file=sys.stderr)
            return

        if not discovered:
            print("No Candy/Hoover BLE appliances found in pairing mode.", file=sys.stderr)
            return

        print(f"\nFound {len(discovered)} appliance(s):")
        for idx, (addr, name) in enumerate(discovered, start=1):
            print(f"  [{idx}] {name} ({addr})")

        choice = input("Select appliance number [1]: ").strip() or "1"
        try:
            device_address = discovered[int(choice) - 1][0]
        except (ValueError, IndexError):
            print("Invalid selection, aborting.", file=sys.stderr)
            return

    print("=" * 60)
    print("Candy Simply-Fi Bluetooth Low Energy (BLE) Provisioning")
    print("=" * 60)
    print(f"Target BLE Device:   {device_address}")
    print(f"Target Wi-Fi SSID:   {args.target_ssid}")
    print(f"Security Mode:       {args.security}")
    print(f"New Encryption Key:  {key}")
    print("=" * 60)

    print("Connecting and transmitting configuration frame...")
    result = asyncio.run(
        provision_ble(
            device_address,
            args.target_ssid,
            target_password,
            args.security,
            key,
            args.timeout,
        )
    )
    print("\nSUCCESS! Appliance configured over BLE.")
    if result.get("mac_address"):
        print(f"Recovered Wi-Fi MAC Address: {result['mac_address']}")
    print(f"Home Assistant Setup Key:    {key}")


def handle_wizard(args: argparse.Namespace) -> None:
    """Interactive wizard guiding the user through full de/re-provisioning."""
    print("=" * 70)
    print("  Candy Simply-Fi Appliance Lifecycle & Provisioning Wizard")
    print("=" * 70)
    print("This wizard will guide you through connecting your Candy/Hoover appliance")
    print("to your home Wi-Fi network without requiring the official mobile app.\n")

    print("Step 1: Put the appliance in Pairing Mode.")
    print("  - For Washers/Dryers: Turn the knob to the Wi-Fi icon or hold the")
    print("    Wi-Fi/Options button for 3-5 seconds until the Wi-Fi icon flashes.")
    print("  - For Dishwashers: Hold the Wi-Fi/Programme button until it beeps.\n")
    input("Press Enter once the appliance Wi-Fi icon is flashing...")

    print("\nStep 2: Choose Provisioning Method:")
    print("  [1] SoftAP Mode (Appliance broadcasts e.g. 'WIFIWASHMACHINE-...' / 'CANDYWASHMACHINE-...' / 'WIFITD-...')")
    print("  [2] BLE Mode (Bluetooth Low Energy - RapidÓ, Bianca, AXI models)")
    choice = input("Select [1 or 2]: ").strip()

    softap_ssid = ""
    is_bianca = False
    unencrypted = False
    dev_addr = ""

    # Step 3: Verify transport connectivity BEFORE asking for home Wi-Fi credentials
    if choice == "1":
        selected_softap = prompt_softap_ready(
            DEFAULT_SOFTAP_IP, DEFAULT_SOFTAP_PORT, SOFTAP_PROBE_TIMEOUT_SECONDS
        )
        if selected_softap is None:
            print("Cancelled.")
            return
        softap_ssid = selected_softap
        is_bianca = input("Is this a Bianca or AXI model? [y/N]: ").strip().lower() == "y"
        unencrypted = (
            input("Use unencrypted configuration? (Rare, only older models) [y/N]: ")
            .strip()
            .lower()
            == "y"
        )
    elif choice == "2":
        if not check_bleak_available():
            print(
                "\nBLE provisioning requires the optional 'bleak' package.\n"
                "Install it with: pip install bleak",
                file=sys.stderr,
            )
            return

        print("\nScanning for nearby Candy/Hoover appliances over BLE...")
        try:
            discovered = asyncio.run(scan_for_candy_ble_devices(args.timeout))
        except Exception as exc:
            print(f"BLE Scan error: {exc}", file=sys.stderr)
            discovered = []

        if discovered:
            print(f"Discovered {len(discovered)} appliance(s):")
            for idx, (addr, name) in enumerate(discovered, start=1):
                print(f"  [{idx}] {name} ({addr})")
            sel = input("Select appliance number [1] (or type address): ").strip() or "1"
            if sel.isdigit() and 1 <= int(sel) <= len(discovered):
                dev_addr = discovered[int(sel) - 1][0]
            else:
                dev_addr = sel
        else:
            dev_addr = input(
                "No appliances found in scan. Enter BLE MAC/UUID manually: "
            ).strip()
            if not dev_addr:
                print("No BLE address provided, exiting.")
                return
    else:
        print("Invalid choice, exiting.")
        return

    # Step 4: Collect target home Wi-Fi credentials
    while True:
        target_ssid = input("\nEnter your home 2.4 GHz Wi-Fi SSID: ").strip()
        if not target_ssid:
            print("Target Wi-Fi SSID cannot be empty.")
            continue
        if choice == "1" and target_ssid.lower() == softap_ssid.lower():
            confirm = (
                input(
                    f"[!] Target Wi-Fi SSID matches the SoftAP SSID ('{softap_ssid}'). "
                    "Are you sure you entered your HOME network? [y/N]: "
                )
                .strip()
                .lower()
            )
            if confirm != "y":
                continue
        break

    target_pass = getpass.getpass("Enter your home Wi-Fi password: ").strip()
    key = generate_random_key(16)

    # Step 5: Execute provisioning
    mac_from_ble = ""
    if choice == "1":
        print(f"\nSending configuration via SoftAP ({DEFAULT_SOFTAP_IP})...")
        try:
            provision_softap(
                DEFAULT_SOFTAP_IP,
                DEFAULT_SOFTAP_PORT,
                softap_ssid,
                is_bianca,
                not unencrypted,
                target_ssid,
                target_pass,
                SECURITY_MODE_WPA_WPA2,
                key,
                args.timeout,
            )
            print("\nPROVISIONING SUCCESSFUL!")
            print(f"Appliance is connecting to '{target_ssid}' with XOR Key: {key}")
        except Exception as exc:
            print(f"\nProvisioning failed: {exc}", file=sys.stderr)
            return
    else:
        try:
            ble_result = asyncio.run(
                provision_ble(
                    dev_addr,
                    target_ssid,
                    target_pass,
                    SECURITY_MODE_WPA_WPA2,
                    key,
                    args.timeout,
                )
            )
            print("\nBLE PROVISIONING SUCCESSFUL!")
            mac_from_ble = ble_result.get("mac_address", "")
            if mac_from_ble:
                print(f"Appliance Wi-Fi MAC Address: {mac_from_ble}")
            print(f"Appliance configured with XOR Key: {key}")
        except Exception as exc:
            print(f"\nBLE Provisioning failed: {exc}", file=sys.stderr)
            return

    print("\nStep 6: Optional Cloud Registration")
    sync_cloud = input("Do you also want to register this appliance with your Simply-Fi cloud account? [y/N]: ").strip().lower() == "y"
    if sync_cloud:
        email = input("Simply-Fi Email: ").strip()
        passwd = getpass.getpass("Simply-Fi Password: ").strip()
        serial = input("Appliance 16-digit Serial Number: ").strip()
        mac = mac_from_ble or input("Appliance Wi-Fi MAC Address: ").strip()
        try:
            tokens = cloud_authenticate(email, passwd, args.timeout)
            cloud_add_appliance(
                tokens,
                serial,
                key,
                target_ssid,
                mac,
                SECURITY_MODE_WPA_WPA2,
                None,
                args.timeout,
            )
            print("Successfully registered on Simply-Fi cloud!")
        except Exception as exc:
            print(f"Cloud registration failed: {exc}", file=sys.stderr)

    print("\nWizard complete!")
    print(f"Home Assistant Setup Key: {key}")


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Candy Simply-Fi Appliance Provisioning & Account Management Helper",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=15.0,
        help="HTTP/Network timeout in seconds (default: 15.0)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # cloud-list
    p_clist = subparsers.add_parser("cloud-list", help="List appliances on Simply-Fi cloud account")
    p_clist.add_argument("--email", help="Account email (prompted if omitted)")
    p_clist.add_argument("--password", help="Account password (prompted if omitted)")
    p_clist.set_defaults(func=handle_cloud_list)

    # cloud-add
    p_cadd = subparsers.add_parser("cloud-add", help="Register an appliance on Simply-Fi cloud")
    p_cadd.add_argument("--email", help="Account email (prompted if omitted)")
    p_cadd.add_argument("--password", help="Account password (prompted if omitted)")
    p_cadd.add_argument("--serial", required=True, help="16-digit serial number")
    p_cadd.add_argument("--mac", required=True, help="Wi-Fi MAC address")
    p_cadd.add_argument("--key", required=True, help="16-character encryption key")
    p_cadd.add_argument("--ssid", required=True, help="Home Wi-Fi SSID")
    p_cadd.add_argument("--security", type=int, default=SECURITY_MODE_WPA_WPA2, help="Security mode (default: 3)")
    p_cadd.add_argument("--purchase-date", help="Purchase date YYYY-MM-DD")
    p_cadd.set_defaults(func=handle_cloud_add)

    # cloud-remove
    p_crem = subparsers.add_parser("cloud-remove", help="Remove an appliance from Simply-Fi cloud")
    p_crem.add_argument("--email", help="Account email (prompted if omitted)")
    p_crem.add_argument("--password", help="Account password (prompted if omitted)")
    p_crem.add_argument("--id", required=True, help="Appliance ID in cloud catalog")
    p_crem.add_argument("-y", "--yes", action="store_true", help="Skip confirmation prompt")
    p_crem.set_defaults(func=handle_cloud_remove)

    # provision-softap
    p_softap = subparsers.add_parser("provision-softap", help="Push Wi-Fi credentials via SoftAP HTTP")
    p_softap.add_argument("--softap-ip", default=DEFAULT_SOFTAP_IP, help=f"SoftAP IP (default: {DEFAULT_SOFTAP_IP})")
    p_softap.add_argument("--port", type=int, default=DEFAULT_SOFTAP_PORT, help=f"SoftAP port (default: {DEFAULT_SOFTAP_PORT})")
    p_softap.add_argument("--softap-ssid", required=True, help="Appliance SoftAP SSID (e.g. WIFIWASHMACHINE-1234 or CANDYWASHMACHINE-1234)")
    p_softap.add_argument("--target-ssid", required=True, help="Target home Wi-Fi SSID")
    p_softap.add_argument("--target-password", help="Target home Wi-Fi password (prompted if omitted)")
    p_softap.add_argument("--security", type=int, default=SECURITY_MODE_WPA_WPA2, help="Security mode (default: 3)")
    p_softap.add_argument("--key", help="16-character encryption key (auto-generated if omitted)")
    p_softap.add_argument("--bianca-axi", action="store_true", help="Set if appliance is Bianca or AXI model")
    p_softap.add_argument("--unencrypted", action="store_true", help="Send configuration in plaintext without XOR encryption")
    p_softap.set_defaults(func=handle_provision_softap)

    # provision-ble
    p_ble = subparsers.add_parser("provision-ble", help="Push Wi-Fi credentials via Bluetooth Low Energy")
    p_ble.add_argument("--device-address", help="BLE MAC address or UUID (auto-discovered if omitted)")
    p_ble.add_argument("--target-ssid", required=True, help="Target home Wi-Fi SSID")
    p_ble.add_argument("--target-password", help="Target home Wi-Fi password (prompted if omitted)")
    p_ble.add_argument("--security", type=int, default=SECURITY_MODE_WPA_WPA2, help="Security mode (default: 3)")
    p_ble.add_argument("--key", help="16-character encryption key (auto-generated if omitted)")
    p_ble.set_defaults(func=handle_provision_ble)

    # wizard
    p_wiz = subparsers.add_parser("wizard", help="Interactive step-by-step guided provisioning wizard")
    p_wiz.set_defaults(func=handle_wizard)

    return parser


def main() -> None:
    """Main CLI execution."""
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except ProvisioningError as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        sys.exit(1)
    except ValueError as exc:
        print(f"\nValidation Error: {exc}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nOperation cancelled by user.", file=sys.stderr)
        sys.exit(130)


if __name__ == "__main__":
    main()
