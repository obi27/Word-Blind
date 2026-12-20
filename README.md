# Word Blind

A free, open-source reading and writing helper for people with dyslexia, in **Danish and English**.

[Dansk](#dansk) · [Credits](CREDITS.md) · [Licence](LICENSE)


https://github.com/user-attachments/assets/edfbdcec-7a83-465a-b130-e9c8db53ec48


**New in this version**
- Word Blind is the new name (the Danish word ordblind, word for word). The settings folder keeps its old name so nobody loses settings. The built program adds itself to the Start menu once (Settings > Other settings > Start-up turns it off).
- New logo. Settings grouped under Reading, Appearance, Dictation, Words and Other settings (press a heading). Appearance gathers the theme, Icons only, Mini mode and Reading Comfort, plus a new card to change the ORDER of the buttons on the floating bar (full bar and Mini mode). Buttons change colour when the mouse is over them. Reset speed button. Reading starts sooner (the first sentence is cut into a short first piece and the next pieces are prepared at the same time). Listen and Spell hides the word list and recommends words when adding one. The mini words now follow your text when you pick a word, even in programs that hide their text cursor (like a browser address bar). The Words button shows a green frame and check mark while the suggestions are on. The System Off button is removed from the menu. Settings > Reading has a voice tester (type a sentence, press Try Voice). After you pick a word the mini words always move to the right of what was typed, and the Words button's check mark stays on (and the word suggestions come back on after a restart). Version 25: the suggestions now sit just below the line you are writing, so they never cover your text, and they follow along when you pick a word. Closing the word suggestions with their own close button turns them completely off, and they stay off. Version 25 also adds a start-up picture (logo, "Wait a second") while the program opens, and Alt+Z / Alt+X / Alt+C to type suggestion 1, 2 or 3 without the mouse. All shortcuts can be changed in Settings > Other settings > Keyboard shortcuts. The Settings text is now larger, and the Menu has a Switch to Danish / English button.

## Features
- Floating toolbar: read text aloud, dictate, and read text from a picture
- Word suggestions beside your typing, or in a panel you can drag
- Offline dictionary with long-word explanations
- Help with look-alike words and a listen-and-spell practice game
- Grammar fix, reading comfort settings, and an offline-only switch
- Wildcards in word suggestions: type `ha?ing` or `hou*e` (`*` = any letters, `?` or `#` = one letter)
- Suggestions learn your phrases (only real words, only on your computer) so likely next words come first
- A PDF reader with page buttons: click a sentence to hear it read from there, with adjustable pauses at punctuation
- Words are typed into other programs without using the clipboard (Windows), the text cursor is found with
  Windows UI Automation, and the suggestion list can be pinned in place or snapped back to the cursor
- Heavy parts (speech model, text recognition) load the first time you use them, and problems are written to a log file
- Dictation: choose a bigger Whisper model for better Danish (Base, Small, Medium, Large turbo), and an optional
  mixed mode (off by default): speak Danish and keep single English words in English, or the other way round
- Alt+Z, Alt+X and Alt+C type the first, second or third suggestion (no mouse needed)
- Your own keyboard shortcuts: Settings > Other settings > Keyboard shortcuts. Press Change and then the new keys for speak, read, stop, pause, word suggestions on/off, pick word 1/2/3 and show/hide the toolbar. Off switches one off, and "Back to the standard shortcuts" resets them.
- Mini word suggestion (optional, in Settings): the three best words in a small strip that follows your typing (beside the cursor, above or below the line, your choice), with or without the list
- Practice My Words: delete a word when you have practised it enough
- Settings: the reading panel and the notebook can stay with the toolbar or be moved freely (the position is remembered)
- Settings: colour of the word being read, show the next sentence, start with Windows, and export, import or reset the settings file
- Smart helper (optional, off until you turn it on): a small AI model that runs only on your own computer, in Danish and English. It improves the order of the word suggestions and adds Fix with AI and Rewrite in the grammar window. Download the model from Settings (blocked while Offline only is on), or put a .gguf file in the `llm_models` folder.
- Improve Text: a button in the grammar window that gives a new wording each time you press it, plus other word choices when you press Fix Grammar again (all on your own computer)
- Notepad tabs (Note, To-Do, Grammar Fix, Dictionary) can be put in any order: Settings > Appearance > Order of the tabs in the notepad
- Drag to reorder: the toolbar buttons and the notepad tabs can be put in any order by dragging them by the dots in Settings > Appearance (like lists in Google Keep), and the notepad tabs can also be dragged in the notepad itself
- The light or dark look follows your computer by default (turn it off under Settings > Appearance > Theme); two-finger scrolling works over the whole Settings window
- Mini mode can show only the logo (Settings > Custom Mini Mode > Show only the logo)
- First start: a "Make it yours" step in the setup lets you change the most useful options on the spot, with a button to open all settings

## Smart helper (optional)
Turn it on in Settings > Notepad > Smart helper. The model file is not part of this project and keeps its own licence: check it on the model's own page before you use or share it. **Check the licence of every model before you use or share it** (some models do not allow commercial use or sharing). Word Blind does not include, review or take responsibility for any model. After the download the helper runs fully on your computer. The model is unloaded after 10 idle minutes.

## Run it (Windows 10 or 11)
Double-click `BUILD EXE.bat` to make `dist\WordBlind.exe`. See [BUILDING.txt](BUILDING.txt).

To run from source with Python 3.12: `python dyslexia_assistant.py`
(missing packages are installed on first start).

## Where things are kept
Settings, notes and the phrase history are in `%APPDATA%\DyslexiaAssistant` for the built program (next to
`dyslexia_assistant.py` when run from source). The log file `dyslexia_assistant.log` is in the same folder (it rotates, so it stays small). It holds technical
messages about what failed, not your text, but attach it when you report a bug and check it first.
"Forget learned phrases" in Settings deletes the phrase history.

## Source layout
`dyslexia_assistant.py` is the program. The folder `dyslexia_app` holds the newer parts, split by job:
`core` (log, worker queue, lazy loading), `integrations` (UI Automation, typing, clipboard, PDF), `prediction`
(wildcards, phrases), `audio` (pauses, mixed dictation), `ocr` and `ui`. Older parts are still inside the main file.
Small tests for the newer parts: `python -m unittest discover tests`.

## Privacy and online services
Turn on **Offline only** in Settings to block the online services.

- **Reading voices:** by default the app reads with the voices installed in Windows, and nothing is sent anywhere.
  **Microsoft's online voices are OFF by default.** You can switch them on in Settings > Other settings > Privacy & Offline.
  They use [`edge-tts`](https://github.com/rany2/edge-tts), an **unofficial** connection to
  Microsoft's online voice service. This project is not affiliated with or endorsed by Microsoft. The
  endpoint can change, limit or block access at any time, and Microsoft's terms may not allow this use.
  If you switch them on, the text read aloud is sent to Microsoft, and you do so at your own responsibility.
  If the service fails, the app tries an installed Windows voice.
- **Grammar Fix** sends your text to [LanguageTool](https://languagetool.org), within the limits of its public API.
- **Online translation** is off by default. If you turn it on, your text is sent to MyMemory, which
  [stores it long term](https://mymemory.translated.net/terms-and-conditions) and may treat it as public data.
- **Online dictionary** lookups send the word to Wiktionary or dictionaryapi.dev.

Do not use the online features with private or sensitive text.

## Password fields
Suggestions are hidden in password boxes that Windows reports as such. Not every program does, so close
the word suggestions or quit the app before typing something secret.

The app reads keystrokes to make suggestions. Antivirus programs may warn about this in an unsigned EXE.

## Reading Danish text from pictures
For æ, ø and å, add **Dansk** under Windows language settings, so Windows' Danish text recognition is
installed. Without it the app uses a backup method and tries to repair the letters, which does not always work.

## About how this was made
The code and the long-word lists were made with the help of AI. They may contain mistakes, and some
long words and explanations may be inaccurate or artificially constructed. Corrections are welcome.

This is a learning aid, not a medical or diagnostic tool.

## Licence
Code: [GNU GPL v3 or later](LICENSE). The logo was made by the project author.
Word data and third-party software keep their own licences; see [CREDITS.md](CREDITS.md). The Danish dictionary
file and the word frequency data are CC BY-SA 4.0; the code is GPL-3.0-or-later. COR, the Danish word register,
is free to use but asks for credit and must not be used to build a competing dictionary product.

---

## Dansk
Et gratis open source-værktøj til læsning og skrivning for ordblinde, på **dansk og engelsk**.

### Funktioner
- Flydende værktøjslinje: oplæsning, diktering og læsning af tekst fra billeder
- Ordforslag ved siden af teksten eller i et panel, du kan trække rundt
- Offline ordbog med forklaringer på lange ord
- Hjælp til ord der ligner hinanden, og et lyt-og-stav-spil
- Grammatiktjek, indstillinger for læsekomfort og en offline-knap
- Jokertegn i ordforslag: skriv `ha?ing` eller `hu*et` (`*` = vilkårlige bogstaver, `?` eller `#` = ét bogstav)
- Forslagene lærer dine vendinger (kun rigtige ord, kun på din computer), så sandsynlige næste ord kommer først
- PDF-læser med sideknapper: klik på en sætning for at høre den læst derfra, med justerbare pauser ved tegnsætning
- Ord skrives ind i andre programmer uden udklipsholderen (Windows), tekstmarkøren findes med Windows UI Automation,
  og forslagslisten kan fastlåses eller snappes tilbage til markøren
- Tunge dele (talemodel, tekstgenkendelse) indlæses første gang, de bruges, og fejl skrives til en logfil
- Diktering: vælg en større Whisper-model for bedre dansk (Base, Small, Medium, Large turbo) og en valgfri
  blandet tilstand (fra som standard): tal dansk, og behold enkelte engelske ord på engelsk, eller omvendt
- Alt+Z, Alt+X og Alt+C skriver forslag 1, 2 eller 3 (uden mus)
- Dine egne tastaturgenveje: Indstillinger > Andre indstillinger > Tastaturgenveje. Tryk Ændr og derefter de nye taster til tal, læs, stop, pause, ordforslag til/fra, ordforslag 1/2/3 og vis/skjul værktøjslinjen. Fra slår en genvej fra, og "Tilbage til standardgenvejene" nulstiller dem.
- Mini-ordforslag (valgfrit, under Indstillinger): de tre bedste ord i en lille stribe, der følger din skrivning (ved siden af markøren, over eller under linjen, du vælger), med eller uden listen
- Øv mine ord: slet et ord, når du har øvet det nok
- Indstillinger: læsepanelet og notesbogen kan blive ved værktøjslinjen eller flyttes frit (placeringen huskes)
- Smart hjælper (valgfri, slået fra som standard): en lille AI-model, der kun kører på din egen computer, på dansk og engelsk. Den forbedrer rækkefølgen af ordforslag og giver Ret med AI og Omskriv i grammatikvinduet. Hent modellen under Indstillinger (spærret, når Kun offline er slået til), eller læg en .gguf-fil i mappen `llm_models`.
- Forbedr tekst: en knap i grammatikvinduet, der giver en ny formulering, hver gang du trykker, og andre ordvalg, når du trykker Ret grammatik igen (alt sker på din egen computer)
- Notesblokkens faner (Note, Opgaver, Grammatik, Ordbog) kan stå i den rækkefølge, du vil: Indstillinger > Udseende > Rækkefølge af fanerne i notesblokken
- Træk for at flytte rundt: værktøjslinjens knapper og notesblokkens faner kan stå i den rækkefølge, du vil, ved at trække i prikkerne under Indstillinger > Udseende (som lister i Google Keep), og fanerne kan også trækkes i selve notesblokken
- Lyst eller mørkt udseende følger som standard din computer (slå det fra under Indstillinger > Udseende > Tema), og to-fingers rulning virker over hele indstillingsvinduet
- Mini-tilstand kan vise kun logoet (Indstillinger > Tilpasset minitilstand > Vis kun logoet)
- Første start: trinnet "Gør den til din egen" lader dig ændre de vigtigste valg med det samme, med en knap til alle indstillinger

### Smart hjælper (valgfri)
Slå den til under Indstillinger > Notesblok > Smart hjælper. Modelfilen er ikke en del af projektet og har sin egen licens: tjek den på modellens egen side, før du bruger eller deler den. **Tjek licensen på hver model, før du bruger eller deler den** (nogle modeller tillader ikke kommerciel brug eller deling). Word Blind indeholder ikke nogen model, gennemgår dem ikke og tager ikke ansvar for dem. Efter hentningen kører hjælperen helt på din computer. Modellen lukkes efter 10 minutters pause.

### Sådan kører du den (Windows 10 eller 11)
Dobbeltklik på `BUILD EXE.bat`. Programmet ligger derefter i `dist\WordBlind.exe`.

### Privatliv
Slå **Kun offline** til i indstillingerne for at blokere onlinetjenester.
Som standard læser appen med de stemmer, der er installeret i Windows, og intet sendes nogen steder hen.
**Microsofts online stemmer er slået FRA som standard.** Du kan slå dem til under Indstillinger > Andre indstillinger > Privatliv.
De bruger `edge-tts`, en **uofficiel** forbindelse til Microsofts online stemmetjeneste.
Projektet er ikke tilknyttet eller godkendt af Microsoft, og tjenesten kan holde op med at virke.
Slår du dem til, sendes oplæst tekst til Microsoft (på eget ansvar). Grammatiktjek til LanguageTool og ordopslag til Wiktionary eller
dictionaryapi.dev. Onlineoversættelse (MyMemory) er slået fra, indtil du selv slår den til.
Luk ordforslagene eller appen, før du skriver noget hemmeligt. Tilføj **Dansk** under Windows' sprogindstillinger,
så æ, ø og å læses bedre fra billeder. Brug ikke onlinefunktionerne til følsomme oplysninger.

### Om projektet
Koden og listerne med lange ord er lavet med hjælp fra AI og kan indeholde fejl.
Appen er et hjælpemiddel, ikke et medicinsk eller diagnostisk værktøj.
