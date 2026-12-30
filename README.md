# 🎵 WCMM: Who changed my mix?

**Blockchain + AI do audytu wersji utworów** · Polski | [English](README.en.md)

![Next.js](https://img.shields.io/badge/Next.js-black?style=flat&logo=next.js)
![NestJS](https://img.shields.io/badge/NestJS-E0234E?style=flat&logo=nestjs&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?style=flat&logo=pytorch&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?style=flat&logo=redis&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-336791?style=flat&logo=postgresql&logoColor=white)
![Solidity](https://img.shields.io/badge/Solidity-363636?style=flat&logo=solidity&logoColor=white)

System sprawdzający, czy plik audio jest zarejestrowanym oryginałem, czy zmienioną kopią. Oryginalne utwory dostają odcisk cyfrowy, który jest rejestrowany w blockchainie; przesłane pliki są porównywane z tym rejestrem i analizowane przez sieć neuronową, która szuka zmian takich jak przyspieszenie lub zwolnienie (time-stretching) i zmiana wysokości dźwięku (pitch-shifting).

Projekt powstał w ramach Zespołowego Projektu Badawczego na Politechnice Gdańskiej. To **proof of concept**: wszystko działa lokalnie, blockchain jest lokalnym łańcuchem testowym, a backend w NestJS zostanie później zastąpiony backendem w C#.

---

## Spis treści

- [Jak to działa](#jak-to-działa)
- [Technologie](#technologie)
- [Struktura projektu](#struktura-projektu)
- [Wymagania](#wymagania)
- [Szybki start](#szybki-start)
- [Części systemu](#części-systemu)
- [Opis API](#opis-api)
- [Konfiguracja](#konfiguracja)
- [Testy i sprawdzenia](#testy-i-sprawdzenia)
- [Znane ograniczenia](#znane-ograniczenia)
- [Dalsza dokumentacja](#dalsza-dokumentacja)
- [Zespół](#zespół)

---

## Jak to działa

Każdy przesłany plik przechodzi jednocześnie dwie ścieżki.

1. **Ścieżka blockchain (szybka).** API liczy skrót SHA-256 pliku i szuka go wśród zarejestrowanych oryginałów. Tabela `songs` w PostgreSQL jest szybkim indeksem łańcucha; gdy według niej utwór jest zarejestrowany, API potwierdza to bezpłatnym odczytem ze smart kontraktu `AudioRegistry`. Wynik wraca razem z odpowiedzią na przesłanie pliku.
2. **Ścieżka AI (wolna).** API wstawia zadanie do kolejki Redis. Worker w Pythonie zamienia dźwięk na spektrogram Mel, przepuszcza go przez sieć CNN i odsyła wynik do API przez webhook, także wtedy, gdy analiza się nie powiedzie.

**Wersje** zapisują historię utworu: jego ślady (stems), szkice, miksy i mastery.

1. API zapisuje plik i jego standardową kopię (WAV, 44,1 kHz, 24 bity) w magazynie poza łańcuchem, razem z plikiem JSON opisującym wersję: typ, autor, czas, co się zmieniło, źródło i wersje nadrzędne.
2. Portfel autora w przeglądarce podpisuje skrót pliku, skróty wersji nadrzędnych i skrót opisu. Przeglądarka najpierw sama liczy skróty, więc nikt nie podpisze przez pomyłkę czegoś innego. Podpis jest bezpłatny.
3. Backend wysyła podpisane wersje do kontraktu i płaci za transakcję. Kontrakt sprawdza podpis, więc backend nie może wymyślić autora.
4. Kontrola integralności mówi, którą zarejestrowaną wersją jest plik, kto i kiedy ją podpisał, jakie ma miejsce w historii czy zapisane pliki są nienaruszone i czy teksty w bazie danych są nadal takie, jakie podpisano. Jeśli w pliku zmieniły się tylko tagi, zgłasza ten sam dźwięk w innym pliku.
**Porównania** mówią, co się zmieniło między dwiema wersjami albo między wersją a plikiem, który nie jest zarejestrowany.

1. API przekazuje oba nagrania workerowi AI. Worker dopasowuje je w czasie, rozdziela instrumenty, mierzy każdą grupę i nazywa zmiany. Raport jest wtedy gotowy, razem z tekstem ze stałych zdań.
2. Jeśli działa [Ollama](https://ollama.com), API prosi mały model językowy o ułożenie tekstu. Worker porównuje każde zdanie z raportem i zastępuje te, które się nie zgadzają. Gdy Ollama nie odpowiada, zostają stałe zdania.
3. Jeśli zmieniło się coś, czego program nie umie nazwać, pisze: „Something was changed, but the program cannot say what”.

Utwór o długości 3:39 zajął 16 s z kartą graficzną (RTX 4060) i 58 s bez niej.

**Rejestracja oryginału** zapisuje jego skrót w łańcuchu. Zapis w łańcuchu trwa kilka bloków, więc API nigdy na niego nie czeka: utwór zapisuje się jako `PENDING`, a zadanie w tle co kilka sekund wysyła wszystkie oczekujące utwory w jednej transakcji `registerBatch` i oznacza je jako `CONFIRMED`, gdy nad nią pojawi się wystarczająco dużo bloków.

**Panel (dashboard)** pokazuje stan łańcucha, podsumowania, oba formularze i najnowsze wyniki, a sam się odświeża, dopóki coś jest w toku.

```text
 Przeglądarka (panel :3001)
        │ HTTP
        ▼
 NestJS API (:3000) ──── PostgreSQL (songs, audio_metadata, tracks, versions, comparisons)
   │        │   ▲
   │        │   └── webhook z wynikiem AI
   │        ▼
   │     kolejka Redis ──► worker AI w Pythonie (:8000)
   │
   ├── HTTP ──► Ollama (:11434), opcjonalnie, opisuje porównania
   │
   ├── S3 ──► SeaweedFS (:8333) z plikami wersji
   │
   └── JSON-RPC ──► węzeł Hardhat (:8545) z kontraktem AudioRegistry
```

---

## Technologie

- **Frontend:** Next.js 16 (React 19), TypeScript, Tailwind CSS 4, TanStack Query, Vitest
- **Backend API:** NestJS 11, TypeScript, TypeORM, Bull, ethers 6, Jest
- **Worker AI:** Python 3.14, FastAPI, PyTorch, torchaudio, librosa, pytest, ruff
- **Baza danych i kolejka:** PostgreSQL 15, Redis 7
- **Magazyn poza łańcuchem:** SeaweedFS (zgodny z S3), FFmpeg do standardowych kopii
- **Blockchain:** Solidity 0.8.28, Hardhat 3, mocha i chai
- **Infrastruktura:** Docker Compose

---

## Struktura projektu

```text
/
├── API/
│   ├── docker-compose.yml   # PostgreSQL, Redis, magazyn plików, lokalny łańcuch i zadanie wdrażające kontrakt
│   └── main-api/            # NestJS API: pliki, utwory, wersje, porównania, weryfikacje, blockchain, webhooki
├── AI/
│   └── ai-worker/           # Worker FastAPI: odbiór z kolejki, model, skrypty treningowe
├── BLOCKCHAIN/              # Projekt Hardhat: kontrakt AudioRegistry, testy, skrypt wdrożenia
├── FRONTEND/
│   └── frontend/            # Panel w Next.js (src/app, src/api, src/components, src/lib)
├── docs/
│   ├── blockchain.pdf       # Jak działa część blockchain, z objaśnieniem kodu
│   ├── system-guide.pdf     # Jak działa cały system i dlaczego tak, dla początkujących (po angielsku)
│   ├── model-guide.pdf      # To samo dla modelu audio
│   ├── design-b-verdict-first.png  # Projekt panelu
│   └── CHANGES.md           # Wszystkie zmiany z 20–29 listopada 2026 (po angielsku)
├── docker-compose.yml       # Cały projekt jednym poleceniem (dołącza API/docker-compose.yml)
└── CLAUDE.md                # Zasady projektu dotyczące kodu, API, testów i commitów
```

---

## Wymagania

- **Node.js 22.13 lub nowszy** (projekt rozwijany na Node 24). Hardhat 3 nie uruchomi się na starszej wersji.
- **Python 3.14** dla workera AI.
- **Docker Desktop**: wystarczy sam, żeby uruchomić cały projekt. Node.js i Python są potrzebne tylko do uruchamiania lub rozwijania części w konsolach.
- **FFmpeg** w `PATH`, dla API (standardowe kopie wersji, inne miejsce podaje `FFMPEG_PATH`) i do treningu (`prepare_musdb.py`). Obraz Dockera z API ma własny. Sam worker dekoduje dźwięk biblioteką `soundfile`, więc przesyłane pliki muszą być w obsługiwanym przez nią formacie, np. WAV, FLAC lub MP3.
- **Portfel w przeglądarce**, np. MetaMask, tylko do podpisywania wersji.
- **Wytrenowane wagi modelu** w `AI/ai-worker/weights/v3/mixauditor-v3.pt` (oraz `weights/v2/mixauditor-v2.pt` lub `weights/v1/mixauditor.pt` dla starszych modeli). Plików wag nie ma w Git. Pobierz [mixauditor-v3.pt](https://github.com/ArseniMokhau/Who-Changed-My-Mix/releases/download/v1.0-submission/mixauditor-v3.pt) z [wydania](https://github.com/ArseniMokhau/Who-Changed-My-Mix/releases/tag/v1.0-submission) i umieść go w tym folderze albo wytrenuj modele samodzielnie (zob. [Worker AI](#worker-ai)). SHA-256 pliku v3 to `28926464ad3ce93542f6b84b5d0d6f8de78bf9abfdaa8b79353c4d5df260d47a`. Bez nich każda analiza kończy się stanem `failed` z podaną przyczyną.

---

## Szybki start

### Wszystko jednym poleceniem (Docker)

```bash
docker compose up -d --build
```

Uruchom je w katalogu głównym repozytorium. Buduje i uruchamia PostgreSQL, Redis, magazyn plików, lokalny łańcuch (i wdraża kontrakt), API, workera AI i panel. Pierwsze budowanie trwa kilka minut, głównie przez PyTorch i model, który rozdziela instrumenty.

`--build` jest potrzebne przy pierwszym uruchomieniu i po zmianie kodu. W innych przypadkach wystarczy `docker compose up -d`. Z `--build` Docker podmienia kontener łańcucha nawet wtedy, gdy nic się nie zmieniło, i łańcuch zaczyna od zera.

Model językowy nie jest częścią tego zestawu. Zainstaluj na komputerze [Ollamę](https://ollama.com), wykonaj raz `ollama pull qwen3.5:4b` (3,3 GB) i zostaw Ollamę włączoną. Bez niej wszystko działa, ale porównania zachowują stałe zdania.

- Panel: http://localhost:3001
- API: http://localhost:3000
- Łańcuch: http://localhost:8545

Worker korzysta z wytrenowanych wag z `AI/ai-worker/weights/` na Twoim komputerze; bez nich każda analiza kończy się stanem `failed`. `docker compose logs -f api ai-worker` pokazuje, co się dzieje, a `docker compose down` zatrzymuje wszystko (łańcuch zostaje wyczyszczony; baza danych zostaje do `docker compose down -v`).

Główny `docker-compose.yml` dołącza `API/docker-compose.yml`, więc używaj jednego albo drugiego: oba publikują te same porty. Zatrzymaj jeden, zanim uruchomisz drugi.

### Części w konsolach (do pracy nad kodem)

Każdy blok uruchom w osobnym terminalu, z katalogu głównego repozytorium.

```bash
# 1. PostgreSQL, Redis, magazyn plików, lokalny łańcuch i wdrożenie kontraktu
cd API
docker compose up -d postgres redis storage blockchain blockchain-deploy
```

```bash
# 2. API pod adresem http://localhost:3000
cd API/main-api
npm install
npm run start:dev
```

```bash
# 3. Worker AI pod adresem http://localhost:8000
cd AI/ai-worker
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --port 8000
```

```bash
# 4. Panel pod adresem http://localhost:3001
cd FRONTEND/frontend
npm install
npm run dev
```

Otwórz http://localhost:3001. Znacznik w prawym górnym rogu powinien pokazywać **Chain online**. Zarejestruj plik w zakładce *Register an original*; sekcja *Your latest registration* pokaże, jak po około 20–30 sekundach dochodzi do stanu `Confirmed`. Upuszczenie tego samego pliku w zakładce *Verify a file* pokaże wtedy **Registered original**, a chwilę później wynik AI.

Aby od razu wypełnić rejestr wieloma utworami:

```bash
cd API/main-api
npm run register:folder -- "ścieżka/do/folderu" "Opcjonalny wykonawca"
```

---

## Części systemu

### Blockchain

`BLOCKCHAIN/` to projekt Hardhat 3 z jednym kontraktem, `AudioRegistry`. Dla wersji (`registerVersions`) zapisuje skrót pliku, wersje nadrzędne, skrót opisu, autora i czas, po sprawdzeniu podpisu autora. Dla każdego skrótu SHA-256 zapisuje, kiedy i z którego konta został zarejestrowany. Rejestrować może tylko portfel backendu (tzw. *registrar*); odczyt jest bezpłatny dla każdego. `registerBatch` pomija skróty już zarejestrowane, więc partię można bezpiecznie wysłać ponownie po przekroczeniu czasu.

Lokalny łańcuch celowo tworzy **jeden blok co 12 sekund**, jak Ethereum, żeby projekt z powolnymi zapisami był sprawdzany na co dzień. `BLOCK_TIME=0` włącza natychmiastowe kopanie bloków.

```bash
# Konsola zamiast Dockera
cd BLOCKCHAIN
npm install
npm run node                # terminal 1: łańcuch pod http://127.0.0.1:8545 (chain id 31337)
npm run deploy:localhost    # terminal 2: zapisuje deployments/localhost.json
```

Krok wdrożenia zapisuje `BLOCKCHAIN/deployments/localhost.json` (adres, chain id, ABI); API czyta ten plik i zauważa nowe wdrożenie bez restartu. Łańcuch istnieje tylko w pamięci: restart usuwa wszystkie bloki, a `docker compose up -d` ponownie uruchamia zadanie wdrażające. Zadanie zostawia kontrakt, jeśli nadal jest w łańcuchu, więc zarejestrowane wcześniej utwory i wersje pozostają ważne. Więcej w [BLOCKCHAIN/README.md](BLOCKCHAIN/README.md) i [docs/blockchain.pdf](docs/blockchain.pdf).

### API

`API/main-api/` to aplikacja NestJS na porcie 3000 (zmiana przez `PORT`).

- moduł `songs`: rejestracja oryginałów, zadanie w tle przenoszące je do łańcucha i lista utworów.
- moduł `versions`: utwory i ich wersje, sprawdzanie podpisu, zadanie w tle dla wersji i kontrola integralności.
- moduł `comparisons`: rozpoczyna porównania, przyjmuje wyniki workera i pyta model językowy.
- moduł `storage`: jedyny kod, który łączy się z magazynem plików.
- moduł `audio`: przesyłanie plików, weryfikacje, kolejka dla workera AI i webhook z jego wynikami.
- moduł `blockchain`: jedyny kod rozmawiający z łańcuchem, przez ethers.

TypeORM sam tworzy i aktualizuje tabele (`synchronize: true`, tylko w trybie deweloperskim). Ustawienia połączenia z bazą i z Redis pochodzą ze zmiennych środowiskowych (zob. [Konfiguracja](#konfiguracja)); wartości domyślne pasują do `API/docker-compose.yml`.

### Wiersz poleceń

To samo bez panelu, z katalogu `API/main-api` przy działającym API. `--json` wypisuje surową odpowiedź.

```bash
npm run wcmm -- tracks
npm run wcmm -- history <id utworu>
npm run wcmm -- check ścieżka/do/pliku.wav
npm run wcmm -- compare <id wersji> <id wersji albo ścieżka/do/pliku.wav>
npm run wcmm -- register ścieżka/do/miksu.wav --track "Mój utwór" --type mix --author Anna --change mix --parent <id wersji>
```

`register` podpisuje kluczem z `WCMM_PRIVATE_KEY`. Użyj tam klucza testowego, nigdy takiego, na którym są pieniądze.

### Worker AI

`AI/ai-worker/` to aplikacja FastAPI, która pobiera zadania z kolejki Redis `bull:audio-analysis`, analizuje plik i wysyła wynik na `POST /audio/webhook/ai-result`.

Model (`model.py`, wersja v3) słucha 3-sekundowych fragmentów i dla każdej zmiany daje osobną odpowiedź tak/nie: `time_stretch`, `pitch_shift` i `resample` (zwykła zmiana prędkości, razem z wysokością dźwięku). Każdy fragment widzi jako dwa spektrogramy i obraz przygotowany pod wysokość dźwięku. Pogłos, silne echo, korekcja (EQ), kompresja i MP3 są losowo dodawane do fragmentów treningowych, żeby model nauczył się je ignorować. Każda odpowiedź jest uśredniana z maksymalnie 20 fragmentów; powyżej 0,5 zmiana uznawana jest za wykrytą, więc jeden plik może mieć ich kilka. `label` to najbardziej prawdopodobna zmiana, a wskaźnik to jej średnie prawdopodobieństwo. Model często myli te trzy zmiany, dlatego panel pisze „speed or pitch probably changed”, a rodzaj zmiany podaje tylko jako najbliższe dopasowanie. Starsze modele v2 (bez obrazu wysokości dźwięku) i v1 (jedna klasa na fragment, tylko time-stretching i pitch-shifting) są nadal dostępne przez `MODEL_VERSION=v2` lub `v1`. Wyniki, metody i ograniczenia są w [EXPERIMENTS.md](AI/ai-worker/EXPERIMENTS.md) (po angielsku), a [docs/model-guide.pdf](docs/model-guide.pdf) wyjaśnia model i jego kod osobom początkującym (po angielsku).

`compare.py` porównuje podejrzany plik z oryginałem i szacuje zmianę tempa, wysokości dźwięku, głośności, korekcji (EQ) i dynamiki oraz wskazuje fragmenty, które się różnią: `python compare.py original.wav suspect.wav`. Korzysta z niego `report.py`, więc wyniki widać w panelu.

`report.py` idzie dalej i nazywa to, co zrobiono między dwiema wersjami: `python report.py original.wav suspect.wav`. Dzieli oba pliki na perkusję, bas, wokal i resztę, porównuje każdą część i zwraca JSON z każdą zmianą (rodzaj, ścieżka, wielkość, pewność), miejscami, które się różnią, i wszystkimi pomiarami. Z `--no-stems` działa dużo szybciej, ale nie wskaże ścieżki. Przy pierwszym użyciu pobiera model do separacji (Hybrid Demucs, 320 MB). `python find_stem.py mix.wav drums.wav` sprawdza, czy ścieżka naprawdę jest w miksie. Metody i wyniki: [EXPERIMENTS.md, rozdział 15](AI/ai-worker/EXPERIMENTS.md#15-naming-the-changes-between-two-versions) (po angielsku).

`describe.py` zamienia taki raport na zdania: `python report.py a.wav b.wav > report.json`, potem `python describe.py report.json`. Układa je mały model językowy na własnym komputerze, a skrypt porównuje każde zdanie z raportem. Zdanie, które nie przejdzie kontroli, zostaje zastąpione stałym. Potrzebna jest [Ollama](https://ollama.com) i jednorazowo `ollama pull qwen3.5:4b` (3,3 GB). Bez Ollamy albo z `--no-llm` cały tekst składa się ze stałych zdań. Metody i wyniki: [rozdział 16](AI/ai-worker/EXPERIMENTS.md#16-a-text-from-a-language-model-checked-against-the-report) (po angielsku).

Porównaliśmy też inne podejścia na tych samych 440 parach plików. Mały wyuczony model, którego używa program, podał dokładnie właściwą listę zmian w 82,5% par (81,8%, odkąd ma drugi zestaw reguł dla wielu zmian naraz), ręcznie napisane reguły w 68,6%, a sam model językowy w 65,7%. Wykrywanie anomalii zauważa 99% zmian, ale oznacza też 19% nieszkodliwych kopii, np. plików MP3. Szczegóły: [rozdział 17](AI/ai-worker/EXPERIMENTS.md#17-which-approach-is-best) (po angielsku). Ostatni test na 25 zachowanych utworach, pary z wieloma zmianami i koszty opisuje [rozdział 18](AI/ai-worker/EXPERIMENTS.md#18-last-test-several-changes-new-songs-and-costs).

Razem z wynikiem worker wysyła każdy przeanalizowany fragment (`index`, `startSec`, `endSec` i prawdopodobieństwo każdej klasy) oraz `modelVersion` (nazwę pliku wag i czas jego zapisu). Logika podsumowania jest w `analysis_result.py`.

Gdy analiza się nie powiedzie (brak wag, plik, którego nie da się zdekodować), worker i tak to zgłasza, a przesłany plik kończy ze stanem `failed` i przyczyną, zamiast czekać w nieskończoność.

Trening modelu:

```bash
cd AI/ai-worker
pip install -r requirements-train.txt
# najpierw ustaw MIXAUDITOR_DATA na ścieżka/do/data
python prepare_musdb.py ścieżka/do/musdb18 ścieżka/do/data/sources   # dekoduje MUSDB18 do WAV 44,1 kHz (wymaga FFmpeg)
python make_pool.py ścieżka/do/data/sources ścieżka/do/data/pools-v3 --echoes ścieżka/do/echoes   # przygotowuje zmienione fragmenty do treningu
python -m experiments.unseen_clips unseen                      # fragmenty walidacyjne z narzędzia, którego nie ma w treningu
python -m experiments.unseen_clips whole                       # fragmenty walidacyjne przesunięte o całe półtony
python -m experiments.lab v3 --seed 0                          # trening
python -m experiments.lab v3 --seed 0 --export
cp weights/v3/worker_seed0.pt weights/v3/mixauditor-v3.pt      # plik, który wczytuje worker
python make_examples.py ścieżka/do/data/sources/test examples  # opcjonalnie: przykładowe zmienione fragmenty do testów
```

Dane treningowe to MUSDB18, używany wyłącznie w celach edukacyjnych: Z. Rafii, A. Liutkus, F.-R. Stöter, S. I. Mimilakis, R. Bittner, *The MUSDB18 corpus for music separation*, 2017, [doi:10.5281/zenodo.1117372](https://doi.org/10.5281/zenodo.1117372). W Git nie ma ani nagrań, ani wag. Wytrenowane wagi udostępniamy na licencji [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), wyłącznie do użytku edukacyjnego i niekomercyjnego.

### Frontend

`FRONTEND/frontend/` to panel w Next.js na porcie 3001, zbudowany według projektu B, „Verdict First” ([docs/design-b-verdict-first.png](docs/design-b-verdict-first.png)):

- **Strona Versions** (`/versions`): wybór utworu, dodanie wersji i podpis portfelem, historia jako oś czasu z autorami, porównanie dwóch wersji albo wersji z plikiem.
- **Strona porównania** (`/comparisons/:id`): oba pliki, tekst i jego pochodzenie, deklaracja autora obok pomiaru, znalezione zmiany z pewnością, pasek z miejscami, które się różnią, i pomiary.
- **Check a file** (`/check`): którą zarejestrowaną wersją jest plik, kto ją podpisał i czy wszystko jest nienaruszone. Plik spoza rejestru można porównać z wersją albo oddać detektorowi.
- **Nagłówek:** odnośniki do *Recent checks*, *Registry*, *Versions* i *Check a file* oraz stan łańcucha („Chain online · block N”).
- **Sekcja główna:** przełącznik między *Verify a file* (pole do przeciągnięcia pliku WAV, FLAC lub MP3) a *Register an original* (plik, tytuł, opcjonalnie wykonawca).
- **Karta wyniku:** jedno proste zdanie odpowiadające na oba pytania (np. „Not a registered original, and its speed or pitch was probably changed.”), cztery kafelki kroków (skrót pliku → rejestr → model → werdykt z wynikiem względem progu 0,50), wykres z jednym słupkiem na każdy 3-sekundowy fragment, informacja, jakie zmiany rozpoznaje model, wyjaśnienia problemów z łańcuchem, błędów AI i limitu 2 minut oraz rozwijany dowód z łańcucha (on-chain proof).
- **Podsumowania:** oryginały w łańcuchu, utwory w drodze do łańcucha, sprawdzone pliki, pliki wyglądające na zmienione.
- **Recent checks:** kliknięcie otwiera sprawdzenie w karcie wyniku.
- **Your latest registration:** rejestracja z tej przeglądarki jako lista kroków (Saved → Submitted → Confirming n of N → Confirmed) albo zwarta lista, gdy w drodze jest kilka rejestracji.

Kolor nigdy nie występuje sam: każdy stan ma też ikonę i tekst. Niebieski oznacza oryginał lub rejestrację, pomarańczowy zmianę, a czerwony tylko błędy. Kontrast tekstu wynosi co najmniej 4,5:1, a elementy dotykowe mają co najmniej 44 px. Panel odświeża się często, gdy coś jest w toku, i rzadko w pozostałych przypadkach, działa od szerokości 360 px i dopasowuje się do jasnego lub ciemnego motywu systemu.

---

## Opis API

| Endpoint | Działanie |
|---|---|
| `POST /api/songs` (multipart: `file`, `title`, opcjonalnie `artist`) | Rejestruje oryginał. Zapisany jako `PENDING`; 201 z `Location` albo 200 z istniejącym utworem, jeśli ten sam plik był już zarejestrowany. |
| `GET /api/songs` | Najnowsze utwory (`?limit`, domyślnie 50, maks. 200) i `counts`, czyli liczba utworów w każdym stanie. |
| `GET /api/songs/:id` | Jeden utwór: `PENDING` → `SUBMITTED` (transakcja wysłana) → `CONFIRMED` albo `FAILED` po ostatniej próbie. `blockNumber` jest ustawiany zaraz po wykopaniu partii; `confirmations` (bieżący blok − `blockNumber` + 1) rośnie do `requiredConfirmations`. Potwierdzone utwory mają też `registeredAt` i `registrant`. |
| `POST /api/verifications` (multipart: `file`) | Sprawdza plik w łańcuchu i zleca analizę AI. 201 z `Location`. |
| `GET /api/verifications` | Najnowsze weryfikacje (`?limit`, domyślnie 20, maks. 100) z licznikami `total` i `manipulated`. |
| `GET /api/verifications/:id` | Jedna weryfikacja: `blockchain.match`, dopasowany utwór, `updatedAt` oraz `ai` ze `status` (`PENDING`, `COMPLETED` albo `FAILED` z `error`), `score`, `isManipulated`, `label`, `segments` i `modelVersion`. Dla pliku `REGISTERED` także `blockchain.proof`: `blockNumber`, `confirmations`, `txHash`, `registrar`, `registeredAt`. Dopóki AI pracuje, odpowiedź ma nagłówek `Retry-After: 2`. |
| `POST /api/tracks` (JSON: `title`, opcjonalnie `artist`), `GET /api/tracks` | Tworzy utwór (201 z `Location`), zwraca najnowsze (`?limit`, domyślnie 50, maks. 200). |
| `GET /api/tracks/:id` | Utwór z całą historią: każda wersja ma `generation`, `parentIds`, `childIds` i `isLatest`. |
| `POST /api/tracks/:id/versions` (multipart: `file`, `artifactType`, `changeType`, `authorName`, `authorAddress`, opcjonalnie `source`, `description`, powtarzane `parentIds`) | Przesyła wersję. 201 z `Location`, stan `AWAITING_SIGNATURE` i `signatureRequest` dla portfela (EIP-712). |
| `PUT /api/versions/:id/signature` (JSON: `signature`) | Przyjmuje tylko podpis autora. Potem wersja przechodzi `PENDING` → `SUBMITTED` → `CONFIRMED`, jak utwór. Ponowne wysłanie dla wersji `FAILED` zaczyna od nowa. |
| `GET /api/versions/:id`, `GET /api/versions/:id/metadata` | Jedna wersja oraz jej opis bajt po bajcie: jego SHA-256 to `metadataHash`. |
| `POST /api/integrity-checks` (multipart: `file`) | Którą zarejestrowaną wersją jest ten plik? `match` to `EXACT_FILE`, `SAME_AUDIO` albo `NONE`; każde dopasowanie ma wersję, utwór, miejsce w historii, `chain` (wartości poniżej), stan zapisanych plików oraz `record`: `VALID`, `CHANGED`, gdy baza danych nie zawiera już tego, co podpisano (`changedFields` wymienia pola), albo `UNAVAILABLE`. Nic nie jest zapisywane, więc odpowiedź to 200. |
| `POST /api/comparisons` (multipart albo JSON: `originalId` oraz `suspectId` lub `file`) | Porównuje wersję z inną wersją tego samego utworu albo z plikiem. 201 z `Location` albo 200, gdy takie porównanie już istnieje. |
| `GET /api/comparisons`, `GET /api/comparisons/:id` | Najnowsze porównania (`?limit`, domyślnie 20, maks. 100) albo jedno: `status` (`PENDING`, `COMPLETED`, `FAILED`), `report`, `text` i `textStatus`: `WRITING`, gdy trwa pytanie do modelu językowego, `CHECKED`, gdy jego zdania przeszły kontrolę, w innym razie `FIXED`. |
| `PUT /api/comparisons/:id/result`, `PUT /api/comparisons/:id/text` | Używane przez workera AI. |
| `GET /api/blockchain` | Czy łańcuch odpowiada, bieżący blok i czy kontrakt jest wdrożony. Zawsze 200. |
| `GET /api/worker` | Czy worker AI działa (`alive`), jego ostatni znak życia, wersja modelu i liczba czekających zadań. Zawsze 200. |
| `POST /audio/verify`, `GET /audio/status/:id` | Starsze ścieżki weryfikacji, działają tak samo jak `/api/verifications`. |
| `POST /audio/webhook/ai-result` | Używany przez workera AI: `completed` z `score`, `isManipulated`, `label`, `segments` (maks. 20) i `modelVersion` albo `failed` z `error`. Treść jest sprawdzana; odpowiedź 400 wymienia każdy problem. |

Wartości `blockchain.match`:

| Wartość | Znaczenie |
|---|---|
| `REGISTERED` | Dokładnie ten plik jest zarejestrowany i łańcuch to potwierdza. |
| `PENDING` | Plik jest zarejestrowany, ale jeszcze nie trafił do łańcucha. |
| `NOT_REGISTERED` | Żaden zarejestrowany oryginał nie jest dokładnie tym plikiem. |
| `CHAIN_MISMATCH` | Według bazy plik jest zarejestrowany, ale łańcuch go nie zna (zwykle łańcuch został wyczyszczony). |
| `CHAIN_UNAVAILABLE` | Nie udało się połączyć z łańcuchem, żeby to potwierdzić. |

Błędy są w formacie JSON z polami `statusCode` i `message`. Niepoprawne dane dają 400, nieznany identyfikator 404, a 503 oznacza brak magazynu plików, FFmpeg albo kontraktu.

`artifactType` to `stem`, `mix`, `master` albo `draft`. `changeType` to `initial` dla wersji bez wersji nadrzędnych, a w innych przypadkach `edit`, `mix`, `master`, `metadata` (tylko tagi, API sprawdza, czy dźwięk jest ten sam) albo `other`.

---

## Konfiguracja

Przy pracy lokalnej wszystkie ustawienia są opcjonalne.

| Zmienna | Używa jej | Domyślnie | Znaczenie |
|---|---|---|---|
| `PORT` | API | `3000` | Port API. |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | API | `localhost`, `5432`, `admin`, `password`, `whocangedmymix` | Połączenie z PostgreSQL. |
| `REDIS_HOST`, `REDIS_PORT` | API, worker AI | `localhost`, `6379` | Połączenie z Redis. |
| `API_URL` | worker AI | `http://localhost:3000` | Adres, na który worker wysyła wyniki. |
| `MODEL_VERSION` | worker AI | `v3` | Używany model: `v1`, `v2` albo `v3`. |
| `LLM_ENABLED` | API | `true` | `false` zostawia stałe zdania i nigdy nie pyta modelu językowego. |
| `LLM_URL` | API, `describe.py` | `http://127.0.0.1:11434` | Adres Ollamy. W Docker Compose to Ollama na Twoim komputerze. |
| `LLM_MODEL` | API, `describe.py` | `qwen3.5:4b` | Model językowy, który opisuje raport. |
| `LLM_TIMEOUT_SEC` | API, `describe.py` | `180`, `120` | Najdłuższe oczekiwanie na odpowiedź. Pierwsza ładuje też model. |
| `COMPARE_STEMS` | worker AI | `true` | `false` porównuje bez rozdzielania instrumentów: dużo szybciej na słabym komputerze, ale bez nazwania zmienionej ścieżki i bez wykrywania nieznanych zmian. |
| `API_URL`, `WCMM_PRIVATE_KEY` | narzędzie wiersza poleceń | `http://localhost:3000`, brak | Adres API i klucz, który podpisuje rejestrowane wersje. |
| `BLOCKCHAIN_RPC_URL` | API | `http://127.0.0.1:8545` | Węzeł łańcucha. |
| `BLOCKCHAIN_DEPLOYMENT_FILE` | API | `../../BLOCKCHAIN/deployments/localhost.json` | Plik wdrożenia, względem `API/main-api`. Wczytywany ponownie po zmianie. |
| `BLOCKCHAIN_PRIVATE_KEY` | API | konto testowe Hardhat #0, tylko chain 31337 | Portfel rejestrujący. Wymagany w każdym innym łańcuchu. |
| `BLOCKCHAIN_CONFIRMATIONS` | API | `2` | Liczba bloków potrzebnych do stanu `CONFIRMED`. |
| `BLOCKCHAIN_BATCH_INTERVAL_MS` | API | `5000` | Jak często wysyłane są oczekujące utwory. |
| `BLOCKCHAIN_BATCH_SIZE` | API | `100` | Maksymalna liczba utworów w jednej transakcji. |
| `BLOCKCHAIN_SUBMIT_TIMEOUT_MS` | API | `120000` | Transakcja niewykopana w tym czasie jest wysyłana ponownie. |
| `BLOCKCHAIN_MAX_ATTEMPTS` | API | `3` | Liczba prób, po której utwór ma stan `FAILED`. |
| `BLOCKCHAIN_READ_TIMEOUT_MS` | API | `3000` | Limit czasu odczytów z łańcucha. |
| `STORAGE_ENDPOINT`, `STORAGE_REGION`, `STORAGE_BUCKET` | API | `http://127.0.0.1:8333`, `us-east-1`, `versions` | Magazyn zgodny z S3. Kontener (bucket) powstaje w razie potrzeby. |
| `STORAGE_ACCESS_KEY`, `STORAGE_SECRET_KEY` | API, magazyn | `wcmm`, `wcmm-local-secret` | Dane logowania do magazynu, tylko do użytku lokalnego. |
| `STORAGE_TIMEOUT_MS` | API | `10000` | Limit czasu dla magazynu. |
| `FFMPEG_PATH`, `FFMPEG_TIMEOUT_MS` | API | `ffmpeg`, `60000` | Program do standardowych kopii i jego limit czasu. |
| `BLOCK_TIME` | łańcuch | `12` | Sekundy między blokami. `0` oznacza natychmiastowe kopanie. |
| `RPC_URL` | skrypt wdrożenia | `http://127.0.0.1:8545` | Węzeł, z którym łączy się skrypt wdrożenia. |
| `REGISTRAR_ADDRESS` | skrypt wdrożenia | wdrażający (konto #0) | Konto, które może rejestrować skróty. |
| `NEXT_PUBLIC_API_URL` | panel | `http://localhost:3000` | Adres API. Ustalany w czasie budowania. |
| `NEXT_PUBLIC_CHAIN_RPC_URL` | panel | `http://localhost:8545` | Adres łańcucha podawany portfelowi, który go nie zna. Ustalany w czasie budowania. |

---

## Testy i sprawdzenia

| Część | Polecenia | Co jest uruchamiane |
|---|---|---|
| Blockchain | `cd BLOCKCHAIN` · `npm test` · `npm run typecheck` | 21 testów kontraktu |
| API | `cd API/main-api` · `npx jest` · `npm run build` | 138 testów jednostkowych. Testy standardowej kopii wymagają FFmpeg. |
| Worker AI | `cd AI/ai-worker` · `pip install -r requirements-dev.txt` · `pip install -r requirements-train.txt` · `python -m pytest` · `python -m ruff check --line-length 125 analysis_result.py settings.py webhook.py heartbeat.py detector.py edits.py dataset.py make_pool.py compare.py alignment.py loudness.py measures.py stems.py classify.py report.py find_stem.py changed.py comparison_job.py facts.py describe.py check_text.py language_model.py experiments article tests` | 238 testów (payload webhooka, znak życia, podsumowanie fragmentów, ustawienia, detektor, generator edycji, zbiory testowe, progi, porównywanie, głośność, nazywanie zmian, sprawdzane teksty, historie wersji, wiele zmian naraz, porównanie podejść, ocena badania z ludźmi, ranking eksperymentów, dodatkowe pomiary do artykułu). Testy zmian wymagają FFmpeg i SoX. |
| Frontend | `cd FRONTEND/frontend` · `npm test` · `npm run typecheck` · `npm run lint` · `npm run build` | 124 testy (nagłówek wyniku, porównanie, kontrola pliku, stan workera, historia, wykres fragmentów, kroki wyniku, lista kroków rejestracji, formatowanie, portfel, kontrola przed podpisem) |

Testy frontendu uruchamiaj z PowerShella lub cmd. W Git Bash mała litera dysku w ścieżce sprawia, że Vitest wczytuje się dwa razy i testy się nie uruchamiają.

---

## Znane ograniczenia

- **Łańcuch rozpoznaje tylko identyczne kopie.** Odcisk to SHA-256 bajtów pliku, więc ponowne zakodowanie albo przycięcie daje inny skrót. Rozpoznawanie zmienionych wersji to zadanie AI.
- **AI nie wykrywa wielu zmian.** Szuka tylko zmian prędkości i wysokości dźwięku. W końcowym teście na 100 nowych utworach oznaczyła 76% plików zmienionych w librosa, 38% w pedalboard i 33% w ffmpeg. Z plików zmienionych w dwóch narzędziach, na których się nie uczyła, oznaczyła 30% (SoX) i 18% (Audacity). Wykryła około jednej czwartej zwykłych zmian prędkości. Wyniki bardzo różnią się między utworami. Dlatego „no signs found” nie dowodzi, że plik jest oryginałem.
- **Nazywanie zmian sprawdzono tylko na sztucznych wersjach.** Na 25 utworach zachowanych na ostatni test `report.py` znalazł każde cięcie, podmieniony fragment, zmianę tempa i wysokości, a dla 81% par podał dokładną listę zmian. Korekcję lub pogłos na jednej ścieżce znajduje tylko w około połowie przypadków. Prawdziwych sesji studyjnych i zmian stereo nie testowano.
- **Małe zmiany nie dostają nazwy.** Cięcia od 0,5 s, zmiany tempa od 0,5% i wysokości od ćwierci półtonu program w naszym teście zawsze nazwał, małe z dopiskiem „measured”. Cięcie 0,1 s często nazywa zmianą tempa. Przy pozostałych zmianach właściwa nazwa pojawia się w dziewięciu na dziesięć przypadków dopiero od około 1 dB głośności, 3 dB korekcji i 2 s podmienionego fragmentu. Przy pogłosie i przy zmianach jednej ścieżki nigdy nie osiągnął tego wyniku. Echo prawdziwego kościoła zauważył zawsze, ale nazwał je pogłosem tylko w 6 z 45 utworów.
- **Wiele zmian naraz jest trudniejsze.** Gdy między dwiema wersjami jest kilka zmian albo gdy 2–5 zmian zrobiono naraz, program nazywa tylko około 64% z nich, a około 90% tego, co nazwie, jest prawdą. Zmiany w jednym instrumencie prawie nigdy wtedy nie nazywa. Najlepiej porównywać krok po kroku. Dwóch plików, które mają mniej niż 10% wspólnego dźwięku, program w ogóle nie porównuje; tak bywa przy wczesnym szkicu i gotowym miksie.
- **Zdanie „coś zmieniono” nie obejmuje słabych zmian.** Na 25 utworach z ostatniego testu ta druga opinia zauważyła 92% wyraźnych zmian bez nazwy, przy 5 fałszywych alarmach na 200 nieszkodliwych kopii (2,5%). To dotyczy utworów z MUSDB18; na 100 utworach z RWC było to 19,7% z 700 kopii. Bardzo cichego szumu i lekkiego tremolo nie zauważyła nigdy.
- **Tekst jest tylko tak dobry jak raport.** `describe.py` porównuje zdania z raportem, a nie z dźwiękiem. Sam model językowy poprawnie opisał 96% faktów. Dwie osoby przeczytały 150 zdań, które przeszły kontrolę, i obie uznały 147 z nich za poprawne. Tekst jest po angielsku.
- **Nieszkodliwe kopie w niektórej muzyce częściej wywołują alarm.** Na 100 utworach z innego zbioru (RWC) porównanie oznaczyło 19,7% z 700 kopii, które tylko zapisano ponownie, głównie jako MP3 lub Opus, a 7% dostało nazwę zmiany, najczęściej pogłos na jednej ścieżce. Na 25 utworach z MUSDB18 z ostatniego testu oznaczyło 2,5% (5 z 200).
- **Fałszywe alarmy są rzadkie, ale się zdarzają.** W końcowym teście błędnie oznaczony został około 1% niezmienionych plików, prawie zawsze te same jeden lub dwa utwory, a w silnym echu dwóch kościołów 0–2%. We wcześniejszym teście na dworcu było to 5%. Prawdziwych nagrań koncertowych nie testowaliśmy.
- **Podpis dowodzi konta, a nie osoby.** Podpisać może każdy, kto ma klucz portfela. Nazwa autora to tylko tekst. Portfele, które same są kontraktami, nie są obsługiwane.
- **Kto pierwszy, ten lepszy.** Plik można zarejestrować raz, w jednym utworze; robi to osoba, która podpisze go pierwsza.
- **Ten sam dźwięk jest rozpoznawany tylko bit po bicie.** Dekodowanie MP3 i zmiana częstotliwości próbkowania mogą się różnić między wersjami FFmpeg; opis podaje użytą wersję. Inny FFmpeg może nie rozpoznać tego samego dźwięku, ale nie wymyśli zgodności.
- **Brak kont użytkowników.** Każdy, kto ma dostęp do API, może dodawać utwory i niepodpisane wersje, a te nie są usuwane.
- **Lokalny łańcuch zapomina.** Istnieje tylko w pamięci. Po restarcie wcześniej zarejestrowane utwory i wersje mają stan `CHAIN_MISMATCH`, dopóki nie zostaną zarejestrowane ponownie.
- **Wspólne konto testowe.** Wdrażający i rejestrujący to to samo konto testowe Hardhat #0, którego klucz jest publiczny. Do czegokolwiek prawdziwego potrzebny jest osobny klucz.
- **Docker służy do pracy lokalnej.** Obrazy działają z ustawieniami deweloperskimi (`synchronize: true`, publiczny klucz testowy Hardhat, łańcuch w pamięci) i nie nadają się do wdrożenia.
- **Format błędów.** Błędy używają domyślnego JSON-a NestJS, a nie ProblemDetails.
- **Istniejące bazy danych.** Kolumna `audio_metadata.createdAt` ma teraz typ `timestamptz`. Przy następnym starcie TypeORM utworzy ją od nowa i wyzeruje dawne czasy przesłania; aby je zachować, najpierw uruchom:
  ```sql
  ALTER TABLE audio_metadata ALTER COLUMN "createdAt" TYPE timestamptz USING "createdAt" AT TIME ZONE 'UTC';
  ```

---

## Dalsza dokumentacja

- [docs/system-guide.pdf](docs/system-guide.pdf): jak działa cały system (kontrakt, API, magazyn plików, podpisy, panel, worker), a potem każda zmiana z uzasadnieniem, dla osób początkujących (po angielsku).
- [docs/blockchain.pdf](docs/blockchain.pdf): jak działa część blockchain, z objaśnieniem kodu, pomiarami gazu i przypadkami awarii (po angielsku). Opisuje stan sprzed dodania endpointów dla panelu.
- [docs/design-b-verdict-first.png](docs/design-b-verdict-first.png): projekt, według którego zbudowany jest panel.
- [docs/CHANGES.md](docs/CHANGES.md): wszystkie zmiany z 20–29 listopada 2026, z powodami, testami i otwartymi sprawami (po angielsku).
- [BLOCKCHAIN/README.md](BLOCKCHAIN/README.md): kontrakt i uruchamianie lokalnego łańcucha (po angielsku).
- [docs/model-guide.pdf](docs/model-guide.pdf): jak działa model audio, jego kod i każda zmiana, dla osób początkujących (po angielsku).
- [AI/ai-worker/EXPERIMENTS.md](AI/ai-worker/EXPERIMENTS.md): wszystkie eksperymenty z modelem: dane, metody, wyniki i ograniczenia (po angielsku).
- [AI/ai-worker/article/REPORT.md](AI/ai-worker/article/REPORT.md): dodatkowe pomiary do artykułu: najmniejsze zmiany, miejsca zmian, inne programy do efektów, ataki na rejestr (po angielsku).
- [CLAUDE.md](CLAUDE.md): zasady dotyczące kodu, API, testów i commitów (po angielsku).

---

## Zespół

Arseni Mokhau · Kateryna Dryzhakova · (dopisz pozostałych członków zespołu)

Politechnika Gdańska, 2026
