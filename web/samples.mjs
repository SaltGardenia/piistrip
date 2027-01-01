/*
 *	Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
 *	SPDX-License-Identifier: MIT
 *
 *	Made-up examples for the website's "try an example" buttons, so a
 *	visitor can see piistrip work without pasting anything of their own.
 *
 *	Every detail is invented afresh on each click: the names are picked from
 *	short lists, and the numbers are random but carry a correct check digit,
 *	as a real one would. Phone numbers come from the ranges each country
 *	keeps for films and examples, so none of them rings anyone.
 */

import { CHECKS } from './engine/checks.mjs';
import { isIban, isNhsNumber, isSaId, isUkNi } from './engine/detect.mjs';

/** @typedef {() => number} Random a number from 0 up to, not including, 1 */

/** @param {Random} r @param {number} from @param {number} to both included */
const between = (r, from, to) => from + Math.floor(r() * (to - from + 1));
/** @template T @param {Random} r @param {T[]} list @returns {T} */
const pick = (r, list) => /** @type {T} */ (list[Math.floor(r() * list.length)]);
/** @param {Random} r @param {number} n */
const digits = (r, n) => Array.from({length: n}, () => between(r, 0, 9)).join('');
/** @param {number} n @param {number} width */
const pad = (n, width = 2) => String(n).padStart(width, '0');

/**
 * Keep making one until the check accepts it. The checks are the ones the
 * finder itself uses, so an example can never be a number it would not find.
 *
 * @param {() => string} make
 * @param {(value: string) => boolean} ok
 */
function valid(make, ok) {
	for (let i = 0; i < 10000; i++) {
		const value = make();
		if (ok(value)) return value;
	}
	throw new Error('Could not make a valid example.');
}

/** @param {Random} r */
const birth = (r) => ({year: between(r, 1955, 2001), month: between(r, 1, 12), day: between(r, 1, 28)});

/** The two check digits of an IBAN, for a country and its account part. @param {string} country @param {string} account */
function ibanFor(country, account) {
	const asDigits = (account + country + '00').replace(/[A-Z]/g, (c) => String(c.charCodeAt(0) - 55));
	let rest = 0;
	for (const d of asDigits) rest = (rest * 10 + Number(d)) % 97;
	return country + pad(98 - rest) + account;
}

/** @param {Random} r */
function usa(r) {
	const first = pick(r, ['Jennifer', 'Michael', 'Ashley', 'David', 'Jessica', 'Robert', 'Emily', 'James']);
	const last = pick(r, ['Martinez', 'Johnson', 'Williams', 'Anderson', 'Thompson', 'Garcia', 'Miller', 'Davis']);
	const [city, state, zip] = pick(r, [['Springfield', 'IL', '627'], ['Austin', 'TX', '787'], ['Portland', 'OR', '972'], ['Columbus', 'OH', '432'], ['Denver', 'CO', '802']]);
	const street = pick(r, ['Maple Street', 'Oak Avenue', 'Cedar Lane', 'Washington Street', 'Lincoln Avenue', 'Park Drive']);
	const ssn = valid(() => `${pad(between(r, 1, 899), 3)}-${pad(between(r, 1, 99))}-${pad(between(r, 1, 9999), 4)}`, /** @type {(v: string) => boolean} */ (CHECKS.us_ssn));
	const area = pick(r, ['212', '312', '415', '512', '617', '720', '503']);
	const b = birth(r);
	const signer = `${pick(r, ['Karen', 'Brian', 'Linda', 'Kevin'])} ${pick(r, ['Foster', 'Hughes', 'Bennett', 'Coleman'])}`;
	return [
		`Dear ${first} ${last},`,
		'',
		`Thank you for your application. We have your Social Security number as ${ssn} and your date of birth as ${pad(b.month)}/${pad(b.day)}/${b.year}.`,
		`We will post your card to ${between(r, 100, 9899)} ${street}, ${city}, ${state} ${zip}${pad(between(r, 1, 99))}.`,
		`If anything is wrong, call us on (${area}) 555-01${pad(between(r, 0, 99))} or write to ${first.toLowerCase()}.${last.toLowerCase()}@example.com.`,
		'',
		'Sincerely,',
		signer,
	].join('\n');
}

