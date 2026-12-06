# Node Web Runtime – experimentell

Nach einer Wiederherstellung repariert die Runtime beim Start Besitzer und fehlende Eigentümerrechte unter `/data/app`. Symlinks werden nicht verfolgt; bei Hardlinks oder fremden Dateisystemen bricht der Start ab. Die Reparatur muss noch auf HAOS getestet werden.

Bei Version 0.2.1 wurde auf HAOS ein Startfehler durch fehlende Ausführungsrechte bestätigt. Version 0.2.2 korrigiert die Rechte für ausführbare Dateien; der Betrieb dieser Korrektur auf dem Zielgerät muss noch geprüft werden.

Dieses AMD64-Add-on startet **eine eigene, vertrauenswürdige Node.js-Anwendung** aus GitHub. Es ist noch nicht auf Home Assistant OS getestet. Es benötigt weder Docker-Socket noch Home-Assistant- oder Supervisor-API; der Schutzmodus soll aktiviert bleiben. Ein Add-on pro Anwendung bietet getrennte private `/data`-Verzeichnisse. Es besteht keine garantierte Netzwerkisolation: Anwendungen können möglicherweise Home Assistant und andere Dienste im lokalen Netz erreichen. Keine fremden oder ungeprüften Repositories verwenden.

## Installation und Konfiguration

Das Repository im Home-Assistant-Add-on-Store hinzufügen, „Node Web Runtime (experimentell)“ installieren und konfigurieren:

```yaml
repository: https://github.com/USER/REPO.git
branch: main
token: ''
interval: 300
health_path: /health
proxy_tls: INHALT_VON_RUNTIME1_BUNDLE
environment:
  - SESSION_SECRET=ein-langes-zufaelliges-geheimnis
```

Für ein öffentliches Repository `token` leer lassen. Für ein privates einen GitHub Fine-grained Token mit **Contents: Read-only** ausschließlich für dieses Repository verwenden. Die Add-on-Konfiguration und Backups enthalten Zugangsdaten: Zugang beschränken, Geheimnisse nie ins Repository übernehmen. `environment` enthält Einträge `NAME=WERT`; `PORT`, `DATA_DIR`, `HOME`, `PATH` und bestimmte Laufzeitvariablen sind reserviert. Build-Skripte erhalten die Anwendungsvariablen; Dependencies und Build-Skripte müssen vertrauenswürdig sein. Der GitHub-Token wird den Build- und Anwendungsprozessen nicht als Umgebungsvariable übergeben.

Optional `build_environment` als kommagetrennte Liste der Namen aus `environment` setzen. Dann erhalten `npm ci` und der Build nur diese Anwendungsvariablen; der Wert `-` gibt keine weiter. Die laufende Anwendung erhält weiterhin `environment`. Ohne die Option gilt aus Kompatibilitätsgründen das bisherige Verhalten. Die Einstellung muss auf der Zielinstallation geprüft werden. Keine Geheimnisse als Build-Variablen aufnehmen, außer der Build benötigt sie ausdrücklich. Build-Abhängigkeiten und das Repository können trotzdem Code ausführen und Netzwerkzugriff haben.

Dieses Add-on begrenzt derzeit keine gesamte CPU-, RAM-, Prozess- oder Datenträgernutzung eines Slots. Eine überlastete Anwendung kann deshalb andere Websites und Home Assistant beeinträchtigen; `nofile` ist keine solche Gesamtgrenze. Mehrere Slots sind getrennte Add-ons, aber keine nachgewiesene Netzwerk- oder Ressourcenisolation. HAOS-/Supervisor-Grenzen, Backups, Firewall und Zugriff auf lokale Dienste auf dem Zielsystem prüfen; nur vertrauenswürdige Anwendungen betreiben.

Die Untersuchung der Supervisor-Grenzen und die verbleibenden Betriebsrisiken stehen in [SICHERHEIT-HAOS.md](../SICHERHEIT-HAOS.md).

Das Add-on starten und das Protokoll prüfen. `health_path` muss bei erfolgreichem Start einen HTTP-Erfolg liefern, z. B. `/health`. Der Dienst wird intern auf Port 8080 angeboten. Anschließend im Add-on „Simple Web Hosting“ unter `proxy_sites` Domain und interne Add-on-Adresse eintragen:

```yaml
proxy_sites:
  - domain: app.example.org
    addon_hostname: 12345678-node-web-runtime
    port: 8080
    tls_server_name: runtime1.internal
```

`12345678` durch die tatsächliche Home-Assistant-Repository-ID ersetzen. Die Einrichtung der mTLS-Zertifikate und des optional integrierten Tunnels steht in der [Hosting-Anleitung](../webhosting/README.md). Der Runtime-Port 8080 akzeptiert ausschließlich TLS mit gültigem Client-Zertifikat. Eine Proxy-Regel veröffentlicht **alle Pfade** des Ziels. Uploads sind auf 32 MiB begrenzt.

## Projektanforderungen

