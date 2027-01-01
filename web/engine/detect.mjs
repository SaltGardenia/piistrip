/*
 *
 *	Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
 *	SPDX-License-Identifier: MIT
 *
 *	Find personal details in a piece of text.
 *
 *	Two kinds of finder:
 *
 *	  Numbers with a check built in (SA ID, NHS number, IBAN, card number)
 *	  and fixed shapes (email, UK National Insurance number, UK postcode,
 *	  phone). These are reliable: a match that fails its check is dropped.
 *
 *	  Names and street addresses, which have no shape. These are found from
 *	  the words around them ("Mr", "Dear", "Name:", "Kind regards",
 *	  "Address:"), the name lists and scorer in names.mjs, the names in
 *	  email addresses, and street words ("Road", "Straat"). They miss some
 *	  and catch some that are not, which is why the page shows every find
 *	  for the person to accept or reject before anything is written.
 *
 *	A caller that knows what a piece of text holds (a table cell under the
 *	header "Surname", say) can pass that as the `hint`: the whole piece is
 *	then that kind of detail. headerType() reads a header for it.
 *
 */


import { CHECKS } from './checks.mjs';
import { nameKind, nameLikeness } from './names.mjs';
import RULES from './rules.json' with { type: 'json' };
/** @typedef {'name'|'address'|'postcode'|'email'|'phone'|'uk_ni'|'nhs'|'sa_id'|'id'|'iban'|'card'|'bank_account'|'sort_code'|'dob'|'passport'|'tax_ref'|'ip'|'us_ssn'|'national_id'|'licence'|'vat'|'routing'|'gps'|'mac'|'secret'|'vehicle'|'date'|'url'|'custom'} PiiType */
/**
 * One find. `cell`: the whole of a spreadsheet or CSV cell, taken because
 * of its column's header.
 *
 * `weak`: a bare number that only passed a check; a find with a label wins
 * over it.
 *
 * @typedef {{start: number, end: number, type: PiiType, value: string, cell?: boolean, weak?: boolean}} Finding
 */

/** The word each kind of detail is replaced with: [Name 1], [UK NI number 1]. */
export const LABELS = /** @type {Record<PiiType, string>} */ ({
	name: 'Name',
	address: 'Address',
	postcode: 'Postcode',
	email: 'Email',
	phone: 'Phone',
	uk_ni: 'UK NI number',
	nhs: 'NHS number',
	sa_id: 'SA ID',
	id: 'ID number',
	iban: 'IBAN',
	card: 'Card',
	bank_account: 'Bank account',
	sort_code: 'Sort code',
	dob: 'Date of birth',
	passport: 'Passport',
	tax_ref: 'Tax number',
	ip: 'IP address',
	...RULES.labels,
});

/** Which find wins when two overlap: lower first. A column header beats everything. */
const PRIORITY = /** @type {Record<PiiType, number>} */ (Object.fromEntries(RULES.priority.map((type, i) => [type, i + 1])));

/* ---------------------------------------------------------------- checks */

/**
 * The Luhn check, on a string of digits (card numbers, SA ID numbers).
 *
 * @param {string} digits
 */
export function luhn(digits) {
	let sum = 0;
	for (let i = 0; i < digits.length; i++) {
		let d = Number(digits[digits.length - 1 - i]);
		if (i % 2 === 1) { d *= 2; if (d > 9) d -= 9; }
		sum += d;
	}
	return digits.length > 0 && sum % 10 === 0;
}

/**
 * A South African ID number: YYMMDD, four digits, citizenship 0–2, a digit,
 * and a Luhn check digit.
 *
 * @param {string} digits 13 digits
 */
export function isSaId(digits) {
	if (!/^\d{13}$/.test(digits)) return false;
	const month = Number(digits.slice(2, 4));
	const day = Number(digits.slice(4, 6));
	if (month < 1 || month > 12 || day < 1 || day > 31) return false;
	if (!'012'.includes(digits[10] ?? '')) return false;
	return luhn(digits);
}

/**
 * An NHS number (England, Wales, Isle of Man): ten digits, modulus-11 check.
 * Numbers are issued from 4xx and 6xx–7xx; that keeps a random ten-digit
 * reference from passing one time in eleven.
 *
 * @param {string} digits 10 digits
 */
export function isNhsNumber(digits) {
	if (!/^[467]\d{9}$/.test(digits)) return false;
	let sum = 0;
	for (let i = 0; i < 9; i++) sum += Number(digits[i]) * (10 - i);
	const check = 11 - (sum % 11);
	if (check === 10) return false;
	return (check === 11 ? 0 : check) === Number(digits[9]);
}

/**
 * An IBAN: country, two check digits, the account; mod-97 of the
 * rearranged number is 1.
 *
 * @param {string} iban without spaces, upper case
 */
