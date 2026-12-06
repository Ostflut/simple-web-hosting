# Simple Web Hosting – 0.2.0-beta

Der auf HAOS bestätigte Zugriffsausfall nach einer Wiederherstellung wird ab 0.2.2-beta durch eine gezielte Reparatur der verwalteten Website-Verzeichnisse behandelt. Symlinks werden nicht verfolgt; Hardlinks und fremde Dateisysteme führen zum Abbruch. Wie die Wiederherstellung die Rechte geändert hat, ist ungeklärt; die Reparatur muss noch auf HAOS getestet werden.

Home-Assistant-Add-on für statische Webseiten aus GitHub. Es ist für AMD64 vorgesehen, führt keinen serverseitigen Code aus und verwendet weder Hostnetzwerk noch Home-Assistant- oder Supervisor-API. Schutzmodus aktiviert lassen.

**Achtung:** Die Speicherüberwachung ist keine harte Dateisystem-Quota. Git kann zwischen Messungen mehr Daten schreiben als die verbleibende Kapazität; andere Dienste können gleichzeitig Speicher verbrauchen. Die gewünschte Reserve und die Limits können daher trotz Abbruch unterschritten bzw. überschritten werden. Auf produktiven Systemen nicht als garantierten Schutz von Home Assistant einsetzen. Downloads werden bei erkannten Grenzwerten abgebrochen, können zwischen zwei Messungen aber darüber hinaus schreiben. Der Sicherheitsabstand beträgt zusätzlich zur Reserve 256 MiB.

## Installation und Tunnel

In Home Assistant unter **Einstellungen → Add-ons → Add-on Store → ⋮ → Repositories** die URL des Repositories hinzufügen und „Simple Web Hosting“ installieren. Konfiguration speichern, Add-on starten und das Protokoll prüfen.

Ohne integrierten Tunnel lauscht der Dienst auf Port 8080 im Add-on-Netz; es wird kein Hostport geöffnet. Mit integriertem Tunnel lauscht er ausschließlich auf `127.0.0.1:8080`. Einrichtung und Migration stehen unter „mTLS und optionaler integrierter Tunnel“. Das folgende Beispiel gilt nur für einen separaten Cloudflared-Connector; dessen Header werden nicht als Besucheridentität vertraut:

```yaml
ingress:
  - hostname: beispiel.de
    service: http://ADDON_HOSTNAME:8080
  - hostname: www.beispiel.de
    service: http://ADDON_HOSTNAME:8080
  - service: http_status:404
```

Für jeden Hostnamen einen DNS-Eintrag zum Tunnel anlegen und den Host-Header erhalten. **Keine Tunnelregel auf Home Assistant, Port 8123, Supervisor oder ein Wildcard-Ziel dafür richten.** Vorhandene Tunnelregeln und öffentliche DNS-Einträge separat prüfen: Das Add-on kann nicht verhindern, dass andere Dienste Home Assistant veröffentlichen.

## Konfiguration

```yaml
interval: 120
total_limit_gb: 40
reserve_gb: 50
download_timeout: 3600
sites:
  - domain: beispiel.de
    repository: https://github.com/USER/REPO.git
    branch: main
    folder: dist
    token: DEIN_TOKEN
    limit_gb: 25
  - domain: www.beispiel.de
    repository: https://github.com/USER/REPO.git
    branch: main
    folder: dist
    token: DEIN_TOKEN
```

Die Voreinstellung beträgt 40 GiB insgesamt, 50 GiB Reserve und kein individuelles Webseitenlimit. Alle Größenangaben sind GiB (1 GiB = 1024³ Bytes). `total_limit_gb` begrenzt den vom Add-on überwachten persistenten Datenbestand; `0` aktiviert den automatischen Modus, bei dem der verfügbare Speicher abzüglich Reserve und 256 MiB Sicherheitsabstand maßgeblich ist. `reserve_gb` reserviert rechnerisch Platz für HA und andere Anwendungen. `limit_gb` ist je Domain optional, `0` bedeutet kein zusätzliches Limit. `download_timeout` gilt pro Git-Aufruf in Sekunden. Einstellungen können ohne Neueinrichtung der Sites geändert werden; Home Assistant startet das Add-on nach einer Konfigurationsänderung neu. Werden Limits gesenkt, werden bestehende Versionen nicht allein deshalb gelöscht; weitere Updates werden bei einer Überschreitung blockiert.

