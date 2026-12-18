// D3 bans GPL and AGPL; LGPL is allowed. Also fail on licences that are not open or not named, so an unknown one is seen.
// An "OR" expression with a GPL option is treated as GPL to stay safe.
export function isBanned(licence) {
  return /(^|[^L])GPL|AGPL|GNU (AFFERO )?GENERAL PUBLIC|AFFERO|^SEE LICENSE IN|^UNLICENSED$/i.test(licence.trim());
}
