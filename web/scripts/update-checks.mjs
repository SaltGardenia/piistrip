/*
 *
 *	Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
 *	SPDX-License-Identifier: MIT
 *
 *	Write cases/checks.json: for each check in checks.mjs, values it takes
 *	and values it refuses. The checks are written twice, in JavaScript and
 *	in Python, and this file holds the two to the same answers
 *	(web/test/checks.test.mjs and tests/test_checks.py).
 *
 *	The values come from the shared cases: every piece of text a shape's
 *	pattern matches there, sorted by what the check says. Where the cases
 *	hold no refused value, one is made by changing the last digit or letter
 *	of a taken one.
 *
 *	Values added by hand under "by_hand" in cases/checks.json are kept: put
 *	the edge cases there (month 13, a reserved prefix), in the list the
 *	check should give. A value that lands in the other list stops this script.
 *
 *	  node scripts/update-checks.mjs
 *
 */

import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import './sync-data.mjs';

const { fill, labelGroup, RULES, spans, tailSpans } = await import('../engine/base.mjs');
const { CHECKS } = await import('../engine/checks.mjs');

const here = (path) => new URL(path, import.meta.url);
const texts = JSON.parse(readFileSync(here('../../cases/cases.json'), 'utf8')).map((c) => c.text);
const MOST = 6;

const file = here('../../cases/checks.json');
/** @type {Record<string, {good: string[], bad: string[], by_hand?: {good?: string[], bad?: string[]}}>} */
const before = existsSync(file) ? JSON.parse(readFileSync(file, 'utf8')) : {};

/** @type {Record<string, {good: string[], bad: string[], by_hand?: {good?: string[], bad?: string[]}}>} */
const out = {};
for (const name of Object.keys(CHECKS).sort()) {
	const byHand = before[name]?.by_hand;
	out[name] = byHand ? {good: [], bad: [], by_hand: byHand} : {good: [], bad: []};
	for (const value of byHand?.good ?? []) if (!CHECKS[name](value)) throw new Error(`${name} refuses ${value}, which by_hand says it takes`);
	for (const value of byHand?.bad ?? []) if (CHECKS[name](value)) throw new Error(`${name} takes ${value}, which by_hand says it refuses`);
}

for (const rule of RULES.shapes) {
	if (!rule.check) continue;
	const re = new RegExp(fill(rule.pattern.replaceAll('{labels}', rule.labels ? labelGroup(rule.labels) : '')), 'gu');
	for (const text of texts) {
		for (const [, , value] of (rule.group ? tailSpans : spans)(text, re)) {
			const list = out[rule.check][CHECKS[rule.check](value) ? 'good' : 'bad'];
			if (!list.includes(value)) list.push(value);
		}
	}
}

/** The value with its last digit or letter changed. @param {string} value */
const next = (value) => value.replace(/[0-9A-Za-z](?=[^0-9A-Za-z]*$)/, (c) => (c === '9' ? '0' : c === 'Z' ? 'A' : c === 'z' ? 'a' : String.fromCharCode(c.charCodeAt(0) + 1)));

for (const [name, lists] of Object.entries(out)) {
	for (const value of lists.good) {
		if (lists.bad.length >= 2) break;
		const changed = next(value);
		if (!CHECKS[name](changed) && !lists.bad.includes(changed)) lists.bad.push(changed);
	}
	lists.good = lists.good.slice(0, MOST);
	lists.bad = lists.bad.slice(0, MOST);
	if (!(lists.good.length + (lists.by_hand?.good?.length ?? 0)) || !(lists.bad.length + (lists.by_hand?.bad?.length ?? 0))) console.log(`no ${lists.good.length ? 'refused' : 'taken'} value for ${name}: add a case to cases/cases.json that has one`);
}

writeFileSync(file, JSON.stringify(out, null, 1) + '\n');
console.log(`${Object.keys(out).length} checks written`);
