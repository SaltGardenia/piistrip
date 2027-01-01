# piistrip

**Sponsored by [automize.co.za](https://automize.co.za).**

[![Tests](https://github.com/automize-co-za/piistrip/actions/workflows/test.yml/badge.svg)](https://github.com/automize-co-za/piistrip/actions/workflows/test.yml)
[![PyPI](https://img.shields.io/pypi/v/piistrip)](https://pypi.org/project/piistrip/)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue)](LICENSE)

Take the personal details out of a piece of text before you give it to an AI model or send it to anyone, and put them back in the answer.

**Try it now at [piistrip.com](https://piistrip.com)**: nothing to install, and your browser blocks the page from sending anything.

![Text is pasted, the personal details are found and replaced by labels, then an answer with labels gets the details back](https://raw.githubusercontent.com/automize-co-za/piistrip/main/docs/demo.gif)

```
Dear Thabo Mokoena,                         Dear [Name 1],
Your ID number 8001015009087 is on file.    Your ID number [SA ID 1] is on file.
Call 082 555 1234.                    →     Call [Phone 1].
```

Each detail becomes a label. The same detail gets the same label every time, so the text still makes sense. You keep a key; with it, the labels in whatever comes back turn into the details again.

- **Nothing is sent.** It runs on your own machine. There is no network code in it.
- **No other packages.** Only the Python standard library.
- **MIT licence.** No warranty: see "Limits" below.

## Install

```
pip install piistrip
```

Python 3.9 or newer.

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

## Use it on the command line

```
piistrip strip   letter.txt --key key.json -o stripped.txt
piistrip restore answer.txt --key key.json -o restored.txt
```

Leave out the file to read from standard input, and `-o` to write to standard output. The key file is written so that only you can read it.

## Use it in the browser

[piistrip.com](https://piistrip.com) is one page: paste text, check what was found, copy the stripped text; later, paste the answer and get the details back.

The page is **sealed**: it carries `Content-Security-Policy: connect-src 'none'`, so your browser refuses any request the page tries to make. You do not have to take anyone's word for it. Open the developer tools, go to the Network tab, and strip some text: nothing goes out. Or load the page, switch off your internet, and use it.

## Use it with Claude

`skill/piistrip/` is a skill for Claude Code and the Claude desktop app. It tells Claude to strip a file before reading it, work on the stripped copy, and put the details back at the end without looking. Copy that folder into your skills folder and install the package.

It covers files on your machine. Anything you type or paste into the chat itself is seen as typed.

## What it finds

| Found reliably, by shape and check digit | Found from the words around them |
|---|---|
| South African ID numbers | Names |
| UK National Insurance and NHS numbers | Street addresses |
| Bank card numbers and IBANs | Dates of birth |
| Email addresses and phone numbers | Passport, tax, bank account and sort code numbers |
| UK postcodes and IP addresses | |

Names are found from words such as "Dear", "Mr" and "Kind regards", from lists of about 45,000 first names and surnames, and from the names in email addresses.

## Limits

- **It does not find everything.** No tool does. A name it does not know, or an address written an unusual way, can be missed. Always read the stripped text before you send it. You are responsible for what you send.
- **Stripped text is not anonymous.** It is pseudonymised: whoever holds the key can put the details back, so under the GDPR and POPIA it is still personal data in your hands. A rare job title or an exact salary can also point to a person.
- **Text only.** It does not open Word, Excel or PDF files.
- **English, with South African and UK details.** Other languages and other countries' ID numbers are not covered yet.

## What is in this repository

| Folder | What |
|---|---|
| `src/piistrip/` | The Python package |
| `tests/` | Its tests |
| `web/` | The website, and the same rules written for the browser (`web/engine/`) |
| `cases/cases.json` | Shared test cases: both versions must give these answers, so they cannot drift apart |
| `skill/piistrip/` | The Claude skill |

The website cannot run Python, and a server would mean your text is sent somewhere, so the browser has its own copy of the rules. `cases/cases.json` is what keeps the two the same.

## Work on it

```
python -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/pytest                      # Python tests, shared cases included

cd web && npm install
npm test                              # browser tests, shared cases included
npm run build && npm run preview      # the sealed website, at http://localhost:4173
```

`npm run dev` is not sealed, so the page refuses to run there. Use `build` and `preview`.

A change to the rules goes into both versions. Make it in `web/engine/`, run `node scripts/update-cases.mjs` in `web/`, read what changed in `cases/cases.json`, then make the same change in `src/piistrip/` until the Python tests pass.

## Report a problem

Open an issue. Describe what was missed or wrongly marked; please do not paste real personal details.

## Licence

MIT. See `LICENSE` and `NOTICE.md`.
