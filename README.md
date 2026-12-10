# Obiteljsko stablo

---

## Što je ovo

Program za grafički prikaz obiteljskog stabla kroz više generacija i koljena. Postavi se program, dvoklik na .exe pa se otvori konzola i u browseru stranica. Kad je gotovo korištenje onda se ugasi stranica u browseru te konzola.

## Prikaz rada aplikacije [v1.0.0]

### Uređivanje svih članova/cijelog obiteljskog stabla
<img src="app-preview/editing_fokusiran.png" alt="Uređivanje svih članova" width="100%">

### Uređivanje jednog člana
<img src="app-preview/editing_svi.png" alt="Uređivanje jednog člana" width="100%">

### Prikaz cijele mreže (svi srodnici i partneri)
<img src="app-preview/prikaz.png" alt="Prikaz cijele mreže" width="100%">

## Koje tehnologije su korištene

| Dio sustava | Tehnologija | Uloga u projektu |
| :--- | :--- | :--- |
| **Backend server** | Python 3.11+, Flask | HTML stranica, REST API, pokreće lokalni server na slobodnom portu. |
| **Baza podataka** | SQLite3 | Pohranjuje osobe, veze i partnerstva u jednu lokalnu datoteku (`obitelj.db`) |
| **Grafički editor** | family-chart (v0.9.0) | Uređivanje osoba i veza (open-source biblioteka: <https://donatso.github.io/family-chart/>) |
| **Prikaz cijele mreže** | D3.js (v7) | Iscrtavanje stabla uz slobodno zumiranje i pomicanje (open-source biblioteka: https://d3js.org/) |
| **Fontovi** | Dejavu Fonts | Korišteni font dopušten za korištenje (<https://dejavu-fonts.github.io/>) |
| **Frontend sučelje** | HTML5, CSS3, JavaScript (ES6) | Frontend (korisničko sučelje) i backend povezani te radi potpuno offline |
| **Pakiranje aplikacije** | PyInstaller (`--onedir`) | Pretvara cijelu aplikaciju u Windows `.exe` datoteku |

## Kako se postavlja

### A. Pokretanje iz izvornog koda (za razvoj)

Za lokalno pokretanje potreban je **Python 3.11** (ili noviji).

1. Preuzmite repozitorij lokalno i uđite u mapu projekta

2. Instalirajte Python biblioteku **Flask**:
   ```bash
   pip install flask
   ```

3. Pokrenite aplikaciju:
   ```bash
   python server.py
   ```

Aplikacija će automatski stvoriti praznu bazu podataka `obitelj.db` (ako već ne postoji (napredno: može se postaviti druga postojeća), pronaći slobodan lokalni port i samostalno otvoriti sučelje u browseru.

### B. Sinteza `.exe` aplikacije

Ako aplikaciju želite pokretati dvoklikom ili je prebaciti na drugo računalo bez instalacije Pythona i potrebnih alata:

1. Instalirajte **PyInstaller**:
   ```bash
   pip install pyinstaller
   ```

2. Pokrenite naredbu za pakiranje aplikacije (`templates` i `static`):
   ```bash
   pyinstaller --onedir --name "ObiteljskoStablo" --add-data "templates;templates" --add-data "static;static" server.py
   ```

3. Otvorite stvorenu mapu `dist\ObiteljskoStablo\` i pokrenite `ObiteljskoStablo.exe`. Baza podataka `obitelj.db` automatski se sprema u istu mapu pokraj `.exe` datoteke (možete prenositi `obitelj.db' bazu podataka s jednog računala na drugo, u toj datoteci se nalazi obiteljsko stablo).

## Upute za pokretanje na Android uređaju (Pydroid 3)

Ove upute opisuju kako pokrenuti aplikaciju koristeći izvorni kod na Android tabletu ili mobitelu pomoću aplikacije **Pydroid 3**.

---

### 1. Preduvjeti (jednokratno postavljanje)

1. Instaliraj besplatnu aplikaciju **Pydroid 3**.
   - *(Ako te aplikacija pri instalaciji paketa zatraži dodatak **Pydroid repository plugin**, potvrdi i instaliraj ga)*

2. **Dopuštenje za rad u pozadini (da Android ne gasi server):**
   - Otvori **Postavke (Settings)** -> **Aplikacije (Apps)** -> **Pydroid 3** -> **Baterija (Battery)**.
   - Odaberi **Neograničeno (Unrestricted)** kako Android ne bi prekinuo Python server dok koristiš preglednik.
   - *(Napomena: Kad sam ugasiš Pydroid 3, server se potpuno zaustavlja i ne troši bateriju.)*

3. **Preuzimanje i raspakiravanje izvornog koda:**
   - Preuzmi ZIP arhivu izvornog koda s GitHuba (`ObiteljskoStablo-v1.6.0.zip` je najnoviji kod koji je testiran na Android uređaju) i raspakiraj
   - Provjeri da raspakirana mapa sadrži glavne datoteke (`server.py`, `database.py`, `tree_layout.py`, `pdf_export.py`) te mape `templates/` i `static/`.

---

### 2. Instalacija potrebnih Python biblioteka

Aplikacija koristi dvije vanjske biblioteke: `flask` i `fpdf2`.

1. Otvori **Pydroid 3**.
2. Dodirni izbornik **☰** (gore lijevo) i odaberi **Pip**.
3. U polje *Library name* upiši `flask` i dodirni **INSTALL**.
4. Nakon što instalacija završi, u isto polje upiši `fpdf2` i dodirni **INSTALL**.

---

### 3. Pokretanje aplikacije

1. U **Pydroidu 3** otvori datoteku `server.py` i pokreni ju
2. U terminalu će se ispisati lokalna adresa na kojoj server radi te će se automatski odmah poslije toga otvoriti grafičko sučelje aplikacije

---

### 4. Rad u aplikaciji

1. Ima sve normalne funkcionalnosti kao i na računalu, samo što radi na dodir
2. Adresu obavezno otvoriti u pravom pregledniku poput Chromea ili Firefoxa, a ne u ugrađenom Google App prozoru. Tad rad i funkcija `Preuzmi PDF`
