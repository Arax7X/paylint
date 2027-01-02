# Paylint

Check SEPA payment files (pain.001) before the bank does: IBAN check digits, totals, amounts, repeated references and possible double payments. It also explains the bank's rejections (pain.002).

**Why I built it:** A rejected payment file costs a day, and the bank's error message rarely says which line is wrong.

`--max-amount 25000` flags any single payment above that, and `--max-total` does the same for a whole file.
