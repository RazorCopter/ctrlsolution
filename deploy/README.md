# CTRL Solution — deploy Docker/Portainer (M5 B2)

Target definitivo di M5: **Azure Ubuntu VM + Docker + Portainer + rete Docker esterna "proxy" +
Nginx Proxy Manager esterno**. Niente provisioning Azure, niente systemd/nginx a livello host,
niente DNS/certificati: tutto questo resta fuori da questo repository e fuori da questo stack.

## 1. Architettura

```
Internet
  -> Nginx Proxy Manager (esterno, gestito fuori da questo stack)
      -> ctrl-nginx:8080          (rete Docker "proxy", esterna)
          -> ctrl-frontend:8081   (SPA statica)
          -> ctrl-backend:8000    (Django + Gunicorn + ReportLab)
              -> ctrl-db:5432     (PostgreSQL, indipendente, mai esposto)
```

Solo `ctrl-nginx` appartiene sia alla rete privata dello stack (`default`) sia alla rete esterna
`proxy`. `ctrl-db` sta solo su `default` e non pubblica la porta 5432. `ctrl-backend` e
`ctrl-frontend` non pubblicano porte sull'host: solo `ctrl-nginx` li raggiunge.

Database, `MEDIA_ROOT` e sessioni Django sono **completamente indipendenti** da SupplyHUB (nessun
DB condiviso, nessun filesystem condiviso, nessun cookie condiviso). In futuro CTRL Solution,
SupplyHUB e un eventuale Portal potranno convivere sulla stessa rete `proxy`, ognuno con il
proprio hostname: questo non richiede alcuna modifica a questo stack. L'SSO/Entra ID comune è una
fase progettuale successiva a M5, non affrontata qui (nessun OAuth/OIDC, nessuna sessione
condivisa, nessun routing cross-app introdotto in questo blocco).

## 2. Differenze intenzionali rispetto a SupplyHUB

| | SupplyHUB | CTRL Solution | Perché |
|---|---|---|---|
| Comando di avvio backend | inline in `command:` del compose | `deploy/scripts/entrypoint.sh` dedicato | più leggibile, stesso effetto; richiesto dalla struttura di questo blocco |
| `POSTGRES_INITDB_ARGS` | `--locale=it_IT.UTF-8` | `--locale=C` (encoding UTF8) | il database di sviluppo di CTRL Solution usa `C`/`C`, verificato (`pg_database.datcollate`), non copiato da SupplyHUB senza controllo |
| `/media/` su nginx | `alias` interno, servito da nginx (ma `internal`, mai pubblico) | **nessuna location `/media/`** | le evidenze e i report PDF di CTRL si scaricano solo dagli endpoint DRF autenticati (`/api/v1/evidences/:id/download`, `/api/v1/reports/:id/download` con verifica SHA-256); nessun motivo per cui nginx debba vedere il filesystem `MEDIA_ROOT` |
| Container applicativi su rete `proxy` | solo `nginx` | solo `nginx` | identico |
| Healthcheck | `/health` solo DB | `/health` DB + `MEDIA_ROOT` (M5 B2 §17) | estensione decisa in M5 |
| Backup | `manage.py backup`, nessuna cifratura | `manage.py backup` (stesso pattern) + cifratura obbligatoria (age/GPG) e manifest SHA-256 a livello di script host | decisione M5 approvata: cifratura obbligatoria per CTRL |

## 3. Prerequisiti sull'host

- Docker + Docker Compose plugin, Portainer già installati (gestiti fuori da questo repository).
- Rete Docker esterna `proxy` già creata (Nginx Proxy Manager/Portainer la usano già). **Non
  creata automaticamente da questo stack**: se manca, `docker compose up`/il deploy Portainer
  falliscono con un errore esplicito (`network proxy declared as external, but could not be
  found`). Solo per un ambiente nuovo/di test dove non esiste ancora:
  ```sh
  docker network create proxy
  ```
- Una cartella dati persistente sull'host, puntata da `CTRL_DATA_DIR` (es.
  `/srv/ctrl-solution` su Azure; il default `./.docker-data` è solo per build/test locali).

