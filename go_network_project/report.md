# Bilgisayar Ağları — Akademik Proje Raporu

## Kapak
- **Ders**: Bilgisayar Ağları
- **Proje**: Ağ üzerinden oynanan Go oyunu (Client-Server)
- **Teknolojiler**: Python, TCP Socket, JSON, Threading, PyQt5, AWS EC2
- **Tarih**: 2026

## Proje amacı
Bu projenin amacı, TCP tabanlı istemci-sunucu mimarisi kullanarak iki oyunculu bir Go oyunu geliştirmek; oyun durumunu merkezi olarak sunucuda tutmak ve PyQt5 ile kullanıcı dostu bir arayüz sağlamaktır. Sunucu uygulaması AWS EC2 üzerinde barındırılabilecek şekilde tasarlanmıştır.

## Problem tanımı
İki oyuncunun farklı bilgisayarlardan bağlanarak Go oynayabileceği bir sistem tasarlanacaktır. İstemciler doğrudan birbirleriyle haberleşmeyecek; tüm iletişim sunucu üzerinden gerçekleşecektir. Hamle doğrulama ve oyun kurallarının uygulanması sunucuda yapılacak, böylece tutarlı ve güvenli bir oyun akışı sağlanacaktır.

## Kullanılan teknolojiler
- **Python 3**: Uygulama geliştirme dili
- **socket (TCP)**: Ağ haberleşmesi
- **threading**: Çoklu istemci ve GUI donmaması için eşzamanlılık
- **json**: Mesaj formatı
- **PyQt5**: İstemci GUI
- **AWS EC2**: Sunucu barındırma ortamı

## Mimari tasarım
Sistem iki ana bileşenden oluşur:
- **Server (`server.py`)**: 2 istemciye hizmet verir, roller atar (BLACK/WHITE), oyun durumunu yönetir, hamleleri doğrular ve yayınlar.
- **Client (`client.py`)**: GUI üzerinden kullanıcıdan hamle alır, sunucuya JSON mesajları gönderir, sunucudan gelen state ile board’u günceller.

Merkezi oyun mantığı ayrı bir modülde tutulur:
- **Game Logic (`game_logic.py`)**: GoGame sınıfı ile board, turn, pass, capture/liberty, skor ve state serileştirme.

## Client-server haberleşme mantığı
- TCP bağlantısı kurulunca sunucu rol atar:
  - İlk bağlanan: **BLACK**
  - İkinci bağlanan: **WHITE**
- Oyun ancak iki oyuncu bağlıysa aktifleşir.
- İstemcilerde GUI donmaması için ağ okuma/yazma ayrı thread’de yapılır.
- Sunucu state değiştikçe iki istemciye de `STATE` mesajı yayınlar (broadcast).

## JSON mesaj yapıları
Mesajlar JSON formatında olup newline (`\n`) delimiter ile ayrılmıştır.

### Client → Server
- `MOVE`: `{ "type": "MOVE", "row": 3, "col": 4 }`
- `PASS`: `{ "type": "PASS" }`
- `RESTART`: `{ "type": "RESTART" }`
- `DISCONNECT`: `{ "type": "DISCONNECT" }`

### Server → Client
- `ASSIGN`: `{ "type": "ASSIGN", "role": "BLACK" }`
- `STATE`: `{ "type": "STATE", "state": { ... } }`
- `ERROR`: `{ "type": "ERROR", "message": "..." }`
- `INFO`: `{ "type": "INFO", "message": "..." }`
- `GAME_OVER`: `{ "type": "GAME_OVER", "winner": "BLACK", "score": { ... }, "state": { ... } }`

## Go oyun mantığı
Bu proje kapsamında Go kuralları 9x9 board üzerinde aşağıdaki şekilde uygulanmıştır:
- Taşlar aynı noktaya tekrar konulamaz.
- Liberty (komşu boşluk) sayımı grup bazında yapılır.
- Rakip grubun liberty’si sıfırlanırsa grup yakalanır ve taşlar kaldırılır.
- Suicide hamleleri reddedilir.
- İki oyuncu arka arkaya PASS yaparsa oyun biter.
- Skor (area): taş sayısı + çevrelenen (territory) boş noktalar.

## GUI ekran açıklamaları
İstemci uygulaması üç ekrandan oluşur:
- **Başlangıç ekranı**:
  - Server IP, Port girişi
  - Connect / Exit
  - Bağlantı durumu etiketi
- **Oyun ekranı**:
  - 9x9 Go board (mouse ile hamle)
  - Rol göstergesi (BLACK/WHITE)
  - Sıra göstergesi
  - Skor alanı
  - Durum mesajı
  - Pass / Restart / Exit
- **Bitiş ekranı**:
  - Kazanan bilgisi
  - Final skor
  - Restart / Exit

## AWS deployment açıklaması
Sunucu uygulaması GUI gerektirmez; EC2 üzerinde konsolda çalıştırılır.

1) Ubuntu EC2 instance oluştur
2) Security Group inbound: Custom TCP / Port 5555 / Source 0.0.0.0/0
3) SSH:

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
- Server IP = EC2 public IP
- Port = 5555

## Karşılaşılan problemler
- TCP bağlantı kopmaları ve hatalı JSON mesajları: sunucu ve istemci tarafında hata yakalama (exception handling) ile crash engellendi.
- GUI donması: ağ okuma/yazma ayrı thread’e taşındı.

## Çözüm yaklaşımları
- Merkezi state: GoGame sınıfı yalnızca sunucuda güncellenir.
- Broadcast: state değişince iki istemciye aynı state gönderilir.
- Validasyon: hamle kontrolü ve capture/liberty hesapları sunucuda yapılır.

## Sonuç
Proje, iki oyunculu Go oyununu TCP üzerinden, JSON mesajlaşma ile, PyQt5 GUI destekli olarak çalıştırmaktadır. Sunucu AWS üzerinde barındırılabilir ve istemciler public IP üzerinden bağlanabilir.

## Gelecekte geliştirmeler
- Ko kuralı eklenmesi
- Daha gelişmiş skor (seki/ileri territory durumları)
- Oyun geçmişi ve hamle geri alma (undo)
- İzleyici (spectator) istemcisi

