# 🥪 Školní samoobslužný systém kantýny (Kiosek & Pokladna)

Systém pro školní bufet nebo kantýnu postavený na **Raspberry Pi 3 Model B** (kompatibilní i s RPi 4 / 5), nepájivém poli s redukcí **T-Cobbler Plus** a čtečce **RFID-RC522**.

Studenti i učitelé si přes něj nakoupí svačinu pomocí RFID karet a klíčenek. Obsluha v pokladně řeší výdej objednávek, sklad, dobíjení kreditu a registraci nových čipů.

---

<!-- ZDE VLOŽ FOTKU CELÉHO PROJEKTU NEBO HLAVNÍ OBRAZOVKY -->
<!-- Příklad: ![Náhled projektu](img/hlavni_nahled.png) -->
<img width="4032" height="3024" alt="IMG_2995" src="https://github.com/user-attachments/assets/4793a183-da4e-49ab-aaaa-b17989a6f8d1" />


---

## ✨ Hlavní funkce

### 1. Samoobslužný kiosek (`kiosk_app.py`)
- **Dotykové rozhraní:** Velké karty produktů s obrázky, cenou a filtrováním podle kategorií.
- **Košík a objednávka:** Přidávání položek do košíku, jeho vysypání a přehled celkové ceny.
- **Platba RFID čipem:** Zaplacení přiložením karty nebo klíčenky ke čtečce.
- **Zvuková odezva:** Krátké pípnutí aktivním bzučákem při načtení čipu.
- **Kontrola zůstatku a skladu:** Hlídání dostatečného kreditu na účtu a automatické zablokování vyprodaných položek.

<!-- ZDE VLOŽ SCREENSHOT KIOSKU -->
<img width="1063" height="777" alt="image" src="https://github.com/user-attachments/assets/97a36b36-7bab-4d03-bbf6-767d0a09d4b8" />


---

### 2. Pokladna pro obsluhu (`cashier_app.py`)
- **Přihlášení obsluhy:** Přístup chráněný uživatelským jménem a heslem.
- **Živé objednávky:** Přehled nových objednávek z kiosku s odznakem počtu čekajících položek a potvrzením výdeje.
- **Dobíjení kreditu a registrace čipů:** Přiložení čipu a dobití hotovosti (+50, +100, +200, +500 Kč nebo vlastní částka), případně registrace nového zákazníka přes registrační okno.
- **Správa zboží a skladu:** Přidávání a úprava produktů, správa kategorií, nahrávání fotek a rychlá změna počtu kusů na skladě.
- **Statistiky a export:** Přehled prodejů, dobití kreditu i naskladnění s filtrováním podle data, kategorie nebo produktu a exportem do CSV.

<!-- ZDE VLOŽ SCREENSHOT POKLADNY -->
<img width="1135" height="741" alt="image" src="https://github.com/user-attachments/assets/9ec49ed4-ec3b-4796-8ee4-b8959a57553a" />


---

## 🛠️ Použitý hardware

- **Počítač:** Raspberry Pi 3 Model B v1.2 (podporováno i Raspberry Pi 4 / 5)
- **Propojení:** Nepájivé pole (breadboard), T-Cobbler Plus se 40pinovým plochým kabelem a propojovací vodiče male-to-male
- **RFID čtečka:** Modul RFID-RC522 (komunikace po sběrnici SPI `/dev/spidev0.0`)
- **Zvuková signalizace:** Aktivní piezoelektrický bzučák připojený na **GPIO 12** (`+`) a **GND** (`-`)
- **Identifikátory:** 13,56 MHz RFID karty a klíčenky (Mifare Classic)

### Zapojení pinů (T-Cobbler Plus → RC522 & bzučák)

| Součástka / Pin | Pin na T-Cobbleru (RPi) | Poznámka |
| :--- | :--- | :--- |
| **RC522 `3.3V`** | `3.3V` | Nikdy nepřipojovat na `5.0V` |
| **RC522 `RST`** | `3V3` | Drží čtečku zapnutou |
| **RC522 `GND`** | `GND` | Společná zem |
| **RC522 `SDA`** | `CE0` (GPIO 8) | Chip Select pro SPI (ne I2C `SDA`) |
| **RC522 `SCK`** | `SCLK` (GPIO 11) | Hodinový signál SPI |
| **RC522 `MOSI`** | `MOSI` (GPIO 10) | Data do čtečky |
| **RC522 `MISO`** | `MISO` (GPIO 9) | Data ze čtečky |
| **Bzučák `+` (delší)** | `#12` (GPIO 12) | Doporučený ochranný rezistor 100–220 Ω |
| **Bzučák `-` (kratší)** | `GND` | Společná zem |

> 📸 *[MÍSTO PRO OBRÁZEK: Schéma zapojení z Cirkit Designeru]*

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
