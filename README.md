# piistrip

**Sponsored by [automize.co.za](https://automize.co.za).**

[![Tests](https://github.com/automize-co-za/piistrip/actions/workflows/test.yml/badge.svg)](https://github.com/automize-co-za/piistrip/actions/workflows/test.yml)
[![PyPI](https://img.shields.io/pypi/v/piistrip)](https://pypi.org/project/piistrip/)
[![npm](https://img.shields.io/npm/v/piistrip)](https://www.npmjs.com/package/piistrip)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue)](LICENSE)

Take the personal details out of a piece of text before you give it to an AI model or send it to anyone, and put them back in the answer.

**Try it now at [piistrip.com](https://piistrip.com)**: nothing to install, and your browser blocks the page from sending anything. Click a made-up example (USA, South Africa, UK, Europe, a developer log) to see it work without typing your own data.

It comes three ways: a **Python package** (`pip install piistrip`), a **JavaScript package** for the browser and Node (`npm install piistrip`), and the **website**. All three run the same rules.

![A made-up example is clicked, the personal details are found and replaced by labels, an answer with labels gets the details back, and the page shows its accuracy and the laws it is built for](https://raw.githubusercontent.com/automize-co-za/piistrip/main/docs/demo.gif)

```
Dear Thabo Mokoena,                         Dear [Name 1],
Your ID number 8001015009087 is on file.    Your ID number [SA ID 1] is on file.
Call 082 555 1234.                    →     Call [Phone 1].
```

Each detail becomes a label. The same detail gets the same label every time, so the text still makes sense. You keep a key; with it, the labels in whatever comes back turn into the details again.

- **No AI inside.** Patterns, check digits and word lists only, so it can sit in front of any AI, gives the same answer every time, and runs in milliseconds.
- **Nothing is sent.** It runs on your own machine. There is no network code in it.
- **No other packages.** The Python package uses only the standard library; the JavaScript package uses nothing at all.
- **MIT licence.** No warranty: see "Limits" below.

## Install

```
pip install piistrip     # Python 3.9 or newer
npm install piistrip     # the browser, and Node 20 or newer
```

## Use it in Python

```python
from piistrip import strip_text, restore_text

stripped = strip_text("Dear Thabo Mokoena, your ID number is 8001015009087.")
stripped.text   # 'Dear [Name 1], your ID number is [SA ID 1].'
stripped.key    # keep this to yourself

# ...send stripped.text to the model...

restore_text("Thank you, [Name 1].", stripped.key).text   # 'Thank you, Thabo Mokoena.'
```

The key is plain data, so you can save it with `json.dump` and load it again with `piistrip.parse_key`. Pass an earlier key as the second argument of `strip_text` and the same person keeps the same label as last time.

To let a person check the finds first, use `find` and `strip`:

```python
from piistrip import find, strip, manual_entity

entities = find(text)                    # every detail found, each one accepted
entities[2].accepted = False             # leave this one as it is
entities.append(manual_entity("name", "Blue Heron"))   # one that was missed
stripped = strip(text, entities)
```

### Switches and your own word lists

```python
strip_text(
    text,
    dates=True,                          # every date, not only a date of birth
    urls=True,                           # every web address
    always=["Project Kestrel", "Acme"],  # your own words: a client, a project, a product
    never=["Victoria Falls"],            # words to leave alone even when they look like a detail
)
```

`find` takes the same four. Your own words are found in any case and come back as they were written.

## Use it on the command line

```
piistrip strip   letter.txt --key key.json -o stripped.txt
piistrip restore answer.txt --key key.json -o restored.txt
```

Leave out the file to read from standard input, and `-o` to write to standard output. The key file is written so that only you can read it.

`strip` also takes `--dates`, `--urls`, `--always words.txt` and `--never words.txt` (one word or phrase on each line).

## Use it in JavaScript

```
npm install piistrip
```

```js
import { stripText, restoreText } from 'piistrip';

const stripped = await stripText('Dear Thabo Mokoena, call 082 555 1234.');
// stripped.text: "Dear [Name 1], call [Phone 1]."
const back = restoreText(answer, stripped.key);

// The same switches and word lists as the Python package:
await stripText(text, null, {dates: true, urls: true, always: ['Project Kestrel'], never: ['Victoria Falls']});
```

The same rules as the Python package, for the browser and Node 20 or later. No other packages, and no network code.

## Use it before an AI, with no AI inside

piistrip has no AI model in it: only patterns, check digits and word lists. So it can sit in front of any AI without sending your text to another one first, it gives the same answer every time, and it runs in a few milliseconds with nothing to download.

## Use it in the browser

[piistrip.com](https://piistrip.com) is one page: paste text, check what was found, copy the stripped text; later, paste the answer and get the details back.

The page also has:

- **Examples to try**: a button each for the USA, South Africa, the UK, Europe and a developer log. Each click makes a new made-up paragraph with valid-looking numbers.
- **How accurate it is**: the measured numbers, with the weak spots shown.
- **The laws it is built for**: what the GDPR and UK GDPR, POPIA, the CCPA and HIPAA ask for, what piistrip takes out for each, and what it does not do yet.
- **Questions**: what it misses, where the key lives, and how to check that nothing is sent.

The page is **sealed**: it carries `Content-Security-Policy: connect-src 'none'`, so your browser refuses any request the page tries to make. You do not have to take anyone's word for it. Open the developer tools, go to the Network tab, and strip some text: nothing goes out. Or load the page, switch off your internet, and use it.

## Use it with Claude

`skill/piistrip/` is a skill for Claude Code and the Claude desktop app. It tells Claude to strip a file before reading it, work on the stripped copy, and put the details back at the end without looking. Copy that folder into your skills folder and install the package.

It covers files on your machine. Anything you type or paste into the chat itself is seen as typed.

## What it finds

| Found by shape and check digit | Found from the words around them |
|---|---|
| Email addresses, phone numbers, bank card numbers, IBANs | Names |
| **South Africa:** ID numbers | Street addresses (US, UK, South African, German, French, Spanish, Italian and Dutch shapes) |
| **UK:** National Insurance and NHS numbers, postcodes, driving licence numbers | Dates of birth |
| **US:** Social Security numbers, employer numbers (EIN), ZIP codes after a state | Passport, tax, bank account, routing and sort code numbers |
| **UAE, Canada, Australia, India:** Emirates ID, Canadian postal codes, Aadhaar numbers, Indian PAN | Canadian social insurance numbers, Australian tax file and Medicare numbers |
| **Europe:** German tax ID, French social security number, Spanish DNI and NIE, Italian codice fiscale, Polish PESEL, Swedish and Danish personal numbers, Irish PPS, Belgian national number, VAT numbers | Dutch BSN, driving licences, medical record and member numbers |
| **Places:** GPS coordinates | ZIP codes, latitude and longitude after their label |
| **Computers:** IP addresses (v4 and v6), MAC addresses | Passwords, API keys and tokens after their label |
| **Secrets:** API keys and tokens of well-known services, private keys, passwords inside web addresses | |
| **Vehicles:** VINs, UK and South African number plates | Number plates after their label |
| **Only when you ask:** every date (`dates`), every web address (`urls`) | Your own words (`always`) |

Names are found from words such as "Dear", "Mr", "Herr", "Madame", "Señor", "My name is" and "Kind regards", from who speaks in a chat or script ("Lisa: ..."), from lists of about 47,000 first names and surnames from 100 or so countries, and from the names in email addresses. A first name on its own is found when the lists are sure of it: not also an everyday word ("Will", "Grace") or a place ("Georgia").

Every rule lives in one file, `src/piistrip/rules.json`, which both versions read.

## The laws it is built for

piistrip is built to help with the GDPR and UK GDPR, South Africa's POPIA, California's CCPA and CPRA, and the US health law HIPAA, by taking the details those laws name out of text before it leaves your hands. It also covers part of what the UAE, Canada, Australia and India use (Emirates ID, social insurance numbers, tax file and Medicare numbers, Aadhaar, PAN). The website lists, law by law, what is taken out and what is not yet.

Using piistrip does not by itself make you compliant, and this is not legal advice. Stripped text is pseudonymised, not anonymous.

## How accurate it is

Measured on two public test sets. The first is the one Microsoft's Presidio project publishes (1,500 made-up English sentences with every personal detail marked):

| | 0.1.0 | 0.2.0 | 0.2.1 |
|---|---:|---:|---:|
| Of what piistrip took out, how much was personal | 98% | 99% | 99% |
| Card numbers found | 79% | 100% | 100% |
| US Social Security numbers found | 12% | 100% | 100% |
| Email and IP addresses found | 99% | 100% | 100% |
| IBANs found | 95% | 95% | 95% |
| Phone numbers found | 45% | 84% | 84% |
| Postcodes found | 0% | 49% | 51% |
| Names found | 37% | 39% | 59% |
| Street addresses found | 9% | 30% | 34% |

The second is harder and closer to real work: 1,500 made-up contracts, statements, emails and forms in seven languages (Gretel's `synthetic_pii_finance_multilingual`). There piistrip 0.2.1 finds 61% of the kinds it looks for: 74% in English, 37% to 62% in the other six languages. Emails 96%, IP addresses (v4) 97%, GPS 92%, phone numbers 86%, street addresses 59%, names 54%. Of what it took out, 82% was marked as personal; most of the rest were postcodes, tax numbers and company addresses that the set does not mark.

Names and addresses are the weak spot, and languages other than English are weaker than English. The full tables, what the numbers mean, and how to run it yourself are in [`bench/RESULTS.md`](bench/RESULTS.md).

## Limits

- **It does not find everything.** No tool does. A name it does not know, or an address written an unusual way, can be missed. Always read the stripped text before you send it. You are responsible for what you send.
- **Stripped text is not anonymous.** It is pseudonymised: whoever holds the key can put the details back, so under the GDPR and POPIA it is still personal data in your hands. A rare job title or an exact salary can also point to a person.
- **Text only.** It does not open Word, Excel or PDF files.
- **A name with no clue around it can be missed.** "Thabo said yes" is found only if the lists are sure "Thabo" is a first name. A surname on its own, or a first name that is also a word or a place, stays. There is no AI model guessing; that is on purpose.
- **English first.** German, French, Spanish, Italian and Dutch titles, greetings, sign-offs, street shapes and ID numbers are covered; other languages are not yet.

## What is in this repository

| Folder | What |
|---|---|
| `src/piistrip/` | The Python package |
| `tests/` | Its tests |
| `web/` | The website, and the same rules written for the browser (`web/engine/`) |
| `src/piistrip/rules.json` | Every rule, written once: both versions read it |
| `cases/` | Shared test cases and check values: both versions must give these answers, so they cannot drift apart |
| `bench/` | The accuracy measure and its results |
| `skill/piistrip/` | The Claude skill |

The website cannot run Python, and a server would mean your text is sent somewhere, so the code that runs the rules exists in both languages. The rules themselves are one file, and `cases/` is what keeps the two versions the same.

## Work on it

```
python -m venv .venv && .venv/bin/pip install -e ".[test,check]"
.venv/bin/pytest --cov                # Python tests, shared cases included
.venv/bin/ruff check src tests bench  # style and mistakes
.venv/bin/mypy                        # types

cd web && npm install
npm test                              # browser tests, shared cases included
npm run lint && npm run types         # style, mistakes and types
npm run build && npm run preview      # the sealed website, at http://localhost:4173
```

`npm run dev` is not sealed, so the page refuses to run there. Use `build` and `preview`.

**Every rule is written once**, in `src/piistrip/rules.json`: the patterns, the word lists, the labels and the order of who wins. Both versions read it. To change what is found, edit that file, run `node scripts/update-cases.mjs` in `web/`, and read what changed in `cases/cases.json`.

Two things are written in both languages, and a shared file holds each pair to the same answers:

| Written twice | Held together by |
|---|---|
| The code that runs the rules (`src/piistrip/` and `web/engine/`, file for file) | `cases/cases.json`: text in, finds and stripped text out |
| The number checks (`checks.py` and `checks.mjs`) | `cases/checks.json`: values each check takes and refuses |

A new check goes into both check files, with a case that uses it; then run `node scripts/update-checks.mjs` in `web/`. [CONTRIBUTING.md](CONTRIBUTING.md) has the rest.

## Report a problem

Open an issue. Describe what was missed or wrongly marked; please do not paste real personal details.

## Licence

MIT. See `LICENSE` and `NOTICE.md`.
