# Credits and licences

## Dictionaries and word data
| Data | Used for | Licence |
|---|---|---|
| [Open English WordNet](https://github.com/globalwordnet/english-wordnet) 2025+, (c) The Open English WordNet Team, derived from Princeton WordNet | English definitions (`dict_en.txt.gz`) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and the [WordNet licence](licenses/WordNet-license.txt) |
| [DanNet](https://wordnet.dk/dannet), version 2026-10-02, Centre for Language Technology (University of Copenhagen) and the Society for Danish Language and Literature | Danish definitions (`dict_da.txt.gz`) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| [COR.EXT](https://ordregister.dk/doc/COR.EXT.html), Det Centrale Ordregister | Extra Danish word forms, downloaded when building | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| [COR](https://ordregister.dk/) (COR1, based on Retskrivningsordbogen), Det Centrale Ordregister, Dansk Sprognævn | Danish word forms, downloaded when building | No licence name is given. The COR specification says the register is "free, openly accessible and open for any use"; the COR project plan asks that COR is credited and not used to build a competing standalone dictionary product |
| [wordfreq](https://github.com/rspeer/wordfreq) by Robyn Speer; its data sources are listed in that project | Word frequency for suggestions, included in the EXE | Code Apache-2.0, data CC BY-SA 4.0 |

**Changes made:** Open English WordNet and DanNet were converted to a compact text format (words, definitions,
long ones shortened, an example, word forms). Open English WordNet was adapted by way of the
[CloudBytes-Academy English Dictionary](https://github.com/CloudBytes-Academy/English-Dictionary-Open-Source) v2.0.0;
only its Open English WordNet rows are included.
The converted Danish file `dict_da.txt.gz` is shared under CC BY-SA 4.0.

Citation: McCrae, Rademaker, Bond, Rudnicka and Fellbaum (2019). *English WordNet 2019: An Open-Source WordNet for English.*

Online lookups may show text from [Wiktionary](https://www.wiktionary.org/) (CC BY-SA), some of it via
[dictionaryapi.dev](https://dictionaryapi.dev/).

`long_words_da.txt` and `long_words_en.txt` were made with AI help and are shared with this project.

## Software
These are installed when building and keep their own licences. The build copies the licence text of every bundled
library into the folder `third_party_licenses` inside the program (see `collect_licenses.py`).

| Package | Licence |
|---|---|
| [edge-tts](https://github.com/rany2/edge-tts) | LGPL-3.0 (some files MIT) |
| faster-whisper, and the Whisper "base" model it downloads | MIT |
| rapidocr-onnxruntime | Apache-2.0 |
| pyphen | GPL-2.0+ / LGPL-2.1+ / MPL-1.1 |
| keyboard | MIT |
| pyperclip, soundfile, numpy | BSD |
| [pypdf](https://github.com/py-pdf/pypdf) (PDF reading) | BSD-3-Clause |
| [llama-cpp-python](https://github.com/abetlen/llama-cpp-python) / llama.cpp (optional smart helper) | MIT |
| [uiautomation](https://github.com/yinkaisheng/Python-UIAutomation-for-Windows) (Windows only), with comtypes | Apache-2.0 (comtypes: MIT) |
| sounddevice | MIT |
| Pillow | MIT-CMU (HPND) |
| PyInstaller (build tool) | GPL-2.0+ with an exception for built programs |
| Python and Tcl/Tk | PSF licence and Tcl/Tk licence |

Those packages bring further libraries of their own, which keep their licences.
The optional smart helper needs a model file (.gguf) that is not part of this project and keeps its own licence: check it on the model's own page before you use or share it.

## Online services
Microsoft's online voices (through the unofficial `edge-tts` connection), [LanguageTool](https://languagetool.org),
MyMemory, Wiktionary and dictionaryapi.dev. This project is not affiliated with any of them.
Product names belong to their owners.
