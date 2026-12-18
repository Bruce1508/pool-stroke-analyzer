// D3 bans GPL and AGPL; LGPL is allowed. Also fail on UNLICENSED and SEE LICENSE IN, which name no open licence.
// An "OR" expression with a GPL option is treated as GPL to stay safe.
export function isBanned(licence) {
  return /(^|[^L])GPL|AGPL|GNU (AFFERO )?GENERAL PUBLIC|AFFERO|^SEE LICENSE IN|^UNLICENSED$/i.test(licence.trim());
}
