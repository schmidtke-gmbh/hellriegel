#!/usr/bin/env python3
"""Google-Ads-Conversion „Anfrage Formular“ in hellriegel-zahnmedizin.de einbauen.

Mehrfach ausführbar: Beim zweiten Lauf werden nur die beiden Kennungen ersetzt.

    python3 werkzeug/ads-conversion-einbauen.py --ads AW-123456789 --label AW-123456789/AbCdEf
    python3 werkzeug/ads-conversion-einbauen.py --ads ... --label ... --landingpage "<Ordner der Landingpage-Quelle>"

Was passiert:
- Alle *.html im Hauptordner: Der Cookie-Block bekommt Consent Mode v2 (Grundstellung
  „abgelehnt“), lädt nach „Alle akzeptieren“ GA4 + Google Ads über ein gtag.js und stellt
  window.hhAnfrage bereit. Die Conversion geht nur mit Zustimmung raus, einmal pro Anfrage
  (transaction_id), ohne Formularinhalte, ohne erweiterte Conversions.
- kontakt.html (klassisches Absenden → /danke): beim Absenden wird die Anfrage vorgemerkt,
  gemeldet wird erst auf /danke, danach gelöscht (Neuladen zählt nicht doppelt).
- erstgespraech.html (Fragebogen bleibt auf der Seite): Meldung direkt nach erfolgreicher Übermittlung.
- zahnimplantate/ (Landingpage): main.js und funnel.js entsprechend.
- datenschutz.html: Absatz „Google Ads Conversion-Tracking“ unter Abschnitt 4.
- netlify.toml: /werkzeug/* wird nicht ausgeliefert.
Nicht angefasst: /anfrage-telefon (Erfassung durch das Praxisteam, keine Website-Anfrage), karriere.html.
"""
import argparse
import pathlib
import re
import sys

MARKE = 'HH-ADS-CONVERSION'
WURZEL = pathlib.Path(__file__).resolve().parent.parent

ALT_ANFANG = """/* Cookie-Einwilligung und Meta-Pixel.
   Der Pixel wird erst geladen, wenn jemand zugestimmt hat. Ohne Zustimmung
   geht keine einzige Anfrage an Facebook raus. */
(function(){
  var SCHLUESSEL = 'hh-einwilligung';
  var PIXEL = '1688834435833525';
  var GA4 = 'G-MNT17TNKHM';

  function gespeichert(){
    try { return localStorage.getItem(SCHLUESSEL); } catch(e){ return null; }
  }
  function speichern(wert){
    try { localStorage.setItem(SCHLUESSEL, wert); } catch(e){}
  }

  function ga4Laden(){
    if (window.gtag) return;
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + GA4;
    document.head.appendChild(s);
    window.dataLayer = window.dataLayer || [];
    window.gtag = function(){ window.dataLayer.push(arguments); };
    gtag('js', new Date());
    gtag('config', GA4, { anonymize_ip: true });
  }

  function messungLaden(){
    pixelLaden();
    ga4Laden();
  }
"""