export function isIban(iban) {
	if (!/^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$/.test(iban)) return false;
	const moved = iban.slice(4) + iban.slice(0, 4);
	let rest = 0;
	for (const ch of moved) {
		const n = ch >= 'A' ? String(ch.charCodeAt(0) - 55) : ch;
		for (const d of n) rest = (rest * 10 + Number(d)) % 97;
	}
	return rest === 1;
}

/**
 * A UK National Insurance number: two letters (not D, F, I, Q, U or V; the
 * second not O; not BG, GB, KN, NK, NT, TN or ZZ), six digits, A–D.
 *
 * @param {string} ni without spaces, upper case
 */
export function isUkNi(ni) {
	if (!/^[A-CEGHJ-PR-TW-Z][A-CEGHJ-NPR-TW-Z]\d{6}[A-D]$/.test(ni)) return false;
	return !['BG', 'GB', 'KN', 'NK', 'NT', 'TN', 'ZZ'].includes(ni.slice(0, 2));
}

/** Digits only. @param {string} s */
const digitsOf = (s) => s.replace(/\D/g, '');

/* ---------------------------------------------------------------- words */

const UPPER = '\\p{Lu}';
// "O'Connor" and "D'Souza" too: a capital, an apostrophe, then the word.
const WORD = `(?:${UPPER}['’])?${UPPER}[\\p{Ll}]+(?:['’-]${UPPER}?[\\p{Ll}]+)*`;
const PARTICLE = `(?:van|von|de|du|der|den|le|la|da|di|del|ter|ten|bin|al|${RULES.words.particles.join('|')})`;
const PARTICLE_WORD = new RegExp(`^${PARTICLE}$`);
const NAME_PART = `(?:${PARTICLE}\\s+){0,2}(?:${WORD}|${UPPER}\\.?)`;
const NAME_RUN = `${NAME_PART}(?:[ \\t]+${NAME_PART}){0,3}`;

/**
 * Capitalised words that are not names, so "Dear Sir" and "Invoice Total"
 * stay as they are. Lower case.
 */
const NOT_NAMES = new Set(`
	a an and the of for to in on at by with from or as is it be we our your my his her their this that these those
	sir madam madame mam customer client colleague team all whom concern hello hi dear regards kind thanks thank yours sincerely faithfully
	monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december
	street st road rd avenue ave lane ln drive dr close crescent cres way place pl court ct terrace gardens grove square sq boulevard blvd park row mews walk parade highway
	limited ltd pty plc inc llc cc bank group company services service holdings trust department office branch head
	invoice account number date total amount balance payment statement reference ref report page section table summary note notes
	south north east west africa african united kingdom england scotland wales ireland london johannesburg cape town durban pretoria
	please yes no not new old mr mrs ms miss dr prof
	director manager chair chairperson chairman secretary officer chief ceo cfo coo cto president vice partner consultant analyst accountant clerk
	assistant supervisor lead engineer attorney advocate doctor nurse teacher administrator coordinator representative agent auditor trustee executor
	sales marketing finance financial human resources legal operations procurement payroll admin support technical senior junior acting deputy general
`.trim().split(/\s+/).concat(RULES.words.not_names));

/** Street words: a number, capitalised words, then one of these is a street address. */
const STREET = `(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Drive|Dr|Close|Crescent|Cres|Way|Place|Pl|Court|Ct|Terrace|Tce|Gardens|Gdns|Grove|Square|Sq|Boulevard|Blvd|Hill|Row|Mews|Walk|Parade|Highway|Hwy|Rise|View|Circle|Straat|Str|Weg|Laan|Rylaan|Singel|${RULES.words.street_words.join('|')})`;

const UK_POSTCODE = '[A-Z]{1,2}\\d[A-Z\\d]?\\s?\\d[A-Z]{2}';

/**
 * A label in either case: `ci('Name')` matches "name", "Name" and "NAME".
 *
 * @param {string} words
 */
function ci(words) {
	return words.replace(/[a-z]/gi, (c) => `[${c.toLowerCase()}${c.toUpperCase()}]`).replace(/ /g, '\\s+');
}

/** @param {string[]} labels */
const labelGroup = (labels) => `(?:${labels.map(ci).join('|')})`;

const NAME_LABELS = labelGroup(['full name', 'name and surname', 'name', 'surname', 'last name', 'first names', 'first name', 'given names', 'given name', 'forenames', 'forename', 'employee name', 'employee', 'client name', 'client', 'customer name', 'customer', 'patient name', 'patient', 'applicant', 'tenant', 'landlord', 'member', 'beneficiary', 'policyholder', 'policy holder', 'account holder', 'contact person', 'contact', 'next of kin', 'spouse', 'witness', 'signed by', 'signed', 'attention', 'attn', 'prepared for', 'insured', ...RULES.words.name_labels]);
const ADDRESS_LABELS = labelGroup(['residential address', 'postal address', 'physical address', 'home address', 'street address', 'address', ...RULES.words.address_labels]);

