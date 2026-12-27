# Using Paylint

Needs Python 3.10 or newer and nothing else.

```sh
pip install git+https://github.com/Arax7X/paylint
paylint payments.xml
```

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
      - uses: Arax7X/paylint@v0.2.1
        with:
          path: payments
```

## Development

```sh
python -m unittest discover -s tests
```
