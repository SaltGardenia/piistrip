# How the seal works: a web page your browser stops from phoning home

Every tool that handles personal data says "we never see your data". You cannot check that. You would have to read their servers.

[piistrip.com](https://piistrip.com) takes personal details out of text before the text goes to an AI. It runs in your browser, and it makes a narrower promise that you *can* check: **once the page has loaded, its code cannot send your text to anyone, because your own browser refuses to let it.** We call that the seal. This is how it works, how to test it yourself, and where it stops.

## One file, and a rule that allows nothing

The built page is a single file. The script, the styles, the fonts and the icon are all written into `index.html`, so once it has arrived there is nothing left to fetch.

That lets the page carry a very strict Content-Security-Policy, a kind of rule browsers have enforced for over a decade:

```
default-src 'none';
connect-src 'none';
script-src 'sha256-…';
style-src 'unsafe-inline';
img-src data:;
font-src data:;
object-src 'none';
base-uri 'none';
form-action 'none';
frame-ancestors 'none'
```

The browser enforces it, not our code. If anything on the page tries to break it, the browser stops the request before it leaves and writes an error in the console.

## What each line shuts

| Rule | What it stops |
|---|---|
| `default-src 'none'` | Loading anything the other lines do not name, from any site, this one included: frames, media, workers |
| `connect-src 'none'` | Every request a script can make: fetch, XHR, WebSocket, beacons |
| `script-src 'sha256-…'` | Running any script except the one in the page, which is named by its fingerprint |
| `img-src data:`, `font-src data:` | Loading a picture or font from anywhere. Only ones written into the page work |
| `style-src 'unsafe-inline'` | Loading a style sheet from anywhere. Only the styles in the page work |
| `form-action 'none'` | Posting a form anywhere |
| `object-src 'none'`, `base-uri 'none'` | Plugins, and tricks that change where the page's links point |
| `frame-ancestors 'none'` | Another site showing the page inside its own |

## Why `connect-src 'none'` alone is not enough

Our first version had `connect-src 'none'` but still allowed pictures and style sheets from our own site (`'self'`). That blocks every call a script can make. But a script can also add a picture to the page, and the address of that picture can carry data: `/pixel.png?text=…`. The browser would have fetched it from our own server.

Our code never did that. But the promise is that the browser stops it, not that we behave. So the page became one file, and `'self'` came out of the rule. Now a picture from our own site is refused like any other.

If you seal a page of your own, test the loads as well as the calls: pictures, style sheets, fonts, frames and CSS backgrounds.

## Set twice

The rule is put in two places:

- **A `<meta>` tag in the page.** It travels with the file, so it holds on any host, and even when you save the page and open it from your disk.
- **A response header** (`dist/_headers`, which Cloudflare Pages reads). A header can do one thing a tag cannot: `frame-ancestors`.

A browser that gets both enforces both.

## The page tests itself, and refuses to run unsealed

A promise in a README is easy to break by accident. So the page checks its own seal every time it loads. It makes two small blobs in memory, then tries to fetch one and to show the other as a picture:

```js
export async function sealStatus() {
	const fetched = await tryBlob('sealed?', 'text/plain', (url) => fetch(url));
	const shown = await tryBlob('<svg xmlns="http://www.w3.org/2000/svg"/>', 'image/svg+xml', showAsPicture);
	return !fetched && !shown;   // sealed only if the browser refused both
}
```

Nothing can leave the browser either way, because the blobs never existed anywhere else. If either one works, the rule is missing or too loose, and the page hides its text box and says it will not run. If the browser refuses both, the page shows "Sealed".

So a copy of the page served without the rule does not quietly work. It stops.

The self-test cannot tell every loose rule from a strict one, so the build is checked too. A script (`web/scripts/check-seal.mjs`) reads the built page and fails the build if the rule allows any host, if the fingerprint does not match the script, or if anything in the page points at a file to load. It runs on every change.

## Test it yourself

You do not have to trust any of this.

1. Open [piistrip.com](https://piistrip.com), then your browser's developer tools, and go to the **Network** tab.
2. Click an example and strip it. No request appears.
3. In the **Console** tab, type `fetch('https://example.com')`, or `new Image().src = '/x.png'`. The browser refuses and names the rule.
4. The strongest test: load the page, **switch off your internet**, and use it. Everything still works, because there is nothing for it to ask anyone.

## Where the seal stops

A seal that claims too much is worth less than one that is honest about its edges.

- **It covers the page after it loads, not the loading.** Your browser asks piistrip.com for the page and its files, like any site. That request holds no text of yours, because you have not typed any yet.
- **A browser rule cannot stop the browser going to another address.** A page can always send you to a new page, and an address can carry data. The code does not do this, and it is open to read, but no policy forbids it. The offline test below covers it.
- **Browser extensions are outside it.** An extension you installed can read any page. That is true of every website.
- **It says nothing about what you do next.** The seal keeps the text on your computer. Once you paste the stripped text into an AI chat, what you pasted is sent, which is the point of stripping it first.

The offline test answers the page's side of this at once: with the network off, nothing can go anywhere.

## Why bother

Because "trust us" is the wrong thing to ask of someone holding other people's personal data. A rule the browser enforces, a self-test that stops the page when the rule is missing, and open code are three things a careful person can check in five minutes.

Any tool that works on sensitive text in the browser can do the same. The whole of it is one file, one strict rule, one self-test, and the discipline to load nothing from anyone: no analytics, no hosted fonts, no CDN.

The code is at [github.com/automize-co-za/piistrip](https://github.com/automize-co-za/piistrip): the policy is in `web/vite.config.mjs` and the self-test in `web/app.mjs`.
