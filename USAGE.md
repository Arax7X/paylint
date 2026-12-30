# Using Paylint

Needs Python 3.10 or newer and nothing else.

```sh
pip install git+https://github.com/Arax7X/paylint
paylint payments.xml
```

The bank's reply (pain.002) can be given the same way: `paylint status.xml` lists what was
rejected or is still pending, with common reason codes in plain words. A rejection gives exit
code 1. "0 rejection(s) listed" is not proof that money has arrived.

`paylint payments.xml --paid statement.xml` also compares the payments with a camt.053
statement and warns when the same account, amount and reference or text already went out.
It only knows about the statements you give it, and a payment that was returned and is
being sent again is flagged too.

Files given together, or in one folder, are also compared with each other, so a batch that was
exported twice is noticed before both copies are uploaded.

`--strict` fails on warnings too, `--json` prints a report.
IBANs are shortened in the output. Files with a DTD are refused.

It checks the common mistakes, not the full ISO 20022 schema or your bank's own rules,
so a clean result does not guarantee acceptance.

## In GitHub Actions

Keep the files in a folder of a private repository and check them on every pull request.

```yaml
name: Paylint
on: pull_request
permissions:
  contents: read
jobs:
  paylint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: Arax7X/paylint@v0.4.0
        with:
          path: payments
```

## Development

```sh
python -m unittest discover -s tests
```

## Header and batch rules

Also checked: message ID, slashes in identifiers, repeated batch IDs, payment method, charge option, past execution dates and the characters in payment text.

## Batch limit

`--max-total 250000` reports an error when a payment file adds up to more than that, as a last check before upload.

## Creditor references

A structured reference that starts with `RF` (ISO 11649) has its check digits verified.

## Known accounts

`--known-accounts suppliers.csv` compares every creditor with your approved list, one `IBAN` or
`IBAN,name` per line. A new account is a warning (add `--strict` to stop on it). A name that is on
the list with another account is an error: confirm such a change with the supplier by phone, since
a changed account number is a common invoice fraud.

## Markdown report

`--markdown` prints the findings as a table to paste into a payment approval.

## Spreadsheet export

`--csv > findings.csv` opens in Excel.