## 4. Variabili d'ambiente

Copiare `deploy/.env.example` in `.env` nella cartella dove vive lo stack e compilare
`DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `POSTGRES_PASSWORD`,
`CTRL_DATA_DIR`. I segreti obbligatori senza default (`${VAR:?Serve VAR}` nel compose) fanno
fallire lo stack al deploy con un messaggio chiaro, non con un errore CSRF difficile da
diagnosticare a runtime (stesso principio di `config/settings/prod.py`, M5 B1).

**Nota**: `deploy/.env.example` è per lo stack Docker. Il file `.env.example` nella radice del
repository resta per lo sviluppo locale senza Docker (`manage.py runserver`/`npm run dev`): sono
due usi distinti, non toccarli a vicenda.

## 5. Build e avvio

```sh
docker compose build
docker compose up -d
docker compose ps        # attendere "healthy" su tutti i 4 servizi
```

In locale/test, `docker-compose.override.yml` (applicato di default insieme a
`docker-compose.yml` nella stessa cartella) pubblica le porte sull'host per verificare senza
passare da Nginx Proxy Manager. **Portainer, quando distribuisce solo `docker-compose.yml` come
stack, non applica l'override**: in produzione nessuna porta è pubblicata, per disegno.

Verifica dall'host (con l'override attivo):

```sh
curl -s http://localhost:8080/healthz
curl -s http://localhost:8080/health
```

## 6. STATIC vs MEDIA

- **STATIC** (`STATIC_ROOT`, CSS/JS dell'admin Django e di `drf-spectacular`): **rigenerabile**.
  Generato da `collectstatic` a ogni avvio del backend (`deploy/scripts/entrypoint.sh`), su un
  volume Docker interno allo stack (`static_data`) condiviso in lettura con `ctrl-nginx`. **Non
  entra nel backup** (§7): perderlo non perde nulla, si rigenera al prossimo avvio.
- **MEDIA** (`MEDIA_ROOT`: evidenze + `ReportFile` PDF): **persistente**, sotto
  `CTRL_DATA_DIR/media` sull'host. Fa parte del backup applicativo (§7) ed è l'unico motivo per
  cui "solo un dump del database" non basta (IL-026).

## 7. Backup e restore

Decisioni M5 approvate (non riaprire): RPO 24h / RTO 4h (target tecnico pre-produzione, non SLA
bancario reale); retention 14 backup giornalieri + 3 mensili; **cifratura obbligatoria**
(`age` preferito, `GPG` in alternativa); nessuna finestra di stop del database durante il dump
(`pg_dump` resta consistente da solo); nessuna retention su `ReportSnapshot`/`ReportFile`/audit/
evidenze (immutabili per disegno, M4).

### Backup

```sh
export BACKUP_RECIPIENT=age1...          # oppure: export BACKUP_GPG_RECIPIENT=ops@esempio.org
deploy/scripts/backup.sh
```

Flusso: `manage.py backup` (dentro `ctrl-backend`) produce `db.sql.gz` + `media.tar.gz` +
`manifest.json` (con `backup_id`, data, commit di rilascio, nomi file, **SHA-256 e dimensione di
entrambi gli archivi**, versione dello script) in una cartella temporanea; lo script host cifra
ogni archivio con `age`/GPG, copia il manifest in chiaro accanto ai file cifrati, **rimuove
sempre il plaintext** (anche in caso di errore: `trap cleanup EXIT INT TERM`) e applica la
retention sui backup cifrati. La chiave privata di decifratura non deve mai stare su questo host
accanto ai backup.

Pianificazione (cron, fuori da questo repository, da impostare sull'host Ubuntu):

```
0 2 * * *  cd /percorso/dello/stack && CTRL_DATA_DIR=/srv/ctrl-solution BACKUP_RECIPIENT=age1... \
           deploy/scripts/backup.sh >> /var/log/ctrl-backup.log 2>&1
