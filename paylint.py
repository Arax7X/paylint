"""Check SEPA credit transfers (pain.001) before the bank does, and explain its reply (pain.002)."""

import argparse
import json
import csv
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

__version__ = "0.4.0"
MAX_BYTES = 50 * 1024 * 1024
SEPA_CHARS = re.compile(r"[A-Za-z0-9/\-?:().,'+ ]*")
BIC = re.compile(r"[A-Z0-9]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?")
IBAN_LENGTHS = {
    "AD": 24, "AT": 20, "BE": 16, "BG": 22, "CH": 21, "CY": 28, "CZ": 24, "DE": 22,
    "DK": 18, "EE": 20, "ES": 24, "FI": 18, "FR": 27, "GB": 22, "GI": 23, "GR": 27,
    "HR": 21, "HU": 28, "IE": 22, "IS": 26, "IT": 27, "LI": 21, "LT": 20, "LU": 20,
    "LV": 21, "MC": 27, "MT": 31, "NL": 18, "NO": 15, "PL": 28, "PT": 25, "RO": 24,
    "SE": 24, "SI": 19, "SK": 24, "SM": 27, "VA": 22,
    "AL": 28, "MD": 24, "ME": 22, "MK": 19, "RS": 22,
}


# Common ISO 20022 status reason codes, in plain words.
REASONS = {
    "AC01": "the account number is wrong",
    "AC04": "the account is closed",
    "AC06": "the account is blocked",
    "AG01": "this kind of transaction is not allowed on the account",
    "AG02": "the bank operation code is not valid",
    "AM02": "the amount is not allowed",
    "AM04": "there is not enough money on the account",
    "AM05": "it is a duplicate",
    "BE04": "the creditor's address is missing or wrong",
    "DT01": "the date is not valid",
    "DU01": "the message ID was used before",
    "FF01": "the file format is not valid",
    "MD01": "there is no valid mandate",
    "MS02": "the customer gave no reason",
    "MS03": "the bank gave no reason",
    "NARR": "the bank explains in its own text",
    "RC01": "the bank code (BIC) is wrong",
    "RR04": "it was stopped for a regulatory reason",
}
ACCEPTED = {"ACCP", "ACCC", "ACFC", "ACSC", "ACSP", "ACTC", "ACCR"}


def iban_problem(iban: str):
    """Why this IBAN is wrong, or None if its format and check digits are fine."""
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{10,30}", iban):
        return "is not in IBAN format"
    expected = IBAN_LENGTHS.get(iban[:2])
    if expected and len(iban) != expected:
        return f"has {len(iban)} characters, {iban[:2]} IBANs have {expected}"
    digits = "".join(str(int(c, 36)) for c in iban[4:] + iban[:4])
    if int(digits) % 97 != 1:
        return "has wrong check digits"
    return None


def _structured_reference(tx) -> str:
    return "".join(_text(tx, "RmtInf/Strd/CdtrRefInf/Ref").split())


def rf_problem(reference: str) -> bool:
    """An ISO 11649 "RF" creditor reference carries check digits, like an IBAN."""
    if not re.match(r"RF\d\d", reference):
        return False
    if not re.fullmatch(r"RF\d\d[A-Z0-9]{1,21}", reference):
        return True
    return int("".join(str(int(c, 36)) for c in reference[4:] + reference[:4])) % 97 != 1


