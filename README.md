# e-Nyaraka: Mfumo wa Kuhifadhi na Kutafuta Nyaraka kwa Taasisi za Serikali (Tanzania)

Mfumo wa kuhifadhi nyaraka kidijitali, kuzitafuta kwa neno muhimu au jina, na kuonyesha nyaraka inayofanana zaidi na ulichotafuta kwanza.

| Sehemu | Teknolojia |
|---|---|
| Backend | Django 5 (Python 3.12) |
| Hifadhidata | MySQL 8 |
| Utafutaji | Elasticsearch 8 (imejengwa juu ya **Apache Lucene**) |
| Usindikaji wa PDF | pypdf + OCR (Tesseract, Kiswahili na Kiingereza) kwa PDF zilizoskaniwa |
| Usindikaji wa Word | python-docx (`.docx`) |
| Frontend | HTML, CSS na JavaScript (bila framework) |

## Vipengele
1. Kupakia PDF
2. Kupakia Word (`.docx`)
3. Kutafuta kwa neno muhimu (ndani ya maudhui yote ya nyaraka), matokeo yanapangwa kwa ukaribu na kila moja ina asilimia ya ukaribu na kipande cha maandishi chenye neno lililotafutwa
4. Kutafuta kwa jina la nyaraka (inasaidia kuandika sehemu ya jina, makosa madogo ya tahajia, na namba ya kumbukumbu), pamoja na mapendekezo wakati wa kuandika
5. Usimamizi wa watumiaji na majukumu
6. Upangaji wa nyaraka kwa makundi, ikiwemo upendekezo wa kundi kiotomatiki kutoka kwenye maudhui

### Majukumu
| Jukumu | Anachoweza kufanya |
|---|---|
| **Msimamizi (Admin)** | Kila kitu: watumiaji, makundi, nyaraka zote |
| **Afisa wa nyaraka** | Kupakia nyaraka, kuhariri/kufuta nyaraka alizopakia mwenyewe, kuona nyaraka za siri |
| **Mtazamaji** | Kutafuta na kusoma nyaraka za wazi tu |

Nyaraka zenye alama ya **Siri** hazionekani kwa Mtazamaji (si kwenye utafutaji, orodha wala kupakua).

---

## 1. Kutoa (extract) faili la ZIP

**Windows:** bofya kulia `nyaraka-system.zip` -> *Extract All…* -> *Extract*.
**Linux / macOS:**
```bash
unzip nyaraka-system.zip
cd nyaraka
```

## 2. Kuendesha kwa Docker (njia rahisi, inapendekezwa)

Mahitaji: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (au Docker Engine + Compose v2). Elasticsearch inahitaji angalau **GB 2 za RAM** kwa Docker.

```bash
cd nyaraka
cp .env.example .env        # (hiari) badilisha nenosiri na SECRET_KEY kwenye .env
docker compose up --build
```
Mara ya kwanza kuanza huchukua dakika kadhaa (kupakua picha za MySQL na Elasticsearch). Subiri hadi uone `Kuanzisha seva`, kisha fungua:

**http://localhost:8000**

Akaunti ya msimamizi wa kwanza (kama hukubadilisha `.env`):
- Jina la mtumiaji: `admin`
- Nenosiri: `Admin@12345`  (**libadilishe mara moja**, ukurasa wa *Nenosiri*)

Kusimamisha: `Ctrl+C`, kisha `docker compose down`. Data huhifadhiwa kwenye *volumes*; `docker compose down -v` hufuta kila kitu.

> **Linux:** Elasticsearch ikishindwa kuanza kwa kosa la `vm.max_map_count`, endesha: `sudo sysctl -w vm.max_map_count=262144`

## 3. Kuendesha bila Docker (kwa maendeleo)

Mahitaji: Python 3.10+, MySQL 8, Elasticsearch 8.x inayoendeshwa kwenye `localhost:9200`. Kwa OCR (si lazima): Tesseract (pamoja na lugha `swa`, `eng`) na Poppler.
Kwa `mysqlclient` Linux: `sudo apt install build-essential pkg-config default-libmysqlclient-dev`. Windows: tumia Docker, au sakinisha kupitia *wheel* ya `mysqlclient`.

```bash
# 1. MySQL: tengeneza hifadhidata
mysql -uroot -p -e "CREATE DATABASE nyaraka CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
                    CREATE USER 'nyaraka'@'%' IDENTIFIED BY 'nyaraka_pass';
                    GRANT ALL ON nyaraka.* TO 'nyaraka'@'%';"

# 2. Mazingira ya Python
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 3. Mipangilio (Linux/macOS; Windows tumia `set` badala ya `export`)
export MYSQL_HOST=127.0.0.1 MYSQL_DATABASE=nyaraka MYSQL_USER=nyaraka MYSQL_PASSWORD=nyaraka_pass
export ELASTICSEARCH_URL=http://localhost:9200
export ADMIN_USERNAME=admin ADMIN_PASSWORD='Admin@12345'

# 4. Andaa na endesha
python manage.py migrate
python manage.py setup_initial      # makundi ya msingi + akaunti ya admin
python manage.py reindex            # huunda index ya Elasticsearch
python manage.py runserver
```
Fungua http://127.0.0.1:8000