NEU_ANFANG = """/* Cookie-Einwilligung: Meta-Pixel, GA4 und Google-Ads-Conversion (HH-ADS-CONVERSION).
   Alles wird erst geladen, wenn jemand zugestimmt hat. Ohne Zustimmung
   geht keine einzige Anfrage an Facebook oder Google raus. */
(function(){
  var SCHLUESSEL = 'hh-einwilligung';
  var PIXEL = '1688834435833525';
  var GA4 = 'G-MNT17TNKHM';
  var ADS = '__ADS__';            /* Google-Ads-Konto Hellriegel Zahnmedizin 286-854-5144 */
  var ADS_ANFRAGE = '__LABEL__';  /* Conversion-Aktion „Anfrage Formular“ */
  var OFFEN = 'hh-anfrage-offen'; /* sessionStorage: abgeschickt, Conversion noch nicht gemeldet */
  var adsBereit = /^AW-[0-9]+$/.test(ADS) && ADS_ANFRAGE.indexOf(ADS + '/') === 0;

  function gespeichert(){
    try { return localStorage.getItem(SCHLUESSEL); } catch(e){ return null; }
  }
  function speichern(wert){
    try { localStorage.setItem(SCHLUESSEL, wert); } catch(e){}
  }

  /* Consent Mode v2: Grundstellung „abgelehnt“. Schreibt nur in den dataLayer, lädt nichts. */
  window.dataLayer = window.dataLayer || [];
  function gtag(){ window.dataLayer.push(arguments); }
  gtag('consent', 'default', { ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied', analytics_storage: 'denied' });

  var googleGeladen = false;
  function googleLaden(){
    if (googleGeladen) return;
    googleGeladen = true;
    /* Messen ja, personalisierte Werbung (Remarketing) nein */
    gtag('consent', 'update', { ad_storage: 'granted', ad_user_data: 'granted', analytics_storage: 'granted' });
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + GA4;
    document.head.appendChild(s);
    window.gtag = gtag;
    gtag('js', new Date());
    gtag('config', GA4, { anonymize_ip: true });
    if (adsBereit) gtag('config', ADS);
  }

  /* Eine Anfrage melden: nur mit Zustimmung, einmal je Anfrage (transaction_id), ohne Formularinhalte */
  function neueId(quelle){ return 'hh-' + quelle + '-' + Date.now() + '-' + Math.random().toString(36).slice(2, 8); }
  function melden(id, quelle){
    if (!googleGeladen) return;
    gtag('event', 'generate_lead', { anfrage: quelle });
    if (adsBereit) gtag('event', 'conversion', { send_to: ADS_ANFRAGE, value: 1.0, currency: 'EUR', transaction_id: id });
  }
  window.hhAnfrage = {
    /* Formular wechselt beim Absenden die Seite (Kontakt → /danke): erst vormerken */
    merken: function(quelle){ try { sessionStorage.setItem(OFFEN, neueId(quelle)); } catch(e){} },
    /* Anfrage ist angekommen und die Seite bleibt stehen (Erstgespräch-Fragebogen) */
    gesendet: function(quelle){ melden(neueId(quelle), quelle); }
  };
  document.addEventListener('submit', function(e){
    var f = e.target;
    if (f && f.getAttribute && f.getAttribute('name') === 'kontakt') window.hhAnfrage.merken('kontakt');
  }, true);
  function vorgemerkteMelden(){
    if (!/\\/danke(\\.html)?\\/?$/.test(location.pathname)) return;
    var id = null;
    try { id = sessionStorage.getItem(OFFEN); sessionStorage.removeItem(OFFEN); } catch(e){}
    if (id) melden(id, id.split('-')[1] || 'kontakt');
  }

  function messungLaden(){
    pixelLaden();
    googleLaden();
  }
"""

ALT_WAHL = """  var wahl = gespeichert();
  if (wahl === 'alle') {
    messungLaden();
  } else if (wahl !== 'notwendig') {"""
NEU_WAHL = """  var wahl = gespeichert();
  if (wahl === 'alle') {
    messungLaden();
  }
  vorgemerkteMelden();
  if (wahl !== 'alle' && wahl !== 'notwendig') {"""

ALT_ERSTGESPRAECH = "      if (window.fbq) fbq('track', 'Lead');\n"
NEU_ERSTGESPRAECH = ("      if (window.fbq) fbq('track', 'Lead');\n"
                     "      if (window.hhAnfrage) window.hhAnfrage.gesendet('erstgespraech');\n")

DATENSCHUTZ_ANKER = '<h2 style="font-size:22px;margin:36px 0 12px;color:var(--c-anthrazit);text-transform:uppercase;letter-spacing:.5px;">5 · Meta-Pixel'
DATENSCHUTZ_TEXT = """<!-- HH-ADS-CONVERSION -->
    <h3 id="google-ads" style="font-size:17px;margin:24px 0 10px;color:var(--c-anthrazit);">Google Ads Conversion-Tracking</h3>
    <p>Wir schalten Anzeigen über <strong>Google Ads</strong> der Google Ireland Limited (Gordon House, Barrow Street, Dublin 4, Irland). Wenn Sie über eine solche Anzeige auf unsere Website kommen und eingewilligt haben, setzt Google ein Cookie, mit dem wir erkennen, dass nach dem Klick auf die Anzeige eine Anfrage über unser Kontakt- oder Erstgesprächsformular abgeschickt wurde (Conversion-Tracking). So sehen wir, welche Anzeigen zu Anfragen führen.</p>
    <p>Dabei übermitteln wir an Google <strong>keine Inhalte Ihrer Anfrage</strong>, keine Namen, E-Mail-Adressen, Telefonnummern oder Gesundheitsangaben. Wir nutzen keine „erweiterten Conversions“ und kein Remarketing (personalisierte Werbung).</p>
    <p><strong>Rechtsgrundlage:</strong> Art. 6 Abs. 1 lit. a DSGVO (Einwilligung über den&nbsp;Cookie-Banner). Ohne Einwilligung wird das Conversion-Tracking nicht geladen. Google ist unter dem EU-U.S. Data Privacy Framework zertifiziert. <strong>Widerruf:</strong> jederzeit über den Punkt „Cookies“ im&nbsp;Fußbereich.</p>

    """

