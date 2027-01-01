# What changed

The newest release is first. Dates are year-month-day.

## Not released yet

- Every pattern and word list now lives in `rules.json`; the code no longer holds a second copy of any rule. What is found has not changed.
- The two big detect files are split: names, addresses and shared parts each have their own file.
- A shared file of values each check takes and refuses (`cases/checks.json`) holds the Python and JavaScript checks to the same answers.
- Style, type and coverage checks run on every change. Workflow actions are pinned to exact commits.
- New: `CONTRIBUTING.md`, `SECURITY.md` and this file.
- Removed the US routing-number check, which nothing had used since 0.2.1.

## 0.2.1 (2027-01-01)

- **Names without a title**: after "My name is" and the like, who speaks in a chat ("Lisa: ..."), and a first name on its own when the lists are sure of it. About 1,650 more names from 100 or so countries.
- **Your own word lists**: `always` and `never`, in Python, JavaScript and on the command line.
- **More countries**: Emirates ID, Canadian social insurance numbers and postal codes, Australian tax file and Medicare numbers, Aadhaar, Indian PAN.
- **Vehicles**: VINs and number plates.
- **Every date and every web address**, each behind a switch that is off unless asked for.
- Fixed: a labelled bank account is no longer called an NHS number. A labelled card or routing number goes even when its check digit is wrong. "San Francisco" and "Dear Policyholder" are not names.
- A second public test set is measured next to the first (`bench/RESULTS.md`).

## 0.2.0 (2027-01-01)

- **United States**: Social Security numbers, employer numbers, ZIP codes, US street addresses and phone numbers.
- **Europe**: tax and ID numbers of ten countries, VAT numbers, and streets, titles and sign-offs in German, French, Spanish, Italian and Dutch.
- **Secrets**: API keys and tokens of well-known services, private keys, passwords after their label.
- **GPS coordinates**, IPv6 and MAC addresses.
- The rules added here live in one data file both versions read.
- An npm package, `piistrip`, with the same rules as the Python package.
- An accuracy measure on a public test set (`bench/`).

## 0.1.0 (2027-01-01)

- First release: a Python package, a sealed website and a Claude skill. Finds names, addresses, emails, phone numbers, and South African and UK numbers; replaces them with labels; puts them back with a key.
