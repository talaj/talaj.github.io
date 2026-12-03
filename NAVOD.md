# Díl na míru – co dál

## 1. Doplnit údaje na webu
V `index.html` nahraďte zástupné texty (hledejte je přes Ctrl+F):

| Hledat | Nahradit za |
|---|---|
| ceník | zkontrolujte, že navržené ceny odpovídají vašim nákladům |
| `https://www.dilnamiru.cz/` | skutečná doména (také v `robots.txt` a `sitemap.xml`) |

Zkontrolujte také odpovědi v sekci „Časté dotazy“. Je tam třeba slib, že prasklý díl vytisknete znovu zdarma.

## 2. Doména a hosting
- **Doména:** podle registru CZ.NIC byla `dilnamiru.cz` v době tvorby webu volná. Registrovat ji můžete u kteréhokoli registrátora (Wedos, Forpsi, Active24 …) za zhruba 200–300 Kč ročně.
- **Hosting zdarma:** celý web je statický (soubory `index.html`, `style.css`, `favicon.svg`, `robots.txt`, `sitemap.xml`), takže stačí:
  - **Cloudflare Pages** nebo **Netlify:** složku přetáhnete myší v prohlížeči (funkce „Deploy / Upload assets“) a v nastavení připojíte vlastní doménu,
  - případně webhosting u registrátora domény: soubory nahrajete přes FTP.

## 3. Google – Profil firmy (nejdůležitější krok)
Díky tomuto profilu se objevíte v Mapách a na dotazy jako „3D tisk náhradní díl Praha“ nebo „oprava myčky díl Praha“.

1. Otevřete https://business.google.com a přihlaste se Google účtem (ideálně založte samostatný účet pro firmu).
2. **Název firmy:** `Díl na míru`. Do názvu nepřidávejte klíčová slova jako „3D tisk Praha“, Google to zakazuje a profil by mohl zablokovat.
3. **Kategorie:** jako hlavní zvolte kategorii pro 3D tisk (v nabídce napište „3D tisk“ a vyberte nejbližší, anglicky *3D printing service*). Jako vedlejší přidejte opravy, které skutečně děláte, např. *Oprava domácích spotřebičů*. V popisu profilu zdůrazněte **modelování a výměnu dílu na místě**. To v Praze nikdo jiný nenabízí.
4. **Poloha:** zvolte, že **nemáte provozovnu pro zákazníky** („Doručuji zboží a poskytuji služby zákazníkům“). Vaše adresa se pak veřejně nezobrazí.
5. **Oblast působnosti:** Praha a okolní obce (Google umožní zadat až 20 oblastí – např. Praha, Černošice, Říčany, Brandýs nad Labem…).
6. Vyplňte telefon a web a nechte si profil **ověřit**. Google obvykle chce krátké video (dílna, auto s nářadím, doklad o živnosti) nebo pošle kód.
7. Po ověření doplňte:
   - popis (můžete použít text z hlavní části webu),
   - otevírací dobu,
   - **fotky**, a to hlavně ukázky „před a po“: rozbitý originál, 3D model, vytištěný díl a díl namontovaný. Ty vás odliší od konkurence nejvíc,
   - služby a ceny.
8. **Recenze:** každého spokojeného zákazníka požádejte o hodnocení. Odkaz pro recenze najdete v profilu pod „Získat více recenzí“. Na lokální výsledky vyhledávání mají recenze největší vliv.

## 4. Google Search Console (volitelné)
Na https://search.google.com/search-console přidejte doménu a odešlete `sitemap.xml`. Web se tak dostane do vyhledávání rychleji.

## 5. Další místa, kde se vyplatí být
- **Firmy.cz (Seznam):** v Česku stále hodně používané, registrace je zdarma.
- **NejŘemeslníci.cz**, **Sluzby.cz**: lidé tu zadávají poptávky na opravy.
- Facebook stránka a místní skupiny (skupiny jednotlivých pražských čtvrtí, „Praha 4 – sousedé“ apod.). Krátká videa „rozbitý díl → nový díl“ se tam dobře šíří.
- Spolupráce se servisy spotřebičů a hodinovými manžely: díly, které neseženou, můžou posílat vám.
- Nabídka 3D tisku na Printables nebo v komunitách 3D tiskařů.

## 6. Dva jazyky

Web má českou a anglickou verzi. Angličtina je na adresách začínajících `/en/` a v záhlaví každé stránky je přepínač **CS / EN**. Když měníte text, cenu nebo novou stránku, upravte obě verze. Technická kontrola, že se jazyky nerozjedou, je v `AGENTS.md`.

## Poznámka k živnosti
Výroba plastových dílů, 3D modelování i jejich montáž patří obvykle pod **volnou živnost** (obory „Výroba, obchod a služby neuvedené v přílohách 1 až 3 živnostenského zákona“, například *Výroba plastových a pryžových výrobků* a *Poskytování technických služeb*). Zásahy do elektrických částí vyžadují zvláštní oprávnění. Při ohlášení živnosti si obory ověřte na živnostenském úřadě.