**Bila Elasticsearch / MySQL (kujaribu haraka tu):**
`DB_ENGINE=sqlite ELASTICSEARCH_ENABLED=0 python manage.py migrate && ... runserver`.
Utafutaji utatumia hifadhidata ya kawaida (polepole na si wa "advanced").

## 4. Jinsi ya kutumia
1. Ingia kwa akaunti ya msimamizi, kisha **Watumiaji -> Mtumiaji mpya** kuunda maafisa na watazamaji.
2. **Makundi:** angalia makundi ya msingi; hariri *maneno muhimu* ya kila kundi ili upangaji wa kiotomatiki ulingane na taasisi yako.
3. **Pakia:** buruta PDF au DOCX, jaza taarifa (kundi likiachwa wazi, mfumo hupendekeza).
4. **Tafuta:** kwenye ukurasa wa mwanzo, chagua *Neno muhimu* au *Jina la nyaraka*. Matokeo yanaonyesha asilimia ya ukaribu.

## 5. Jinsi Elasticsearch/Lucene inavyotumika
Elasticsearch ndiyo injini ya Apache Lucene yenye API ya HTTP, kwa hiyo mipangilio ya Lucene ya hali ya juu inafanyika ndani ya `documents/services/search.py`:
- **Analyzers maalum:** lowercase, asciifolding, stopwords za Kiswahili na Kiingereza, stemmer ya Kiingereza
- **Synonyms wakati wa kutafuta** (mf. *bajeti* = *budget*, *mkataba* = *contract*): hariri orodha `SYNONYMS`
- **Edge n-gram** kwa utafutaji wa jina na mapendekezo
- **BM25** yenye `k1=1.2`, `b=0.75`, **fuzzy matching**, **phrase boost**, **highlighting**
- Ukibadilisha analyzers/synonyms: `python manage.py reindex --recreate` (au `docker compose exec web python manage.py reindex --recreate`)

Elasticsearch ikizimika, mfumo hurudi kiotomatiki kwenye utafutaji wa MySQL, na nyaraka mpya zinaweza kuorodheshwa baadaye kwa `reindex`.

## 6. Muundo wa mradi
```
config/        mipangilio, urls
accounts/      watumiaji, majukumu (Profile), ruhusa, setup_initial
documents/
  models.py    Category, Document
  views.py     tafuta, pakia, orodha, maelezo, makundi
  services/
    extract.py   PDF (+OCR) na DOCX -> maandishi
    classify.py  upangaji wa kundi kiotomatiki
    search.py    Elasticsearch + fallback ya MySQL
    pipeline.py  extract -> classify -> index
  tests.py     majaribio 21
templates/ static/   HTML, CSS, JS
Dockerfile, docker-compose.yml, docker-entrypoint.sh
```

## 7. Majaribio ya kiotomatiki
```bash
pip install -r requirements-dev.txt
DB_ENGINE=sqlite ELASTICSEARCH_ENABLED=0 python manage.py test
```

## 8. Kabla ya kutumia kwa uzalishaji (production)
- Weka `DJANGO_SECRET_KEY` ndefu ya nasibu, `DJANGO_DEBUG=0`, na `DJANGO_ALLOWED_HOSTS` sahihi
- Badilisha nenosiri zote za chaguo-msingi (admin, MySQL)
- Weka HTTPS mbele ya mfumo (Nginx/Apache reverse proxy) na uwashe `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`
- Elasticsearch imewekwa **bila usalama (xpack security off)** kwa urahisi wa majaribio; kwa production iwashe usalama au iache ndani ya mtandao wa ndani tu (usiifungue kwenye mtandao wa umma)
- Hifadhi nakala (backup) za volume ya MySQL na folda ya `media/`
- Faili hutolewa kupitia view inayokagua ruhusa (si URL ya wazi); usiweke `media/` kwenye seva ya wavuti moja kwa moja

## 9. Mipaka ya sasa
- Word: `.docx` tu (faili za zamani za `.doc` hazikubaliki; zibadilishe kuwa `.docx` kwanza)
- Ukubwa wa juu wa faili: MB 25 (`MAX_UPLOAD_MB`)
- OCR inasoma hadi kurasa 40 za kwanza za PDF iliyoskaniwa (`OCR_MAX_PAGES`); ubora hutegemea ubora wa skani
- Usindikaji wa nyaraka hufanyika wakati wa kupakia (synchronous); kwa idadi kubwa sana ya nyaraka kubwa, fikiria foleni ya kazi (Celery)
