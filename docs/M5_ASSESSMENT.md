# M5 · Fase 1 — Hardening / Deployment Assessment

Analisi preliminare, nessun codice applicativo o infrastrutturale introdotto in questa fase.
Fonti esaminate: `STATO_SVILUPPO.md`, `00_DISCOVERY.md`, `ISSUE_LOG.md`, `HANDOVER_M4.md`,
`M4_REPORT.md`, `README.md`, `backend/config/settings/{base,dev,prod,test}.py`,
`backend/requirements*.txt`, `frontend/package.json`, modelli/viste di upload, download,
audit, autenticazione, healthcheck (`backend/core/views.py`, già presente).

## 1. Stato iniziale M5

Nessun artefatto di deploy nel repo (Dockerfile, compose, Makefile, systemd unit, nginx conf,
pipeline CI): confermato, coincide con `IL-020`. Esiste già una base di produzione non banale in
`backend/config/settings/prod.py` (HSTS, redirect HTTPS, cookie secure, nosniff, referrer policy,
X-Frame-Options DENY) e un healthcheck DB-only (`GET /health`). Mai eseguito un deploy reale: tutto
quanto segue è analisi statica del codice, non verifica operativa.

## 2. Definizione di "production ready" per questo progetto

Gate minimo e verificabile, senza Kubernetes né infrastrutture complesse:

1. Deploy ripetibile su una singola VM Linux da un commit pulito, con procedura scritta eseguibile
   da chi non ha partecipato allo sviluppo (bus factor).
2. Partenza da DB vuoto (migrazioni + bootstrap utenti) **e** da DB esistente (upgrade) entrambe
   testate.
3. Backup eseguito e **ripristino verificato** (DB + `MEDIA_ROOT`) su un ambiente separato.
4. Configurazione di produzione attiva per davvero: `DEBUG=False`, `SECRET_KEY` non di default,
   `ALLOWED_HOSTS`/`CSRF_TRUSTED_ORIGINS` espliciti, cookie `Secure`, HTTPS reale (anche
   self-signed in test).
5. Healthcheck esposto e osservato dal reverse proxy/systemd per il restart.
6. Smoke test post-deploy: login, generazione e download di un report PDF, un giro delle pagine
   principali.
7. Logging strutturato raccolto (anche solo su file/journal) e audit applicativo verificato.
8. Gate di test (backend, frontend, E2E) verde sul commit distribuito.

Non è richiesto: queue/worker asincroni, alta disponibilità, CDN, WAF, SSO reale (resta stub).

## 3. Strategia di deploy raccomandata

