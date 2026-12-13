# Graf Düzlemselleştirme (Graph Planarization) ve Kuratowski Alt Graf Analiz Uygulaması

Ayrık Matematik ve Graf Teorisi ders sunumları için **tamamen saf Python (standart kütüphane)** algoritmaları ve **PyQt6** grafik arayüzü ile sıfırdan geliştirilmiş etkileşimli graf düzlemselleştirme ve Kuratowski alt graf analiz uygulamasıdır. Harici hiçbir graf veya geometri kütüphanesi kullanılmaz.

## Algoritmik Mimari (Saf Python)

- **Özel Graf Veri Yapısı ve Temel Algoritmalar (`core/graph.py`):**
  - `SimpleGraph`: Komşuluk kümesi (adjacency set) tabanlı yönsüz basit graf (self-loop ve paralel kenar engelli).
  - BFS ile bağlı bileşenler (`connected_components`) ve en kısa basit yol (`shortest_path`).
  - DFS ile basit döngü bulma (`find_simple_cycle`).
  - Yinelemeli Tarjan algoritması ile köprü kenarlar (`find_bridges`), eklem noktaları (`articulation_points`) ve 2-bağlı bileşenler (`biconnected_components`).
- **DMP Düzlemsellik Testi (`core/dmp.py`):**
  - Demoucron–Malgrange–Pertuiset (DMP) algoritması ile 2-bağlı bileşen bazlı düzlemsellik testi ve yön tutarlı kombinatoryal yüz (face) listesi üretimi.
  - Hızlı ön kontroller ($|V| \le 4$ ve $|E| > 3|V| - 6$).
- **Kuratowski Alt Graf Çıkarımı (`core/kuratowski.py`):**
  - DMP'den dönen düzlemsel olmayan 2-bağlı bileşen üzerinde kenar-minimal düzlemsel olmayan alt graf indirgemesi.
  - Derecesi 2 olan düğümlerin yinelemeli olarak bastırılmasıyla (homeomorfik indirgeme) kesin `F5 (K5)` ve `K3,3` sınıflandırması.
- **Kesişimsiz Düzlemsel Çizim Motoru (`core/planar_layout.py`):**
  - Bağlı bileşenlere ayırma; ağaç (döngüsüz) bileşenler için katmanlı kesişimsiz ağaç yerleşimi.
  - Döngülü bileşenler için 2-bağlı yüz gömmelerinin eklem noktalarında birleştirilmesi, tekrarlı düğüm içeren yüzlerin paralel kenarsız basit döngülere dönüştürülmesi ve basit düzlemsel üçgenleme (3-bağlılık).
  - Dış üçgenin eşkenar üçgene sabitlenmesi ve iç düğümler için **Tutte Barisantrik Gömme** lineer denklem sisteminin kısmi pivotlamalı Gauss eliminasyonu ile çözülmesi.
  - Çok bileşenli graflarda bounding-box bazlı yan yana çakışmasız yerleşim ve 2D CCW + doğrusallık testi (`core/geometry.py`) ile `Kesişim Sayısı: 0` doğrulaması.
- **Akıllı Kenar Koparma (`core/planar_engine.py`):**
  - Tarjan `find_bridges()` ile köprü olmayan Kuratowski kenarlarına öncelik verilmesi ve mevcut graftaki derece toplamı `deg(u) + deg(v)` en yüksek olan kenarın deterministik olarak koparılması.

## Proje Yapısı

```text
graf_duzlemsellestirme/
├── main.py                     # Uygulama giriş noktası
├── core/
│   ├── graph.py                # SimpleGraph, BFS/DFS, Tarjan köprü / eklem / 2-bağlı bileşenler
│   ├── dmp.py                  # Demoucron-Malgrange-Pertuiset (DMP) düzlemsellik testi ve yüz gömme
│   ├── kuratowski.py           # Kenar-minimal Kuratowski alt graf çıkarımı ve F5/K3,3 sınıflandırması
│   ├── planar_layout.py        # Üçgenleştirme + Tutte Barisantrik Gömme (Gauss eliminasyonu)
│   ├── geometry.py             # 2D CCW kesişim kontrolü, çakışma testi ve koordinat normalizasyonu
│   ├── planar_engine.py        # Akıllı kenar koparma, Euler eşitsizliği, derece tablosu ve JSON
│   └── presets.py              # Hazır test grafları ve rastgele graf üreteci
├── ui/
│   ├── graph_canvas.py         # QGraphicsView/QGraphicsScene tabanlı etkileşimli tuval
│   └── main_window.py          # Ana pencere, kontrol çubuğu, derece tablosu ve adım günlüğü
├── tests/
│   └── test_planar_engine.py   # Otomatik pytest birim testleri
├── requirements.txt
└── README.md
```

## Kurulum ve Çalıştırma

```bash
cd c:\PROJELER\graf_duzlemsellestirme
pip install -r requirements.txt
python main.py
```

## Otomatik Testleri Çalıştırma

```bash
cd c:\PROJELER\graf_duzlemsellestirme
python -m pytest -v
```
