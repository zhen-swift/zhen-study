"""The home network's privacy and evidence helpers, for priming (S8) and phase 3 (S9). Pure where it can be.

PROTOCOL-v2 §4 and RUN.md "Private data": phase 3's raw captures and artifacts name household devices. They stay in
the private folder (`/Users/zhenstudy/zhen-study2-private/`, mode 700) and are never copied or pushed. What goes
to `data/`, which `/study-sync` copies and git keeps, is built here **field by field from an allow-list**, every
address and hardware address replaced by a salted hash, and then checked: a committed record that still holds a
home address or a hardware address is never written (`assert_clean`), the job stops instead.

    h-<16 hex>  = sha256(salt + normalised address)[:16]

The salt is 32 random bytes in the private folder, made once (`ensure_salt`). One salt for the whole study, so an
address hashes the same in every block, condition and night, and the pseudo-ground truth is a union of hashes.
Each record carries `salt_id` (sha256 of the salt, first 8 hex) so a record hashed under another salt shows.
"""

from __future__ import annotations

import hashlib
import ipaddress
import os
import re
import secrets
import subprocess
from pathlib import Path

PRIVATE = Path(os.environ.get("ZHEN_STUDY2_PRIVATE", "/Users/zhenstudy/zhen-study2-private"))

MAC = re.compile(r"(?<![0-9A-Fa-f:])([0-9A-Fa-f]{1,2}(?::[0-9A-Fa-f]{1,2}){5})(?![0-9A-Fa-f:])")
IP4 = re.compile(r"(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.])")
HASHED = re.compile(r"^h-[0-9a-f]{16}$")


# ── the salt and the hash ─────────────────────────────────────────────────────────────────────────────────────

def ensure_salt(private=None):
    """The study's salt, made on first use (mode 600). Returns its bytes."""
    path = Path(private or PRIVATE) / "salt"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_hex(32) + "\n")
    return path.read_text().strip().encode()


def salt_id(salt):
    return hashlib.sha256(salt).hexdigest()[:8]


def norm(address):
    """One spelling per address: IPv4 as dotted decimal, hardware addresses lower case with two-digit octets."""
    if MAC.fullmatch(address):
        return ":".join(o.zfill(2) for o in address.lower().split(":"))
    return str(ipaddress.ip_address(address))


def hashed(salt, address):
    return "h-" + hashlib.sha256(salt + norm(address).encode()).hexdigest()[:16]


# ── the guard ─────────────────────────────────────────────────────────────────────────────────────────────────