> **SUPERATO da una decisione successiva, non riaprire la raccomandazione sotto.** L'infrastruttura
> reale è stata resa nota dopo questa Fase 1: Azure Ubuntu VM con Docker, Portainer e Nginx Proxy
> Manager già pronti, gestiti esternamente a questo repository. Il target definitivo di M5 è
> **stack Docker/Portainer**, non systemd/nginx a livello host (vedi `deploy/README.md` per
> l'architettura realizzata in M5 B2). Il confronto sotto resta come traccia della Fase 1 — a
> quella data, senza conoscere l'infrastruttura reale, Docker non sembrava portare un vantaggio
> netto; con Portainer/Docker già disponibili e gestiti da altri, l'equazione cambia e Docker è la
> scelta giusta (riusa l'infrastruttura esistente invece di introdurne una parallela).

Confronto (storico, Fase 1, con l'ipotesi — poi superata — di una VM senza Docker/Portainer già pronti):

| | systemd + nginx | Docker Compose |
|---|---|---|
| Coerenza con filosofia progetto (semplice, niente over-engineering) | Alta | Media |
| Curva per chi mantiene (team Architecture, non SRE dedicato) | Bassa | Media (immagini, rete, volumi) |
| Debug diretto (log, file, DB) | Immediato | Richiede `exec`/volumi mappati |
| Riproducibilità dell'ambiente | Media (richiede uno script di provisioning) | Alta |
| Isolamento dipendenze di sistema | Basso | Alto |
| Costo di introduzione ora | Nullo (già c'è systemd ovunque) | Nuovo strumento da imparare/gestire |

Il progetto gira già su un solo processo Django (WSGI/gunicorn) + un solo DB Postgres + file
statici/media su disco: non ci sono più servizi da orchestrare, quindi Compose non porta un
vantaggio reale oggi. Da riconsiderare solo se si introducono più ambienti paralleli o un worker
(§7). Pacchetto raccomandato:

- `gunicorn` (già in `requirements.txt`) dietro **nginx** come reverse proxy/TLS-terminator e
  servitore di `STATIC_ROOT`/`MEDIA_ROOT` (con l'endpoint media comunque autenticato via Django,
  non servito direttamente da nginx — vedi §5).
- Unit `systemd` per il processo gunicorn (restart automatico, log su journal).
- PostgreSQL via package di sistema o container ufficiale separato (non serve Compose per questo).
- Script di deploy minimale (`deploy.sh` o simile): pull, venv, `pip install`, `migrate`,
  `collectstatic`, restart systemd — da scrivere in B2.
- Build frontend (`npm run build`) come step CI/deploy, artefatti statici serviti da nginx.

## 4. Security assessment

| # | Area | Stato attuale | Severità | Nota |
|---|---|---|---|---|
| 1 | `DEBUG` | `False` di default in `base.py`, forzato in `prod.py` | — | ok |
| 2 | `SECRET_KEY` | default insicuro in `base.py`, ma `prod.py` lo rende **obbligatorio** (`required=True`) | — | ok, verificare che l'env di deploy lo imposti davvero |
| 3 | `ALLOWED_HOSTS` | da env, nessun default permissivo in prod | — | ok |
| 4 | `CSRF_TRUSTED_ORIGINS` | da env, nessun default in prod (lista vuota se non settata) | MEDIUM | va documentato/validato al bootstrap: se vuoto, ogni scrittura da UI fallisce silenziosamente in modo confuso |
| 5 | Cookie `Secure/HttpOnly/SameSite` | `SESSION_COOKIE_HTTPONLY=True` sempre; `SESSION_COOKIE_SECURE`/`CSRF_COOKIE_SECURE` da env (default `True` in prod); `SameSite=Lax` | — | ok |
| 6 | HTTPS redirect/HSTS | `SECURE_SSL_REDIRECT`, `SECURE_HSTS_*` (1 anno, subdomains, preload) attivi in prod | — | ok, ma HSTS preload è irreversibile per il dominio: valutare se davvero si vuole preload **prima** di abilitarlo (BLOCKER se il dominio non è pronto per un impegno permanente) |
| 7 | Host validation / CSRF | `CsrfViewMiddleware` attivo, `APPEND_SLASH=False` coerente con le route API | — | ok |
| 8 | Login throttling | `ScopedRateThrottle` 10/min configurato, ma **non coperto da test** (disattivato in `settings.test`, IL-018) | MEDIUM | throttle teorico finché non è testato: un refactor futuro potrebbe romperlo senza che nessun test lo segnali |
| 9 | Upload (evidenze) | `FileField` libero (`evidences/%Y/%m/`), `ALLOWED_UPLOAD_EXTENSIONS` esiste solo per l'import Excel (`.xlsx`), non per le evidenze | HIGH | nessun controllo di estensione/tipo né limite dimensione specifico sulle evidenze caricate dagli utenti: solo i limiti globali `DATA_UPLOAD_MAX_MEMORY_SIZE`/`FILE_UPLOAD_MAX_MEMORY_SIZE`. Va verificato il model/serializer delle evidenze in M5 B1 |
| 10 | Dimensione upload | `MAX_UPLOAD_BYTES` 25MB (dev) / 10MB (prod) sui limiti Django globali | LOW | adeguato per Excel/evidenze tipiche; da confermare con i Lead |
| 11 | Path traversal | `upload_to` con pattern fissi (`%Y/%m/`), nomi gestiti da Django (`FileField` genera nomi univoci) | LOW | rischio teorico basso: Django già mitiga la maggior parte dei casi; non rilevata costruzione manuale di path da input utente |
| 12 | Download report | `GET /reports/:id/download`: verifica SHA-256 prima di servire, `nosniff`, filename sanitizzato, autenticato, audit `report.downloaded` | — | buona pratica già implementata (M4 B3) |
| 13 | Download evidenze | servite "solo da endpoint autenticato" per nota di progetto (IL-026) — da **verificare concretamente** che non esista un path statico diretto su `MEDIA_ROOT` servito da nginx in produzione | HIGH (da verificare) | se nginx in prod serve `/media/` direttamente, bypassa l'autenticazione Django: deve restare dietro una view autenticata o un meccanismo `X-Accel-Redirect` con controllo permessi a monte |
| 14 | Error disclosure | `EXCEPTION_HANDLER` custom (`problem_detail_handler`); `DEBUG=False` in prod evita stack trace | — | ok, da verificare che il formato "problem detail" non esponga dettagli interni (query, path assoluti) |
| 15 | Audit | `AdminAuditEvent` (azioni admin/import) + audit di dominio per Board/evidenze/report; nessun segreto nei `details` (dichiarato) | — | buona base, da estendere se emergono nuove azioni sensibili in M5 |
| 16 | Permissions/capability | Modello a capability con default per ruolo + override DB, `RESERVED_CAPABILITIES` non assegnabili (`imports.run`, `users.manage`, `privileges.manage`) | — | disegno solido; nessuna regression automatica sui permessi (da aggiungere al gate, §11) |
| 17 | Utenti demo | `seed_demo_users` **solo se `DEBUG`**: password nota (`ArchGate-Demo-2026!`) in chiaro in doc/env | BLOCKER se eseguito in prod | va vietato esplicitamente a livello di comando (già gated da `DEBUG`, ma verificare non sia bypassabile da riga di comando in un ambiente con `DEBUG=True` per errore) |
| 18 | CORS | `CORS_ALLOWED_ORIGINS=[]` in prod, nessuna origin permissiva | — | ok, ma `CORS_ALLOW_CREDENTIALS` non è impostato esplicitamente in prod (eredita da base/non settato): da fissare esplicitamente a `False`/non necessario se frontend e backend sono same-origin dietro lo stesso nginx |
| 19 | Dipendenze | nessun pinning esatto (`Django>=5.2,<6`, `reportlab>=5.1,<6`, ecc.): range aperti, non versioni esatte | MEDIUM | per un deploy ripetibile servono versioni risolte e congelate (lockfile `pip freeze` o `pip-tools`), non solo range |
| 20 | Dipendenze frontend | `package-lock.json` presente (da verificare sia committato e aggiornato) | LOW | verificare in B1 |
| 21 | Admin Django | `admin/` è montato e usa `LOGIN_URL="/admin/login/"` come login generale dell'app: **l'interfaccia admin di Django è esposta** | MEDIUM | va verificato chi può accedervi (solo superuser?) e se va esposta in prod o solo su rete interna/IP ristretto |
| 22 | SECRET_KEY management | letto da `.env` via `config.env`, `.env` è gitignored | — | ok come pattern; in prod serve un secret manager o perlomeno permessi file ristretti (`chmod 600`), da formalizzare nella procedura di deploy |

Non è security theater perché non rilevata, quindi non classificata come rischio: scansione
antimalware sugli upload (nota IL-026, consapevolmente fuori scopo: nessun requisito bancario
fornito in merito) e tagged PDF (decisione M4 già presa, non un rischio di sicurezza).

## 5. Strategia backup/restore e proposta RPO/RTO

**Lo snapshot del solo DB non basta**: `MEDIA_ROOT` contiene `evidences/` (upload utente) e
`reports/` (`ReportFile`, il cui `sha256` è registrato nel DB — un restore che disallinei DB e
file rompe la verifica di integrità ad ogni download). Backup deve essere **atomico tra i due**:

- **PostgreSQL**: `pg_dump` (formato custom `-Fc`) con cron giornaliero; eventualmente WAL
  archiving se si vuole un RPO sub-giornaliero (non necessario in M5, proponibile in futuro).
- **MEDIA_ROOT**: archivio incrementale (`rsync --link-dest` o `tar` giornaliero) sincronizzato
  **nella stessa finestra** del dump DB, per evitare disallineamenti tra `ReportFile.sha256` e il
  file su disco.
- **Retention dei backup**: proposta iniziale 14 giorni di backup giornalieri + 3 mensili, **da
  approvare** (nessun requisito bancario fornito).
- **Encryption**: i backup contengono dati di progetto interni, non dati personali sensibili di
  terzi noti finora; cifratura a riposo del backup (es. `age`/`gpg` su file finale, o storage già
  cifrato) è **raccomandata ma non bloccante** salvo diversa indicazione della sicurezza bancaria
  — **decisione da confermare**.
- **Procedura di restore**: script unico che (1) ferma l'app, (2) ricrea il DB da dump, (3)
  ripristina `MEDIA_ROOT` dallo stesso punto nel tempo, (4) esegue `migrate --check`, (5) smoke
  test (login, lettura di un report esistente, verifica hash). Un test "backup eseguito" senza
  restore non conta come gate (lo chiede esplicitamente anche il punto 11).
- **RPO/RTO proposti (valori tecnici iniziali, da approvare, non requisiti bancari dati)**:
  - RPO: 24h (backup giornaliero singolo ambiente di test/pre-produzione).
  - RTO: 4h (restore manuale guidato da procedura scritta, non automatizzato in M5).

## 6. Proposta di retention

| Categoria | Conservare | Per quanto | Archiviazione | Cancellazione | Implicazioni |
|---|---|---|---|---|---|
| `ReportSnapshot` | Sì, sempre (append-only) | Indefinito | N/A (già nel DB primario) | **Non prevista una DELETE applicativa**: violerebbe l'immutabilità voluta in M4 e il trigger PostgreSQL la impedisce comunque. Solo una procedura di espurgo manuale, fuori applicazione, con audit esplicito, potrebbe rimuovere righe molto vecchie — da valutare solo se lo spazio diventa un problema reale | Qualsiasi cancellazione rompe la tracciabilità (`payload_sha256` riferito da `ReportFile`) |
| `ReportFile` | Sì, il file binario | Più lungo possibile; se lo storage cresce troppo, valutare solo l'**archiviazione** (storage più lento/freddo) dei file più vecchi di N anni, non la cancellazione | Storage freddo per i file oltre soglia (proposta: 2 anni) | Idem: cancellare il file senza cancellare `ReportSnapshot` lascia un riferimento rotto; se mai necessario, serve un nuovo stato esplicito (es. `ARCHIVED`/`PURGED`) nel modello, non una DELETE silenziosa — **non implementare in M5 senza decisione esplicita** |
| `ImportBatch` / snapshot di rollback | Sì, il batch recente (rollback = solo ultimo batch, per design M2) | I batch vecchi non servono più al rollback (solo l'ultimo è utilizzabile) | Lo snapshot JSON dei batch vecchi può essere **potato** (già annotato IL-031) | I batch stessi (metadati: data, esito) possono restare per audit; solo il payload voluminoso va potato | Va fatto con un comando esplicito e audit, non una cron silenziosa |
| Audit (`AdminAuditEvent` e audit di dominio) | Sì | Proposta: 5 anni (coerente con esigenze di compliance tipiche, **da confermare con la banca**) | Dopo la soglia, esportazione su storage freddo prima di un'eventuale cancellazione | Cancellazione solo dopo export verificato | L'audit è la prova delle decisioni Board/chiusura: non va mai perso senza una politica approvata |
| Evidenze (file utente) | Sì | Legate al ciclo di vita del progetto/controllo; nessuna scadenza nota | N/A in M5 | Solo la rimozione già prevista dal dominio (Lead, motivo, audit `evidence.removed`, IL-022) | Nessuna cancellazione massiva automatica proposta |

Principio comune: **nessuna DELETE introdotta in M5 su dati che il dominio ha reso immutabili o
tracciati da audit**; dove serve contenere lo storage, la leva è l'archiviazione a freddo, non la
cancellazione. Ogni retention concreta (durate, soglie) è una proposta tecnica iniziale da
approvare, non un requisito bancario noto.

## 7. Performance assessment e decisione queue

Dati reali disponibili: dashboard ~329ms/15 progetti; PDF portafoglio reale ~4-6s/28 pagine;
scheda progetto <1s; caso sintetico estremo 48 progetti × 34 controlli ~10s/82 pagine (nota
`IL-048`, già classificata "accettabile per sincrono").

**Decisione: NO queue/worker in M5.** Nessuno dei numeri osservati si avvicina a soglie che
rendano il rendering sincrono inaccettabile (timeout HTTP tipici 30-60s). Soglia concreta
proposta: **se il rendering di un singolo report supera ~15 secondi in condizioni reali** (non il
caso sintetico estremo), riconsiderare una coda (Celery/RQ + Redis) — non prima. Introdurre
Celery/Redis ora aggiungerebbe un servizio, un broker e un worker da operare senza un bisogno
misurato: va contro la filosofia del progetto.

Altri punti performance, dall'analisi del codice:

- Query: M3 (`IL-039`) carica tutti i progetti e filtra in memoria — annotato "ok fino a centinaia
  di progetti", coerente con la dimensione reale del portafoglio (15 progetti). Non bloccante per
  M5.
- Paginazione: cursore standard (`StandardCursorPagination`, 50/pagina) su elenco progetti/report
  — adeguata.
- Heatmap/ranking (`IL-040`): pensati per decine di progetti, non paginati — coerente con la scala
  attuale, da rivedere solo se il portafoglio cresce di ordine di grandezza (nota, non bloccante).
- Storage PDF: file su disco via `MEDIA_ROOT`, nessuna query N+1 nota nel rendering (B2: "nessuna
  query, nessun import dalle API" nel renderer).
- Dashboard (`IL-041`): nessuna cache server-side, ricalcolo a ogni cambio filtro — accettabile sui
  volumi attuali.

**Benchmark M5 ripetibili proposti** (da eseguire in B3, con dataset reale):

1. Tempo di generazione report di portafoglio (reale) e scheda progetto, 3 run, media/mediana.
2. Tempo di risposta dashboard KPI con filtri default e con intervallo `365gg`/`ytd`.
3. Tempo di import Excel completo (già misurato implicitamente da `IL-019`, suite lenta ~3 min per
   via dell'history su 450 esiti: da ri-misurare isolato, non nella suite pytest).

## 8. Observability minima

- **Logging applicativo**: già JSON strutturato (`python-json-logger`, handler `stdout`) — basta
  raccoglierlo (journal/systemd già lo fa se gunicorn scrive su stdout, oppure redirect a file con
  rotazione `logrotate`). Nessuno stack pesante necessario (no ELK/Grafana in M5).
- **Request/error logging**: valutare l'aggiunta di un `request_id`/correlation id nei log (non
  presente oggi) per correlare una richiesta HTTP con le righe di log e con l'audit applicativo —
  utile ma non bloccante, proposta per B3.
- **Audit utente** (già esistente, M1-M4): azioni di dominio (Board, chiusura, import, report) —
  **distinto** dal logging applicativo, che copre invece errori/richieste/eccezioni tecniche. Non
  sovrapporli: l'audit è per la banca/compliance, il log applicativo è per chi opera il servizio.
- **Health endpoint**: **già presente** (`GET /health`, `backend/core/views.py`), verifica solo il
  DB oggi. Proposta B2: estenderlo a un controllo minimo di scrittura su `MEDIA_ROOT` (spazio/
  permessi) senza diventare un health-check pesante.
- **Spazio disco**: nessun controllo applicativo; da monitorare a livello di sistema (es. un
  controllo cron/systemd-timer separato, non nell'app) — proposta B3, non in app.
- **Error rate / tempo generazione PDF / stato backup**: non esiste oggi una vista aggregata;
  proposta minima per B3: un comando `manage.py` che riassume (ultimi N errori da audit
  `report.failed`/`report.integrity_failed`, tempo medio ultimi render, data dell'ultimo backup
  riuscito) — non un dashboard, un report testuale/JSON per operatore.

## 9. Dependency / supply-chain assessment

- **Backend**: `requirements.txt`/`requirements-dev.txt` con range (`>=X,<Y`), non versioni
  risolte esatte: per un deploy ripetibile serve generare un lock (`pip freeze` post-install o
  `pip-compile`) e congelarlo per il deploy, mantenendo i range nei file sorgente per gli
  aggiornamenti controllati. Nessun aggiornamento di versione va fatto in questa fase.
- `reportlab>=5.1,<6`: unica dipendenza "pesante" non standard Django; font Inter (OFL, licenza
  presente in `reports/render/assets/fonts/`) e logo PNG locali, nessuna dipendenza da servizio
  esterno per il rendering — buona postura di supply-chain (nessuna chiamata a servizi terzi a
  runtime per i report).
- `pypdf`, `pymupdf`: solo `requirements-dev.txt` (test/anteprima), correttamente esclusi da
  produzione.
- **Frontend**: `package.json` con versioni pinnate esatte (non caret `^`) per le dipendenze di
  runtime — buona pratica già in uso; verificare che `package-lock.json` sia committato e
  aggiornato (non verificato in questa fase, da fare in B1). Un'eccezione: `@axe-core/playwright`
  usa `^4.10.2` (solo dev/test, impatto basso).
- Nessuna dipendenza apparentemente inutilizzata rilevata a colpo d'occhio nelle liste; una verifica
  puntuale (`npm ls`/`pip check` + un controllo di import non usati) va fatta in B1, non assunta qui.
- **Controlli ripetibili proposti** (da introdurre in CI, non eseguiti ora): `pip-audit` (Python),
  `npm audit` (Node) come step non bloccante in prima battuta (report, non gate) finché non si
  stabilisce una soglia di severità accettata dal team.

## 10. Proposta CI/CD (pipeline minima, non implementata in questa fase)

Baseline proposta, eseguita su un runner CI (es. GitHub Actions/Azure DevOps, da scegliere in base
all'hosting del repo — non assunto qui):

| Step | Quando |
|---|---|
| `ruff check` (backend) | ogni commit/PR |
| `pytest` (backend, con Postgres di servizio) | ogni commit/PR |
| `eslint`/`prettier --check`, `tsc -b --noEmit`, `vitest run`, `vite build` (frontend) | ogni commit/PR |
| Playwright E2E | su PR verso `main` (più lento: non ad ogni commit) e su `main` |
| `pip-audit` / `npm audit` (report, non bloccante inizialmente) | su `main`, settimanale |
| Migrazioni (`migrate --check`/`makemigrations --check --dry-run`) | ogni commit/PR |
| Health check post-deploy | dopo il deploy |
| Smoke test (login, generazione+download report) | dopo il deploy |

Non implementare la pipeline in Fase 1: qui si propone solo la struttura, da realizzare in M5 B3.

## 11. Classificazione issue aperte

**A — da risolvere prima della chiusura M5:**

- `IL-018` (login throttle non testato): un gate di sicurezza non verificato automaticamente è un
  rischio diretto per il target M5.
- `IL-020` (deploy non scaffoldato): è l'oggetto stesso di M5.
- `IL-026` (backup di `MEDIA_ROOT`, nessuna scansione antimalware dichiarata nota): il backup va
  risolto in M5 (§5); la non-scansione resta una nota accettata, non un'azione.
- `IL-044` (limiti del trigger di immutabilità: non copre `TRUNCATE` né il superuser DB): da
  documentare esplicitamente nella procedura di hardening/accessi DB di produzione (chi ha
  credenziali superuser sul DB di prod deve essere un insieme minimo e noto).
- `IL-048` (performance rendering sincrono): già valutata qui (§7), decisione presa; da
  formalizzare come benchmark ripetibile in B3.
- `IL-050` (dipendenze, pinning): da risolvere nel lock di produzione (§9).

**B — utile ma non bloccante:**

- `IL-019` (suite lenta ~8-9 min, non ~3 min: il dato in issue log è di M1, oggi è più lenta per
  la crescita della suite — nota superata dai fatti, da aggiornare il testo dell'issue, non il
  comportamento).
- `IL-029` (migrazione volontaria di catalogo non implementata).
- `IL-032` (export Excel senza filtro periodo).
- `IL-040`/`IL-041` (scalabilità heatmap/dashboard, cache lato server): non rilevanti alla scala
  attuale (15 progetti).
- `IL-047` (rifiniture estetiche PDF).

**C — dato/processo organizzativo (non tecnico):**

- `IL-021` (nomi tecnici legacy `archgate`/`ag_*` non rinominati nel rebrand): decisione di
  prodotto, nessun impatto di sicurezza o funzionale; rimandabile a piacere.
- `IL-035` (readiness 15/15 ARANCIONE sui dati reali): è un fatto sui dati (go-live/verifiche non
  compilati), non un difetto applicativo.
- `IL-038` (storico non ricostruibile per prossima verifica/Board): decisione di dominio già presa
  e documentata, non un'azione.
- `IL-046` (apostrofo raddoppiato nei dati importati): correzione sorgente Excel, non codice.

**D — backlog futuro:**

- `IL-031` (potatura degli snapshot di rollback import vecchi): rimandabile, impatto solo
  sullo spazio occupato nel tempo.
- `IL-037` (IAA pooled, nota di spiegazione UI): cosmetico.
- `IL-039` (scalabilità motore KPI oltre centinaia di progetti): non attuale.
- `IL-043`/`IL-045` (vincoli già rispettati dal renderer M4, restano solo come documentazione).

`IL-039` e `IL-040`/`IL-041` compaiono sia in B che in D nella lista fornita dall'utente
(`IL-040`, `IL-041`): classificate qui come **B**, perché valgono come promemoria di scalabilità
da non perdere, non come puro backlog senza data.

## 12. Gate finale M5 (proposta)

Tutti i seguenti devono essere verdi prima di dichiarare M5 chiusa:

1. Suite backend (`pytest`) verde sul commit di release.
2. Suite frontend (lint, `tsc`, `vitest`, `build`) verde.
3. E2E Playwright verde.
4. Test espliciti sulla configurazione di produzione: `DEBUG=False`, `SECRET_KEY` non-default,
   cookie secure, HSTS, redirect HTTPS attivi quando `prod` è il settings module (nuovo test da
   scrivere in B1, oggi non esiste una verifica automatica di `prod.py`).
5. Test di regressione sui permessi/capability (nuova matrice ruolo × azione, oggi non esiste un
   test dedicato che enumera "chi può fare cosa" in un colpo solo — da scrivere in B1).
6. Backup eseguito **e restore eseguito e verificato** su un ambiente separato (non solo "il
   comando è girato senza errori": verifica dei dati e degli hash dopo il restore).
7. Migrazioni da database vuoto (ambiente pulito) verificate.
8. Migrazione/upgrade da un dump del DB di sviluppo/pre-produzione esistente verificata.
9. Deploy pulito su VM di test eseguito seguendo solo la procedura scritta (nessun intervento
   manuale non documentato).
10. Restart del servizio (systemd) verificato, incluso il comportamento dopo un riavvio della VM.
11. Healthcheck verificato (risponde 200 a sistema sano, 503 con DB non raggiungibile).
12. Smoke test: login con utente reale, generazione report portafoglio e scheda progetto, download
    verificato (hash), lettura dashboard.
13. Verifica concreta di `MEDIA_ROOT`: permessi, presenza nel backup, servito solo da endpoint
    autenticato (non da nginx direttamente) in produzione.
14. Test di un recovery ragionevole: simulare un arresto del processo applicativo (non del DB) e
    verificare il restart automatico via systemd senza intervento manuale.

## 13. Piano M5 per blocchi

**B1 — Production/security baseline**
- Obiettivo: rendere la configurazione di produzione verificata da test, non solo da lettura del
  codice; chiudere i buchi di sicurezza classificati A non legati al deploy fisico.
- Attività: test automatico su `settings.prod` (punto 4 del gate); test di regressione permessi/
  capability (punto 5); verifica e, se necessario, correzione dei controlli di estensione/
  dimensione sulle evidenze (§4.9); verifica upload/download evidenze non bypassabile da nginx
  (§4.13); lock delle dipendenze Python (§9); decisione formale su login throttle testato (chiude
  `IL-018`).
- Test: nuovi test backend su config prod, permessi, upload; suite esistente verde.
- Risultato verificabile: nuovi test committati e verdi; nessuna regressione.
- Issue chiuse: `IL-018`, parzialmente `IL-050`.
- Dipendenze: nessuna (può iniziare subito).

**B2 — Deploy + backup/restore**
- Obiettivo: procedura di deploy scritta e un restore verificato una volta.
- Attività: script di provisioning/deploy (systemd + nginx, §3); script di backup (DB + `MEDIA_ROOT`
  atomico, §5); procedura di restore documentata ed eseguita su una VM di test; estensione minima
  dell'healthcheck (`MEDIA_ROOT`, §8).
- Test: deploy pulito da zero su VM di test; migrazione da DB vuoto e da DB esistente; backup +
  restore con verifica hash/dati; restart systemd.
- Risultato verificabile: VM di test raggiungibile, report scaricabile dopo un deploy pulito;
  restore testato con evidenza scritta (quanti dati, quanto tempo, cosa verificato).
- Issue chiuse: `IL-020`, `IL-026`.
- Dipendenze: B1 (config di prod verificata) consigliato prima, non strettamente bloccante.

**B3 — CI/observability/performance/retention**
- Obiettivo: automazione del gate e politiche operative scritte (non solo eseguite a mano).
- Attività: pipeline CI minima (§10); benchmark performance ripetibili (§7) con decisione queue
  confermata; politica di retention scritta e approvata per le categorie del §6 (nessuna DELETE
  implementata su dati immutabili); correlation id nei log (opzionale); comando di riepilogo
  operativo (errori/tempi render/stato backup, §8).
- Test: pipeline eseguita almeno una volta su un commit reale; benchmark eseguiti e documentati.
- Risultato verificabile: pipeline CI verde su un PR di prova; documento di retention approvato;
  numeri di benchmark in `docs/M5_ASSESSMENT.md` o un nuovo `M5_PERFORMANCE.md`.
- Issue chiuse: `IL-048` (formalizzata), eventualmente `IL-019` (testo aggiornato).
- Dipendenze: B1 e B2 completati (la pipeline deve poter eseguire un deploy di smoke).

**B4 — Full verification + release/handover**
- Obiettivo: eseguire l'intero gate finale (§12) end-to-end e produrre l'handover di M5.
- Attività: esecuzione completa del gate (tutti i 14 punti); fix di eventuali difetti emersi;
  `docs/HANDOVER_M5.md`; aggiornamento `STATO_SVILUPPO.md` e `ISSUE_LOG.md`.
- Test: gate finale §12 completo.
- Risultato verificabile: deploy pulito, riavvio, backup/restore, smoke test tutti eseguiti e
  documentati con esito; recap finale all'utente per approvazione.
- Issue chiuse: chiusura formale di quelle classificate A ancora aperte.
- Dipendenze: B1, B2, B3.

Nessuna micro-suddivisione ulteriore proposta: 4 blocchi coprono l'intero scopo richiesto senza
frammentare eccessivamente.

## 14. Decisioni che richiedono conferma

1. **HSTS preload** (§4.6): impegno permanente e difficile da revocare per il dominio reale — va
   confermato prima di abilitarlo in produzione, o disattivato (`SECURE_HSTS_PRELOAD=False`) finché
   non si è certi.
2. **Retention e archiviazione** (§6): durate proposte (backup 14gg+3 mensili; audit 5 anni;
   archiviazione `ReportFile` oltre 2 anni) sono valori tecnici iniziali, non requisiti bancari
   noti — da approvare o correggere.
3. **RPO/RTO** (§5): 24h / 4h proposti come valori tecnici iniziali per un ambiente di
   test/pre-produzione, non per produzione bancaria piena — da confermare o alzare il livello di
   servizio richiesto.
4. **Cifratura dei backup**: raccomandata ma non implementata di default — da confermare se
   obbligatoria per policy bancaria.
5. **Esposizione di Django admin** (§4.21) in produzione: da decidere se mantenerla (con accesso
   ristretto) o disabilitarla del tutto.
6. **Scelta dello strumento CI** (§10): GitHub Actions o altro, in base a dove è ospitato il
   repository — non assunto in questa analisi.
7. **Scansione antimalware sugli upload**: consapevolmente esclusa dallo scopo (nessun requisito
   fornito) — confermare che resti fuori scopo.

## 15. Stima di avanzamento complessivo del progetto

Sul piano a milestone M0-M5: **M0-M4 chiuse e approvate (5 milestone su 6) = ~80-85%** del piano
originale. M5 (hardening/deploy) resta l'unica milestone aperta ed è, per sua natura, meno
voluminosa in codice applicativo ma significativa per poter dichiarare il prodotto distribuibile:
stima **M5 pesa un ulteriore 10-15%** del progetto complessivo. **Stima complessiva: ~85% del
progetto completo**, con il restante 15% concentrato nella messa in produzione reale (deploy,
backup/restore verificati, CI, chiusura delle issue di sicurezza classificate A).

## 19. M5 B2 — Docker/Portainer deploy + backup/restore: risultato

Target reale (sostituisce la raccomandazione storica del §3): **Azure Ubuntu VM + Docker +
Portainer + rete Docker esterna "proxy" + Nginx Proxy Manager esterno**. Architettura, Dockerfile,
compose, script operativi e procedura Portainer completi in `deploy/README.md` (non duplicati
qui).

**Fatto e verificato per davvero in questa sessione** (nessun Docker Engine disponibile sulla
macchina usata, quindi il perimetro verificabile era quello eseguibile senza di esso):

- `manage.py backup`/`manage.py restore` eseguiti contro il PostgreSQL di sviluppo reale di
  questo progetto (non simulato): backup del DB reale, restore su un database dedicato
  usa-e-getta con verifica che i dati tornino identici (`SELECT count(*)` coincide), e verifica
  che un backup con un byte alterato nel dump venga **rifiutato** dal restore (SHA-256).
- Cifratura GPG eseguita realmente (chiave di prova generata ad hoc): round-trip
  encrypt→decrypt byte-identico con gli stessi comandi usati in `deploy/scripts/backup.sh`/
  `restore.sh`.
- `docker-compose.yml`/`docker-compose.override.yml`: validità YAML verificata (parser Python).
- Tutti gli script shell (`entrypoint.sh`, `backup.sh`, `restore.sh`, `smoke.sh`): verifica di
  sintassi (`sh -n`), nessun errore.
- Frontend: `npm run build` (lo stesso comando eseguito dal build stage di
  `deploy/Dockerfile.frontend`) e `tsc -b --noEmit` eseguiti con successo sul codice reale.
- Suite backend completa (407 test) e `ruff check .`: verdi dopo tutte le modifiche di B2.

**Non eseguito, perché richiede un Docker Engine reale** (IL-053, da fare prima di chiudere M5,
idealmente in B4 su un host con Docker): `docker compose build` delle 3 immagini applicative,
l'avvio reale dei 4 container e la verifica del loro stato "healthy", i test funzionali dentro lo
stack (login, dashboard, import, generazione/download report, upload/download evidenza), il test
di persistenza (`docker compose down` senza `-v` poi `up`), il disaster-restore test end-to-end
completo (§29 della richiesta), il test da database vuoto e di upgrade **dentro i container**, e
un'eventuale scansione Trivy delle immagini. Questo documento non dichiara verificato nulla di
questa lista: resta esplicitamente da fare.

Decisioni confermate in B2 (coerenti con la Fase 1, §16): nessuna location `/media/` su
`ctrl-nginx` (le evidenze/report si scaricano solo dagli endpoint Django autenticati); Gunicorn
`--workers 3 --threads 2 --timeout 120` (margine sui tempi reali di rendering PDF, M4 IL-048);
`POSTGRES_INITDB_ARGS` con `--locale=C` (verificato sul DB di sviluppo reale, non copiato da
SupplyHUB senza controllo — IL-054); Django admin mantenuto con autenticazione obbligatoria, ma
restrizione di rete non implementata in questo blocco perché la rete amministrativa reale non è
nota (documentate le due opzioni percorribili in `deploy/README.md` §9).

## 20. M5 B2 — Verifica reale su Docker Engine (chiusura IL-053)

Il gate completo di B2 è stato eseguito **realmente** su un Docker Engine reale: una VM Azure
Ubuntu esistente (già operativa con Docker, Docker Compose v5.7.0, Portainer, Nginx Proxy
Manager, e lo stack SupplyHUB "imola" in produzione). Stack CTRL creato con project name
dedicato `ctrl-solution` e `CTRL_DATA_DIR` dedicato, mai sovrapposto a SupplyHUB. SupplyHUB,
Portainer e Nginx Proxy Manager sono rimasti operativi e inalterati per tutta la verifica
(controllato prima/dopo ogni passo distruttivo).

**Risultati**: build ~2 minuti (immagini backend 449MB, frontend 84MB, nginx 74MB); avvio da
database vuoto con i 4 container `healthy`; isolamento di rete confermato (`ctrl-db`/
`ctrl-backend`/`ctrl-frontend` solo su `ctrl-solution_default`, solo `ctrl-nginx` anche su
`proxy`, nessuna porta pubblicata sull'host, raggiungibilità di `ctrl-nginx:8080` confermata
realmente da `nginx-proxy-manager` via DNS e `curl`); test applicativi completi (login,
dashboard, un progetto sintetico dichiarato come tale, 3 generazioni di report di portafoglio +
1 scheda progetto, download con verifica SHA-256 — identico su disco e via API, upload/download
di un'evidenza sintetica byte-identico); persistenza verificata con `docker compose down` (senza
`-v`) e `up` (dati, snapshot, file, evidenza e SHA-256 tutti invariati); **disaster restore
end-to-end completato in ~27 secondi** (RTO target 4h, ampio margine) con dati e SHA-256 identici
prima/dopo; un backup manomesso (copia alterata, mai il backup originale) correttamente rifiutato
già alla decifratura GPG; upgrade/redeploy (rebuild + `--force-recreate`) e restart singolo/
completo dello stack con recovery automatico; scansione Trivy eseguita via container (nessuna
installazione sull'host) sulle 3 immagini — la maggioranza dei finding HIGH/CRITICAL sono nei
package di sistema delle immagini base (Debian/Alpine), non nel codice applicativo; un HIGH con
fix disponibile (`setuptools`, nel livello Python base, non invocato a runtime) segnalato per un
futuro aggiornamento dell'immagine base, nessun aggiornamento massivo eseguito ora.

**Tre bug reali trovati e corretti** durante questa verifica (dettaglio completo in
`deploy/README.md` §13, non duplicato qui): permessi dei bind mount da host non scrivibili
dall'utente non-root (corretto con `gosu`, pattern standard); `docker compose exec` che entra
come root invece che come l'utente applicativo, causando un cleanup del plaintext di backup
fallito silenziosamente (corretto riportando la proprietà dei file); `manage.py restore` che
falliva su un database già migrato dall'entrypoint, perché il dump SQL ricrea lo schema da zero
(corretto saltando le migrazioni per il comando di restore e svuotando lo schema prima di
applicare il dump).

**IL-020, IL-026, IL-048, IL-053 chiuse con questa verifica reale**, non solo progettata.

## 21. Esposizione HTTPS reale — bloccata su DNS e credenziali NPM (completato tutto il resto)

Tentativo di pubblicare CTRL Solution su `https://ctrl-solution-bmed.italynorth.cloudapp.azure.com`
dietro Nginx Proxy Manager (NPM), sullo stesso host Docker già verificato in M5 B2 §20
(SupplyHUB "imola", Portainer, NPM — tutti rimasti operativi e inalterati).

**Completato e verificato**:

- Baseline di produzione reale su Django applicata e verificata: `DJANGO_ALLOWED_HOSTS` e
  `CSRF_TRUSTED_ORIGINS` aggiornati con l'hostname target; `COOKIE_SECURE=True`,
  `SECURE_SSL_REDIRECT=True` attivati (nessun indebolimento della baseline M5 B1); verificato che
  `/health` risponde 301 senza `X-Forwarded-Proto: https` (corretto: un client diretto non è
  HTTPS) e 200 con l'intestazione che NPM invia davvero; `ctrl-nginx` propaga correttamente
  `X-Forwarded-Proto`/`X-Forwarded-For`/`Host` (nessuna modifica necessaria, già corretto dal
  design B2). `docker compose ps` dopo la ricreazione di `backend`/`nginx`: tutti healthy.
- `deploy/scripts/smoke.sh` aggiornato per simulare l'intestazione che NPM invia davvero
  (`X-Forwarded-Proto: https`), non per bypassare il redirect: senza questo i controlli interni
  fallivano con la nuova baseline, correttamente.
- Account applicativo `gianvito.admin` creato con ruolo `admin` (17 capability, tutte quelle del
  ruolo), **`is_staff=False`/`is_superuser=False` verificati** (non Django superuser): login via
  API riuscito, `/api/v1/auth/session` riporta `roles: ['admin']`, dashboard raggiungibile,
  `/admin/` Django risponde 302 (redirect al login admin, nessun accesso) con questo account —
  esattamente la separazione voluta in M5 B1 tra ruolo applicativo e privilegi Django. Password a
  28 caratteri generata localmente, trasferita una sola volta nel container per impostarla via
  `User.set_password()` (hash verificato, mai scritto a mano), poi rimossa sia dall'host che dal
  container; mostrata una sola volta nella consegna all'utente, non salvata in alcun file
  versionato né in log persistenti.
- Sanity check SupplyHUB (solo lettura): `https://imola-bmed.italynorth.cloudapp.azure.com/`
  risponde 200, `http://` risponde 301 (redirect a HTTPS) — nessuna regressione.

**Bloccato, nessun workaround inventato** (come richiesto):

1. **DNS**: `ctrl-solution-bmed.italynorth.cloudapp.azure.com` **non esiste** (NXDOMAIN,
   verificato sia dal resolver locale sia da `8.8.8.8`). Gli hostname Azure nel formato
   `<label>-bmed.italynorth.cloudapp.azure.com` sono il **DNS name label di una specifica risorsa
   Public IP** di Azure (un'etichetta per risorsa): `imola-bmed` risolve verso lo stesso IP di
   questa VM (`172.213.241.102`, già usato dalla risorsa Public IP esistente), mentre
   `portainer-bmed` e `proxy-bmed` risolvono verso **IP pubblici diversi** — sono label di
   risorse Public IP differenti, non voci arbitrarie di una zona DNS generica che chiunque possa
   popolare. Non ho credenziali/accesso al piano di gestione Azure (nessun `az` autenticato
   disponibile in questa sessione) per crearne una nuova o modificarne una esistente.
   **Azione esatta richiesta all'utente**: nel portale Azure (o con `az` autenticato), creare una
   nuova risorsa Public IP associata alla NIC di questa VM (o una configurazione IP secondaria),
   impostarne il **DNS name label** a `ctrl-solution-bmed`, e verificare che il traffico su quella
   nuova IP raggiunga comunque NPM (porte 80/443) sulla stessa VM — comando indicativo:
   `az network public-ip create --resource-group <rg> --name ctrl-solution-pip --dns-name ctrl-solution-bmed --location italynorth`
   seguito dall'associazione alla NIC della VM. **Non ho toccato** `imola-bmed`/`portainer-bmed`/
   `proxy-bmed`. In alternativa, più semplice: usare un hostname su un dominio che l'utente già
   controlla altrove (un normale record A verso `172.213.241.102`), evitando del tutto il
   meccanismo dei DNS label di Azure.
2. **Credenziali Nginx Proxy Manager**: non ho le credenziali di accesso all'interfaccia/API di
   NPM (GUI raggiungibile solo su `127.0.0.1:81` via tunnel SSH, nessuna credenziale salvata in
   chiaro sull'host, correttamente). Creare un Proxy Host "a mano" modificando il database SQLite
   di NPM bypasserebbe il modello di configurazione supportato (esplicitamente escluso dalle
   istruzioni). **Azione richiesta all'utente**: aprire un tunnel SSH verso `127.0.0.1:81` sulla
   VM, accedere alla GUI di NPM con le proprie credenziali amministrative, e creare un nuovo
   Proxy Host con `Domain Name=ctrl-solution-bmed.italynorth.cloudapp.azure.com` (o l'hostname
   scelto), `Forward Hostname=ctrl-nginx`, `Forward Port=8080`, `Scheme=http` — **solo dopo** che
   il punto 1 (DNS) è risolto, altrimenti anche la richiesta del certificato Let's Encrypt
   fallirebbe.

Nessun tentativo di Let's Encrypt è stato eseguito (dipende da entrambi i blocchi sopra: senza
DNS risolto la validazione HTTP-01 fallirebbe comunque, e senza il Proxy Host creato non c'è
nulla da proteggere con un certificato).

## 22. IL-056 risolta — esposizione HTTPS reale raggiunta

L'utente ha risolto autonomamente entrambi i blocchi del §21 (DNS e credenziali NPM), usando
l'hostname reale **`ctrl-solution.italynorth.cloudapp.azure.com`** (diverso da quello ipotizzato
in Fase 1, `ctrl-solution-bmed...`). Al primo accesso l'app rispondeva `400 Bad Request`: non un
problema di rete/TLS/NPM (tutta la catena instradava correttamente, come confermato dal fatto che
la risposta veniva già dal nostro Django), ma `DJANGO_ALLOWED_HOSTS`/`CSRF_TRUSTED_ORIGINS`
sull'`.env` dello stack erano ancora impostati sul vecchio hostname ipotizzato. Corretto
allineandoli al nome reale (entrambi gli hostname restano accettati), `ctrl-backend` ricreato.

Verificato dall'esterno, con l'HTTPS pubblico reale: `GET /` → 200; `GET /health` → 200
(`database: ok`, `media_root: ok`); `GET /api/v1/auth/session` senza cookie → 401
`session_expired` (comportamento corretto, non più un errore di host). CTRL Solution è quindi
**realmente raggiungibile in HTTPS** su `https://ctrl-solution.italynorth.cloudapp.azure.com`.

## 23. M5 B3 — Retention formalizzata (completa la proposta di Fase 1, §6)

Nessuna cancellazione aggressiva introdotta in questo blocco; solo la formalizzazione già
richiesta, con le due categorie che in Fase 1 restavano implicite.

| Categoria | Retention | Cancellazione | Nota |
|---|---|---|---|
| Backup (DB+MEDIA_ROOT cifrati) | 14 giornalieri + 3 mensili | Automatica, solo sui backup fuori retention (`deploy/scripts/backup.sh`) | Mai l'unico backup rimasto (lo script non cancella se è il solo presente) |
| `ReportSnapshot` | Indefinita | **Nessuna**, nemmeno manuale (trigger PostgreSQL + controllo applicativo, M4) | Confermato, non violato in M5 |
| `ReportFile` | Indefinita | **Nessuna automatica** M5; eventuale archiviazione a freddo oltre 2 anni resta solo una proposta futura (Fase 1 §6) | Idem |
| Audit (`AdminAuditEvent`) | Proposta 5 anni | Nessuna in M5 | **Da validare con policy aziendale**, non una decisione presa qui |
| **`ImportBatch` (nuovo, M5 B3)** | Metadati (filename, stato, report, date) indefiniti; il campo `snapshot` (payload JSON per il rollback, IL-031) ha senso solo per **l'ultimo batch APPLIED** — `rollback_blockers` già impedisce il rollback di un batch non più ultimo | **Nessuna cancellazione automatica implementata qui.** Proposta per un futuro comando esplicito (`manage.py prune_import_snapshots`, non scritto in questa sessione): svuota `snapshot` dei batch che non sono più l'ultimo APPLIED, lascia metadati e audit intatti | Coerente con l'audit esistente (`import.*`); non tocca `ReportSnapshot`/trigger M4 |
| **Evidenze (nuovo, M5 B3)** | Legate al ciclo di vita del progetto/controllo: nessuna scadenza propria. Se il progetto viene **archiviato** (M5 B2.2) le evidenze restano (lo storico non si altera); se un giorno venisse **eliminato** (solo quando non ha storico, quindi mai con evidenze — `deletion_blockers` lo impedisce) sarebbero comunque cancellate in cascata, mai da una policy di retention a tempo | **Nessuna cancellazione aggressiva**: la sola rimozione prevista resta quella già esistente (Lead, motivo, audit `evidence.removed`, IL-022), mai automatica | Nessuna relazione diretta con `ReportFile`: un report include metadati delle evidenze (§M4), non il file stesso |

Nessuna di queste proposte viola il trigger di immutabilità M4: `ImportBatch`/`Evidence` sono
modelli distinti da `ReportSnapshot`/`ReportFile`, mai toccati dal trigger.

## 24. M5 B3 — Risultato (CI, observability, performance, supply chain)

**IL-051 (npm audit, parziale)**: `react-router-dom` aggiornato `6.27.0` → `6.30.6` (fix non-major,
trascina `react-router`/`@remix-run/router`): i finding HIGH/CRITICAL su questo pacchetto sono
risolti, verificato con `npm audit` prima/dopo. `zod` **non aggiornato**: l'unica versione con
fix (`4.6.6`) richiede un major (`3.x`→`4.x`), esplicitamente escluso da questo blocco. Rischio
residuo **documentato e valutato a impatto pratico basso**: la validazione `zod` in CTRL
Solution avviene solo lato client (form/risposte API fidate), l'enforcement reale (dimensioni,
tipi) resta lato Django; un attacco richiederebbe comunque un payload che il backend ha già
validato o rifiutato prima. Inserito in allowlist esplicita e motivata in `ci/run-security.sh`,
non silenziato: **IL-051 resta aperta** solo per questo residuo, da richiudere con un futuro
major bump pianificato, non con un fix oggi.

**Supply chain**: `pip-audit` runtime e dev → nessuna vulnerabilità nota (eseguito con gli stessi
strumenti di M5 B1, rimossi dopo l'uso per non restare come dipendenza permanente del venv).
`pip check` pulito. `npm audit` dopo il fix: 21 avvisi (2 critical, 5 high, 12 moderate, 2 low);
tutti i critical/high restanti sono **solo dev** (vite/vitest/playwright/postcss/tinypool) tranne
`zod` (runtime, allowlisted e motivato sopra).

**CI vendor-neutral**: `ci/run-backend.sh`, `run-frontend.sh`, `run-security.sh`, `run-e2e.sh`,
`run-deploy-checks.sh`, `run-all.sh` — nessun provider assunto, **eseguiti realmente in questa
sessione** (non solo scritti): backend 416 test verdi, frontend lint/typecheck/vitest/build
verdi, security con la politica runtime/dev descritta in `ci/README.md`. Nessun file
`.github/workflows/*` committato: la scelta del provider resta aperta.

**Observability**: `manage.py status_report` (nuovo, non distruttivo, eseguito realmente:
versione/release, migrazioni pendenti, DB, MEDIA_ROOT con spazio disco, ultimo backup se
`BACKUP_DIR` è visibile da questo ambiente, numero di report FAILED) — testato sia senza backup
disponibile sia con un backup reale generato al volo. Logging applicativo del rendering PDF
(`reports.render`, JSON strutturato su stdout, **distinto dall'audit utente** `AdminAuditEvent`):
durata e pagine per ogni rendering, riuscito o fallito. Nessun Prometheus/Grafana/ELK introdotto:
stdout/stderr dei container resta il modello.

**Performance (benchmark reale, `backend/scripts/benchmark_m5_b3.py`, dataset reale 15
progetti)**: dashboard KPI (`load_portfolio`+`compute_dashboard`) ~0,07s medi, **7 query fisse**
indipendenti dal numero di progetti; report di portafoglio ~4,8-5,2s/28 pagine; scheda progetto
~1,1-1,3s/5 pagine — coerenti con i numeri già noti di M4 B2 e M5 B2 (container, dataset
sintetico, ~2,4-2,5s). **Decisione queue confermata: NO**, i report reali restano stabilmente
sotto i 15s di soglia; nessun Redis/Celery introdotto.

**Retention**: formalizzata in §23 (`ImportBatch`, Evidenze — le due categorie che restavano
implicite in Fase 1).

## 25. M5 B2.2 Blocco B — Database & Backup: risultato

Principio applicato: **UI = visibilità/richiesta di operazioni sicure; CLI/operatore = operazioni
distruttive reali**. Nessuna eccezione a questo principio in questo blocco.

**Implementato**: `backend/domain/system_admin.py` (stato DB/MEDIA_ROOT, backup applicativo,
verifica integrità, piano di ripristino, riepilogo report/import — riusa `manage.py backup`,
nessuna duplicazione di pg_dump/manifest/SHA-256), `backend/api/system_views.py` (4 view, tutte
`CanManageBackups`), `backend/core/management/commands/reset_test_environment.py` (CLI-only),
`frontend/src/features/admin/DatabaseBackupPanel.tsx` (nuova sezione in Amministrazione).

**Due backup, mai confusi**: applicativo (questo blocco, in chiaro, verificabile da qui) vs
operativo cifrato (`deploy/scripts/backup.sh`, M5 B2, chiave dell'operatore — mai in questo
container). La UI lo dichiara esplicitamente in un avviso visibile, non lo finge equivalente.

**Perimetro del reset, analizzato come richiesto**: progetti+cascata (sessioni, esiti, evidenze,
debiti, Board, chiusure, link, controlli), anagrafiche, import batch. **Mai**: utenti/ruoli/
capability, catalogo, parametri KPI, audit, `ReportSnapshot`/`ReportFile`. Un progetto con almeno
un report generato resta protetto dal vincolo `PROTECT` già esistente (M4): il comando lo
**rileva, salta e segnala** nel report finale — non tenta mai di disattivare o bypassare il
trigger. Questo è il limite esatto, documentato come richiesto, non un workaround.

**Bug reali trovati e corretti** (non solo nuove funzionalità): logica di verifica integrità
ambigua; il controllo ambiente del comando reset si basava su `settings.DEBUG`, che il test
runner di Django forza sempre a `False` — reso robusto controllando il settings module attivo
invece; due violazioni WCAG reali (trovate dall'E2E con axe-core, non ipotizzate) per elementi
`<dt>/<dd>`/`<p>` fuori da una struttura `<dl>` valida.

**Verifiche di sicurezza esplicite** (punto 23 della richiesta): nessuna chiave privata nel
repository (`grep` su pattern PEM/PGP, nessun risultato), nessun socket Docker montato o
referenziato, nessun endpoint HTTP esegue restore/reset (verificato sia per assenza nel routing
sia con un test che tenta rotte plausibili e riceve 404), reset impossibile con
`config.settings.prod` attivo (verificato con un test dedicato).

**Test**: 25 backend, 8 frontend, 2 E2E (ambiente usa-e-getta `archgate_e2e`, mai l'istanza Azure
attiva). Il reset distruttivo reale è stato eseguito solo via `pytest` (database di test
disposable di Django, mai un ambiente persistente), mai nell'E2E standard, come richiesto.

Regressione finale: backend 445/445, frontend lint/tsc/vitest(56)/build verdi, security
pip-audit+npm audit verdi (nessun nuovo rischio rispetto a M5 B3).

## 26. M5 B4 — Final Release Gate: risultato

**Fase A (finalizzazione)**: nessuna nuova feature, nessun TODO tecnico bloccante trovato
(`backend/`, `frontend/src`). Revisione statica di `docker-compose.yml`/`deploy/Dockerfile.*`/
`deploy/.env.example`: coerenti con la verifica reale di M5 B2 (IL-053), nessuna modifica
necessaria; confermato che `ALLOW_TEST_RESET`/`BACKUP_DIR` non compaiono in nessun file del
deploy di produzione.

**Fase B (unica regressione finale)** — eseguita una sola volta, nessun riciclo:

- Backend: `ruff check .` pulito; `pytest -q -p no:cacheprovider` → **445 passed** in 452.85s.
- Frontend: `eslint`+`prettier` (via `npm run lint`) puliti; `tsc -b --noEmit` pulito; `vitest
  run` → **56 passed** (7 file); `vite build` pulito (763 KB minificato / 223 KB gzip, un solo
  chunk oltre 500KB — warning non bloccante, nessun code-splitting richiesto in M5).
- E2E: `npm run e2e` → **20 passed** in 4.0m, incluse le 2 nuove `database-backup.spec.ts`
  (M5 B2.2 Blocco B).
- Security: `pip check` pulito; `pip-audit` su `requirements.txt` e `requirements-dev.txt`:
  **nessuna vulnerabilità nota**; `npm audit --omit=dev`: 5 avvisi, tutti non bloccanti —
  `zod` (IL-051, major richiesto), `react-router`/`react-router-dom` (**nuovo**, IL-061, major
  richiesto, stessa classe di `zod`), `postcss` (transitivo di build via `tailwindcss`, mai nel
  bundle servito al browser), `i18next` (DoS via deep-merge, nessun percorso con input utente in
  questo progetto). Tutti gli altri avvisi del `npm audit` completo (eslint, typescript-eslint,
  vite, vitest, playwright, tinypool, minimatch) sono `devDependencies`, non raggiungono la
  build di produzione.
- Deploy: revisione statica soltanto (nessuna ri-verifica reale su Azure/Docker Engine, non
  richiesta e non eseguita per costruzione del blocco — M5 B2/IL-053 resta il riferimento reale).

**Nessun blocker (categoria A)**. Issue log aggiornato con IL-061 (nuovo residuo, non bloccante)
e IL-062 (chiusura formale del gate). Documentazione finale: `docs/HANDOVER_M5.md` (nuovo),
`docs/STATO_SVILUPPO.md` e `README.md` aggiornati allo stato finale.

**M5 CLOSED — 100%. PROJECT RELEASE READY — 100%.** Nessun deploy eseguito sulla VM Azure in
questo blocco: decisione separata, successiva a questa chiusura.