/** How a letter is closed. The line after one is looked at for a name; an address ends before one. */
const SIGN_OFFS = ['kind regards', 'best regards', 'warm regards', 'regards', 'yours sincerely', 'yours faithfully', 'sincerely', 'many thanks', 'thanks', 'thank you', 'best wishes', 'cheers', 'vriendelike groete', 'groete', ...RULES.words.signoffs];

/* -------------------------------------------------------------- finders */

/**
 * Every match of `re` in `text`, as [start, end, matched text].
 *
 * @param {string} text
 * @param {RegExp} re must have the g flag
 * @returns {Array<[number, number, string]>}
 */
function spans(text, re) {
	/** @type {Array<[number, number, string]>} */
	const out = [];
	for (const m of text.matchAll(re)) {
		if (m.index === undefined || m[0] === '') continue;
		out.push([m.index, m.index + m[0].length, m[0]]);
	}
	return out;
}

/**
 * Like spans(), for a pattern whose LAST group is the detail: its offset is
 * the end of the match minus its length, which holds as long as nothing
 * follows the group in the pattern.
 *
 * @param {string} text
 * @param {RegExp} re must have the g flag; the detail is its last group, at the end
 * @returns {Array<[number, number, string]>}
 */
function tailSpans(text, re) {
	/** @type {Array<[number, number, string]>} */
	const out = [];
	for (const m of text.matchAll(re)) {
		const found = m[m.length - 1];
		if (!found || m.index === undefined) continue;
		const end = m.index + m[0].length;
		out.push([end - found.length, end, found]);
	}
	return out;
}

/**
 * Drop trailing words that are not names ("John Smith Invoice" → "John
 * Smith"); null if nothing name-like is left.
 *
 * @param {string} run
 */
function trimName(run) {
	const words = run.split(/\s+/);
	/** @param {string|undefined} w */
	const notName = (w) => w !== undefined && NOT_NAMES.has(w.toLowerCase().replace(/\.$/, ''));
	while (notName(words[words.length - 1])) words.pop();
	while (notName(words[0])) words.shift();
	if (!words.length) return null;
	// At least one real word, not only initials ("S.I.").
	if (!words.some((w) => w.replace(/\.$/, '').length > 1 && !w.includes('.'))) return null;
	return words.join(' ');
}

/**
 * Names: after a title, a label, "Dear" or a sign-off, in an email address,
 * and runs of capitalised words that the name lists back up (names.mjs).
 *
 * @param {string} text
 * @returns {Finding[]}
 */
function findNames(text) {
	const found = [...contextNames(text), ...introNames(text), ...speakerNames(text), ...listedNames(text), ...emailNames(text), ...loneNames(text)];
	found.push(...listNeighbours(text, found));

	/** @type {Finding[]} */
	const out = [];
	for (const [start, , run] of found) {
		const name = trimName(run);
		if (!name) continue;
		const at = text.indexOf(name, start);
		if (at < 0) continue;
		out.push({start: at, end: at + name.length, type: 'name', value: name});
	}
	return out;
}

/**
 * A name where the words before it say one comes: "Mr", "Name:", "Dear",
 * and, where the words themselves look like a name too, "From:" and the
 * line after "Kind regards".
 *
 * @param {string} text
 * @returns {Array<[number, number, string]>}
 */
function contextNames(text) {
	const titled = new RegExp(`\\b(?:Mr|Mrs|Ms|Miss|Mx|Dr|Prof|Sir|Dame|Adv|Rev|Mnr|Mev|Me|${RULES.words.titles.join('|')})\\.?[ \\t]+(${NAME_RUN})`, 'gu');
	const labelled = new RegExp(`(?:^|[\\n\\t;|])[ \\t]*${NAME_LABELS}[ \\t]*[:\\-–][ \\t]*([A-Z][A-Z'’-]+(?:,?[ \\t]+[A-Z][A-Z'’-]+){0,3}(?![\\p{Ll}])|${NAME_RUN})`, 'gu');
	const dear = new RegExp(`\\b(?:Dear|Hi|Hello|Beste|Geagte|${RULES.words.greetings.join('|').replace(/ /g, '[ \\t]+')})[ \\t]+(${NAME_RUN})`, 'gu');
	const header = new RegExp(`(?:^|\\n)[ \\t]*${labelGroup(['from', 'to', 'cc', 'bcc', 'van', 'aan', ...RULES.words.headers])}[ \\t]*:[ \\t]*(${NAME_RUN})`, 'gu');
	const signOff = new RegExp(`${labelGroup(SIGN_OFFS)}[,.!]?[ \\t]*\\r?\\n(?:[ \\t]*\\r?\\n)?[ \\t]*(${NAME_RUN})`, 'gu');
	return [
		...tailSpans(text, titled),
		...tailSpans(text, labelled),
		...tailSpans(text, dear),
		...tailSpans(text, header).filter(([, , run]) => looksLikeAName(run)),
		...tailSpans(text, signOff).filter(([, , run]) => looksLikeAName(run)),
	];
}

