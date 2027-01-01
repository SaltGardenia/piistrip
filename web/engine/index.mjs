/*
 *
 *	Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
 *	SPDX-License-Identifier: MIT
 *
 *	piistrip: take the personal details out of a piece of text, and put them
 *	back later from a key.
 *
 *	  stripText()     text in; text with labels like [Name 1], and the key, out
 *	  restoreText()   text with labels + the key in; the original details out
 *
 *	For a review step between finding and replacing (untick a find, add one
 *	that was missed), use find() and strip():
 *
 *	  find()          the details found in the text, each one accepted
 *	  strip()         the text with the accepted details replaced
 *
 *	Nothing here sends anything anywhere: there is no network code in this
 *	package, and it uses no other package.
 *
 */

import { detect, LABELS } from './detect.mjs';
import { hasNameData, useNameData } from './names.mjs';
import { assignLabels, buildMatchers, countLabels, entitiesFrom, manualEntity, matchesIn, parseKey, replaceAll, restoreMatches } from './pseudonymise.mjs';

/** @typedef {import('./pseudonymise.mjs').KeyFile} KeyFile */
/** @typedef {import('./pseudonymise.mjs').Entity} Entity */
/** @typedef {import('./pseudonymise.mjs').Matcher} Matcher */

/**
 * Load the name lists (about 150 KB compressed; the Python version reads the same file) if they are not in yet.
 * Names cannot be looked for before this.
 */
export async function loadNames() {
	if (hasNameData()) return;
	useNameData((await import('./names.json', {with: {type: 'json'}})).default);
}

/**
 * The personal details found in `text`, in the order first found. Each one
 * starts accepted; set `accepted = false` on any that should stay as it is.
 *
 * @param {string} text
 * @returns {Promise<Entity[]>}
 */
export async function find(text) {
	await loadNames();
	return entitiesFrom(detect(text));
}

/**
 * `text` with every accepted detail replaced by its label, the key that
 * turns the labels back, and how often each label was written.
 *
 * @param {string} text
 * @param {Entity[]} entities from find(), with any changes made in review
 * @param {KeyFile|null} [key] a key from earlier, so the same detail keeps its label
 * @returns {{text: string, key: KeyFile, labels: Map<string, string>, counts: Map<string, number>, matchers: Matcher[]}}
 */
export function strip(text, entities, key = null) {
	const {labels, key: newKey} = assignLabels(entities, key);
	const matchers = buildMatchers(entities, labels);
	return {text: replaceAll(text, matchers), key: newKey, labels, counts: countLabels([text], matchers), matchers};
}

/**
 * find() and strip() in one step, with every find accepted.
 *
 * It finds most details, not all of them. Read the result before sending it.
 *
 * @param {string} text
 * @param {KeyFile|null} [key] a key from earlier, so the same detail keeps its label
 * @returns {Promise<{text: string, key: KeyFile, entities: Entity[]}>}
 */
export async function stripText(text, key = null) {
	const entities = await find(text);
	const done = strip(text, entities, key);
	return {text: done.text, key: done.key, entities};
}

/**
 * `text` with every label the key knows turned back into its detail.
 *
 * @param {string} text
 * @param {KeyFile} key
 * @returns {{text: string, restored: number, unknown: string[]}} `unknown` are labels this key does not hold
 */
export function restoreText(text, key) {
	const {matches, unknown} = restoreMatches(text, key);
	let out = '';
	let at = 0;
	for (const m of matches) {
		out += text.slice(at, m.start) + m.label;
		at = m.end;
	}
	return {text: out + text.slice(at), restored: matches.length, unknown};
}

export { detect, LABELS, manualEntity, matchesIn, parseKey };