/** @param {Random} r */
function southAfrica(r) {
	const first = pick(r, ['Thabo', 'Nomvula', 'Sipho', 'Lerato', 'Pieter', 'Zanele', 'Johan', 'Ayanda']);
	const last = pick(r, ['Mokoena', 'Khumalo', 'Dlamini', 'Naidoo', 'Botha', 'Nkosi', 'van der Merwe', 'Mahlangu']);
	const [suburb, code] = pick(r, [['Sandton', '2196'], ['Rondebosch', '7700'], ['Umhlanga', '4319'], ['Centurion', '0157'], ['Stellenbosch', '7600']]);
	const street = pick(r, ['Protea Street', 'Jacaranda Avenue', 'Church Street', 'Main Road', 'Kerk Straat']);
	const b = birth(r);
	const id = valid(() => `${pad(b.year % 100)}${pad(b.month)}${pad(b.day)}${digits(r, 4)}08${between(r, 0, 9)}`, isSaId);
	const account = digits(r, 10);
	const signer = `${pick(r, ['Refilwe', 'Andile', 'Marius', 'Fatima'])} ${pick(r, ['Mabaso', 'Pillay', 'Venter', 'Zulu'])}`;
	return [
		`Dear ${first} ${last},`,
		'',
		`We have received your application. Your ID number ${id} is on file.`,
		`Your statement will be posted to ${between(r, 1, 250)} ${street}, ${suburb}, ${code}.`,
		`Your refund will be paid into account number ${account}. Please call us on 0${between(r, 11, 87)} 555 01${pad(between(r, 0, 99))} or write to ${first.toLowerCase()}@example.co.za if this is wrong.`,
		'',
		'Kind regards,',
		signer,
	].join('\n');
}

/** @param {Random} r */
function uk(r) {
	const title = pick(r, ['Mr', 'Mrs', 'Ms', 'Dr']);
	const first = pick(r, ['Oliver', 'Amelia', 'Harry', 'Priya', 'George', 'Charlotte', 'Mohammed', 'Sophie']);
	const last = pick(r, ['Bennett', 'Patel', 'Hughes', 'Campbell', 'Morgan', 'Turner', 'Clarke', 'Evans']);
	const [town, postcode] = pick(r, [['London', 'SW1A 2AA'], ['Manchester', 'M1 4BT'], ['Leeds', 'LS1 4AP'], ['Bristol', 'BS1 5TR'], ['Edinburgh', 'EH1 1YZ']]);
	const street = pick(r, ['High Street', 'Church Lane', 'Station Road', 'Victoria Road', 'Mill Lane']);
	const letters = 'ABCEGHJKLMNPRSTWXYZ';
	const ni = valid(() => `${pick(r, [...letters])}${pick(r, [...letters])} ${digits(r, 2)} ${digits(r, 2)} ${digits(r, 2)} ${pick(r, ['A', 'B', 'C', 'D'])}`, (v) => isUkNi(v.replace(/ /g, '')));
	const nhs = valid(() => `${between(r, 400, 799)} ${digits(r, 3)} ${digits(r, 4)}`, (v) => isNhsNumber(v.replace(/ /g, '')));
	const signer = `${pick(r, ['Eleanor', 'Thomas', 'Hannah', 'Daniel'])} ${pick(r, ['Whitfield', 'Marsh', 'Holloway', 'Pearce'])}`;
	return [
		`Dear ${title} ${last},`,
		'',
		`Thank you for registering ${first} ${last} with the practice. The NHS number is ${nhs} and the National Insurance number is ${ni}.`,
		`Our letters will go to ${between(r, 1, 180)} ${street}, ${town} ${postcode}.`,
		`Refunds are paid to sort code ${digits(r, 2)}-${digits(r, 2)}-${digits(r, 2)}, account number ${digits(r, 8)}. You can reach us on 020 7946 0${pad(between(r, 0, 999), 3)} or 07700 900${pad(between(r, 0, 999), 3)}.`,
		'',
		'Yours sincerely,',
		signer,
	].join('\n');
}

