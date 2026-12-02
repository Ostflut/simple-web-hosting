# Node Web Runtime – experimentell

Dieses AMD64-Add-on startet **eine eigene, vertrauenswürdige Node.js-Anwendung** aus GitHub. Es ist noch nicht auf Home Assistant OS getestet. Es benötigt weder Docker-Socket noch Home-Assistant- oder Supervisor-API; der Schutzmodus soll aktiviert bleiben. Ein Add-on pro Anwendung bietet getrennte private `/data`-Verzeichnisse. Es besteht keine garantierte Netzwerkisolation: Anwendungen können möglicherweise Home Assistant und andere Dienste im lokalen Netz erreichen. Keine fremden oder ungeprüften Repositories verwenden.

## Installation und Konfiguration

Das Repository im Home-Assistant-Add-on-Store hinzufügen, „Node Web Runtime (experimentell)“ installieren und konfigurieren:

```yaml
repository: https://github.com/USER/REPO.git
branch: main
token: ''
interval: 300
health_path: /health
environment:
  - SESSION_SECRET=ein-langes-zufaelliges-geheimnis
```

Für ein öffentliches Repository `token` leer lassen. Für ein privates einen GitHub Fine-grained Token mit **Contents: Read-only** ausschließlich für dieses Repository verwenden. Die Add-on-Konfiguration und Backups enthalten Zugangsdaten: Zugang beschränken, Geheimnisse nie ins Repository übernehmen. `environment` enthält Einträge `NAME=WERT`; `PORT`, `DATA_DIR`, `HOME`, `PATH` und bestimmte Laufzeitvariablen sind reserviert. Build-Skripte erhalten die Anwendungsvariablen; Dependencies und Build-Skripte müssen vertrauenswürdig sein. Der GitHub-Token wird den Build- und Anwendungsprozessen nicht als Umgebungsvariable übergeben.

Das Add-on starten und das Protokoll prüfen. `health_path` muss bei erfolgreichem Start einen HTTP-Erfolg liefern, z. B. `/health`. Der Dienst wird intern auf Port 8080 angeboten. Anschließend im Add-on „Simple Web Hosting“ unter `proxy_sites` Domain und interne Add-on-Adresse eintragen:

```yaml
proxy_sites:
  - domain: app.example.org
    addon_hostname: 12345678-node-web-runtime
    port: 8080
    external_https: true
```

`12345678` durch die tatsächliche Home-Assistant-Repository-ID ersetzen. Der interne Name ist die Add-on-ID mit Bindestrichen statt Unterstrichen; die Erreichbarkeit muss auf dem eigenen HAOS geprüft werden. Der Cloudflare Tunnel zeigt wie bei statischen Seiten auf das bestehende Hosting-Add-on, erhält den Host-Header und übernimmt HTTPS. Eine Proxy-Regel veröffentlicht **alle Pfade** des Ziels. Nicht auf Home Assistant oder Verwaltungsdienste zeigen lassen. Der Proxy reicht die Adresse des Tunnel-Gegenübers als `X-Forwarded-For` weiter; sie ist keine verlässliche Besucheradresse. Uploads sind auf 32 MiB begrenzt.

## Projektanforderungen

* GitHub-Repository mit `package.json`, `package-lock.json` und `npm start`; `npm ci` installiert die Abhängigkeiten. `npm run build` wird ausgeführt, wenn das Skript existiert. Das gilt auch für Next.js-Projekte mit den üblichen build- und start-Skripten.
* Der Server verwendet `process.env.PORT` und muss auf `127.0.0.1` oder `0.0.0.0` lauschen. Ein schneller, unabhängiger Health-Endpunkt wird empfohlen.
* SQLite-Datenbanken, Uploads und andere veränderliche Dateien unter `process.env.DATA_DIR` speichern. Das Release-Verzeichnis ist nicht für dauerhafte Daten vorgesehen. Der Build hat keinen direkten Zugriff auf `DATA_DIR`. Andere Datenbankserver müssen separat eingerichtet werden; dieses Add-on installiert keine PostgreSQL-, MariaDB- oder Redis-Dienste.
* `npm ci` und Build müssen auf AMD64/Alpine Linux und der im Image installierten Node-Version funktionieren. Dockerfile, Compose, Yarn, pnpm, Git LFS und Git-Submodule werden nicht automatisch unterstützt. Das Release ist schreibgeschützt; Next.js-Funktionen, die im Release zur Laufzeit Dateien schreiben (etwa bestimmte Caches), können Anpassungen erfordern. Next.js und native npm-Module sind vor Einsatz auf HAOS zu testen.

Die Runtime prüft den Branch regelmäßig und baut Änderungen. Ein neuer Prozess muss den Healthcheck bestehen, bevor NGINX umschaltet. Bei einem fehlgeschlagenen Build oder Start bleibt der laufende Prozess zunächst verfügbar. Der Healthcheck beweist nicht, dass die gesamte Anwendung funktioniert. Datenbankmigrationen und Änderungen an gemeinsamen Daten werden beim Zurückwechseln des Codes **nicht** rückgängig gemacht. Vor Updates insbesondere Datenbanken und Uploads sichern; Home-Assistant-Backups und deren Wiederherstellung auf dem Zielgerät prüfen. Die Runtime erstellt keine eigenen automatischen Backups, keine harten CPU-, RAM- oder Speicherquoten und keine vollständige App-Sandbox.

## Mehrere Anwendungen

Home Assistant installiert denselben Add-on-Slug nicht mehrfach. Für weitere Anwendungen ein eigenes Repository beziehungsweise einen lokalen Add-on-Ordner mit einer Kopie von `node_runtime` anlegen und in dessen `config.yaml` `slug` und `name` eindeutig ändern. Jede Kopie separat installieren und konfigurieren und eine eigene Proxy-Regel anlegen. Diese Schritte und die Add-on-DNS-Namen sind auf HAOS noch nicht geprüft.

## Fehlerbehebung

Im Add-on-Protokoll URL, Branch, GitHub-Berechtigungen, `npm ci`, Build und Healthcheck prüfen. `health_path` muss ohne Login erreichbar sein. SQLite, Uploads und Umgebungsvariablen der Anwendung selbst prüfen. Das Add-on ersetzt keine Anwendungsabsicherung: Login, Sitzungen, CSRF-Schutz, sichere Cookies und Datenbankmigrationen bleiben Aufgabe des Projekts.
