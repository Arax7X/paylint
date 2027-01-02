# Changelog

## Unreleased

- `--max-amount` flags large single payments.
- `--paid` with a long statement is much faster.
- A message, batch or payment ID with characters outside the basic SEPA set, such as `_` or `#`, gives a warning.
- An IBAN written in groups in the bank's reply is shortened too.
- Redirected output on Windows no longer crashes on names with letters outside its codepage.
- Cutting the output short, as with `| head`, no longer ends in an error.
- A known-accounts file with a comment above its header line is read.
- A PmtInfId longer than 35 characters is reported.
- An execution date given with a time (`DtTm`) is no longer reported as missing.
- Several files end with one combined count and total.
- A batch without ReqdExctnDt is reported.
- A creditor IBAN outside the SEPA area gives a warning.
- A wrong debtor BIC is reported.
- IBAN lengths are checked for the newest SEPA countries.
- A pain.002 status `ACFC` (accepted, funds checked) is no longer listed as a warning.
- An `NbOfTxs` written with leading zeros, such as `002`, is no longer called wrong.
- Two `Ustrd` texts in one payment are reported, and text together with a structured reference gets a warning.
- A BIC with digits in its first four characters, which ISO 20022 allows, is no longer reported as wrong.
- A non-EUR currency is reported even when the amount is also wrong, so both can be fixed at once.
- A requested execution date on a weekend or TARGET holiday gets a warning.
- `--known-accounts FILE` warns about a payment to an account that is not on your approved list, and reports an error when a listed supplier is paid on a different account.
- `--csv` exports findings for spreadsheets.
- `--markdown` prints a table of findings.
- Files checked together are compared: a message ID used by two of them is an error, and the same payment in two of them is a warning.
- A mistyped `RF` creditor reference is reported before the bank sees it.
- Equal payments with different structured references are no longer called a double payment, and `--paid` compares those references too.
- Files ending in `.XML` are no longer skipped when you pass a folder.
- A bad `--max-total` value is reported instead of crashing.
- `--max-total` stops a batch above a limit.
- Warns about payment text a bank may reject.
- Warns when the requested execution date has passed.
- `ChrgBr` other than `SLEV` is reported.
- `PmtMtd` other than `TRF` is reported.
- A repeated `PmtInfId` is reported.
- Identifiers may not start or end with `/` or contain `//`.
- `MsgId` must be present and at most 35 characters.

## 0.4.0

- `--paid` compares a payment file with a bank statement and warns about payments already sent
- Explains the DU01 and NARR reason codes

## 0.3.0

- Reads the bank's pain.002 status report and explains rejections

## 0.2.1

- A payment batch with no transactions is now reported

## 0.2.0

- New GitHub Action that marks problems on pull requests
- Folders can be given as well as files

## 0.1.0

- First version
