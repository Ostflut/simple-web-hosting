# Simple Web Hosting – 0.2.0-beta

Der auf HAOS bestätigte Zugriffsausfall nach einer Wiederherstellung wird ab 0.2.2-beta durch eine gezielte Reparatur der verwalteten Website-Verzeichnisse behandelt. Symlinks werden nicht verfolgt; Hardlinks und fremde Dateisysteme führen zum Abbruch. Wie die Wiederherstellung die Rechte geändert hat, ist ungeklärt; die Reparatur muss noch auf HAOS getestet werden.

Home-Assistant-Add-on für statische Webseiten aus GitHub. Es ist für AMD64 vorgesehen, führt keinen serverseitigen Code aus und verwendet weder Hostnetzwerk noch Home-Assistant- oder Supervisor-API. Schutzmodus aktiviert lassen.

**Achtung:** Die Speicherüberwachung ist keine harte Dateisystem-Quota. Git kann zwischen Messungen mehr Daten schreiben als die verbleibende Kapazität; andere Dienste können gleichzeitig Speicher verbrauchen. Die gewünschte Reserve und die Limits können daher trotz Abbruch unterschritten bzw. überschritten werden. Auf produktiven Systemen nicht als garantierten Schutz von Home Assistant einsetzen. Downloads werden bei erkannten Grenzwerten abgebrochen, können zwischen zwei Messungen aber darüber hinaus schreiben. Der Sicherheitsabstand beträgt zusätzlich zur Reserve 256 MiB.

## Installation und Tunnel

In Home Assistant unter **Einstellungen → Add-ons → Add-on Store → ⋮ → Repositories** die URL des Repositories hinzufügen und „Simple Web Hosting“ installieren. Konfiguration speichern, Add-on starten und das Protokoll prüfen.

Der Dienst lauscht ausschließlich auf Port 8080 im Add-on-Netz; es wird kein Hostport geöffnet. Die konkrete interne DNS-Adresse und Erreichbarkeit hängen vom verwendeten Tunnel-Add-on ab und müssen auf HAOS getestet werden. Beispiel für eine cloudflared-Ingress-Konfiguration (Platzhalter ersetzen):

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
# Vertrauenswürdige Tunnel-Gegenstelle

Optional kann pro `proxy_sites`-Eintrag `trusted_tunnel_ip` auf genau eine verifizierte IP-Adresse des Cloudflared-Add-ons gesetzt werden. Nur von dieser direkten Gegenstelle übernimmt NGINX `CF-Connecting-IP`; für andere Gegenstellen wird der Header ignoriert. Keine Subnetze oder Platzhalter eintragen. Ohne Einstellung bleibt die direkte Gegenstelle die Client-Adresse. Diese Funktion und das verfügbare NGINX-Real-IP-Modul müssen auf dem konkreten HAOS getestet werden.

Cloudflared ist noch einzurichten. Danach die tatsächlich von Simple Web Hosting gesehene Tunnel-Adresse und die von Node Web Runtime gesehene Simple-Web-Hosting-Adresse über die HAOS-/Supervisor-Netzwerkdiagnose ermitteln. Die Adressen nach Neustarts beider Add-ons, HA-Neustart und Add-on-Updates erneut prüfen; interne Hostnamen allein beweisen keine stabilen IPs. Nur bei bestätigter Stabilität exakt konfigurieren, sonst keine Header als Besucheridentität verwenden. Direkte Zugriffe auf interne Ports gesondert beschränken. Schutzmodus nicht deaktivieren. Die App muss die folgenden Proxy-Hops ebenfalls einzeln vertrauen; Einzelheiten stehen in der Arcade-Dokumentation. Ein Tunnel oder diese Einstellung beweist keine Netzwerkisolation.
