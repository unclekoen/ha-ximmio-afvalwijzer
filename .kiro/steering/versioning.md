# Versienotatie

Dit project volgt het versieformaat van Home Assistant: `YYYY.MM.PATCHbN`.

- `YYYY` — jaar
- `MM` — maand (zonder leading zero)
- `PATCH` — patchnummer binnen de maand, begint bij `0`
- `bN` — bètanummer, begint bij `b0`; bij een nieuwe maand reset naar `b0`

## Voorbeelden

| Situatie | Versie |
|---|---|
| Eerste beta in november 2026 | `2026.11.0b0` |
| Tweede beta in november 2026 | `2026.11.0b1` |
| Eerste beta in december 2026 | `2026.12.0b0` |
| Bugfix-release in december 2026 | `2026.12.1b0` |

## Regels

- `manifest.json` en de GitHub release tag moeten **identiek** zijn.
- CHANGELOG-secties gebruiken dezelfde versiestring als koptekst.
- Gebruik geen formaten zoals `2026.11.07-beta` — deze zijn ongeldig voor HA (AwesomeVersion/PEP 440).
- Maak de GitHub release tag altijd **ná** de manifest-versie-bump commit, zodat de tag naar de juiste commit wijst.
- Publiceer de release als **Pre-release** zolang het versienummer een bèta-aanduiding bevat.