def target_closed(day: date) -> bool:
    """Whether TARGET, which settles SEPA payments, is closed on this day."""
    # Easter Sunday in the Gregorian calendar (Meeus/Jones/Butcher).
    a, (b, c) = day.year % 19, divmod(day.year, 100)
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    l = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    month, rest = divmod(h + l - 7 * ((a + 11 * h + 22 * l) // 451) + 114, 31)
    easter = date(day.year, month, rest + 1)
    return (day.weekday() >= 5
            or (day.month, day.day) in {(1, 1), (5, 1), (12, 25), (12, 26)}
            or (day - easter).days in (-2, 1))


def mask(iban: str) -> str:
    return iban[:4] + "…" + iban[-4:] if len(iban) > 8 else "…"


def _load(data: bytes):
    if len(data) > MAX_BYTES:
        raise ValueError("file is larger than 50 MB")
    # Payment files never need a DTD, and refusing one rules out entity attacks.
    if b"<!DOCTYPE" in data.replace(b"\0", b""):
        raise ValueError("DTD declarations are not allowed")
    try:
        root = ET.fromstring(data)
    except (ET.ParseError, LookupError, ValueError) as error:
        raise ValueError(f"not valid XML: {error}") from None
    for element in root.iter():
        element.tag = element.tag.rsplit("}", 1)[-1]
    return root


def _text(element, path: str) -> str:
    found = element.find(path)
    return (found.text or "").strip() if found is not None else ""


def _number(text: str):
    if not re.fullmatch(r"\d+(\.\d+)?", text):
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def _clean(text: str) -> str:
    """One printable line, with any IBAN in it shortened."""
    text = "".join(c for c in " ".join(text.split()) if c.isprintable())

    def shorten(match):
        # Banks also write an IBAN in groups. A capitalised word after it looks like one
        # more group, so groups are dropped from the end until the check digits fit.
        value, rest = match.group(), ""
        while True:
            compact = re.sub(r"[ -]", "", value)
            if 15 <= len(compact) <= 34 and not iban_problem(compact):
                return mask(compact) + rest
            cut = max(value.rfind(" "), value.rfind("-"))
            if cut < 0:
                return mask(value) + rest if re.fullmatch(r"[A-Z0-9]{14,34}", value) else match.group()
            value, rest = value[:cut], value[cut:] + rest

    return re.sub(r"\b[A-Z]{2}\d{2}(?:[ -]?[A-Z0-9]{1,30})+\b", shorten, text)


def _reasons(element) -> str:
    parts = []
    for info in element.findall("StsRsnInf"):
        code = _clean(_text(info, "Rsn/Cd") or _text(info, "Rsn/Prtry"))
        extra = _clean(" ".join((a.text or "") for a in info.findall("AddtlInf")))
        if code:
            parts.append(f"{code} ({REASONS[code]})" if code in REASONS else code)
        if extra:
            parts.append(extra)
    return "; ".join(parts)


def read_status(report):
    """Findings for a pain.002 reply. Anything not clearly accepted is listed."""
    findings, counts = [], {"rejected": 0, "statuses": 0}

    def look(where, element, code_path):
        status = _clean(_text(element, code_path))
        reasons = _reasons(element)
        if not status and not reasons:
            return
        counts["statuses"] += 1
        if status in ACCEPTED:
            return
        level, words = "warning", f"status {status or 'not given'}"
        if status == "RJCT":
            level, words = "error", "rejected"
            counts["rejected"] += 1
        elif status == "PART":
            words = "partly accepted"
        elif status == "PDNG":
            words = "still pending"
        elif status == "ACWC":
            words = "accepted with a change"
        findings.append({"level": level, "where": where,
                         "message": f"{words}: {reasons}" if reasons else words})

    for group in report.findall("OrgnlGrpInfAndSts"):
        look("whole file", group, "GrpSts")
    for number, batch in enumerate(report.findall("OrgnlPmtInfAndSts"), 1):
        where = f"batch {_clean(_text(batch, 'OrgnlPmtInfId')) or number}"
        look(where, batch, "PmtInfSts")
        for index, tx in enumerate(batch.findall("TxInfAndSts"), 1):
            name = _clean(_text(tx, "OrgnlEndToEndId"))
            look(f"{where}, payment {name or index}", tx, "TxSts")
    if not counts["statuses"]:
        findings.append({"level": "error", "where": "file",
                         "message": "the report holds no status"})
    # "Partly accepted" means something was refused, even if it is not listed.
    if not counts["rejected"] and any(f["message"].startswith("partly") for f in findings):
        findings.append({"level": "error", "where": "file",
                         "message": "partly accepted, but no rejected payment is listed; ask the bank"})
    return findings, {"type": "status report", "rejected": counts["rejected"]}


def read_paid(data: bytes):
    """Outgoing payments on a camt.053 statement, and how many could not be read."""
    root = _load(data)
    if not root.findall("BkToCstmrStmt/Stmt"):
        raise ValueError("not a camt.053 statement")
    paid, unreadable = [], 0
    for entry in root.findall("BkToCstmrStmt/Stmt/Ntry"):
        # A reversed credit is also a debit, but it is not a payment.
        if _text(entry, "CdtDbtInd") != "DBIT" or _text(entry, "RvslInd") in ("true", "1"):
            continue
        details = entry.findall("NtryDtls/TxDtls")
        if not details:
            unreadable += 1
        for tx in details:
            amount = (tx.find("AmtDtls/TxAmt/Amt") if tx.find("Amt") is None else tx.find("Amt"))
            if amount is None and len(details) == 1:
                amount = entry.find("Amt")
            value = _number((amount.text or "").strip()) if amount is not None else None
            iban = _text(tx, "RltdPties/CdtrAcct/Id/IBAN")
            reference = _text(tx, "Refs/EndToEndId")
            reference = "" if reference == "NOTPROVIDED" else reference
            remittance = " ".join((t.text or "").strip() for t in tx.findall("RmtInf/Ustrd"))
            structured = _structured_reference(tx)
            if value is None or not iban or not (reference or remittance or structured):
                unreadable += 1
                continue
            paid.append({"iban": iban, "amount": value, "currency": amount.get("Ccy"),
                         "reference": reference, "text": remittance, "structured": structured,
                         "date": _text(entry, "BookgDt/Dt") or _text(entry, "BookgDt/DtTm")[:10]})
    return paid, unreadable


def already_paid(data: bytes, paid):
    """Warn about payments in a pain.001 file that the statement shows as sent."""
    root = _load(data)
    initiation = root if root.tag == "CstmrCdtTrfInitn" else root.find("CstmrCdtTrfInitn")
    if initiation is None:
        return []
    findings = []
    # Looking at every old payment for every new one is too slow for a long statement.
    same_amount = {}
    for old in paid:
        for kind in ("reference", "text", "structured"):
            if old[kind]:
                key = (old["iban"], old["amount"], old["currency"], kind, old[kind])
                same_amount.setdefault(key, []).append(old)
    for number, batch in enumerate(initiation.findall("PmtInf"), 1):
        for index, tx in enumerate(batch.findall("CdtTrfTxInf"), 1):
            element = tx.find("Amt/InstdAmt")
            if element is None:
                continue
            amount = _number((element.text or "").strip())
            iban = _text(tx, "CdtrAcct/Id/IBAN")
            reference = _text(tx, "PmtId/EndToEndId")
            reference = "" if reference == "NOTPROVIDED" else reference
            remittance = _text(tx, "RmtInf/Ustrd")
            structured = _structured_reference(tx)
            # Account and amount alone would flag every monthly rent payment.
            alike = (old for kind, value in (("reference", reference), ("text", remittance),
                                             ("structured", structured))
                     for old in same_amount.get((iban, amount, element.get("Ccy"), kind, value), []))
            for old in alike:
                # Two different invoice references mean two different invoices.
                if not (structured and old["structured"] and structured != old["structured"]):
                    findings.append({
                        "level": "warning",
                        "where": f"batch {_text(batch, 'PmtInfId') or number}, transaction {index}",
                        "message": f"looks already paid on {old['date']}: same account, amount "
                                   "and reference or text"})
                    break
    return findings


def _name(text: str) -> str:
    return " ".join(text.split()).casefold()


def read_accounts(path):
    """Approved creditor accounts, one "IBAN" or "IBAN,name" per line, as (IBANs, names)."""
    with open(path, encoding="utf-8-sig", newline="") as handle:
        # The separator shows in the first line that holds data, not in a comment.
        sample = next((l for l in handle if l.strip() and not l.lstrip().startswith("#")), "")
        handle.seek(0)
        delimiter = ";" if sample.count(";") > sample.count(",") else ","
        rows = list(enumerate(csv.reader(handle, delimiter=delimiter), 1))
    ibans, names, header = set(), {}, True
    for line, row in rows:
        first = "".join(row[0].split()).upper() if row else ""
        # Empty lines, comments and a header line, also one below a comment, are left out.
        if not first or first.startswith("#"):
            continue
        if header:
            header = False
            if not any(map(str.isdigit, first)):
                continue
        # A typo here would make every payment to this supplier look new.
        if iban_problem(first):
            raise ValueError(f"line {line}: not a valid IBAN")
        ibans.add(first)
        if len(row) > 1 and row[1].strip():
            names.setdefault(_name(row[1]), []).append(first)
    if not ibans:
        raise ValueError("no accounts in the file")
    return ibans, names


def unknown_accounts(data: bytes, accounts):
    """Payments to accounts that are not on the approved list, a common sign of invoice fraud."""
    root = _load(data)
    initiation = root if root.tag == "CstmrCdtTrfInitn" else root.find("CstmrCdtTrfInitn")
    if initiation is None:
        return []
    ibans, names = accounts
    findings = []
    for number, batch in enumerate(initiation.findall("PmtInf"), 1):
        for index, tx in enumerate(batch.findall("CdtTrfTxInf"), 1):
            iban = _text(tx, "CdtrAcct/Id/IBAN")
            if not iban or iban in ibans:
                continue
            name = _text(tx, "Cdtr/Nm")
            listed = names.get(_name(name))
            findings.append({
                "level": "error" if listed else "warning",
                "where": f"batch {_text(batch, 'PmtInfId') or number}, transaction {index}",
                "message": f"{_clean(name)} is on your list with another account "
                           f"({', '.join(map(mask, listed))}), not {mask(iban)}; confirm the change"
                           if listed else
                           f"creditor account {mask(iban)} is not on your list of known accounts"})
    return findings


def large_payments(data: bytes, limit):
    """Single payments above an amount that someone should look at."""
    root = _load(data)
    initiation = root if root.tag == "CstmrCdtTrfInitn" else root.find("CstmrCdtTrfInitn")
    if initiation is None:
        return []
    findings = []
    for number, batch in enumerate(initiation.findall("PmtInf"), 1):
        for index, tx in enumerate(batch.findall("CdtTrfTxInf"), 1):
            amount = _number(_text(tx, "Amt/InstdAmt"))
            if amount is not None and amount > limit:
                findings.append({
                    "level": "error",
                    "where": f"batch {_text(batch, 'PmtInfId') or number}, transaction {index}",
                    "message": f"amount {amount} to {_clean(_text(tx, 'Cdtr/Nm'))} is above the limit of {limit}"})
    return findings


def across_files(data: bytes, name: str, seen: dict):
    """What this pain.001 file repeats from an earlier one in the same run."""
    root = _load(data)
    initiation = root if root.tag == "CstmrCdtTrfInitn" else root.find("CstmrCdtTrfInitn")
    if initiation is None:
        return []
    findings = []
    message_id = _text(initiation, "GrpHdr/MsgId")
    if message_id:
        earlier = seen.setdefault(message_id, name)
        if earlier != name:
            findings.append({"level": "error", "where": "group header",
                             "message": f"MsgId {_clean(message_id)} is also used by {earlier}; "
                                        "is this the same batch twice?"})
    for number, batch in enumerate(initiation.findall("PmtInf"), 1):
        for index, tx in enumerate(batch.findall("CdtTrfTxInf"), 1):
            reference = _text(tx, "PmtId/EndToEndId")
            reference = "" if reference == "NOTPROVIDED" else reference
            remittance = _text(tx, "RmtInf/Ustrd")
            structured = _structured_reference(tx)
            amount = _number(_text(tx, "Amt/InstdAmt"))
            iban = _text(tx, "CdtrAcct/Id/IBAN")
            # Without any reference or text, equal payments cannot be told apart.
            if not (iban and amount and (reference or remittance or structured)):
                continue
            key = (iban, amount, reference, remittance, structured)
            earlier = seen.setdefault(key, name)
            if earlier != name:
                findings.append({
                    "level": "warning",
                    "where": f"batch {_text(batch, 'PmtInfId') or number}, transaction {index}",
                    "message": f"same account, amount and reference or text as a payment in "
                               f"{earlier}; possible double payment"})
    return findings


def check(data: bytes):
    """Return (findings, summary). Each finding has a level, a place and a message."""
    root = _load(data)
    report = root if root.tag == "CstmrPmtStsRpt" else root.find("CstmrPmtStsRpt")
    if report is not None:
        return read_status(report)
    initiation = root if root.tag == "CstmrCdtTrfInitn" else root.find("CstmrCdtTrfInitn")
    if initiation is None:
        raise ValueError("not a pain.001 credit transfer or pain.002 status file")

    findings = []

    def add(where, message, level="error"):
        findings.append({"level": level, "where": where, "message": message})

    def totals(where, element, transactions, total, required):
        declared_count = _text(element, "NbOfTxs")
        declared_sum = _text(element, "CtrlSum")
        if declared_count:
            if (declared_count.lstrip("0") or "0") != str(len(transactions)):
                add(where, f"NbOfTxs says {declared_count}, "
                           f"found {len(transactions)} transaction(s)")
        elif required:
            add(where, "NbOfTxs is missing")
        if declared_sum and _number(declared_sum) != total:
            add(where, f"CtrlSum says {declared_sum}, transactions add up to {total}")

    def party(where, element, path, label):
        name = _text(element, f"{path}/Nm")
        if not name:
            add(where, f"{label} name is missing")
        elif len(name) > 70:
            add(where, f"{label} name is longer than 70 characters")
        elif not SEPA_CHARS.fullmatch(name):
            add(where, f"{label} name has characters outside the basic SEPA set", "warning")

    def account(where, element, path, label):
        iban = _text(element, f"{path}/Id/IBAN")
        if not iban:
            add(where, f"{label} IBAN is missing")
            return ""
        problem = iban_problem(iban)
        if problem:
            add(where, f"{label} IBAN {mask(iban)} {problem}")
        return iban

    everything, grand_total = [], Decimal(0)
    seen_ids, seen_payments = {}, {}
    batches = initiation.findall("PmtInf")
    if not batches:
        add("file", "no payment batches (PmtInf)")

    for number, batch in enumerate(batches, 1):
        where = f"batch {_text(batch, 'PmtInfId') or number}"
        batch_id = _text(batch, "PmtInfId")
        if batch_id and batch_id in [_text(other, "PmtInfId") for other in batches[:number - 1]]:
            add(where, "PmtInfId is used by an earlier batch")
        if len(batch_id) > 35:
            add(where, "PmtInfId is longer than 35 characters")
        method = _text(batch, "PmtMtd")
        if method and method != "TRF":
            add(where, f"PmtMtd is {_clean(method)!r}, a credit transfer uses TRF")
        for charges in {_text(e, "ChrgBr") for e in [batch, *batch.findall("CdtTrfTxInf")]}:
            if charges and charges != "SLEV":
                add(where, f"ChrgBr is {_clean(charges)!r}, SEPA uses SLEV")
        # Newer versions give the date as Dt or as a date and time, DtTm.
        wanted = (_text(batch, "ReqdExctnDt") or _text(batch, "ReqdExctnDt/Dt")
                  or _text(batch, "ReqdExctnDt/DtTm"))
        if not wanted:
            add(where, "ReqdExctnDt is missing")
        try:
            day = date.fromisoformat(wanted[:10]) if wanted else None
            if day and day < date.today():
                add(where, f"requested execution date {_clean(wanted)} is in the past", "warning")
            elif day and target_closed(day):
                add(where, f"requested execution date {_clean(wanted)} is a weekend or TARGET holiday, "
                           "so the bank moves or rejects it", "warning")
        except ValueError:
            add(where, f"ReqdExctnDt {_clean(wanted)!r} is not a date")
        party(where, batch, "Dbtr", "debtor")
        account(where, batch, "DbtrAcct", "debtor")
        own = _text(batch, "DbtrAgt/FinInstnId/BIC") or _text(batch, "DbtrAgt/FinInstnId/BICFI")
        if own and not BIC.fullmatch(own):
            add(where, "debtor BIC is not 8 or 11 valid characters")
        transactions = batch.findall("CdtTrfTxInf")
        batch_total = Decimal(0)
        if not transactions:
            add(where, "has no transactions")
        for index, tx in enumerate(transactions, 1):
            end_to_end = _text(tx, "PmtId/EndToEndId")
            at = f"{where}, transaction {index}"
            if not end_to_end:
                add(at, "EndToEndId is missing")
            elif end_to_end != "NOTPROVIDED":
                if len(end_to_end) > 35:
                    add(at, "EndToEndId is longer than 35 characters")
                if end_to_end in seen_ids:
                    add(at, f"EndToEndId {end_to_end} already used in {seen_ids[end_to_end]}")
                seen_ids.setdefault(end_to_end, at)

            party(at, tx, "Cdtr", "creditor")
            iban = account(at, tx, "CdtrAcct", "creditor")
            if iban and not iban_problem(iban) and iban[:2] not in IBAN_LENGTHS:
                add(at, f"creditor account is in {iban[:2]}, outside the SEPA area", "warning")
            bic = _text(tx, "CdtrAgt/FinInstnId/BIC") or _text(tx, "CdtrAgt/FinInstnId/BICFI")
            if bic and not BIC.fullmatch(bic):
                add(at, "creditor BIC is not 8 or 11 valid characters")

            element = tx.find("Amt/InstdAmt")
            raw = (element.text or "").strip() if element is not None else ""
            if element is not None and element.get("Ccy") != "EUR":
                add(at, f"currency is {element.get('Ccy')!r}, SEPA transfers use EUR")
            amount = _number(raw)
            if amount is None or amount <= 0:
                add(at, f"amount {raw!r} is not a positive number")
            else:
                if amount.as_tuple().exponent < -2:
                    add(at, f"amount {raw} has more than two decimals")
                if amount > Decimal("999999999.99"):
                    add(at, f"amount {raw} is above the SEPA maximum")
                batch_total += amount

            structured = _structured_reference(tx).upper()
            if rf_problem(structured):
                shown = "".join(c for c in structured[:35] if c.isprintable())
                add(at, f"creditor reference {shown} has wrong check digits or format")
            remittance = _text(tx, "RmtInf/Ustrd")
            lines = len(tx.findall("RmtInf/Ustrd"))
            if lines > 1:
                add(at, "more than one Ustrd text, SEPA allows one")
            if lines and tx.find("RmtInf/Strd") is not None:
                add(at, "both Ustrd text and a structured reference, SEPA allows one of them",
                    "warning")
            if len(remittance) > 140:
                add(at, "remittance text is longer than 140 characters")
            if not SEPA_CHARS.fullmatch(remittance):
                add(at, "remittance text has characters outside the basic SEPA set", "warning")

            if iban and amount:
                # A structured reference is what tells two equal invoices apart.
                key = (iban, amount, remittance, _structured_reference(tx))
                if key in seen_payments:
                    add(at, f"same account, amount and text as {seen_payments[key]}; "
                            "possible double payment", "warning")
                seen_payments.setdefault(key, at)

        totals(where, batch, transactions, batch_total, required=False)
        everything += transactions
        grand_total += batch_total

    identifiers = [("group header", "MsgId", _text(initiation, "GrpHdr/MsgId"))]
    for batch in batches:
        identifiers.append(("batch", "PmtInfId", _text(batch, "PmtInfId")))
        identifiers += [("payment", "EndToEndId", _text(tx, "PmtId/EndToEndId"))
                        for tx in batch.findall("CdtTrfTxInf")]
    for place, label, value in identifiers:
        if value.startswith("/") or value.endswith("/") or "//" in value:
            add(place, f"{label} {_clean(value)} starts or ends with / or contains //")

    for place, label, value in identifiers:
        if not SEPA_CHARS.fullmatch(value):
            add(place, f"{label} {_clean(value)} has characters outside the basic SEPA set",
                "warning")

    header = initiation.find("GrpHdr")
    if header is None:
        add("file", "group header (GrpHdr) is missing")
    else:
        message_id = _text(header, "MsgId")
        if not message_id:
            add("group header", "MsgId is missing")
        elif len(message_id) > 35:
            add("group header", "MsgId is longer than 35 characters")
        totals("group header", header, everything, grand_total, required=True)

    summary = {"batches": len(batches), "transactions": len(everything),
               "total": str(grand_total)}
    return findings, summary


def _escape(text: str, is_property: bool = False) -> str:
    text = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return text.replace(":", "%3A").replace(",", "%2C") if is_property else text


def _expand(names, suffix: str):
    """Files as given, and every matching file inside any folder."""
    found = []
    for name in names:
        path = Path(name)
        if path.is_dir():
            inside = sorted(str(p) for p in path.rglob("*")
                            if p.suffix.lower() == suffix and p.is_file())
            if not inside:
                raise ValueError(f"no {suffix} files in {name}")
            found += inside
        else:
            found.append(name)
    return found


def _money(text):
    try:
        value = Decimal(text)
    except ArithmeticError:
        raise argparse.ArgumentTypeError(f"not an amount: {text}") from None
    if not value.is_finite():
        raise argparse.ArgumentTypeError(f"not an amount: {text}")
    return value


def markdown_table(header, rows):
    cell = lambda value: str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ")
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(map(cell, row)) + " |" for row in rows]
    return "\n".join(lines)


def table_rows(reports):
    return [[r["file"], f["level"], f["where"], f["message"]] for r in reports for f in r["findings"]]


def safe_cell(value):
    """Excel runs a cell that starts with = + - or @ as a formula, so text is quoted."""
    text = "" if value is None else str(value)
    if text[:1] in ("=", "+", "-", "@", "\t", "\r") and not re.fullmatch(r"-?\d+(\.\d+)?", text):
        return "'" + text
    return text


def write_csv(header, rows):
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(header)
    writer.writerows([safe_cell(value) for value in row] for row in rows)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="paylint", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("files", nargs="+", help="pain.001 or pain.002 XML files, or folders of them")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true")
    output.add_argument("--markdown", action="store_true", help="a table for approval notes")
    output.add_argument("--csv", action="store_true", help="for spreadsheets")
    output.add_argument("--github", action="store_true", help="GitHub Actions annotations")
    parser.add_argument("--strict", action="store_true", help="fail on warnings too")
    parser.add_argument("--paid", action="append", default=[], metavar="STATEMENT",
                        help="camt.053 statement to compare against; can be repeated")
    parser.add_argument("--max-total", type=_money, metavar="EUR",
                        help="report an error when a file's total is above this")
    parser.add_argument("--max-amount", type=_money, metavar="EUR",
                        help="report an error for a single payment above this")
    parser.add_argument("--known-accounts", metavar="FILE",
                        help="approved creditor accounts, one IBAN or IBAN,name per line")
    args = parser.parse_args(argv)

    paid = []
    for name in args.paid:
        try:
            with open(name, "rb") as handle:
                found, unreadable = read_paid(handle.read(MAX_BYTES + 1))
        except (OSError, ValueError) as error:
            print(f"paylint: {name}: {error}", file=sys.stderr)
            return 2
        paid += found
        # Say what was compared, so silence is not mistaken for "nothing was paid".
        print(f"paylint: {name}: comparing with {len(found)} outgoing payment(s), "
              f"{unreadable} could not be compared", file=sys.stderr)

    accounts = None
    if args.known_accounts:
        try:
            accounts = read_accounts(args.known_accounts)
        except (OSError, ValueError, csv.Error) as error:
            print(f"paylint: {args.known_accounts}: {error}", file=sys.stderr)
            return 2

    status, reports, seen = 0, [], {}
    try:
        # Listed twice, a file would look like every payment in it goes out twice.
        files = list({Path(f).resolve(): f for f in _expand(args.files, ".xml")}.values())
    except ValueError as error:
        print(f"paylint: {error}", file=sys.stderr)
        return 2
    for name in files:
        try:
            with open(name, "rb") as handle:
                data = handle.read(MAX_BYTES + 1)
            findings, summary = check(data)
            findings += across_files(data, name, seen)
            if paid:
                findings += already_paid(data, paid)
            if args.max_amount is not None:
                findings += large_payments(data, args.max_amount)
            if accounts:
                findings += unknown_accounts(data, accounts)
        except (OSError, ValueError) as error:
            print(f"paylint: {name}: {error}", file=sys.stderr)
            if args.github:
                print(f"::error file={_escape(name, True)},title=paylint::{_escape(str(error))}")
            status = 2
            continue
        if args.max_total is not None and "total" in summary and Decimal(str(summary["total"])) > args.max_total:
            findings.append({"level": "error", "where": "file",
                             "message": f"total {summary['total']} is above the limit of {args.max_total}"})
        failing = [f for f in findings if args.strict or f["level"] == "error"]
        status = max(status, 1 if failing else 0)
        reports.append({"file": name, **summary, "findings": findings})
        if not (args.json or args.markdown or args.csv):
            for f in findings:
                if args.github:
                    print(f"::{f['level']} file={_escape(name, True)},title=paylint::"
                          f"{_escape(f['where'] + ': ' + f['message'])}")
                else:
                    print(f"{name}: {f['level']}: {f['where']}: {f['message']}")
            if "rejected" in summary:
                print(f"{name}: status report, {summary['rejected']} rejection(s) listed")
            else:
                print(f"{name}: {summary['transactions']} transaction(s), "
                      f"EUR {summary['total']}, {len(findings)} finding(s)")
    payments = [r for r in reports if "total" in r]
    if len(payments) > 1 and not (args.json or args.markdown or args.csv or args.github):
        total = sum(Decimal(str(r["total"])) for r in payments)
        print(f"all files: {sum(r['transactions'] for r in payments)} transaction(s), EUR {total:.2f}")
    if args.json:
        print(json.dumps(reports, indent=2))
    elif args.csv:
        write_csv(["file", "level", "where", "message"], table_rows(reports))
    elif args.markdown:
        print(markdown_table(["file", "level", "where", "message"], table_rows(reports)))
    return status


def run():
    """main(), but quiet when the reader of a pipe stops early, as `head` does."""
    # Redirected output on Windows cannot hold every letter that a name can.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    try:
        code = main()
        sys.stdout.flush()
        return code
    except BrokenPipeError:
        # Send what is still buffered nowhere, so that exiting stays quiet too.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 141


if __name__ == "__main__":
    sys.exit(run())
