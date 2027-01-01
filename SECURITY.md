# Reporting a security problem

piistrip stands between personal data and the place it is sent, so a hole here matters. Please tell us in private first.

## How to report

Use **Report a vulnerability** on the repository's Security tab:
<https://github.com/automize-co-za/piistrip/security/advisories/new>

That opens a private report only the maintainers can see. Please do not open a public issue for a security problem, and do not put real personal data in a report: a made-up example that shows the problem is enough.

We aim to answer within 5 working days, and to tell you what we will do and when.

## What counts

- The website sending anything anywhere: a request the seal does not stop, or a way to switch the seal off.
- Either package opening a network connection, or writing your text or key anywhere you did not ask it to.
- A key file readable by other users of the machine after `piistrip strip` wrote it.
- Restored text that differs from the original, or a label that is put back as another person's detail.
- A pattern that makes the tool hang on a short piece of text.
- Anything in a release (PyPI, npm, the website) that is not what this repository builds.

## What does not

A detail that piistrip **misses** is a limit, not a hole: the readme says it does not find everything, and asks you to read the stripped text before you send it. Those reports are welcome as ordinary issues, with made-up data.

## Versions

Fixes go into the newest release on PyPI and npm, and the website is redeployed from it.
