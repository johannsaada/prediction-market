# Site des paris, version 2

Asked on 30 Nov 2026: an interface that makes one want to spend time on it. PC first, readable on a phone;
putting it online for the iPhone comes later.

Direction from the ui-ux-pro-max skill (installed in `.claude/skills/` for this repo only, not in git):
style "Dark Mode (OLED)", fintech/trading. Navy ground `#020617`, cards `#0b1222`, Inter (served locally),
tabular digits. Green `#22c55e` and red only for the gain and the loss, amber only for what is live, one fixed
colour per version (never green or red), v4 dashed as the reference.

## Screens

- **Ce soir** (`#soir`, home): one night (default the current night, UTC − 6 h), arrows to the nights before.
  Total of the night, one tile per version, then the games as cards: in play, started, to come, finished,
  with the live score (ESPN) and the bets of each version. A card unfolds its bets.
- **Versions** (`#versions`): cumulative curve (each version from its first night; "Mêmes nuits seulement"
  for a fair comparison), one card per version with a square per night (green or red, value on hover and in
  the label), nights won and lost, the current streak, best and worst night. A card opens its detail: result
  by price band, sport, type of bet and time before the game.
- **Pépites** (`#pepites`): every segment of one version on 1 or 2 criteria (sport, league, type of bet, band,
  time before the game), with at least N bets, ranked by reliability, gain or return. Reliability is the
  z-score of the gain under "the price was right": a bet at price p with stake s has mean 0 and variance
  s²(1 − p)/p. Solide ≥ 3, à surveiller ≥ 2. "Stable": same sign on both halves of the nights. A pair that
  keeps every bet of one of its criteria is dropped. A row opens the matching games.
- **Matchs** (`#matchs`): the bets grouped by game, newest first, 40 a page, search and status; a row unfolds.
- **Tableau** (`#tableau`): the pivot table of version 1, with the new "Pris avant le match" dimension.

Filters, shared by all screens: version chips, period (7 nights, 30 nights, all, or a chosen range), sport,
and "Plus de filtres" for league, type, band and time before the game. "Ce soir" ignores the period.

The counting rules do not change (only "gagné" and "perdu" count), the server and its API do not change
except the font file. The light theme is gone: the chosen style is dark only.
