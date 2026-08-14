# Network-Based Go Game

Python ile geliştirilmiş, **Client-Server mimarisine sahip iki oyunculu ağ tabanlı Go oyunu**. Projede TCP Socket Programming, PyQt5, Threading ve JSON tabanlı haberleşme kullanılmıştır. Sunucu AWS EC2 üzerinde çalıştırılarak istemcilerin internet üzerinden oyuna bağlanabilmesi sağlanmıştır.

## 🎮 Proje Özellikleri

* 9x9 Go oyun tahtası
* İki oyunculu Client-Server mimarisi
* TCP Socket bağlantısı
* JSON tabanlı mesajlaşma
* BLACK / WHITE oyuncu rol sistemi
* Gerçek zamanlı oyun durumu senkronizasyonu
* PyQt5 grafik kullanıcı arayüzü
* Mouse ile taş yerleştirme
* Oyuncu sırası kontrolü
* Taş grubu ve Liberty (nefes) kontrolü
* Rakip taşları ele geçirme (Capture)
* Suicide Move engelleme
* PASS sistemi
* İki ardışık PASS sonrasında oyunun bitmesi
* Chinese Rules (Area Scoring) tabanlı skor hesaplama
* Territory hesaplama
* Restart ve Disconnect işlemleri
* AWS EC2 üzerinde sunucu desteği

## 🛠️ Kullanılan Teknolojiler

* **Python 3**
* **PyQt5**
* **TCP Socket Programming**
* **Threading**
* **JSON**
* **AWS EC2**

## 🏗️ Sistem Mimarisi

Proje temel olarak istemci-sunucu mimarisine göre geliştirilmiştir.

```text
        Client 1 (BLACK)
               |
               | TCP / JSON
               |
        +--------------+
        |    SERVER    |
        |   AWS EC2    |
        |  Port: 5555  |
        +--------------+
               |
               | TCP / JSON
               |
        Client 2 (WHITE)
```

Sunucu oyunun merkezi kontrol noktasıdır. Oyuncuların yaptığı hamleler istemciden sunucuya gönderilir. Sunucu hamlenin geçerliliğini kontrol eder, oyun durumunu günceller ve yeni durumu iki istemciye de gönderir.

## 📁 Proje Yapısı

```text
go_project/
│
├── server/
│   ├── server.py
│   └── game_logic.py
│
├── client/
│   └── main.py
│
├── report/
│   └── report.pdf
│
└── requirements.txt
```

### `server.py`

TCP bağlantılarını ve oyuncuları yönetir. İki oyuncuya BLACK ve WHITE rolleri atanır. İstemcilerden gelen MOVE, PASS, RESTART ve DISCONNECT mesajları burada işlenir.

### `game_logic.py`

Go oyununun temel kurallarını içerir. Taş yerleştirme, grup bulma, liberty kontrolü, capture sistemi, suicide move kontrolü, territory ve skor hesaplama işlemleri burada gerçekleştirilir.

### `client/main.py`

PyQt5 tabanlı grafik kullanıcı arayüzünü ve istemci ağ bağlantısını içerir. Kullanıcı sunucu IP adresini girerek oyuna bağlanabilir ve Go tahtası üzerinde mouse ile hamle yapabilir.

## 🌐 Client-Server Haberleşmesi

Client ve server arasında JSON formatında mesajlar kullanılmaktadır.

Örnek bir hamle mesajı:

```json
{
    "type": "MOVE",
    "row": 3,
    "col": 4
}
```

Projede kullanılan temel mesaj tipleri:

```text
MOVE
PASS
STATE
ASSIGN
INFO
ERROR
GAME_OVER
RESTART
DISCONNECT
```

## ☁️ AWS

Sunucu uygulaması **AWS EC2 Windows Server** üzerinde çalıştırılabilecek şekilde yapılandırılmıştır.

Server `5555` numaralı TCP portunu dinler. Client uygulamasına EC2 instance'ın Public IPv4 adresi girilerek internet üzerinden bağlantı kurulabilir.

## 🚀 Çalıştırma

Gerekli Python paketlerini yükleyin:

```bash
pip install -r requirements.txt
```

Server'ı çalıştırın:

```bash
cd server
python server.py
```

Client'ı çalıştırın:

```bash
cd client
python main.py
```

İki ayrı client çalıştırılarak aynı server IP adresine bağlanıldığında ilk oyuncu **BLACK**, ikinci oyuncu ise **WHITE** olarak atanır.

## 📌 Proje Kapsamı

Bu proje, Bilgisayar Ağları dersi kapsamında TCP Socket Programming, Client-Server mimarisi, çoklu istemci yönetimi ve ağ üzerinden gerçek zamanlı veri aktarımı konularının uygulanması amacıyla geliştirilmiştir.