ALT_MAIN_GA4 = """    function ga4Laden() {
      if (window.gtag || !MESSUNG.ga4) return;
      var s = document.createElement('script');
      s.async = true;
      s.src = 'https://www.googletagmanager.com/gtag/js?id=' + MESSUNG.ga4;
      document.head.appendChild(s);
      window.dataLayer = window.dataLayer || [];
      window.gtag = function () { window.dataLayer.push(arguments); };
      window.gtag('js', new Date());
      window.gtag('config', MESSUNG.ga4, { anonymize_ip: true });
    }"""
NEU_MAIN_GA4 = """    /* HH-ADS-CONVERSION: Consent Mode v2 (Grundstellung „abgelehnt“), GA4 + Google Ads über ein gtag.js */
    window.dataLayer = window.dataLayer || [];
    function gtag() { window.dataLayer.push(arguments); }
    gtag('consent', 'default', { ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied', analytics_storage: 'denied' });
    var adsBereit = /^AW-[0-9]+$/.test(MESSUNG.ads) && MESSUNG.adsAnfrage.indexOf(MESSUNG.ads + '/') === 0;
    var googleGeladen = false;
    function ga4Laden() {
      if (googleGeladen || !MESSUNG.ga4) return;
      googleGeladen = true;
      gtag('consent', 'update', { ad_storage: 'granted', ad_user_data: 'granted', analytics_storage: 'granted' });
      var s = document.createElement('script');
      s.async = true;
      s.src = 'https://www.googletagmanager.com/gtag/js?id=' + MESSUNG.ga4;
      document.head.appendChild(s);
      window.gtag = gtag;
      gtag('js', new Date());
      gtag('config', MESSUNG.ga4, { anonymize_ip: true });
      if (adsBereit) gtag('config', MESSUNG.ads);
    }
    /* Anfrage melden: nur mit Zustimmung, einmal je Anfrage (transaction_id), ohne Formularinhalte */
    window.hhAnfrage = {
      gesendet: function (quelle) {
        if (!googleGeladen || !adsBereit) return;
        var id = 'hh-' + quelle + '-' + Date.now() + '-' + Math.random().toString(36).slice(2, 8);
        gtag('event', 'conversion', { send_to: MESSUNG.adsAnfrage, value: 1.0, currency: 'EUR', transaction_id: id });
      }
    };"""

ALT_MAIN_MESSUNG = "    schluessel: 'hh-einwilligung',\n"
NEU_MAIN_MESSUNG = ("    ads: '__ADS__',                  // Google-Ads-Konto Hellriegel Zahnmedizin 286-854-5144\n"
                    "    adsAnfrage: '__LABEL__',         // Conversion-Aktion „Anfrage Formular“\n"
                    "    schluessel: 'hh-einwilligung',\n")

ALT_FUNNEL = "      if (window.gtag) window.gtag('event', 'generate_lead', { funnel: FUNNEL });\n"
NEU_FUNNEL = ("      if (window.gtag) window.gtag('event', 'generate_lead', { funnel: FUNNEL });\n"
              "      if (window.hhAnfrage) window.hhAnfrage.gesendet('landingpage');\n")

NETLIFY_ALT = """[[redirects]]
  from = "/test/*\""""