/** @param {Random} r */
function europe(r) {
	const last = pick(r, ['Müller', 'Schmidt', 'Schneider', 'Fischer', 'Weber', 'Wagner']);
	const [title, greeting] = pick(r, [['Herr', 'Sehr geehrter'], ['Frau', 'Sehr geehrte']]);
	const [town, code] = pick(r, [['Berlin', '10115'], ['München', '80331'], ['Hamburg', '20095'], ['Köln', '50667']]);
	const street = pick(r, ['Hauptstraße', 'Bahnhofstraße', 'Gartenstraße', 'Schillerstraße']);
	const taxId = valid(() => `${between(r, 1, 9)}${digits(r, 10)}`, /** @type {(v: string) => boolean} */ (CHECKS.de_steuer_id));
	const iban = valid(() => ibanFor('DE', digits(r, 18)), isIban).replace(/(.{4})/g, '$1 ').trim();
	const dniNumber = digits(r, 8);
	const dni = dniNumber + 'TRWAGMYFPDXBNJZSQVHLCKE'[Number(dniNumber) % 23];
	const spanish = `${pick(r, ['María', 'Carmen', 'Javier', 'Pablo'])} ${pick(r, ['Fernández', 'Rodríguez', 'Sánchez', 'Romero'])}`;
	const french = pick(r, ['Dupont', 'Moreau', 'Lefèvre', 'Girard']);
	const signer = `${pick(r, ['Anna', 'Lukas', 'Sabine', 'Jonas'])} ${pick(r, ['Hoffmann', 'Becker', 'Koch', 'Richter'])}`;
	return [
		`${greeting} ${title} ${last},`,
		'',
		`Ihre Steuer-ID ${taxId} und Ihre IBAN ${iban} liegen uns vor.`,
		`Anschrift: ${street} ${between(r, 1, 120)}, ${code} ${town}. Telefon: +49 30 555 01${pad(between(r, 0, 99))}.`,
		'',
		`In Madrid: Estimada ${spanish}, su DNI ${dni} consta en el expediente. Dirección: Calle Mayor ${between(r, 1, 90)}, 28013 Madrid.`,
		`In Paris: Bonjour Madame ${french}, votre dossier est au ${between(r, 1, 90)} rue de la Paix, 75002 Paris. Téléphone : +33 1 99 00 ${digits(r, 2)} ${digits(r, 2)}.`,
		'',
		'Mit freundlichen Grüßen',
		signer,
	].join('\n');
}

/** @param {Random} r */
function developer(r) {
	const hex = (/** @type {number} */ n) => Array.from({length: n}, () => between(r, 0, 15).toString(16)).join('');
	const user = pick(r, ['jmartinez', 'tmokoena', 'obennett', 'amuller']);
	return [
		`2027-01-01 09:${pad(between(r, 0, 59))}:${pad(between(r, 0, 59))} login ok user=${user}@example.com from 203.0.113.${between(r, 1, 254)}`,
		`device MAC ${Array.from({length: 6}, () => hex(2).toUpperCase()).join(':')}, also seen on 2001:db8:${hex(4)}::${hex(4)}`,
		`last position ${(between(r, -3500, 5500) / 100).toFixed(2)}${digits(r, 2)}, ${(between(r, -9000, 14000) / 100).toFixed(2)}${digits(r, 2)}`,
		`DATABASE_URL=postgres://app:${hex(12)}@db.internal.example.com/prod`,
		`api_key = "sk-live-${hex(24)}"`,
		`password: ${pick(r, ['Blue', 'Green', 'Amber'])}${pick(r, ['Horse', 'River', 'Cloud'])}${between(r, 10, 99)}!`,
	].join('\n');
}