Die Berechnung umfasst persistente Git-Caches, temporäre Dateien und veröffentlichte Versionen unter `/data/sites`. Der Cache wird nach erfolgreichen Updates bereinigt; misslungene temporäre Arbeitsverzeichnisse werden entfernt. Alte Versionen werden nach einem erfolgreichen Wechsel entfernt. Entfernte Domains behalten ihren Datenbestand und zählen weiter zum Gesamtlimit; sie werden nicht automatisch gelöscht. Die Prüfung beginnt normalerweise alle 120 Sekunden; Sites laufen nacheinander. Dauert eine Runde länger, verlängert sich das Intervall. Pro Domain meldet das Protokoll Verbrauch, freien Speicher und rechnerisch verfügbare Kapazität. Werte sind Näherungen und keine Reservierung. Updates benötigen zeitweise Platz für Git-Daten, temporäre Arbeitsdaten und alte und neue Website zugleich.

Die Beta unterstützt kein Git LFS: Erkannte LFS-Zeiger in veröffentlichten Dateien führen zum Abbruch, die bisherige Version bleibt erhalten. GitHub schränkt Dateigrößen und Repository-Größen selbst ein; eine Website über 10 GiB ist mit regulärem Git nicht ohne Weiteres praktikabel. Git LFS und ein separater lokaler Medienordner sind als Erweiterungen für Version 1.1 vorgesehen; in dieser Beta sind sie nicht implementiert. Es gibt keine künstliche Grenze von 10 GiB pro Website. Getestet wurde eine Datei mit 192 MiB, nicht eine Website über 10 GiB. Git kann je nach Repository und Dateityp zusätzlichen Arbeitsspeicher benötigen.

Für öffentliche Repositories `token` weglassen. Für private Repositories einen GitHub Fine-grained Personal Access Token mit Zugriff nur auf das jeweilige Repository und **Contents: Read-only** verwenden. Token nur in der Add-on-Konfiguration speichern, niemals im Repository, in URLs oder in veröffentlichten Dateien. Wer Zugriff auf die Add-on-Konfiguration oder den Host hat, kann den Token auslesen. Bei Verdacht auf Offenlegung sofort widerrufen.

Der Ordner muss eine fertige `index.html` enthalten; `.` bezeichnet die Repository-Wurzel. Es werden nur ausgewählte statische Dateitypen kopiert. **Alle kopierten Dateien sind öffentlich**, auch bei einem privaten Repository: Die Filter erkennen keine Geheimnisse in HTML, JavaScript, JSON oder anderen erlaubten Dateien. Vor Veröffentlichung Inhalt und Abhängigkeiten prüfen. Keine symbolischen Links oder versteckten Dateien werden veröffentlicht. Kein SPA-Fallback. Der Export verwendet `git archive`: `.gitattributes`-Regeln wie `export-ignore` und `export-subst` werden berücksichtigt.

Bei Problemen Protokoll, Repository-URL, Branch, Berechtigung und Ordner prüfen; unbekannte Hostnamen liefern 404. Installation, privater GitHub-Zugriff und Tunnelverbindung müssen auf dem konkreten HAOS-System getestet werden.

## Status und Tests

Beta: Die beschriebenen Grundfunktionen wurden auf echtem HAOS getestet. Abschließende Tests auf dem eigenen HAOS und mit Cloudflare stehen vor Version 1.0.0 noch aus. Die Tests können mit `python3 -m unittest discover -s tests -v` ausgeführt werden.

## Experimentelle Node-Runtime

Für eigene Node.js- und Next.js-Anwendungen steht ein separates Add-on bereit. Es wurde noch nicht auf HAOS getestet. Installation, Proxy-Konfiguration, Projektanforderungen und Sicherheitsgrenzen stehen in der [Runtime-Anleitung](../node_runtime/README.md). Der bisherige statische Betrieb bleibt unverändert.
## mTLS und optionaler integrierter Tunnel

