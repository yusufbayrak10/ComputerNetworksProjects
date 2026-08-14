# Go Network Project (Client-Server, PyQt5)

Bu proje, **Bilgisayar Ağları** dersi için hazırlanmış, TCP üzerinden çalışan, iki oyunculu (BLACK/WHITE) **9x9 Go** oyunudur. Tüm oyun durumu **sunucuda merkezi** tutulur; istemciler sadece kullanıcı etkileşimi ve GUI sağlar.

## Proje amacı
- TCP socket ve JSON mesajlaşma kullanarak **client-server** mimarisinde iki oyunculu bir Go oyunu geliştirmek
- Sunucuyu AWS (EC2) üzerinde çalıştırıp istemcilerin **IP ile** bağlanabilmesini sağlamak
- PyQt5 ile kullanıcı dostu bir GUI sunmak (başlangıç, oyun, bitiş ekranları)

## Kullanılan teknolojiler
- Python 3
- TCP Socket (`socket`)
- Threading (`threading`)
- JSON mesajlaşma (`json`)
- GUI: **PyQt5**

## Sistem mimarisi (özet)
- **Server (`server.py`)**
  - `0.0.0.0:5555` üzerinde dinler
  - Maksimum **2 client** kabul eder
  - İlk bağlanan **BLACK**, ikinci **WHITE**
  - Hamle doğrulama + capture/liberty mantığı sunucuda yapılır
  - Oyun durumu değiştikçe iki client’a da `STATE` yayınlar
- **Client (`client.py`)**
  - PyQt5 ile 3 ekran: Start / Game / End
  - Network iletişimi GUI’yi dondurmamak için ayrı thread’de yürür
  - Mouse tıklamasıyla taş koyma, Pass/Restart butonları

## JSON mesajlaşma
Mesajlar **newline (`\n`) delimiter** ile ayrılır.

### Client → Server
- `MOVE`

```json
{"type":"MOVE","row":3,"col":4}
```

- `PASS`

```json
{"type":"PASS"}
```

- `RESTART`

```json
{"type":"RESTART"}
```

- `DISCONNECT`

```json
{"type":"DISCONNECT"}
```

### Server → Client
- `ASSIGN` (rol atama): `{"type":"ASSIGN","role":"BLACK"}`
- `STATE` (tüm oyun durumu): `{"type":"STATE","state":{...}}`
- `INFO` / `ERROR` (kullanıcı mesajları)
- `GAME_OVER` (iki PASS sonrası oyun bitti)

## Go kuralları (bu projedeki kapsam)
- Board: **9x9**
- Aynı noktaya iki kez taş konulamaz
- Liberty (komşu boşluk) kontrolü
- Capture: rakip grubun liberty’si kalmazsa taşlar kaldırılır
- **Suicide hamlesi reddedilir** (taş koyunca kendi grubunun liberty’si 0 kalıyorsa ve capture ile açılmıyorsa)
- Ko kuralı bu sürümde uygulanmamıştır (akademik kapsam için basit tutuldu)
- Oyun bitişi: iki oyuncu art arda **PASS** yaparsa
- Basit skor (area): **taş sayısı + çevrelenen (territory) boş noktalar**

## Kurulum
Python 3 kurulu olmalıdır.

```bash
pip install -r requirements.txt
```

## Çalıştırma (Local test)
### Terminal 1 (Server)

```bash
python server.py
```

### Terminal 2 (Client 1)

```bash
python client.py
```

### Terminal 3 (Client 2)

```bash
python client.py
```

Client Start ekranında:
- Server IP: `127.0.0.1`
- Port: `5555`

## AWS EC2 deployment (Ubuntu) — Zorunlu bölüm
1) Ubuntu EC2 instance oluştur

2) Security Group inbound:
- **Custom TCP**
- **Port 5555**
- **Source 0.0.0.0/0**

3) SSH bağlantı:

```bash
ssh -i key.pem ubuntu@EC2_PUBLIC_IP
```

4) Python kurulumu:

```bash
sudo apt update
sudo apt install python3 python3-pip -y
```

5) Dosya yükleme:

```bash
scp -i key.pem server.py game_logic.py requirements.txt ubuntu@EC2_PUBLIC_IP:/home/ubuntu/go_project/
```

6) Server başlatma:

```bash
cd /home/ubuntu/go_project
python3 server.py
```

7) Client bağlantısı:
- Server IP = **EC2 public IP**
- Port = `5555`

## Dosya açıklamaları
- `game_logic.py`: Go oyun mantığı (liberty/capture/pass/score/state)
- `server.py`: TCP server + 2 client + threading + merkezi state + broadcast
- `client.py`: PyQt5 GUI + network thread + board çizimi + input
- `requirements.txt`: bağımlılıklar
- `report.md`: akademik rapor taslağı

## Bilinen sınırlamalar
- Ko kuralı yoktur.
- Territory hesabı basit tutulmuştur: iki renge de temas eden boş bölgeler (dame) puan getirmez; seki gibi ileri durumlar modellenmemiştir.

## Hata çözümü (Troubleshooting)
- Client bağlanamıyorsa:
  - IP/Port doğru mu kontrol edin
  - AWS Security Group inbound 5555 açık mı
  - EC2 üzerinde server çalışıyor mu
- “Server already has 2 players” hatası:
  - Sunucu aynı anda sadece 2 oyuncu kabul eder