/** @param {Random} r */
function ireland(r) {
	const first = pick(r, ['Aoife', 'Conor', 'Niamh', 'Seán', 'Ciara', 'Eoin', 'Siobhán', 'Declan']);
	const last = pick(r, ['Murphy', "O'Brien", 'Gallagher', 'McCarthy', 'Byrne', 'Walsh', "O'Sullivan", 'Doyle']);
	const [town, county, key] = pick(r, [['Dungarvan', 'Waterford', 'X35'], ['Ballina', 'Mayo', 'F26'], ['Tralee', 'Kerry', 'V92'], ['Navan', 'Meath', 'C15'], ['Ennis', 'Clare', 'V95']]);
	const street = pick(r, ['Main Street', 'Church Road', 'Bridge Street', 'Abbey Road', 'Chapel Lane']);
	const unique = `${pick(r, [...'ACDEFHKNPRTVWXY'])}${between(r, 0, 9)}${pick(r, [...'ACDEFHKNPRTVWXY'])}${between(r, 0, 9)}`;
	const pps = valid(() => `${digits(r, 7)}${pick(r, [...'ABCDEFGHIJKLMNOPQRSTUVW'])}`, /** @type {(v: string) => boolean} */ (CHECKS.ie_pps));
	const account = `AIBK9311${digits(r, 2)}${digits(r, 8)}`;
	const signer = `${pick(r, ['Fiona', 'Pádraig', 'Orla', 'Cormac'])} ${pick(r, ['Kavanagh', 'Nolan', 'Fitzgerald', 'Brennan'])}`;
	return [
		`Dear ${first} ${last},`,
		'',
		`Thank you for your claim. We have your PPS number as ${pps}.`,
		`Our letters will go to ${between(r, 1, 90)} ${street}, ${town}, Co. ${county}, ${key} ${unique}.`,
		`Payment goes to IBAN ${ibanFor('IE', account).replace(/(.{4})/g, '$1 ').trim()}. You can reach us on (01) 555 ${pad(between(r, 0, 9999), 4)} or 087 555 ${pad(between(r, 0, 9999), 4)}.`,
		'',
		'Kind regards,',
		signer,
	].join('\n');
}

/** @param {Random} r */
function switzerland(r) {
	const [title, first] = pick(r, [['Herr', 'Reto'], ['Herr', 'Urs'], ['Herr', 'Lukas'], ['Frau', 'Regula'], ['Frau', 'Sabine'], ['Frau', 'Nadine']]);
	const last = pick(r, ['Müller', 'Brunner', 'Keller', 'Bühlmann', 'Zimmermann', 'Widmer', 'Steiner', 'Gerber']);
	const [town, code] = pick(r, [['Zürich', '8001'], ['Bern', '3011'], ['Basel', '4051'], ['Luzern', '6003'], ['Winterthur', '8400']]);
	const street = pick(r, ['Bahnhofstrasse', 'Seestrasse', 'Dorfstrasse', 'Kirchgasse', 'Lindenweg']);
	const ahv = valid(() => `756.${digits(r, 4)}.${digits(r, 4)}.${digits(r, 2)}`, /** @type {(v: string) => boolean} */ (CHECKS.ch_ahv));
	const account = `00762${digits(r, 12)}`;
	const signer = `${pick(r, ['Andreas', 'Franziska', 'Stefan', 'Claudia'])} ${pick(r, ['Baumann', 'Huber', 'Meier', 'Moser'])}`;
	return [
		`Sehr geehrte${title === 'Herr' ? 'r' : ''} ${title} ${last}`,
		'',
		`Wir haben Ihre Anmeldung erhalten. Ihre AHV-Nummer lautet ${ahv}, geboren am ${pad(between(r, 1, 28))}.${pad(between(r, 1, 12))}.${between(r, 1955, 2001)}.`,
		`Die Unterlagen gehen an ${first} ${last}, ${street} ${between(r, 1, 120)}, ${code} ${town}.`,
		`Die Rückzahlung erfolgt auf IBAN ${ibanFor('CH', account).replace(/(.{4})/g, '$1 ').trim()}. Sie erreichen uns unter 044 555 ${digits(r, 2)} ${digits(r, 2)} oder +41 79 555 ${digits(r, 2)} ${digits(r, 2)}.`,
		'',
		'Freundliche Grüsse',
		signer,
	].join('\n');
}

/** The examples, in the order their buttons are shown: the USA first, then by name. */
export const SAMPLES = /** @type {const} */ ({
	usa: {label: 'USA', make: usa},
	dev: {label: 'Developer log', make: developer},
	eu: {label: 'Europe', make: europe},
	ie: {label: 'Ireland', make: ireland},
	za: {label: 'South Africa', make: southAfrica},
	ch: {label: 'Switzerland', make: switzerland},
	uk: {label: 'UK', make: uk},
});

/**
 * A made-up example for one region.
 *
 * @param {keyof typeof SAMPLES} region
 * @param {Random} [random]
 */
export const sample = (region, random = Math.random) => SAMPLES[region].make(random);
