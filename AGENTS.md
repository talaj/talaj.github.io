# Díl na míru

Web je dvojjazyčný. Čeština je výchozí jazyk (`x-default`), angličtina žije pod `/en/`.

Při každé úpravě textu, ceny, slibu, odkazu nebo nové stránky uprav obě jazykové verze. Pak spusť:

```bash
python3 scripts/check-i18n.py
```

Kontrola musí skončit bez chyb. Když se změní znění v obou jazycích najednou, po kontrole překladu zapiš pár příkazem `python3 scripts/check-i18n.py --accept-copy`. Příkaz odmítne změnu, která je jen v jednom jazyce.

## Co patří k sobě

Mapa stránek je `i18n/pages.json`. Zámek odstavců je `i18n/copy-lock.json`. Nová stránka se přidává do mapy, do `sitemap.xml`, do `llms.txt` i `en/llms.txt` a jako český i anglický HTML soubor. Na každé stránce zůstává přepínač CS/EN a odkazy `hreflang` pro `cs`, `en` a `x-default`.

Stejná zůstávají i čísla sekcí (`cenik`, `kontakt` a ostatní `id`), aby přepnutí jazyka zachovalo rozjetou část stránky. Ceny, telefon, e-mail, IČO, adresa a sliby (posouzení zdarma, nový výtisk zdarma, když funkční díl praskne, nejprve hledat díl ke koupi) musí být v obou jazycích stejné. Název firmy **Díl na míru** se nepřekládá.

Anglický text piš anglicky. Nenechávej v něm české věty. Právní adresu, jméno Jiří Drbálek a značku Škoda nech v původním tvaru.

## English

The site is bilingual. Czech is `x-default`; English pages live under `/en/`. Every content change updates both language files. Run `python3 scripts/check-i18n.py` and keep it passing. After a real bilingual edit, record it with `python3 scripts/check-i18n.py --accept-copy`. That command refuses a change made in only one language.

Add new pages to `i18n/pages.json`, `sitemap.xml`, `llms.txt` and `en/llms.txt`. Keep the CS/EN switch, hreflang, and existing section ids. Prices, phone, email, company ID, address and the same promises must match. Do not translate the business name Díl na míru.
