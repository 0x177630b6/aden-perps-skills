# ADEN Trading — Symbol Map

## Crypto Perpetuals

| User Alias | Orderly Symbol | Base Asset |
|------------|---------------|------------|
| BTC, Bitcoin | PERP_BTC_USDC | BTC |
| ETH, Ethereum | PERP_ETH_USDC | ETH |
| SOL, Solana | PERP_SOL_USDC | SOL |
| BNB | PERP_BNB_USDC | BNB |
| XRP, Ripple | PERP_XRP_USDC | XRP |
| DOGE, Dogecoin | PERP_DOGE_USDC | DOGE |
| LINK, Chainlink | PERP_LINK_USDC | LINK |
| AVAX, Avalanche | PERP_AVAX_USDC | AVAX |
| ADA, Cardano | PERP_ADA_USDC | ADA |
| SUI | PERP_SUI_USDC | SUI |
| APT, Aptos | PERP_APT_USDC | APT |
| LTC, Litecoin | PERP_LTC_USDC | LTC |
| BCH, Bitcoin Cash | PERP_BCH_USDC | BCH |
| HBAR, Hedera | PERP_HBAR_USDC | HBAR |
| HYPE, Hyperliquid | PERP_HYPE_USDC | HYPE |
| ONDO | PERP_ONDO_USDC | ONDO |
| ORDER, Orderly | PERP_ORDER_USDC | ORDER |
| TRX, Tron | PERP_TRX_USDC | TRX |
| SHIB, 1000SHIB | PERP_1000SHIB_USDC | 1000SHIB |

## Stock & Index Perpetuals

| User Alias | Orderly Symbol | Underlying |
|------------|---------------|------------|
| TSLA, Tesla | PERP_TSLA_USDC | Tesla Inc. |
| NVDA, Nvidia | PERP_NVDA_USDC | NVIDIA Corp. |
| GOOGL, Google, Alphabet | PERP_GOOGL_USDC | Alphabet Inc. |
| US500, SPX, S&P 500 | PERP_US500_USDC | S&P 500 Index |
| USTECH100, Nasdaq, QQQ | PERP_USTECH100_USDC | Nasdaq 100 Index |

## Resolution Rules

1. User input is **case-insensitive** — the CLI auto-uppercases
2. If user says just "BTC", resolve to `PERP_BTC_USDC`
3. The pattern is always `PERP_{BASE}_USDC`
4. For SHIB, note it's `1000SHIB` (1000x multiplier) not `SHIB`
5. If unsure which symbol the user means, run `trade.py markets` and show the list
6. To refresh this list, run: `trade.py markets`
