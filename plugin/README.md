# piistrip for Claude

A skill that lets Claude work on a text file without seeing the personal details in it.

Claude runs the `piistrip` command to replace each name, ID number, address, phone number, email and bank detail with a label such as `[Name 1]`. It reads only the stripped copy, does the work you asked for, and then runs the command again to put the details back in its answer, without looking at the result.

## Install

In Claude Code:

```
/plugin install piistrip --marketplace automize-co-za/piistrip
```

## What it needs

The skill runs a command-line tool that you install yourself. The steps are in the [piistrip readme](https://github.com/automize-co-za/piistrip#quick-start). The skill does not install anything.

## What it does on your machine

The plugin ships no code, no hooks and no MCP server: it is one skill, a page of instructions. Those instructions have Claude run one command, `piistrip`, and nothing else:

- `piistrip strip <file>` writes two files beside the one you named: `<file>.stripped.txt` and the key file `<file>.piistrip-key.json`.
- `piistrip restore <answer>` writes the restored answer beside it.

It changes no settings and installs nothing. `piistrip` is open source (MIT) with no dependencies and no network code; its source is in [this repository](https://github.com/automize-co-za/piistrip/tree/main/src/piistrip).

## What data it sends

None. The plugin has no server, no hooks and no MCP server. The `piistrip` tool has no network code: it reads your file and writes the stripped copy and a key file beside it, on your machine. The key file holds the real details; Claude is told never to read it, the original or the restored file.

Only the stripped copy is read by Claude, so what reaches the model is your text with labels in place of the details. piistrip finds most personal details, not all of them (the measured numbers are in the [main readme](https://github.com/automize-co-za/piistrip#how-accurate-it-is)), so read the stripped copy yourself when it matters.

## Use it

Ask Claude to "strip this file first" or to keep personal details away from the model, and name the file. It works on text files (`.txt`, `.md`, `.csv`, `.json`, logs, source files), not on Word, Excel or PDF files.

Privacy: see [PRIVACY.md](PRIVACY.md). MIT license. Sponsored by [automize.co.za](https://automize.co.za).
