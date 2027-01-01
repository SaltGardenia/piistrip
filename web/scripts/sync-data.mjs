/*
 *	Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
 *	SPDX-License-Identifier: MIT
 *
 *	Copies the name lists and the rules from the Python package into
 *	engine/, where the browser version reads them. The Python package holds
 *	the one true copy; the copies in engine/ are not kept in git.
 *
 *	vite.config.mjs runs this, so a build, the dev server and the tests all
 *	have fresh copies. `npm pack` runs it too (package.json, "prepack").
 */

import { copyFileSync } from 'node:fs';

export function syncData() {
	for (const file of ['names.json', 'rules.json']) {
		copyFileSync(new URL(`../../src/piistrip/${file}`, import.meta.url), new URL(`../engine/${file}`, import.meta.url));
	}
}

if (process.argv[1] && import.meta.url.endsWith(process.argv[1].split('/').pop() ?? '')) syncData();
