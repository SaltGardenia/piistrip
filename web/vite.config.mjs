/*
 *	Builds the website (index.html, app.mjs, engine/) into dist/.
 *
 *	The built page is sealed: its Content-Security-Policy has
 *	`connect-src 'none'`, so the browser itself refuses any request the
 *	page's scripts try to make. The rule is set twice, from the one constant
 *	below: as a <meta> tag in the page (works on any host, and from a file
 *	on disk) and as a response header in dist/_headers (Cloudflare Pages and
 *	Netlify read that file). A browser enforces both.
 */

import { defineConfig } from 'vite';
import { syncData } from './scripts/sync-data.mjs';

// Fresh copies of the name lists and rules for the build, the dev server and the tests.
syncData();

/** What the page may load: its own files, and nothing over the network once it runs. */
const POLICY = [
	"default-src 'self'",
	"connect-src 'none'",
	"script-src 'self'",
	"style-src 'self' 'unsafe-inline'",
	"img-src 'self' data:",
	"object-src 'none'",
	"base-uri 'none'",
	"form-action 'none'",
].join('; ');

/** frame-ancestors only works as a header, so it is not in the <meta> tag. */
const HEADER_POLICY = POLICY + "; frame-ancestors 'none'";

/** @returns {import('vite').Plugin} */
function sealed() {
	return {
		name: 'piistrip-sealed',
		apply: 'build',
		transformIndexHtml: (html) => html.replace('<!-- sealed -->', `<meta http-equiv="Content-Security-Policy" content="${POLICY}">`),
		generateBundle() {
			this.emitFile({
				type: 'asset',
				fileName: '_headers',
				source: `/*\n  Content-Security-Policy: ${HEADER_POLICY}\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: no-referrer\n`,
			});
		},
	};
}

export default defineConfig({
	root: '.',
	base: './',
	plugins: [sealed()],
	build: {
		outDir: 'dist',
		emptyOutDir: true,
		// The polyfill fetches scripts itself, which a sealed page may not do.
		modulePreload: {polyfill: false},
	},
	preview: {
		headers: {'Content-Security-Policy': HEADER_POLICY},
	},
	test: {
		include: ['test/**/*.test.mjs'],
		coverage: {
			// The rules both versions share, and the example makers. app.mjs is the page itself: it is tried in a browser.
			include: ['engine/*.mjs', 'samples.mjs'],
			reporter: ['text-summary'],
			// The floor: a change that leaves more of the rules untested fails.
			thresholds: {lines: 97, branches: 88},
		},
	},
});
