/** What a spoken or typed line opens. Read-only on purpose: nothing here trades or changes the AI mode. */
export type VoiceCommand = { path: string; symbol?: string }

// How people say the markets in Uzbek, Russian and English → the start of the symbol (or its base currency).
const MARKETS: [RegExp, string][] = [
  [/\b(oltin|gold)|золот/u, 'XAU'],
  [/\b(bitko[iy]n|bitcoin|btc)|битко[ий]н/u, 'BTC'],
  [/\b(efir|ethereum|eth\b)|эфир/u, 'ETH'],
  [/\b(solana|sol\b)|солан/u, 'SOL'],
  [/\b(ripple|xrp)|риппл/u, 'XRP'],
  [/\b(bnb)/u, 'BNB'],
  [/\b(yevro|evro|euro)|евро/u, 'EUR'],
  [/\b(funt|pound|sterling)|фунт/u, 'GBP'],
  [/\b(iyena|yena|yen)|(^|\s)[ий]ен/u, 'JPY'],
]

// The order matters: "savdolar tarixi" is history even though it mentions trades.
const PAGES: [RegExp, string][] = [
  [/\b(tarix|statistika|history|statistics)|истори|статистик/u, '/history'],
  [/\b(sozlama|settings?\b)|настрой/u, '/settings'],
  [/\b(tahlil|analiz|analysis|agent|ai(ga|ni|ning)?\b)|анализ|агент|(^|\s)ии(\s|$)/u, '/ai'],
  [/\b(grafi[kg]|chart|sham)|график|свеч/u, '/chart'],
]

const normalize = (s: string) =>
  s
    .toLowerCase()
    .replace(/[ʻʼ‘’`']/g, '')
    .replace(/ё/g, 'е')
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim()

function findSymbol(text: string, symbols: string[]): string | undefined {
  // "eur usd", "EUR/USD" and "eurusd" are the same market
  const joined = text.replace(/ /g, '')
  const exact = symbols.find((s) => joined.includes(s.toLowerCase()))
  if (exact) return exact
  const named = MARKETS.find(([re]) => re.test(text))?.[1]
  return named && (symbols.find((s) => s.startsWith(named)) ?? symbols.find((s) => s.includes(named)))
}

export function parseCommand(text: string, symbols: string[]): VoiceCommand | null {
  const said = normalize(text)
  if (!said) return null
  const page = PAGES.find(([re]) => re.test(said))?.[1]
  const symbol = findSymbol(said, symbols)
  // Only the chart has a page per market, so a named market always means its chart.
  if (symbol && page !== '/history' && page !== '/settings') return { path: `/chart/${symbol}`, symbol }
  return page ? { path: page } : null
}