```

### Restore (operazione distruttiva)

```sh
export BACKUP_IDENTITY=/percorso/alla/chiave-privata.age   # oppure: usare GPG con la chiave già importata
deploy/scripts/restore.sh --backup 20261126-020000 --confirm-restore 20261126-020000
```

Richiede lo stesso `backup_id` due volte (nessuna conferma indiretta). Flusso: decifra in una
cartella temporanea (un backup manomesso o corrotto fallisce già alla decifratura/verifica SHA-256,
testato sia in modo sintetico che su Docker reale — §13), ferma `backend`/`frontend`/`nginx` (il
database resta attivo), **svuota lo schema del database CTRL** (`DROP SCHEMA public CASCADE`,
necessario perché il dump SQL ricrea l'intero schema incluso il trigger di immutabilità: uno
schema già migrato lo farebbe fallire — bug reale trovato e corretto in M5 B2, §13), esegue
`manage.py restore --confirm` in un container temporaneo che salta le migrazioni normali, riavvia
lo stack, attende l'healthcheck di `ctrl-backend` ed esegue lo smoke test. Pulisce sempre i file in
chiaro temporanei.

## 8. Nginx Proxy Manager (istruzioni operative minime)

Configurato esternamente a questo stack. Valori da impostare nel Proxy Host di NPM:

- **Forward Hostname**: `ctrl-nginx`
- **Forward Port**: `8080`
- **Forward Scheme**: `http`
- **Domain Names**: il hostname scelto (es. `ctrl.vostrodominio.it`)
- **SSL**: gestito da NPM (certificato Let's Encrypt o altro)
- **Force SSL**: gestito da NPM
- **Websocket**: non necessario (CTRL Solution non ne usa)

Il container NPM e `ctrl-nginx` devono essere entrambi sulla rete Docker `proxy` (verificato:
DNS Docker `ctrl-nginx` risolto correttamente dal container NPM, `curl` riuscito su
`http://ctrl-nginx:8080/healthz`).

Quando il dominio è assegnato, impostare nell'`.env` dello stack:

```
DJANGO_ALLOWED_HOSTS=ctrl.vostrodominio.it
CSRF_TRUSTED_ORIGINS=https://ctrl.vostrodominio.it
```

e rifare il deploy (`docker compose up -d` o "Pull and redeploy" da Portainer): senza questo
Django rifiuta Host/Origin non attendibili (verificato dai test di `settings.prod`, M5 B1).

### Tentativo di esposizione reale (hostname `ctrl-solution-bmed.italynorth.cloudapp.azure.com`)

Baseline `.env` applicata e verificata (`DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`,
`COOKIE_SECURE=True`, `SECURE_SSL_REDIRECT=True`) — vedi `docs/M5_ASSESSMENT.md` §21 per il
dettaglio completo. **Due blocchi fuori dal perimetro di questo stack**, nessun workaround:

1. **DNS**: l'hostname non esiste (NXDOMAIN). Gli hostname `<label>-bmed.italynorth.cloudapp.azure.com`
   sono il DNS name label di una specifica risorsa Public IP Azure: serve crearne una nuova
   (associata a questa VM) con quel label, dal portale/CLI Azure (permessi non disponibili in
   questa sessione).
2. **Credenziali NPM**: non disponibili in questa sessione (GUI solo su `127.0.0.1:81` via
   tunnel SSH). Il Proxy Host va creato dalla GUI/API di NPM con le credenziali dell'utente, non
   modificando il database SQLite di NPM direttamente.

Una volta risolto il punto 1, il punto 2 richiede solo l'accesso GUI dell'utente con i valori
indicati sopra (Forward Hostname/Port/Scheme), poi Let's Encrypt può essere richiesto da NPM.

## 9. Django admin

Decisione M5 confermata: Django admin resta disponibile (autenticazione obbligatoria,
`is_staff`/`is_superuser`, mai implicati dai ruoli applicativi — verificato in M5 B1), ma **non
deve essere liberamente raggiungibile dalla rete utenti normale**. Due opzioni, entrambe
percorribili con l'infrastruttura descritta, nessuna delle due implementata qui perché la rete
amministrativa reale non è nota a questo blocco:

- **A. In `ctrl-nginx`** (`deploy/nginx.conf`, blocco `location /admin/`): aggiungere un
  `allow <rete-amministrativa>; deny all;` quando si conosce il range IP/la rete da cui gli
  amministratori si collegano.
- **B. In Nginx Proxy Manager**: un secondo Proxy Host (o un "Access List" di NPM) dedicato solo
  al path `/admin/`, con restrizione IP a livello di NPM invece che di `ctrl-nginx`.

**Requisito da configurare al deploy reale**: prima di esporre pubblicamente questo stack,
scegliere una delle due opzioni e applicarla con la rete amministrativa reale (non inventata qui
per non introdurre un'allowlist falsa).

## 10. Procedura Portainer (passo-passo)

1. Verificare il prerequisito: la rete `proxy` esiste già su questo Docker Engine.
2. Decidere/preparare `CTRL_DATA_DIR` sull'host (es. `/srv/ctrl-solution`), proprietario e
   permessi coerenti con l'utente non-root del container backend (uid 10001).
3. Portainer → **Stacks** → **Add stack** → Git repository (o upload del contenuto di questo
   repository) → puntare a `docker-compose.yml` alla radice.
4. Impostare le **Environment variables** dello stack (gli stessi nomi di `deploy/.env.example`):
   `CTRL_DATA_DIR`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`,
   `POSTGRES_PASSWORD`, ecc.
5. **Deploy the stack**.
6. Verificare che i 4 container siano `healthy` (Portainer → Containers, colonna Health, o
   `docker compose ps`).
7. Controllare i log di `ctrl-backend` (migrazioni, bootstrap ruoli, avvio Gunicorn senza errori).
8. Verificare l'endpoint HTTP interno: da un altro container sulla rete `proxy` (o da NPM),
   `http://ctrl-nginx:8080/healthz` e `/health`.
9. Collegare Nginx Proxy Manager (§8).
10. **Upgrade**: aggiornare il codice (nuovo commit), poi in Portainer "Pull and redeploy" sullo
    stack (ricostruisce le immagini con il nuovo codice, `entrypoint.sh` applica le migrazioni).
11. **Prima di ogni upgrade**: eseguire `deploy/scripts/backup.sh` (§7). Non saltare questo passo:
    è l'unico modo per tornare indietro se l'upgrade introduce un problema.
12. **Rollback operativo**: se l'upgrade fallisce, ridistribuire l'immagine/il commit precedente
    da Portainer; se anche il database è stato alterato da una migrazione irreversibile, l'unica
    via è `deploy/scripts/restore.sh` con il backup fatto al punto 11.

## 11. Gunicorn: perché questi valori

```
--workers 3 --threads 2 --timeout 120
```

3 worker sincroni × 2 thread = 6 richieste concorrenti circa, adeguato al carico reale del
progetto (15 progetti nel portafoglio reale, pochi utenti concorrenti attesi — team Solution
Architecture). `--timeout 120` dà margine abbondante al rendering PDF sincrono (M4 IL-048: ~10s
nel caso sintetico estremo, 4-6s nel caso reale): un timeout troppo corto farebbe terminare il
worker proprio durante una generazione di report legittima. Nessuna coda introdotta (decisione
M5 Fase 1): se il rendering reale dovesse mai superare ~15s, la soglia di rivalutazione per una
coda è già definita in `docs/M5_ASSESSMENT.md` §7.

## 12. Sicurezza del container

- `ctrl-backend` gira come utente non-root (`uid 10001`), nessun privilegio aggiuntivo, nessun
  accesso al socket Docker.
- Nessun segreto nell'immagine: `DJANGO_SECRET_KEY`/`POSTGRES_PASSWORD` arrivano solo da
  variabili d'ambiente a runtime, mai `COPY`-ati né scritti in un layer.
- `.dockerignore` esclude `.git`, `.env`, `backend/tests`, `backend/requirements-dev*.txt`,
  `node_modules`, `.venv`, dati reali (`doc/`, `.docker-data/`): il contesto di build non porta
  nulla di superfluo o sensibile nelle immagini.
- `ctrl-frontend`/`ctrl-nginx`: immagini minimali (`nginx-unprivileged`, `nginx:alpine`), nessun
  segreto, configurazione nginx montata come file, non generata a runtime da input esterno.
- `ctrl-db`: solo sulla rete `default`, nessuna porta pubblicata.

## 13. Verifica eseguita su Docker Engine reale (M5 B2, IL-053 chiusa)

Tutto il gate B2 è stato **eseguito realmente** (non solo progettato) su un Docker Engine reale:
una VM Azure Ubuntu esistente, già operativa con Docker, Portainer, Nginx Proxy Manager e lo
stack SupplyHUB ("imola") in produzione. Lo stack CTRL è stato creato con project name dedicato
**`ctrl-solution`** e `CTRL_DATA_DIR` dedicato (`/home/imolaadmin/ctrl-solution/data`), mai
sovrapposto a SupplyHUB; SupplyHUB, Portainer e Nginx Proxy Manager sono rimasti operativi e
inalterati per tutta la verifica (controllato ad ogni passo). Risultati completi nel recap fornito
all'utente; qui solo i tre bug reali trovati e corretti, perché riguardano direttamente questi
artefatti:

1. **Bind mount non scrivibile dall'utente non-root** (`MEDIA_ROOT`, `/health` restava 503 per
   sempre): Docker crea i bind mount da host come `root:root`, non scrivibili dall'utente
   applicativo (`uid 10001`). Corretto facendo partire l'entrypoint come root solo per il `chown`
   dei path montati, poi droppando i privilegi con `gosu app` prima di eseguire qualunque comando
   (`deploy/Dockerfile.backend`, `deploy/scripts/entrypoint.sh`). Lo stesso chown deve tollerare un
   mount `:ro` (il backup decifrato letto da `restore.sh`) senza interrompere lo script.