/** @param {string} run a name with a word the lists are sure of */
const hasSureName = (run) => nameWords(run).some((w) => sureFirst(w) || sureSurname(w));

/**
 * A name after words that introduce one. After "My name is" any capitalised
 * words count; after weaker words ("this is", "by", "thanks") the lists
 * must be sure of one of them, so "by Friday" stays; after "I am",
 * two words that both look like names count too, and "I am Happy" stays.
 *
 * @param {string} text
 * @returns {Array<[number, number, string]>}
 */
function introNames(text) {
	const strong = new RegExp(`(?<![\\p{L}])${labelGroup(RULES.words.name_intros_strong)}[ \\t]+(${NAME_RUN})`, 'gu');
	const self = new RegExp(`(?<![\\p{L}])${labelGroup(RULES.words.name_intros_self)}[ \\t]+(${NAME_RUN})`, 'gu');
	const weak = new RegExp(`(?<![\\p{L}])${labelGroup(RULES.words.name_intros)}[ \\t]+(${NAME_RUN})`, 'gu');
	const listed = (/** @type {string} */ run) => looksLikeAName(run) && hasSureName(run);
	// After "I am", two or more words that all look like names are a full name, known to the lists or not: "I'm Abelardo Trevisano".
	const fullName = (/** @type {string} */ run) => ((words) => words.length >= 2 && words.every((w) => !NOT_NAMES.has(w.toLowerCase()) && nameLikeness(w) >= 0.5))(nameWords(run));
	return [
		...tailSpans(text, strong),
		...tailSpans(text, self).filter(([, , run]) => listed(run) || fullName(run)),
		...tailSpans(text, weak).filter(([, , run]) => listed(run)),
	];
}

/**
 * Who speaks, in a script or a chat: "Lisa: Remember me?". Only a first
 * name the lists are sure of, so "Note:" and "Subject:" stay.
 *
 * @param {string} text
 * @returns {Array<[number, number, string]>}
 */
