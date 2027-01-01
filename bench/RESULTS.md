# Accuracy on a public test set

piistrip 0.2.0, on `synth_dataset_v2.json` from Microsoft's presidio-research: 1,500 made-up
English sentences with every personal detail marked. Run it yourself with `python bench/accuracy.py`.

## The kinds piistrip looks for

| Kind | Marked in the test set | Found | Share found |
|---|---:|---:|---:|
| Names | 857 | 330 | 39% |
| Street addresses | 598 | 182 | 30% |
| Postcodes | 37 | 18 | 49% |
| Phone numbers | 92 | 77 | 84% |
| Email addresses | 49 | 49 | 100% |
| Card numbers | 136 | 136 | 100% |
| IBANs | 21 | 20 | 95% |
| US Social Security numbers | 16 | 16 | 100% |
| US driving licences | 5 | 5 | 100% |
| IP addresses | 14 | 14 | 100% |
| **All of these** | **1825** | **847** | **46%** |

Of the 1,061 details piistrip took out, 1,050 (99%) were marked as personal in the test set.

## How to read these numbers

- **What it takes out is almost always right.** That is the design: rules and check digits, no guessing.
- **Numbers with a shape are found reliably**: cards, IBANs, emails, Social Security numbers, IP addresses.
- **Names are the weak spot.** A name is found from a clue ("Dear", "Mr", "Name:", a sign-off, an email address) or
  from lists of known names. Much of this test set is a bare first name in a made-up line of dialogue, with no clue.
- **Addresses**: the test set glues street shapes from many countries to random towns, which no rule fits.
  Addresses written the usual US, UK, South African, German, French, Spanish, Italian and Dutch way do better.
- This is why piistrip shows you every find and asks you to read the stripped text before you send it.

## Kinds the test set marks that piistrip leaves alone

| Kind | Marked in the test set | Taken out anyway | Share |
|---|---:|---:|---:|
| Countries, cities and states | 411 | 25 | 6% |
| Organisations | 250 | 7 | 3% |
| Dates and times (piistrip takes only a date of birth, after its label) | 119 | 24 | 20% |
| Job titles and "Dr." | 92 | 0 | 0% |
| Ages | 74 | 0 | 0% |
| Nationalities | 55 | 0 | 0% |
| Website addresses | 37 | 0 | 0% |
