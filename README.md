# 🥪 Školní samoobslužný systém kantýny (Kiosek & Pokladna)

Systém pro školní bufet nebo kantýnu postavený na **Raspberry Pi 5** a výukové desce **Freenove Projects Board v1.1** (FNK0054).

Studenti i učitelé si přes něj nakoupí svačinu pomocí RFID karet a klíčenek. Obsluha v pokladně řeší výdej objednávek, sklad, dobíjení kreditu a registraci nových čipů.

---

<!-- ZDE VLOŽ FOTKU CELÉHO PROJEKTU NEBO HLAVNÍ OBRAZOVKY -->
<!-- Příklad: ![Náhled projektu](img/hlavni_nahled.png) -->
<img width="1024" height="768" alt="media_1792747002405_3e8d87df" src="https://github.com/user-attachments/assets/38e0ef22-8e77-4f88-8c25-8fc5b718143b" />

---

## ✨ Hlavní funkce

### 1. Samoobslužný kiosek (`kiosk_app.py`)
- **Dotykové rozhraní:** Velké karty produktů s obrázky, cenou a filtrováním podle kategorií.
- **Košík a objednávka:** Přidávání položek do košíku, jeho vysypání a přehled celkové ceny.
- **Platba RFID čipem:** Zaplacení přiložením karty nebo klíčenky ke čtečce.
- **Zvuková odezva:** Krátké pípnutí aktivním bzučákem na desce při načtení čipu.
- **Kontrola zůstatku a skladu:** Hlídání dostatečného kreditu na účtu a automatické zablokování vyprodaných položek.

<!-- ZDE VLOŽ SCREENSHOT KIOSKU -->
<img width="1051" height="683" alt="Snímek obrazovky 2026-10-28 221752" src="https://github.com/user-attachments/assets/dc628665-67f0-47c7-9e27-034af6afbf6d" />

---

### 2. Pokladna pro obsluhu (`cashier_app.py`)
- **Přihlášení obsluhy:** Přístup chráněný uživatelským jménem a heslem.
- **Živé objednávky:** Přehled nových objednávek z kiosku s odznakem počtu čekajících položek a potvrzením výdeje.
- **Dobíjení kreditu a registrace čipů:** Přiložení čipu a dobití hotovosti (+50, +100, +200, +500 Kč nebo vlastní částka), případně registrace nového zákazníka přes registrační okno.
- **Správa zboží a skladu:** Přidávání a úprava produktů, správa kategorií, nahrávání fotek a rychlá změna počtu kusů na skladě.
- **Statistiky a export:** Přehled prodejů, dobití kreditu i naskladnění s filtrováním podle data, kategorie nebo produktu a exportem do CSV.

<!-- ZDE VLOŽ SCREENSHOT POKLADNY -->
<img width="1133" height="737" alt="Snímek obrazovky 2026-10-28 221429" src="https://github.com/user-attachments/assets/bbe1ef5d-d913-4b0c-a040-739cd2f195b5" />

---

## 🛠️ Použitý hardware

- **Počítač:** Raspberry Pi 5 (podporováno i Raspberry Pi 4 / 3)
- **Výuková deska:** Freenove Projects Board v1.1
- **RFID čtečka:** RC522 (komunikace po sběrnici SPI `/dev/spidev0.0`)
- **Zvuková signalizace:** Aktivní bzučák na desce (GPIO 12, přepínač č. 3)
- **Identifikátory:** 13.56 MHz RFID karty a klíčenky (Mifare Classic)

> ⚠️ **Nastavení desky Freenove:**  
> Na červeném přepínači funkcí (*Function Selection*) přepněte páčku **č. 3 (Active Buzzer)** nahoru do polohy **ON**.

---

## 🚀 Instalace a první nastavení

### Krok 1: Povolení rozhraní SPI na Raspberry Pi
Aby deska komunikovala s RFID čtečkou, musí být v systému zapnutá sběrnice SPI:
1. V terminálu Raspberry Pi spusťte konfiguraci:
   ```bash
   sudo raspi-config
   ```
2. Zvolte **Interface Options** -> **SPI**.
3. Vyberte **Yes** a potvrďte **Finish**.

---

### Krok 2: Instalace závislostí
Ve složce `install/` jsou připravené skripty, které nainstalují potřebné knihovny (Tkinter, Pillow a další balíčky pro Python):

- **Na Raspberry Pi / Linuxu:**
  V terminálu přejděte do složky projektu a spusťte:
  ```bash
  bash install/install_linux.sh
  ```

- **Na počítači s Windows (pro testování):**
  Dvakrát klikněte na soubor:
  ```text
  install/install_windows.bat
  ```

---

## 🎮 Spuštění aplikací

### 1. Rychlé spuštění přes skripty (Doporučeno)
V hlavní složce jsou spouštěcí skripty, které si samy nastaví pracovní cestu:
- **Samoobslužný kiosek:**
  ```bash
  ./spustit_kiosek.sh
  ```
- **Pokladna / Správa:**
  ```bash
  ./spustit_pokladna.sh
  ```
*(Na Raspberry Pi na ně lze v grafickém správci souborů jen dvakrát kliknout a zvolit „Spustit v terminálu“.)*

---

### 2. Spuštění přímo přes Python
- **Samoobslužný kiosek:**
  ```bash
  python3 kiosk_app.py
  ```
- **Pokladna / Správa:**
  ```bash
  python3 cashier_app.py
  ```
- **Rychlý test RFID čtečky a bzučáku:**
  ```bash
  python3 test_rfid.py
  ```

---

### 3. Spouštění přes ikony na ploše
Ve složce `utilities/` jsou připravení zástupci pro plochu:
- `Spustit_Kiosek.desktop`
- `Spustit_Pokladna.desktop`

Stačí je zkopírovat na plochu Raspberry Pi a spouštět dvojklikem.

---

## 🧪 Testovací režim (bez připojeného hardwaru na PC)
Pro vyzkoušení na běžném notebooku nebo PC bez Raspberry Pi slouží testovací verze:
- **Testovací kiosek:** `python TEST_kiosk_app.py`
- **Testovací pokladna:** `python TEST_cashier_app.py`

Obsahují tlačítka pro simulaci přiložení RFID čipu a nevyžadují žádný fyzický hardware.
