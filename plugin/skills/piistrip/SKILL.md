---
name: piistrip
description: Strip personal details (names, ID numbers, addresses, phone numbers, emails, bank details) out of a text file before reading it, work on the stripped copy, then put the details back into the result. Use when the user asks to keep personal data, PII or client details away from the model, says "strip this first", or names a file as containing personal information.
---

# piistrip: work on a file without seeing the personal details in it

piistrip replaces each personal detail in a text file with a label such as `[Name 1]` or `[US SSN 1]`, and writes a key file that can turn the labels back. You read only the stripped copy. The key and the original stay on the user's machine and are never read by you.

It works on text files (`.txt`, `.md`, `.csv`, `.json`, logs, source files). It does not open Word, Excel or PDF files: ask the user to save those as text first.

## Set-up

Check that the tool is installed:

```
piistrip --version
```

If it is not, stop and tell the user. piistrip is a Python package they install themselves; the steps are at https://github.com/automize-co-za/piistrip#quick-start. Do not install it for them.

## Steps

1. **Do not open the original file.** Do not read it, print it, search it or pass it to any other tool. If you have already read it, say so plainly: the details are already in this conversation and stripping now does not undo that.

2. **Strip it.** Put the key and the stripped copy beside the original:

   ```
   piistrip strip "<file>" --key "<file>.piistrip-key.json" -o "<file>.stripped.txt"
   ```

   If the person gives words that must always go (a client, a project), put them in a file, one on each line, and add `--always "<that file>"`; add `--dates` or `--urls` if they ask for every date or web address to go too.

   The tool reports how many places it replaced. Several files that belong together should share one `--key`, so a person is the same label in all of them.

3. **Read only the stripped copy**, and do the work the user asked for on it. Keep every label exactly as written, brackets and number included: `[Name 1]`, never "Name 1" or "the first person". A changed label cannot be turned back.

4. **Write your result to a file**, with the labels still in it, for example `<file>.answer.txt`.

5. **Put the details back**, without looking at the outcome:

   ```
   piistrip restore "<file>.answer.txt" --key "<file>.piistrip-key.json" -o "<file>.answer.restored.txt"
   ```

6. **Tell the user** where the restored file is, and how many labels were turned back (the tool reports it). Do not open the restored file or the key file to check them. If the tool says some labels were not in the key, tell the user which.

## Rules

- **Never read the key file or the restored file.** They hold the real details.
- **Never ask the user to paste the details** to fill a gap. Work with the labels.
- **Say what it cannot promise.** The tool finds most personal details, not all of them: a name it does not know or an address written an unusual way can be left in the stripped copy. If you notice something in the stripped copy that looks like a personal detail, stop, tell the user what kind of thing it is and on which line (do not repeat it), and ask them to remove it or add it before you go on.
- **This covers files, not the conversation.** Anything the user types or pastes into the chat is seen as typed. If they paste personal details, tell them, and suggest they put the text in a file and let you strip it first.
- **Keep the key.** Do not delete the key file; the user needs it to restore later work. Suggest they keep it out of version control (for example by adding `*.piistrip-key.json` to `.gitignore`).