NETLIFY_NEU = """[[redirects]]
  from = "/werkzeug/*"
  to = "/404.html"
  status = 404
  force = true

[[redirects]]
  from = "/test/*\""""


def kennungen_setzen(text, ads, label):
    """Platzhalter oder alte Kennungen durch die aktuellen ersetzen."""
    text = text.replace('__ADS__', ads).replace('__LABEL__', label)
    text = re.sub(r"(var ADS = ')[^']*(';)", lambda m: m.group(1) + ads + m.group(2), text)
    text = re.sub(r"(var ADS_ANFRAGE = ')[^']*(';)", lambda m: m.group(1) + label + m.group(2), text)
    text = re.sub(r"(    ads: ')[^']*(',)", lambda m: m.group(1) + ads + m.group(2), text)
    text = re.sub(r"(    adsAnfrage: ')[^']*(',)", lambda m: m.group(1) + label + m.group(2), text)
    return text


def bearbeiten(pfad, schritte, ads, label, bericht):
    text = pfad.read_text(encoding='utf-8')
    vorher = text
    for alt, neu, schon in schritte:
        if schon and schon in text:
            continue
        if text.count(alt) != 1:
            bericht.append(f'FEHLT  {pfad}: Stelle nicht eindeutig ({text.count(alt)}×): {alt.strip().splitlines()[0][:60]}')
            continue
        text = text.replace(alt, neu)
    text = kennungen_setzen(text, ads, label)
    if text != vorher:
        pfad.write_text(text, encoding='utf-8')
        bericht.append(f'GEÄNDERT {pfad}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ads', required=True, help='Google-Tag-ID des Ads-Kontos, z. B. AW-123456789')
    ap.add_argument('--label', required=True, help='send_to der Aktion „Anfrage Formular“, z. B. AW-123456789/AbCdEf')
    ap.add_argument('--landingpage', help='zusätzlich diesen Landingpage-Quellordner (mit assets/js) anpassen')
    a = ap.parse_args()
    if not (re.fullmatch(r'AW-[0-9]+', a.ads) and a.label.startswith(a.ads + '/')):
        print('Hinweis: Kennungen sind Platzhalter – der Code lädt dann kein Ads-Tag und meldet keine Conversion.')

    bericht = []
    for html in sorted(WURZEL.glob('*.html')):
        schritte = []
        text = html.read_text(encoding='utf-8')
        if "var SCHLUESSEL = 'hh-einwilligung';" in text:
            schritte += [(ALT_ANFANG, NEU_ANFANG, MARKE), (ALT_WAHL, NEU_WAHL, 'vorgemerkteMelden();\n  if (wahl')]
        if html.name == 'erstgespraech.html':
            schritte.append((ALT_ERSTGESPRAECH, NEU_ERSTGESPRAECH, "hhAnfrage.gesendet('erstgespraech')"))
        if html.name == 'datenschutz.html':
            schritte.append((DATENSCHUTZ_ANKER, DATENSCHUTZ_TEXT + DATENSCHUTZ_ANKER, 'id="google-ads"'))
        if schritte:
            bearbeiten(html, schritte, a.ads, a.label, bericht)

    lp_ordner = [WURZEL / 'zahnimplantate']
    if a.landingpage:
        lp_ordner.append(pathlib.Path(a.landingpage).expanduser().resolve())
    for lp in lp_ordner:
        bearbeiten(lp / 'assets/js/main.js',
                   [(ALT_MAIN_MESSUNG, NEU_MAIN_MESSUNG, 'adsAnfrage:'), (ALT_MAIN_GA4, NEU_MAIN_GA4, MARKE)],
                   a.ads, a.label, bericht)
        bearbeiten(lp / 'assets/js/funnel.js',
                   [(ALT_FUNNEL, NEU_FUNNEL, "hhAnfrage.gesendet('landingpage')")], a.ads, a.label, bericht)

    bearbeiten(WURZEL / 'netlify.toml', [(NETLIFY_ALT, NETLIFY_NEU, '/werkzeug/*')], a.ads, a.label, bericht)

    print('\n'.join(bericht) or 'Nichts zu tun (schon eingebaut, Kennungen unverändert).')
    return 1 if any(z.startswith('FEHLT') for z in bericht) else 0


if __name__ == '__main__':
    sys.exit(main())
