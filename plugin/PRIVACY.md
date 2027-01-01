# Privacy: the piistrip plugin for Claude

**The plugin collects nothing and sends nothing.** It has no server, no account, no analytics, no hooks and no MCP server. Its makers never receive your files, your text, the key file or any usage data.

## What happens on your machine

- The skill tells Claude to run the `piistrip` command, which you install yourself. That command has no network code.
- It reads the text file you name and writes two files beside it: a stripped copy, with labels such as `[Name 1]` in place of personal details, and a key file that can turn the labels back.
- **The key file holds the real personal details.** It stays on your machine until you delete it. On Mac and Linux it is written so only your user can read it; on Windows it is as private as its folder.
- Claude is told to read only the stripped copy, and never the original, the key file or the restored file.

## What reaches Claude

The stripped copy: your text with labels where the details were. How that text is handled is covered by your agreement with Anthropic, not by this plugin.

piistrip finds most personal details, not all of them. A detail it misses stays in the stripped copy and is read by Claude. Read the stripped copy yourself when it matters.

## Retention

Nothing is retained by the plugin or its makers, because nothing is received. The files on your machine stay until you delete them.

## Contact

Questions: open an issue at https://github.com/automize-co-za/piistrip/issues. To report a security problem privately, see [SECURITY.md](https://github.com/automize-co-za/piistrip/blob/main/SECURITY.md).

The plugin is maintained by Capitol Hill Consulting (Pty) Ltd, which trades as automize.co.za.