function speakerNames(text) {
	return tailSpans(text, /(?:^|\n)[ \t>]*(\p{Lu}\p{Ll}+)(?=[ \t]*:[ \t]*["“']?\p{L})/gu).filter(([, , word]) => sureFirst(word));
}

const PLACES = new Set(RULES.words.places);
// "San Francisco", "Los Angeles": the word after one of these is part of a place.
const PLACE_START = new RegExp(`(?<![\\p{L}])(?:${RULES.words.place_starts.join('|')})[ \\t]+$`, 'u');
const PLACE_FIRST = new RegExp(`^(?:${RULES.words.place_starts.join('|')})[ \\t]`, 'u');

/**
 * A place, not a person: the run starts with "San" or "Los", or comes
 * straight after one.
 *
 * @param {string} text
 * @param {[number, number, string]} span
 */
function isPlace(text, [start, , run]) {
	return PLACE_FIRST.test(run) || PLACE_START.test(text.slice(Math.max(0, start - 8), start));
}

/**
 * A first name on its own, with nothing around it to say so: "Remember me,
 * Nathan?". Only one the lists are sure of: not also an everyday word
 * ("Will", "Grace") and not also a place ("Georgia", "Florence").
 *
 * @param {string} text
 * @returns {Array<[number, number, string]>}
 */
function loneNames(text) {
	return spans(text, /(?<![\p{L}\p{N}'’-])\p{Lu}\p{Ll}{2,}(?![\p{L}\p{N}-])/gu).filter(([start, , word]) => sureFirst(word) && !NOT_NAMES.has(word.toLowerCase()) && !PLACES.has(word.toLowerCase()) && !isPlace(text, [start, 0, word]));
}

/**
 * Names with nothing around them to say so: a run of capitalised words the
 * lists back up, "J. Botha", "JOHN SMITH" and "Smith, John".
 *
 * @param {string} text
 * @returns {Array<[number, number, string]>}
 */
function listedNames(text) {
	const runs = new RegExp(`(?<![\\p{L}\\p{N}])${WORD}(?:[ \\t]+${NAME_PART}){1,3}`, 'gu');
	const initials = new RegExp(`(?<![\\p{L}\\p{N}.])(?:${UPPER}\\.[ \\t]?){1,3}[ \\t]*(?:${PARTICLE}[ \\t]+){0,2}${WORD}`, 'gu');
	const capitals = /(?<![\p{L}\p{N}])\p{Lu}{2,}(?:[’'-]\p{Lu}+)?(?:[ \t]+\p{Lu}{2,}(?:[’'-]\p{Lu}+)?){1,3}(?![\p{L}\p{N}])/gu;
	// Not inside a list of full names: "Sipho Dlamini, Sipho Nkosi" has "Dlamini, Sipho" in it.
	const reversed = new RegExp(`(?<![\\p{L}\\p{N}])(?<!\\p{Lu}[\\p{Ll}'’-]*[ \\t]+)${WORD},[ \\t]+${WORD}(?![\\p{L}\\p{N}])(?![ \\t]+\\p{Lu})`, 'gu');
	return [
		...spans(text, runs).flatMap(withoutTitles).filter((span) => isNameRun(span[2]) && !isPlace(text, span)),
		...spans(text, initials).filter(([, , run]) => isInitialledName(run)),
		...spans(text, capitals).filter(([, , run]) => isCapitalsName(run)),
		...spans(text, reversed).filter(([, , run]) => isReversedName(run)),
	];
}

/**
 * A run of capitalised words cut where a word is no name ("Sales Director
 * Chukwuemeka Adebayo" → "Chukwuemeka Adebayo"), each piece kept with
 * where it starts.
 *
 * @param {[number, number, string]} span
 * @returns {Array<[number, number, string]>}
 */
function withoutTitles([start, , run]) {
	/** @type {Array<[number, number, string]>} */
	const out = [];
	/** @type {Array<{at: number, word: string}>} */
	let piece = [];
	const flush = () => {
		const first = piece[0];
		const last = piece[piece.length - 1];
		if (first && last && piece.length > 1) out.push([start + first.at, start + last.at + last.word.length, run.slice(first.at, last.at + last.word.length)]);
		piece = [];
	};
	for (const m of run.matchAll(/\S+/g)) {
		if (NOT_NAMES.has(m[0].toLowerCase().replace(/\.$/, ''))) flush();
		else piece.push({at: m.index, word: m[0]});
	}
	flush();
	return out;
}

/** @param {string} run @returns {string[]} the words of a name, without "van", "de" and initials */
const nameWords = (run) => run.split(/\s+/).filter((w) => w.replace(/\.$/, '').length > 1 && !PARTICLE_WORD.test(w));

/** @param {string|undefined} word a first name that is not also an everyday word */
const sureFirst = (word) => word !== undefined && ((k) => k.first && !k.word)(nameKind(word));
/** @param {string|undefined} word a surname that is not also an everyday word */
const sureSurname = (word) => word !== undefined && ((k) => k.surname && !k.word)(nameKind(word));
/** @param {string|undefined} word a surname, or a word that looks like one */
const likelySurname = (word) => word !== undefined && (nameKind(word).surname || nameKind(word).first) && nameLikeness(word) >= 0.5;

/**
 * "Thabo Mokoena", "Mark Botha", "Oyelaran Dlamini": a first name the
 * lists are sure of, or a weaker one (an everyday word, or no list has it
 * but it looks like a name) with a surname the lists are sure of.
 *
 * @param {string} run
 */
function isNameRun(run) {
	const words = nameWords(run);
	const first = words[0];
	const last = words.length > 1 ? words[words.length - 1] : undefined;
	if (first === undefined || last === undefined || NOT_NAMES.has(first.toLowerCase())) return false;
	if (sureFirst(first)) return true;
	if (nameKind(first).first) return sureSurname(last) || likelySurname(last);
	return sureSurname(last) && nameLikeness(first) >= 0.7;
}

/** "J. Botha", "J.P. van der Merwe": initials, then a surname, or "van der", "de" and a capitalised word. @param {string} run */
function isInitialledName(run) {
	return sureSurname(nameWords(run).pop()) || run.split(/\s+/).some((w) => PARTICLE_WORD.test(w));
}

/** "JOHN SMITH": in capitals only with a first name and a surname the lists know. @param {string} run */
function isCapitalsName(run) {
	const words = nameWords(run);
	return words.length >= 2 && sureFirst(words[0]) && Boolean(nameKind(words[words.length - 1] ?? '').surname);
}

/** "Smith, John": a surname, a comma, a first name. @param {string} run */
function isReversedName(run) {
	const [surname, first] = run.split(/,\s+/);
	return surname !== undefined && surname !== first && nameKind(surname).surname && sureFirst(first);
}

/**
 * Words after "From:" or a sign-off that look like a name, not "The
 * Finance Team": every word a name the lists know or name-like, and at
 * least one the lists know.
 *
 * @param {string} run
 */
function looksLikeAName(run) {
	const words = nameWords(trimName(run) ?? '');
	if (!words.length) return false;
	const known = words.filter((w) => ((k) => k.first || k.surname)(nameKind(w)));
	return known.length > 0 && words.every((w) => known.includes(w) || nameLikeness(w) >= 0.6);
}

/**
 * A name in a list next to a name already found ("Grace Okonkwo, Will
 * Smith"), when the lists know every word of it: the list says it is a
 * person, the words say it is a name, though both are everyday words too.
 *
 * @param {string} text
 * @param {Array<[number, number, string]>} found
 * @returns {Array<[number, number, string]>}
 */
function listNeighbours(text, found) {
	/** @type {Array<[number, number, string]>} */
	const out = [];
	const after = new RegExp(`^(?:,|;|[ \\t]+(?:and|&|en))[ \\t]+(${NAME_RUN})`, 'u');
	for (const [, end] of found) {
		const m = after.exec(text.slice(end, end + 120));
		const run = m?.[1];
		if (!m || !run || !nameWords(run).every((w) => ((k) => k.first || k.surname)(nameKind(w)))) continue;
		const start = end + m[0].length - run.length;
		out.push([start, start + run.length, run]);
	}
	return out;
}

/**
 * "John Smith" wherever the text has it, when an email address in the text
 * is john.smith@… and the lists know one of the two names: the address
 * says those two words are a person.
 *
 * @param {string} text
 * @returns {Array<[number, number, string]>}
 */
function emailNames(text) {
	/** @type {Array<[number, number, string]>} */
	const out = [];
	for (const m of text.matchAll(/(?<![\w.+-])([A-Za-z]{2,})[._-]([A-Za-z]{2,})@[A-Za-z\d-]+\./g)) {
		const [, a, b] = m;
		if (!a || !b || !(sureFirst(a) || sureSurname(b))) continue;
		const re = new RegExp(`(?<![\\p{L}])${a}[ \\t]+${b}(?![\\p{L}])`, 'giu');
		out.push(...spans(text, re));
	}
	return out;
}

/**
 * Street addresses ("12 Long Street, Gardens, Cape Town, 8001"), PO boxes,
 * whatever follows an "Address:" label, and UK postcodes.
 *
 * @param {string} text
 * @returns {Finding[]}
 */
function findAddresses(text) {
	/** @type {Finding[]} */
	const out = [];
	const fill = (/** @type {string} */ pattern) => pattern.replaceAll('{WORD}', WORD).replaceAll('{STATES}', RULES.words.us_states.join('|')).replaceAll('{UKPC}', UK_POSTCODE);
	const tail = `(?:(?:,[ \\t]*|[ \\t]*\\n[ \\t]*)(?:(?:${UK_POSTCODE}|${RULES.address.tail_first.map(fill).join('|')}|\\d{4}|${WORD}(?:[ \\t]+${WORD}){0,3})(?=[ \\t]*(?:,|\\n|$|\\.))|(?:${RULES.address.tail_codes.map(fill).join('|')})(?![\\p{L}\\p{N}-])))*`;

	const street = new RegExp(`(?:\\b(?:Unit|Flat|Apartment|Apt|Suite|Woonstel)[ \\t]+\\w+,?[ \\t]+)?\\b\\d{1,5}[A-Za-z]?(?:[ \\t]*[-–][ \\t]*\\d{1,5})?,?[ \\t]+(?:${WORD}[ \\t]+){0,4}${STREET}(?![\\p{L}\\p{N}])\\.?${RULES.address.after_street}${tail}`, 'gu');
	for (const [start, end, value] of spans(text, street)) out.push({start, end, type: 'address', value});

	// Streets written the European way: "Hauptstraße 12", "12 rue de la Paix", "Calle Mayor 5".
	for (const pattern of RULES.address.streets) {
		for (const [start, end, value] of spans(text, new RegExp(fill(pattern).replaceAll('{TAIL}', tail), 'gu'))) out.push({start, end, type: 'address', value});
	}

	const box = new RegExp(`\\b(?:P\\.?\\s?O\\.?\\s?Box|Private\\s+Bag|Posbus|Privaatsak)[ \\t]+\\d+${tail}`, 'gu');
	for (const [start, end, value] of spans(text, box)) out.push({start, end, type: 'address', value});

	// "Address: …" to the end of the line, and up to three short lines after
	// it that look like more of the same (no label of their own).
	const labelled = new RegExp(`(?:^|[\\n\\t;|])[ \\t]*${ADDRESS_LABELS}[ \\t]*[:\\-–][ \\t]*([^\\n:]{4,}(?:\\n[ \\t]*[^\\n:]{2,40}(?=\\n|$)){0,3})`, 'gu');
	for (const [start, , value] of tailSpans(text, labelled)) {
		const trimmed = withoutSignOff(value).replace(/[\s.]+$/, '');
		out.push({start, end: start + trimmed.length, type: 'address', value: trimmed});
	}

	const postcode = new RegExp(`\\b${UK_POSTCODE}\\b`, 'g');
	for (const [start, end, value] of spans(text, postcode)) out.push({start, end, type: 'postcode', value});

	return out;
}

/**
 * The lines after "Address:" that are still the address: not past a line
 * that ends a sentence, and not a sign-off ("Kind regards") or what follows it.
 *
 * @param {string} value
 */
function withoutSignOff(value) {
	const lines = value.split('\n');
	let keep = 1;
	while (keep < lines.length) {
		const before = (lines[keep - 1] ?? '').trimEnd();
		const line = (lines[keep] ?? '').trim().toLowerCase().replace(/[,.!]+$/, '');
		if (before.endsWith('.') || SIGN_OFFS.includes(line)) break;
		keep++;
	}
	return lines.slice(0, keep).join('\n');
}

/**
 * A detail that only counts after its label ("Passport no: 123456789"):
 * the label, up to 30 characters of anything that is not a newline, then
 * the value.
 *
 * @param {string} text
 * @param {string[]} labels
 * @param {string} value the value's pattern
 * @param {PiiType} type
 * @returns {Finding[]}
 */
function afterLabel(text, labels, value, type) {
	const re = new RegExp(`${labelGroup(labels)}[^\\n\\d]{0,30}?(${value})(?![\\p{L}\\p{N}])`, 'gu');
	return tailSpans(text, re).map(([start, end, v]) => ({start, end, type, value: v}));
}

/**
 * The rules of rules.json, ready to run: a pattern, whether its last group
 * is the detail, and the check a match must pass.
 */
const SHAPES = RULES.shapes.map((/** @type {{type: string, pattern: string, labels?: string[], group?: boolean, check?: string, weak?: boolean, option?: string}} */ rule) => {
	const check = rule.check ? CHECKS[rule.check] : undefined;
	if (rule.check && !check) throw new Error(`rules.json names a check that does not exist: ${rule.check}`);
	return {
		type: /** @type {PiiType} */ (rule.type),
		re: new RegExp(rule.pattern.replaceAll('{labels}', rule.labels ? labelGroup(rule.labels) : ''), 'gu'),
		group: rule.group === true,
		weak: rule.weak === true,
		option: rule.option,
		check,
	};
});

const DATE = '\\d{1,2}[/.\\-]\\d{1,2}[/.\\-]\\d{2,4}|\\d{4}-\\d{2}-\\d{2}|\\d{1,2}(?:st|nd|rd|th)?\\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\\.?,?\\s+\\d{4}';

/**
 * Every personal detail found in `text`, without overlaps, in order.
 *
 * @param {string} text
 * @param {PiiType|null} [hint]
 what the whole text is, from its column header
 * @param {{dates?: boolean, urls?: boolean}} [options] also take out every date, every web address
 * @returns {Finding[]}
 */
export function detect(text, hint = null, options = {}) {
	/** @type {Finding[]} */
	const all = [];
	/** @param {RegExp} re @param {PiiType} type @param {(v: string) => boolean} [ok] */
	const add = (re, type, ok = () => true) => {
		for (const [start, end, value] of spans(text, re)) if (ok(value)) all.push({start, end, type, value});
	};

	if (hint) {
		const value = text.trim();
		if (value.length >= 2 && value.length <= 200 && /[\p{L}\p{N}]/u.test(value)) {
			const start = text.indexOf(value);
			// A finder with a check that takes the whole cell knows better than
			// the header: an "ID number" column cell that is an SA ID is an SA
			// ID, so it gets the same label as that number anywhere else.
			const own = detect(value).find((f) => f.start === 0 && f.end === value.length && PRIORITY[f.type] <= PRIORITY.sort_code);
			// The cell is taken whole, which covers whatever else is in it.
			return [{start, end: start + value.length, type: own ? own.type : hint, value, cell: true}];
		}
	}

	add(/(?<![\w.+-])[\w.+-]+@[A-Za-z\d-]+(?:\.[A-Za-z\d-]+)*\.[A-Za-z]{2,}\b/g, 'email');
	add(/(?<![\d])\d{6}[ ]?\d{4}[ ]?\d{3}(?!\d)/g, 'sa_id', (v) => isSaId(digitsOf(v)));
	// One ten-digit number in eleven passes the NHS check by chance, so this find is weak:
	// "account number 4578396576" stays a bank account.
	for (const [start, end, value] of spans(text, /(?<![\d])\d{3}[ -]?\d{3}[ -]?\d{4}(?!\d)/g)) {
		if (isNhsNumber(digitsOf(value))) all.push({start, end, type: 'nhs', value, weak: true});
	}
	add(/\b[A-Z]{2}\d{2}(?:[ ]?[A-Z\d]){11,30}\b/g, 'iban', (v) => isIban(v.replace(/ /g, '')));
	add(/(?<![\d])[3-6]\d{3}(?:[ -]?\d){9,15}(?!\d)/g, 'card', (v) => {
		const d = digitsOf(v);
		return d.length >= 13 && d.length <= 19 && luhn(d) && !isSaId(d);
	});
	add(/\b[A-Za-z]{2}[ ]?\d{2}[ ]?\d{2}[ ]?\d{2}[ ]?[A-Da-d]\b/g, 'uk_ni', (v) => isUkNi(v.replace(/ /g, '').toUpperCase()));
	add(/(?<![\w.])(?:\+\d{1,3}[ .-]?)?(?:\(0?\d{1,4}\)[ .-]?)?\d{2,4}(?:[ .-]?\d{2,4}){2,4}(?![\w])/g, 'phone', (v) => {
		const d = digitsOf(v);
		return (v.startsWith('+') || v.startsWith('0') || v.startsWith('(0')) && d.length >= 9 && d.length <= 15;
	});
	add(/\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b/g, 'ip');

	for (const shape of SHAPES) {
		if (shape.option && !options[/** @type {'dates'|'urls'} */ (shape.option)]) continue;
		const check = shape.check;
		for (const [start, end, value] of (shape.group ? tailSpans : spans)(text, shape.re)) {
			if (!check || check(value)) all.push(shape.weak ? {start, end, type: shape.type, value, weak: true} : {start, end, type: shape.type, value});
		}
	}

	all.push(...afterLabel(text, ['date of birth', 'birth date', 'birthdate', 'dob', 'd.o.b.', 'born', 'geboortedatum', ...RULES.words.dob_labels], DATE, 'dob'));
	all.push(...afterLabel(text, ['passport number', 'passport no', 'passport', ...RULES.words.passport_labels], '[A-Z]{0,2}\\d{6,9}', 'passport'));
	all.push(...afterLabel(text, ['income tax number', 'tax reference number', 'tax reference', 'tax number', 'tax ref', 'utr', ...RULES.words.tax_labels], '\\d[\\d ]{8,12}\\d', 'tax_ref'));
	all.push(...afterLabel(text, ['account number', 'account no', 'acc no', 'bank account'], '\\d[\\d -]{4,16}\\d', 'bank_account'));
	all.push(...afterLabel(text, ['sort code'], '\\d{2}-\\d{2}-\\d{2}|\\d{6}', 'sort_code'));
	all.push(...afterLabel(text, ['id number', 'id no', 'identity number', 'national id', 'id'], '\\d{6,13}', 'id'));

	all.push(...findAddresses(text));
	all.push(...findNames(text));

	return resolveOverlaps(all);
}

/**
 * Keep one find where finds overlap: the one that comes first in PRIORITY,
 * then the longer.
 *
 * @param {Finding[]} findings
 * @returns {Finding[]}
 */
export function resolveOverlaps(findings) {
	// A weak find ranks just after the kinds that are only found by their label.
	const rank = (/** @type {Finding} */ f) => (f.weak ? PRIORITY.dob + 0.5 : PRIORITY[f.type]);
	const ranked = [...findings].sort((a, b) => rank(a) - rank(b) || (b.end - b.start) - (a.end - a.start) || a.start - b.start);
	/** @type {Finding[]} */
	const kept = [];
	for (const f of ranked) {
		if (f.end <= f.start) continue;
		if (kept.some((k) => f.start < k.end && k.start < f.end)) continue;
		kept.push(f);
	}
	return kept.sort((a, b) => a.start - b.start).map(({weak, ...f}) => f);
}

/**
 * Header words for each kind of detail, checked in this order. A name comes
 * last, after the words that rule a person out (HEADER_NOT_A_PERSON).
 *
 * @type {Array<[RegExp, PiiType]>}
 */
const HEADER_RULES = [
	[/e-?mail/, 'email'],
	[/\b(?:phone|mobile|cell|cellphone|tel|telephone|fax)\b|contact (?:number|no)/, 'phone'],
	[/national insurance|\bnino?\b|\bni (?:number|no)\b/, 'uk_ni'],
	[/\bnhs\b/, 'nhs'],
	[/passport/, 'passport'],
	[/\biban\b/, 'iban'],
	[/sort ?code/, 'sort_code'],
	[/account (?:number|no)|\bacc(?:ount)? no\b|bank account/, 'bank_account'],
	[/income tax|tax (?:number|no|ref|reference)|\butr\b/, 'tax_ref'],
	[/birth|\bdob\b|d o b/, 'dob'],
	[/\b(?:rsa |sa )?id(?:entity)? ?(?:number|no)\b|^id$|identity/, 'id'],
	[/post ?code|zip ?code|postal code/, 'postcode'],
	[/address|street|^house/, 'address'],
];

/** Header words that are about a company, a thing or a number, not a person ("Company name", "Employee number"). */
const HEADER_NOT_A_PERSON = /company|product|file|bank|branch|business|trading|item|project|process|department|job|role|title|street name|town|city|country|province|county|region|suburb|\b(?:number|no|num|code|id|ref|reference|date|count|amount|total|type|status|grade|level)\b/;

const HEADER_PERSON = /\bnames?\b|surname|forename|initials|employee|client|customer|patient|applicant|tenant|spouse|next of kin|beneficiary|policyholder|account holder|contact person|member/;

/**
 * What a column holds, from its header: "Surname" → name, "ID number" → id.
 * Null when the header does not say.
 *
 * @param {string} header
 * @returns {PiiType|null}
 */
export function headerType(header) {
	const h = header.trim().toLowerCase().replace(/[_.]+/g, ' ').replace(/\s+/g, ' ');
	if (!h) return null;
	const rule = HEADER_RULES.find(([re]) => re.test(h));
	if (rule) return rule[1];
	return !HEADER_NOT_A_PERSON.test(h) && HEADER_PERSON.test(h) ? 'name' : null;
}
