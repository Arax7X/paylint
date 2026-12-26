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

## Development

```sh
python -m unittest discover -s tests
```