**Die neue Runtime benötigt mTLS.** Auf einem vertrauenswürdigen POSIX-Rechner mit Python 3 und OpenSSL im Repository ausführen: `python3 scripts/create-proxy-certificates.py /sicherer/neuer/ordner`. Das Ziel darf noch nicht existieren. Der Ordner enthält die CA, private Schlüssel und fünf geheime `*.bundle`-Dateien. Jeweils den gesamten Inhalt von `hosting.bundle` als `proxy_tls` im Hosting-Add-on und `runtime1.bundle` bis `runtime4.bundle` als `proxy_tls` im entsprechenden Runtime-Slot eintragen. Im zugehörigen `proxy_sites`-Eintrag `tls_server_name` auf `runtime1.internal` bis `runtime4.internal` setzen. Nur verwendete Slots konfigurieren. Die CA und privaten Schlüssel niemals veröffentlichen oder in Logs kopieren.

Für den integrierten Tunnel einen **remote verwalteten** Cloudflare Tunnel verwenden und dessen Tunnel-Token als `cloudflared_token` im Hosting-Add-on hinterlegen. Die öffentlichen Hostnamen im Cloudflare-Dashboard einzeln auf `http://127.0.0.1:8080` zeigen lassen; keine Home-Assistant- oder Supervisor-Ziele konfigurieren. Das Add-on lauscht in diesem Modus nur auf Loopback. Ohne Token läuft kein integrierter Tunnel; Hosting lauscht weiterhin im Add-on-Netz und verwirft eingehende Besucher-IP-Header. Der Zugriff auf Runtime-Slots bleibt in beiden Fällen mTLS-geschützt. Nur im integrierten Modus wird `CF-Connecting-IP` vom lokalen Tunnel übernommen; die Anwendung darf ausschließlich die vom lokalen Runtime-Proxy gesetzten Header vertrauen.

Bei fehlender oder ungültiger Besucher-IP wird die Anfrage im integrierten Modus abgewiesen, statt `127.0.0.1` als Besucher auszugeben. Das Protokoll wird anhand des von Cloudflare überschriebenen `X-Forwarded-Proto` auf `http` oder `https` begrenzt; ohne integrierten Connector wird immer `http` weitergereicht. Die alte Einstellung `external_https` bestätigt daher keine HTTPS-Verbindung mehr. Cloudflare Workers und Header-Transformationsregeln sind Teil dieser Vertrauenskette und dürfen diese Header nicht mit ungeprüften Werten überschreiben. Cloudflared ist im Add-on-Image auf Version `2026.12.0` festgelegt und aktualisiert sich nicht selbst. Sicherheitsupdates erfordern eine neue Add-on-Version mit aktualisiertem Image.

**Migration:** Vorher Backups aller betroffenen Add-ons erstellen. Zertifikatspakete eintragen und `trusted_tunnel_ip` entfernen. Den bisherigen Cloudflared-Connector stoppen, bevor derselbe Tunnel mit dem neuen lokalen Ziel gestartet wird; alte Connectoren könnten sonst weiterhin das alte Ziel verwenden. Bei lokal verwaltetem Tunnel zuerst einen remote verwalteten Tunnel und passende Hostnamen einrichten. Erreichbarkeit, WebSockets, falsche Zertifikate und Neustart aller Add-ons auf HAOS prüfen. Erst nach erfolgreichem Test das alte Add-on entfernen. Die Umstellung unterbricht den Dienst.

**Sicherung und Erneuerung:** Die Add-on-Konfigurationen enthalten private Schlüssel und den Tunnel-Token. Verschlüsselte Home-Assistant-Backups aller beteiligten Add-ons sowie eine getrennte, verschlüsselte Sicherung des Zertifikatordners erstellen; Zugriff streng beschränken. HA-Backupumfang und Wiederherstellung praktisch prüfen. Zertifikate gelten 365 Tage; vor Ablauf einen neuen Ordner samt neuer CA und neuen Paketen erstellen, alle beteiligten Add-ons koordiniert aktualisieren und neu starten. Während unterschiedlicher Stände schlägt die Verbindung geschlossen fehl. Alte Sicherungen enthalten alte Schlüssel; bei Offenlegung Tunnel-Token rotieren und alle Zertifikate ersetzen. Es gibt keine automatische Erneuerung.

Der Loopback-Vertrag der Anwendung ist **keine erzwungene Isolation gegen kompromittierten Anwendungscode**. Keine zusätzlichen Berechtigungen oder Abschaltung des Schutzmodus sind vorgesehen. Die komplette Strecke ist noch auf HAOS zu prüfen.