2. **`docker compose exec` entra come root**: a differenza del processo principale (che passa
   sempre dall'entrypoint e da `gosu`), un `exec` separato (usato da `backup.sh` per lanciare
   `manage.py backup`) usa l'utente di default dell'immagine. I file del backup finivano
   `root:root` sul bind mount, e il cleanup del plaintext falliva silenziosamente per chi esegue
   lo script come utente non privilegiato. Corretto riportando la proprietà dei file all'utente
   host subito dopo il backup (`chown -R "$(id -u):$(id -g)"` via un secondo `exec --user root`).
3. **`restore` su uno schema non vuoto**: l'entrypoint esegue sempre `migrate` prima di qualunque
   comando; per un container di restore questo crea lo schema (incluso il trigger di
   immutabilità) **prima** che il dump SQL provi a ricrearlo, con un errore
   `function ... already exists`. Corretto in due punti: l'entrypoint salta
   migrate/bootstrap/collectstatic quando rileva `manage.py restore` nel comando; `restore.sh`
   svuota davvero lo schema (`DROP SCHEMA public CASCADE; CREATE SCHEMA public;`, solo sul
   database CTRL) prima di applicare il dump.

**Nota operativa** (non un bug, ma da tenere a mente al primo deploy): se `CTRL_DATA_DIR/backups`
viene creata dal primo `docker compose up` prima di eseguire mai `backup.sh`, Docker la crea come
`root:root` e l'utente che lancia `backup.sh` da host non può scriverci sotto (`mkdir` fallisce).
Soluzione: creare `CTRL_DATA_DIR/backups` a mano (`mkdir -p`) di proprietà dell'utente che eseguirà
i backup, **prima** del primo `docker compose up`, oppure correggerne la proprietà una volta con
`chown` se è già stata creata da Docker.

Risultati numerici chiave della verifica reale: build ~2 minuti (immagini 449MB/84MB/74MB);
rendering report nel container ~2.4-2.5s a run (dataset sintetico di test, 3 run) — **NO queue
confermata anche nel container** (IL-048); disaster restore end-to-end completato in ~27 secondi
(RTO target 4h, ampio margine); persistenza, upgrade/redeploy e restart verificati con dati
identici prima/dopo (confronto SHA-256 del PDF, conteggi DB); backup corrotto correttamente
rifiutato (checksum GPG, prima ancora della verifica SHA-256 applicativa).
