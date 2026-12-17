// D3 bans GPL and AGPL. LGPL is allowed by D3 (D35 avoids it where a choice exists). An "OR" expression with a GPL option is treated as GPL to stay safe.
export function isBanned(licence) {
  return /(^|[^L])GPL|AGPL/i.test(licence);
}