* GitHub-Repository mit `package.json`, `package-lock.json` und `npm start`; `npm ci` installiert die Abhängigkeiten. `npm run build` wird ausgeführt, wenn das Skript existiert. Das gilt auch für Next.js-Projekte mit den üblichen build- und start-Skripten.
* Der Server verwendet `process.env.PORT` und muss ausschließlich auf `127.0.0.1` lauschen. Er darf keine weiteren Netzwerkports öffnen. Ein schneller, unabhängiger Health-Endpunkt wird empfohlen. Dies ist ein Anwendungsvertrag und keine erzwungene Isolation gegenüber kompromittiertem Anwendungscode.
* Besucherbezogene Limits dürfen `X-Forwarded-For` nur bei direkter Gegenstelle `127.0.0.1` und gültigem `X-Runtime-Proxy-Token` übernehmen. Der Token muss mit der von der Runtime erzeugten Umgebungsvariable `RUNTIME_PROXY_TOKEN` übereinstimmen und darf nicht ausgegeben werden. Nur eine gültige IP akzeptieren; sonst die direkte Gegenstelle verwenden. Das Token wird nicht an den Build übergeben.
* SQLite-Datenbanken, Uploads und andere veränderliche Dateien unter `process.env.DATA_DIR` speichern. Das Release-Verzeichnis ist nicht für dauerhafte Daten vorgesehen. Der Build hat keinen direkten Zugriff auf `DATA_DIR`. Andere Datenbankserver müssen separat eingerichtet werden; dieses Add-on installiert keine PostgreSQL-, MariaDB- oder Redis-Dienste.
* `npm ci` und Build müssen auf AMD64/Alpine Linux und der im Image installierten Node-Version funktionieren. Dockerfile, Compose, Yarn, pnpm, Git LFS und Git-Submodule werden nicht automatisch unterstützt. Das Release ist schreibgeschützt; Next.js-Funktionen, die im Release zur Laufzeit Dateien schreiben (etwa bestimmte Caches), können Anpassungen erfordern. Next.js und native npm-Module sind vor Einsatz auf HAOS zu testen.

Die Runtime prüft den Branch regelmäßig und baut Änderungen. Ein neuer Prozess muss den Healthcheck bestehen, bevor NGINX umschaltet. Bei einem fehlgeschlagenen Build oder Start bleibt der laufende Prozess zunächst verfügbar. Der Healthcheck beweist nicht, dass die gesamte Anwendung funktioniert. Datenbankmigrationen und Änderungen an gemeinsamen Daten werden beim Zurückwechseln des Codes **nicht** rückgängig gemacht. Vor Updates insbesondere Datenbanken und Uploads sichern; Home-Assistant-Backups und deren Wiederherstellung auf dem Zielgerät prüfen. Für Sicherung und Wiederherstellung wird die Home-Assistant-Backupfunktion verwendet (siehe unten). Das Limit `nofile: 4096` begrenzt offene Dateien pro Prozess. Harte CPU-, RAM- oder Speicherquoten und eine vollständige App-Sandbox gibt es nicht.

## Mehrere Anwendungen

Im Add-on-Store stehen vier getrennte Slots bereit: „Node Web Runtime“ und „Node Web Runtime 2“, „3“ und „4“. Je Anwendung genau einen Slot installieren und separat konfigurieren; die Slots haben unabhängige `/data`-Verzeichnisse und Prozesse. Für jeden Slot im Hosting-Add-on eine eigene `proxy_sites`-Regel eintragen, beispielsweise `12345678-node-web-runtime-2` für Slot 2. Die exakten DNS-Namen und die Isolierung müssen auf HAOS noch geprüft werden. Der Schutzmodus bleibt eingeschaltet. Mehr als vier Anwendungen benötigen weiterhin zusätzliche Slugs.

## Automatische Sicherung und Wiederherstellung

In Home Assistant unter **Einstellungen → System → Backups** die automatische Sicherung aktivieren und sicherstellen, dass alle verwendeten Runtime-Add-ons enthalten sind. Home Assistant verwaltet Zeitplan, Aufbewahrung und Sicherungsziel; die Runtime erstellt keine eigene zweite Sicherung. Die Add-ons deklarieren `backup: cold`: Der Supervisor hält die jeweilige Anwendung während ihrer Sicherung an. SQLite und Uploads unter `/data/app` werden so zusammen mit den anderen privaten Add-on-Daten gesichert. Dies verursacht eine kurze Unterbrechung. Unabhängige externe Datenbanken brauchen eine eigene konsistente Sicherung. Es gibt keinen atomaren gemeinsamen Snapshot über mehrere Add-ons.

Zum Wiederherstellen in **Einstellungen → System → Backups** die gewünschte Sicherung auswählen und die betreffende Runtime samt ihren Daten wiederherstellen. Dabei wird der aktuelle Datenbestand durch den Sicherungsstand ersetzt. Vorher eine aktuelle Sicherung erstellen und die Home-Assistant-Anleitung für die eigene Version beachten. Eine Sicherung auf einem anderen Gerät oder externen Datenträger aufbewahren. Automatik, tatsächlicher Umfang, Wiederherstellung und Verfügbarkeit während der Sicherung müssen auf dem konkreten HAOS getestet werden.

## Zusätzliche Datenbanken

Separat installierte PostgreSQL-, MariaDB- oder Redis-Add-ons können grundsätzlich über ihren internen Hostnamen und Zugangsdaten in Anwendungsvariablen verwendet werden, sofern das jeweilige Add-on Netzwerkzugriff gestattet. Die Runtime richtet sie nicht ein und sichert sie nicht mit. Hosts, Ports, Berechtigungen, TLS und Sicherung nach der Anleitung des jeweiligen Add-ons konfigurieren und auf HAOS prüfen; keine Admin-Zugangsdaten verwenden.

## Fehlerbehebung

Im Add-on-Protokoll URL, Branch, GitHub-Berechtigungen, `npm ci`, Build und Healthcheck prüfen. `health_path` muss ohne Login erreichbar sein. SQLite, Uploads und Umgebungsvariablen der Anwendung selbst prüfen. Das Add-on ersetzt keine Anwendungsabsicherung: Login, Sitzungen, CSRF-Schutz, sichere Cookies und Datenbankmigrationen bleiben Aufgabe des Projekts.