def leaks(obj, cidr, path="$"):
    """Every string in `obj` (keys too) holding a hardware address or an address inside `cidr`. Empty means clean."""
    net = ipaddress.ip_network(cidr)
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            found += leaks(k, cidr, f"{path}.<key>")
            found += leaks(v, cidr, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            found += leaks(v, cidr, f"{path}[{i}]")
    elif isinstance(obj, str):
        if MAC.search(obj):
            found.append(f"{path}: hardware address")
        for m in IP4.finditer(obj):
            try:
                if ipaddress.ip_address(m.group(1)) in net:
                    found.append(f"{path}: home address")
            except ValueError:
                pass
    return found


def scrub_text(salt, text, cidr):
    """Free text (an error, a degradation's reason) with every home or hardware address replaced by its hash."""
    if text is None:
        return None
    net = ipaddress.ip_network(cidr)
    text = MAC.sub(lambda m: hashed(salt, m.group(1)), str(text))

    def ip(m):
        try:
            return hashed(salt, m.group(1)) if ipaddress.ip_address(m.group(1)) in net else m.group(1)
        except ValueError:
            return m.group(1)
    return IP4.sub(ip, text)


def assert_clean(record, cidr):
    problems = leaks(record, cidr)
    if problems:
        raise SystemExit("a committed record would carry raw addresses, nothing written: " + "; ".join(problems[:5]))
    return record


def committed_argv(argv, cidr, private):
    """The argv as the committed record keeps it: the home network named by its config key, private paths kept
    (they hold no address)."""
    return ["<home.cidr>" if a == cidr else a for a in argv]


# ── projections: what of a parsed run the committed record keeps ──────────────────────────────────────────────

def project_zhen(salt, parsed, cidr):
    """zhen.parse's output, allow-listed. Addresses become hashes; free text is scrubbed."""
    if not parsed.get("ok"):
        return {"ok": False, "error": scrub_text(salt, parsed.get("error"), cidr), "found": []}
    h = lambda a: hashed(salt, a)  # noqa: E731
    reach = dict(parsed.get("reach") or {})
    if isinstance(reach.get("expected_missing"), list):
        reach["expected_missing"] = sorted(h(a) for a in reach["expected_missing"])
    hosts = []
    for d in parsed.get("hosts") or []:
        hosts.append({"addresses": sorted(h(a) for a in d.get("addresses") or []),
                      "discovered_via": list(d.get("discovered_via") or []), "mac_present": bool(d.get("mac_present")),
                      "found_after_millis": d.get("found_after_millis"),
                      "first_contact_millis": d.get("first_contact_millis"),
                      "first_contact_cold": d.get("first_contact_cold")})
    engine = parsed.get("engine") or {}
    degradations = parsed.get("degradations") or []
    return {
        "ok": True, "error": None, "schema": parsed.get("schema"),
        "found": sorted({h(a) for a in parsed.get("addresses") or []}),
        "hosts": sorted(hosts, key=lambda d: d["addresses"]),
        "local_count": len(parsed.get("local") or []),
        "outcome": parsed.get("outcome"), "mode": parsed.get("mode"),
        "engine": {"kind": engine.get("kind"), "name": engine.get("name")},
        "tool": {"name": (parsed.get("tool") or {}).get("name"), "version": (parsed.get("tool") or {}).get("version")},
        "tool_self_reported_millis": parsed.get("tool_self_reported_millis"),
        "reach": reach, "neighbor_watch": parsed.get("neighbor_watch"), "ipv6_window": parsed.get("ipv6_window"),
        "discovery": parsed.get("discovery"),
        "degradations": [{"stage": d.get("stage"), "recoverable": d.get("recoverable"),
                          "reason": scrub_text(salt, d.get("reason"), cidr)}
                         for d in degradations if isinstance(d, dict)],
    }


def project_nmap(salt, parsed, cidr):
    """study 1's parse_nmap_xml output, allow-listed: found hashed, each host's discovery reason kept."""
    if not parsed.get("ok"):
        return {"ok": False, "error": scrub_text(salt, parsed.get("error"), cidr), "found": []}
    reasons = parsed.get("reasons") or {}
    return {"ok": True, "error": None,
            "found": sorted({hashed(salt, a) for a in parsed.get("addresses") or []}),
            "reasons": {hashed(salt, a): r for a, r in sorted(reasons.items())},
            "tool_self_reported_seconds": parsed.get("tool_self_reported_seconds")}


# ── the capture: who was on the wire ──────────────────────────────────────────────────────────────────────────

#: A line's IPv4 source (`IP a.b.c.d.port >` or `IP a.b.c.d >`), an ARP request's sender (`tell X`) and an ARP
#: reply's sender (`X is-at`).
_IP_SRC = re.compile(r"\bIP (\d+\.\d+\.\d+\.\d+)(?:\.\d+)? > ")
_ARP_TELL = re.compile(r"ARP, Request who-has \S+ tell (\d+\.\d+\.\d+\.\d+)")
_ARP_IS_AT = re.compile(r"ARP, Reply (\d+\.\d+\.\d+\.\d+) is-at ")


def senders(lines, cidr, scanner):
    """Addresses inside `cidr` that **sent** something in a capture: an IPv4 packet, an ARP request or an ARP reply.
    Not addresses merely asked for: a sweep asks for every address. The scanner itself is left out.
    PROTOCOL-v2 §4's "every address in home.cidr seen in that block's capture", read as senders (LEDGER 2026-12-07).
    Also returns the scanner's own ARP requests (R3, §7: root zhen counts only with ARP from the scanner)."""
    net = ipaddress.ip_network(cidr)
    seen, scanner_arp = set(), 0
    for line in lines:
        for pattern in (_IP_SRC, _ARP_TELL, _ARP_IS_AT):
            m = pattern.search(line)
            if not m:
                continue
            a = m.group(1)
            if a == scanner:
                if pattern is _ARP_TELL:
                    scanner_arp += 1
                continue
            try:
                if ipaddress.ip_address(a) in net:
                    seen.add(a)
            except ValueError:
                pass
    return seen, scanner_arp


def read_senders(pcap, cidr, scanner):
    """`senders` over a pcap (`tcpdump -r -nn`, no privilege). None when the capture cannot be read."""
    try:
        p = subprocess.run(["tcpdump", "-r", str(pcap), "-nn"], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if p.returncode != 0:
        return None
    return senders(p.stdout.splitlines(), cidr, scanner)


def project_wire(salt, summary):
    """study 1's summarise_pcap counts, with every by-address table hashed."""
    out = {}
    for k, v in (summary or {}).items():
        if isinstance(v, dict):
            out[k] = {hashed(salt, a): n for a, n in sorted(v.items())}
        elif isinstance(v, (int, float, type(None))) or k == "status":
            out[k] = v
        else:
            out[k] = None
    return out


# ── the Wi-Fi covariate ───────────────────────────────────────────────────────────────────────────────────────

_WIFI_FIELDS = {"Power": "power", "Op Mode": "op_mode", "Channel": "channel", "CCA": "cca", "RSSI": "rssi",
                "Noise": "noise", "PHY Mode": "phy_mode", "Tx Rate": "tx_rate"}


def parse_wdutil(text):
    """`wdutil info`'s WIFI section, allow-listed: no SSID, no BSSID, no addresses. `cca` is the channel's busy
    fraction as the radio measured it, the covariate PROTOCOL-v2 §4 names. The mini scans over Ethernet (`en0`):
    when its radio is off or not associated there is no channel to measure, and the record says
    `not_applicable` (LEDGER 2026-12-07, JC)."""
    section, inside = {}, False
    for line in (text or "").splitlines():
        s = line.strip()
        if s == "WIFI":
            inside = True
            continue
        if inside and re.fullmatch(r"[A-Z][A-Z0-9 ]+", s) and s != "WIFI":
            break
        if inside and ":" in s:
            key, _, value = s.partition(":")
            if key.strip() in _WIFI_FIELDS:
                section[_WIFI_FIELDS[key.strip()]] = value.strip()
    cca = None
    if "cca" in section:
        m = re.search(r"(\d+(?:\.\d+)?)", section["cca"])
        cca = float(m.group(1)) if m else None
    associated = bool(section.get("channel")) and section.get("op_mode", "").upper() not in ("", "NONE")
    status = "ok" if cca is not None and associated else "not_applicable"
    if status != "ok":
        cca = None          # a radio that is off reports "CCA : 0 %": not a measurement
    reason = None if status == "ok" else (
        "Wi-Fi is off" if section.get("power", "").lower().startswith("off") else
        "Wi-Fi is not associated: the mini scans over Ethernet" if not associated else "no CCA in wdutil info")
    return {"status": status, "reason": reason, "channel_utilisation_percent": cca,
            **{k: section.get(k) for k in ("power", "op_mode", "channel", "rssi", "noise", "phy_mode")}}


def wifi_covariate(timeout=30.0):
    """`sudo -n wdutil info` (zhenstudy's grant), parsed. The raw text is returned too, for the private folder."""
    try:
        p = subprocess.run(["sudo", "-n", "/usr/bin/wdutil", "info"], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"status": "unavailable", "reason": str(error)[:200], "channel_utilisation_percent": None}, ""
    if p.returncode != 0:
        return {"status": "unavailable", "reason": (p.stderr or "").strip()[:200],
                "channel_utilisation_percent": None}, p.stdout
    return parse_wdutil(p.stdout), p.stdout
