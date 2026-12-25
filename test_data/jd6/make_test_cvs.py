"""Make 50 fictional test CVs for JD6 (Key Account Manager - Packaging Solutions) plus an answer key.

    python make_test_cvs.py [output_folder]

Every CV is written from a profile below, and the expected result for every requirement is worked
out from the same profile, so the answer key always matches what is in the CV.
All people, companies, e-mails and phone numbers are invented (example.com, 0000 numbers).

Output:
  cvs/                      50 CVs (DOCX and PDF, English and German, several layouts)
  extras/                   1 scanned-style PDF without a text layer (should be reported as unreadable)
  answer_key_jd6.csv        for check_accuracy.py / run_accuracy.py --key
  overview.csv              one row per candidate: expected fit, B2B field years, what is being tested
"""
import csv
import os
import random
import sys
from dataclasses import dataclass, field
from datetime import date

import docx
from docx.shared import Pt
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, FrameBreak, NextPageTemplate, PageTemplate,
                                Paragraph, SimpleDocTemplate, Spacer)

TODAY = date(2026, 12, 12)
rng = random.Random(6)

# ---------------------------------------------------------------- answer key: requirement keys
# req_key must be a lower-case piece of the requirement text in YOUR checklist
# (python show_checklist.py <jd>). Change them here or in the CSV if your checklist words differ.
KEYS = {
    "degree": "degree",
    "b2b": "b2b",
    "acq": "new customer",
    "ka": "key account",
    "crm": "crm",
    "german": "german",
    "english": "english",
    "licence": "driving",
    "industry": "packaging",
    "fairs": "trade fair",
}
# rough recruiter weights, only for the "expected fit" column in overview.csv
FIT_WEIGHTS = dict(b2b=3, acq=3, ka=3, german=3, crm=2, english=2, licence=2, degree=1, industry=1, fairs=1)

# ---------------------------------------------------------------- industries (fictional companies)
IND = {
    "packaging": dict(truth="full",
        en=["flexible packaging films", "corrugated cardboard packaging", "labelling and packaging machines",
            "food-grade plastic trays"],
        de=["Verpackungsfolien", "Wellpappverpackungen", "Etikettier- und Verpackungsmaschinen",
            "Lebensmittelschalen aus Kunststoff"],
        cust_en="food and consumer goods manufacturers", cust_de="Lebensmittel- und Konsumgüterhersteller",
        companies=["Hansa Folientechnik GmbH", "Weserpack GmbH", "Elbe Verpackungssysteme GmbH",
                   "Kartonagen Lueneburg GmbH", "Nordsee Packaging Solutions GmbH"],
        fairs=["FachPack", "interpack"]),
    "food": dict(truth="full",
        en=["dairy products", "bakery ingredients", "frozen foods", "snack products"],
        de=["Molkereiprodukte", "Backzutaten", "Tiefkühlprodukte", "Snackprodukte"],
        cust_en="food retailers and wholesalers", cust_de="Lebensmittelhandel und Großhandel",
        companies=["Elbtal Foods AG", "Holsteiner Molkerei eG", "Backwerk Zutaten GmbH",
                   "Friesland Tiefkuehl GmbH", "Marsch Snacks GmbH"],
        fairs=["Anuga", "Internorga"]),
    "beverage": dict(truth="full",
        en=["soft drinks and juices"], de=["Erfrischungsgetränke und Säfte"],
        cust_en="beverage wholesalers and gastronomy chains", cust_de="Getränkegroßhandel und Gastronomieketten",
        companies=["Kuestenquell Getraenke GmbH", "Alsterbrunnen GmbH"], fairs=["Internorga"]),
    "consumer": dict(truth="partial", note="UNSURE: consumer goods (cosmetics), not packaging or food",
        en=["personal care and cosmetics products"], de=["Körperpflege- und Kosmetikprodukte"],
        cust_en="drugstore and retail chains", cust_de="Drogerie- und Handelsketten",
        companies=["Lindenblatt Cosmetics GmbH", "Fjord Care GmbH"], fairs=["Ambiente"]),
    "plastics": dict(truth="partial", note="UNSURE: plastics supplier, close to packaging",
        en=["plastic granulates and films for industry"], de=["Kunststoffgranulate und Industriefolien"],
        cust_en="plastics processors", cust_de="kunststoffverarbeitende Unternehmen",
        companies=["Polymer Nord GmbH", "Granulat Werke Stade GmbH"], fairs=["K trade fair in Duesseldorf"]),
    "industrial": dict(truth="not_found",
        en=["machine tools", "industrial sensors"], de=["Werkzeugmaschinen", "Industriesensoren"],
        cust_en="manufacturing companies", cust_de="Industrieunternehmen",
        companies=["Tecmo Antriebstechnik GmbH", "Sensoric Nord GmbH"], fairs=["Hannover Messe"]),
    "it": dict(truth="not_found",
        en=["business software", "IT hardware and services"], de=["Unternehmenssoftware", "IT-Hardware und Services"],
        cust_en="small and mid-sized companies", cust_de="kleine und mittlere Unternehmen",
        companies=["Datenwerk Systems GmbH", "Cloudhafen GmbH"], fairs=["it-sa"]),
    "office": dict(truth="not_found", en=["office furniture"], de=["Büromöbel"],
        cust_en="companies and public authorities", cust_de="Unternehmen und Behörden",
        companies=["Buero Design Nord GmbH"], fairs=["Orgatec"]),
    "medical": dict(truth="not_found", en=["medical devices"], de=["Medizinprodukte"],
        cust_en="hospitals and clinics", cust_de="Kliniken und Praxen",
        companies=["Medivista GmbH"], fairs=["MEDICA"]),
    "logistics": dict(truth="not_found", en=["contract logistics services"], de=["Kontraktlogistik"],
        cust_en="retail and industrial companies", cust_de="Handels- und Industrieunternehmen",
        companies=["Hafenlogistik Nord GmbH"], fairs=["transport logistic"]),
    "electronics": dict(truth="not_found", en=["consumer electronics"], de=["Unterhaltungselektronik"],
        cust_en="private customers", cust_de="Privatkunden", companies=["TechnoMarkt Filiale Altona"], fairs=[]),
    "fashion": dict(truth="not_found", en=["fashion and accessories"], de=["Mode und Accessoires"],
        cust_en="private customers", cust_de="Privatkunden", companies=["Modehaus Strandgut"], fairs=[]),
    "cars": dict(truth="not_found", en=["new and used cars"], de=["Neu- und Gebrauchtwagen"],
        cust_en="private customers", cust_de="Privatkunden", companies=["Autohaus Elbmarsch GmbH"], fairs=[]),
    "gastronomy": dict(truth="partial", note="UNSURE: restaurant kitchen, not the food industry",
        en=[], de=[], cust_en="", cust_de="", companies=["Restaurant Hafenblick"], fairs=[]),
    "none": dict(truth="not_found", en=[], de=[], cust_en="", cust_de="", companies=[], fairs=[]),
}
SECTOR = {"packaging": ("packaging", "Verpackung"), "food": ("food", "Lebensmittel"),
          "beverage": ("beverages", "Getränke"), "consumer": ("cosmetics", "Kosmetik"),
          "plastics": ("plastics", "Kunststoffe"), "industrial": ("industrial goods", "Industriegüter"),
          "it": ("IT", "IT"), "office": ("office furniture", "Büromöbel"),
          "medical": ("medical devices", "Medizinprodukte"), "logistics": ("logistics", "Logistik")}
REGIONS_EN = ["Hamburg and Schleswig-Holstein", "Lower Saxony and Bremen", "Northern Germany",
              "Berlin and Brandenburg", "North Rhine-Westphalia"]
REGIONS_DE = ["Hamburg und Schleswig-Holstein", "Niedersachsen und Bremen", "Norddeutschland",
              "Berlin und Brandenburg", "Nordrhein-Westfalen"]


@dataclass
class Role:
    kind: str                 # field | inside | b2c | other
    title: str
    industry: str
    start: str                # "YYYY-MM"
    end: str | None = None    # None = present
    acq: int = 0              # 0 none, 1 partial, 2 full
    ka: int = 0
    crm: str | None = None    # CRM used in this job (named in a bullet)
    fair: int = 0             # 1 attended, 2 planned/staffed
    company: str | None = None
    city: str = "Hamburg"
    extra: list = field(default_factory=list)   # extra bullets (other jobs, traps)


@dataclass
class Person:
    first: str
    last: str
    lang: str                 # en | de
    fmt: str                  # docx | pdf
    layout: str               # classic | table | summary | simple | twocol
    tier: str
    roles: list
    degree: tuple             # (kind, text, school, years) kind: full|partial|apprent_comm|apprent_other|none
    german: str               # native|C2|C1|fluent|B2|B1|A2
    english: str              # C2|C1|B2|fluent|B1|A2|none
    others: list = field(default_factory=list)  # other languages, as written
    licence: bool = True
    crm_list: str | None = None   # CRM named in the skills list only
    certs: list = field(default_factory=list)   # (text, is_crm)
    summary: str | None = None
    skills: list | None = None
    city: str = "Hamburg"
    tests: str = ""               # what this CV is meant to test
    override: dict = field(default_factory=dict)  # req -> (status, note)
    datefmt: str = "slash"        # slash: 03/2019   mon: Mar 2019


def R(*args, **kwargs):
    return Role(*args, **kwargs)


DEG = {
    "ba_bus": ("full", "B.A. Business Administration"), "bwl": ("full", "B.A. Betriebswirtschaftslehre"),
    "ma_bwl": ("full", "M.A. Betriebswirtschaftslehre"), "msc_econ": ("full", "M.Sc. Economics"),
    "ba_econ": ("full", "B.A. Economics"), "ba_im": ("full", "B.A. International Management"),
    "bsc_ie": ("full", "B.Sc. Industrial Engineering"), "wing": ("full", "B.Sc. Wirtschaftsingenieurwesen"),
    "beng_pack": ("full", "B.Eng. Packaging Technology"), "beng": ("full", "B.Eng. Mechanical Engineering"),
    "dipl_ing": ("full", "Dipl.-Ing. Mechanical Engineering"), "mba": ("full", "MBA, B.A. Business Administration"),
    "ba_mkt": ("full", "B.A. Marketing Management"), "ba_mkt_de": ("full", "B.A. Marketing Management"),
    "bwl_de_bsc": ("full", "B.Sc. Betriebswirtschaftslehre"), "ba_acc": ("full", "B.A. Accounting and Finance"),
    "ba_comm": ("partial", "B.A. Communication Studies"), "ma_ling": ("partial", "M.A. Linguistics"),
    "ba_event": ("partial", "B.A. Event Management"), "bsc_cs": ("partial", "B.Sc. Computer Science"),
    "med": ("partial", "M.Ed. Primary Education"), "msc_ds": ("partial", "M.Sc. Data Science"),
    "bsc_foodchem": ("partial", "B.Sc. Food Chemistry"), "ba_psy": ("partial", "B.A. Psychology"),
    "kfm_gross": ("apprent_comm", "Kauffrau im Groß- und Außenhandel (Ausbildung, IHK)"),
    "kfm_einzel": ("apprent_comm", "Kaufmann im Einzelhandel (Ausbildung, IHK)"),
    "buero": ("apprent_comm", "Kauffrau für Büromanagement (Ausbildung, IHK)"),
    "auto_kfm": ("apprent_comm", "Apprenticeship as automotive sales clerk (Automobilkaufmann, IHK)"),
    "koch": ("apprent_other", "Apprenticeship as a chef (IHK)"),
    "pflege": ("apprent_other", "Ausbildung Gesundheits- und Krankenpflegerin"),
    "lager": ("apprent_other", "Ausbildung Fachkraft für Lagerlogistik (IHK)"),
    "mecha": ("apprent_other", "Apprenticeship as mechatronics technician (IHK)"),
    "abitur": ("none", "Abitur (A-levels)"), "abitur_de": ("none", "Abitur"),
}
SCHOOLS = ["Universität Hamburg", "HAW Hamburg", "Leuphana Universität Lüneburg", "Hochschule Bremen",
           "Fachhochschule Kiel", "Universität Bremen", "Hochschule Hannover"]


def D(key, end_year, years=3, school=None):
    kind, text = DEG[key]
    if kind in ("apprent_comm", "apprent_other"):
        school = school or "Berufsschule Hamburg"
    elif kind == "none":
        school = school or "Gymnasium Altona"
    return (kind, text, school or rng.choice(SCHOOLS), (end_year - years, end_year))


# ---------------------------------------------------------------- the 50 candidates
P = Person
PEOPLE = [
    # ---------------- strong
    P("Jonas", "Albers", "en", "docx", "classic", "strong", [
        R("field", "Key Account Manager", "packaging", "2020-03", None, acq=2, ka=2, crm="Salesforce", fair=2),
        R("field", "Sales Representative (Field Sales)", "food", "2016-04", "2020-02", acq=2, ka=1, crm="Salesforce", fair=1)],
      D("ba_bus", 2016), "native", "C1", tests="Clear strong match"),
    P("Lena", "Brandt", "de", "docx", "classic", "strong", [
        R("field", "Key Account Managerin", "food", "2018-01", None, acq=2, ka=2, crm="SAP CRM", fair=2),
        R("field", "Außendienstmitarbeiterin", "packaging", "2014-09", "2017-12", acq=2, ka=1)],
      D("bwl", 2014), "native", "C1", tests="Strong match, German CV"),
    P("Mehmet", "Yilmaz", "en", "pdf", "simple", "strong", [
        R("field", "Area Sales Manager", "packaging", "2019-06", None, acq=2, ka=2, crm="HubSpot", fair=1),
        R("inside", "Technical Sales Consultant (Inside Sales)", "packaging", "2016-08", "2019-05", acq=1)],
      D("beng_pack", 2016), "native", "C1", others=["Turkish - native"], datefmt="mon",
      tests="Strong; engineering degree; CRM other than Salesforce"),
    P("Sophie", "Hartmann", "en", "docx", "table", "strong", [
        R("field", "Key Account Manager Beverages", "beverage", "2017-02", None, acq=2, ka=2, crm="Salesforce", fair=2)],
      D("msc_econ", 2016, 2), "native", "C2", others=["French - B2"], tests="Strong; experience in a table layout"),
    P("Lukas", "Petersen", "de", "pdf", "twocol", "strong", [
        R("field", "Key Account Manager", "packaging", "2022-01", None, acq=2, ka=2, crm="Salesforce", fair=2),
        R("field", "Gebietsverkaufsleiter", "food", "2015-05", "2021-12", acq=2, ka=1, crm="Salesforce", fair=1)],
      D("wing", 2015), "native", "C1", tests="Strong; two-column PDF, German"),
    P("Anna", "Kowalski", "en", "docx", "summary", "strong", [
        R("field", "Key Account Manager", "consumer", "2016-10", None, acq=2, ka=2, crm="Salesforce", fair=2),
        R("inside", "Sales Coordinator", "consumer", "2014-02", "2016-09", acq=1)],
      D("ba_im", 2014), "C2", "C1", others=["Polish - native"], datefmt="mon",
      tests="Strong in sales, but cosmetics instead of packaging/food (nice-to-have partial)"),
    P("Tobias", "Lange", "en", "docx", "classic", "strong", [
        R("field", "Key Account Manager Packaging Machines", "packaging", "2018-04", None, acq=2, ka=2, crm="Salesforce", fair=2),
        R("field", "Sales Engineer", "industrial", "2012-09", "2018-03", acq=2, ka=1, crm="SAP CRM")],
      D("dipl_ing", 2012, 5), "native", "C1", tests="Strong; long career, engineering background"),
    P("Julia", "Neumann", "en", "pdf", "simple", "strong", [
        R("field", "Key Account Manager", "food", "2019-09", None, acq=2, ka=2, crm="Microsoft Dynamics 365", fair=1),
        R("field", "Junior Sales Representative", "food", "2017-01", "2019-08", acq=1, ka=1)],
      D("ba_bus", 2016), "native", "B2", tests="Strong; English exactly B2 (meets 'B2 or higher')"),

    # ---------------- good (one or two gaps)
    P("Felix", "Schulz", "en", "docx", "classic", "good", [
        R("field", "Account Executive (Field Sales)", "it", "2018-03", None, acq=2, ka=2, crm="Salesforce")],
      D("ba_bus", 2017), "native", "C1", tests="Good sales profile, IT industry, no trade fairs"),
    P("Marie", "Becker", "de", "docx", "table", "good", [
        R("field", "Außendienstmitarbeiterin Lebensmittel", "food", "2016-01", None, acq=2, ka=2, crm="SAP CRM", fair=1)],
      D("kfm_gross", 2015), "native", "B2",
      tests="Good; commercial apprenticeship instead of a degree ('comparable qualification'?)"),
    P("Ahmed", "Hassan", "en", "docx", "classic", "good", [
        R("field", "Key Account Manager", "packaging", "2021-02", None, acq=2, ka=2, fair=1),
        R("field", "Sales Manager (Field)", "logistics", "2018-05", "2021-01", acq=2)],
      D("bsc_ie", 2018), "C1", "C2", others=["Arabic - native"], crm_list="Salesforce",
      tests="CRM only named in the skills list, never in a job"),
    P("Katharina", "Vogel", "en", "pdf", "twocol", "good", [
        R("field", "Sales Representative (Field Sales)", "food", "2019-01", None, acq=2, ka=1, crm="Salesforce", fair=2)],
      D("ba_bus", 2018), "native", "B1", tests="English B1 (below B2); key accounts only partly"),
    P("Niklas", "Wagner", "en", "docx", "summary", "good", [
        R("field", "Field Sales Representative", "packaging", "2024-10", None, acq=2, ka=1, crm="HubSpot", fair=1),
        R("inside", "Inside Sales Representative", "packaging", "2021-09", "2024-09", acq=1, crm="HubSpot")],
      D("ba_bus", 2021), "native", "C1", datefmt="mon",
      tests="Only about 2 years FIELD sales (plus 3 years inside sales): years partly met"),
    P("Elif", "Demir", "de", "docx", "classic", "good", [
        R("field", "Key Account Managerin", "plastics", "2017-07", None, acq=2, ka=2, crm="Salesforce", fair=2)],
      D("bwl", 2016), "native", "C1", others=["Türkisch - Muttersprache"],
      tests="Strong sales, plastics industry (nice-to-have unsure)"),
    P("David", "Fischer", "en", "pdf", "simple", "good", [
        R("field", "Sales Manager Medical Devices", "medical", "2016-03", None, acq=2, ka=2, crm="Salesforce", fair=1)],
      D("ba_bus", 2015), "native", "C1", licence=False, tests="No driving licence mentioned"),
    P("Merle", "Wolf", "en", "docx", "table", "good", [
        R("field", "Key Account Manager", "food", "2018-06", None, acq=2, ka=2, crm="Salesforce", fair=2)],
      D("ba_comm", 2017), "native", "C1", tests="Degree in an unrelated field (communication studies)"),
    P("Sebastian", "Koch", "en", "docx", "classic", "good", [
        R("field", "Regional Sales Manager", "office", "2015-02", None, acq=2, ka=2, fair=1)],
      D("ba_bus", 2014), "native", "B2", certs=[("Salesforce Sales Cloud certification (online course, 2025)", True)],
      tests="CRM only as a certificate/course, no CRM use in a job"),
    P("Laura", "Richter", "de", "pdf", "simple", "good", [
        R("field", "Key Account Managerin Getränke", "beverage", "2020-01", None, acq=1, ka=2, crm="Salesforce", fair=1),
        R("field", "Vertriebsmitarbeiterin Außendienst", "beverage", "2017-03", "2019-12", ka=1)],
      D("ma_bwl", 2016, 2), "native", "C1", tests="New-customer acquisition only partly shown"),
    P("Florian", "Krause", "en", "docx", "classic", "good", [
        R("field", "Technical Sales Manager", "industrial", "2014-05", None, acq=2, ka=2, crm="SAP CRM", fair=2)],
      D("beng", 2014), "native", "C1", tests="Strong sales, machinery industry"),
    P("Svenja", "Meyer", "en", "docx", "summary", "good", [
        R("field", "Area Sales Manager", "food", "2017-04", None, acq=2, ka=2, crm="HubSpot")],
      D("ba_bus", 2016), "native", "B1", datefmt="mon", tests="English B1 and no trade fairs"),

    # ---------------- tricky
    P("Patrick", "Byrne", "en", "docx", "classic", "tricky", [
        R("field", "Key Account Manager", "packaging", "2016-05", None, acq=2, ka=2, crm="Salesforce", fair=2)],
      D("ba_bus", 2015), "B2", "C2", tests="German only B2 (C1 required); English native"),
    P("Nadine", "Keller", "en", "pdf", "simple", "tricky", [
        R("inside", "Senior Inside Sales Representative", "packaging", "2019-08", None, acq=1, ka=1, crm="Salesforce", fair=1),
        R("inside", "Inside Sales Representative", "packaging", "2015-10", "2019-07", acq=1, crm="Salesforce")],
      D("ba_bus", 2015), "native", "C1", tests="7 years INSIDE sales, no field sales"),
    P("Dominik", "Hoffmann", "en", "docx", "classic", "tricky", [
        R("field", "Head of Sales North", "packaging", "2020-01", None, acq=2, ka=2, crm="Salesforce", fair=2),
        R("field", "Key Account Manager", "packaging", "2016-01", "2019-12", acq=2, ka=2, crm="Salesforce", fair=2),
        R("field", "Sales Representative", "food", "2011-04", "2015-12", acq=2, ka=1)],
      D("mba", 2011, 5), "native", "C1", tests="Overqualified (15 years, Head of Sales)"),
    P("Carla", "Ruiz", "en", "docx", "table", "tricky", [
        R("field", "Key Account Manager", "food", "2018-02", None, acq=2, ka=2, crm="Salesforce", fair=1)],
      D("ba_bus", 2017), "fluent", "C1", others=["Spanish - native"], datefmt="mon",
      tests="German 'fluent' without a CEFR level"),
    P("Yusuf", "Aydin", "de", "docx", "classic", "tricky", [
        R("field", "Vertriebsmitarbeiter Außendienst", "it", "2025-06", None, acq=1, ka=1, crm="HubSpot"),
        R("b2c", "Verkäufer", "electronics", "2015-08", "2019-07")],
      D("kfm_einzel", 2015), "native", "B1",
      tests="Mostly retail (B2C); only 1.5 years B2B field sales"),
    P("Ines", "Lorenz", "en", "pdf", "twocol", "tricky", [
        R("field", "Key Account Manager", "food", "2022-09", None, acq=2, ka=1, crm="Salesforce"),
        R("field", "Key Account Manager", "packaging", "2014-03", "2020-06", acq=2, ka=2, crm="Salesforce", fair=2)],
      D("ba_bus", 2013), "native", "C1", tests="Career gap 2020-2022"),
    P("Matteo", "Romano", "en", "docx", "classic", "tricky", [
        R("field", "Key Account Manager", "food", "2015-09", None, acq=2, ka=2, crm="Salesforce", fair=2, city="Milan")],
      D("ba_econ", 2014), "B1", "C1", others=["Italian - native"], city="Milan",
      tests="Strong sales, but German only B1"),
    P("Olga", "Ivanova", "en", "pdf", "simple", "tricky", [
        R("field", "Business Development Manager (Field)", "logistics", "2025-03", None, acq=2, ka=1, crm="Pipedrive"),
        R("inside", "Sales Manager (Inside Sales)", "logistics", "2019-01", "2025-02", acq=2, ka=1, crm="Pipedrive")],
      D("ma_ling", 2018, 2), "C1", "C1", others=["Russian - native"],
      tests="Linguistics degree; mostly inside sales; Pipedrive as CRM"),
    P("Piotr", "Nowak", "en", "docx", "summary", "tricky", [
        R("inside", "Inside Sales Representative", "food", "2022-04", None, acq=1, ka=1),
        R("other", "Customer Service Representative", "food", "2019-02", "2022-03",
          extra=["Handled customer complaints and order changes by phone and e-mail",
                 "Processed returns and credit notes"])],
      D("abitur", 2018), "C1", "B2", others=["Polish - native"],
      certs=[("Certified Key Account Manager (IHK course, 2024)", False),
             ("Salesforce Certified Associate (2025)", True)],
      tests="Certificates (Key Account Manager, Salesforce) without matching work experience; no degree"),
    P("Greta", "Jansen", "de", "docx", "table", "tricky", [
        R("field", "Junior Außendienstmitarbeiterin", "food", "2025-02", None, acq=1),
        R("other", "Marketing Managerin", "food", "2019-04", "2025-01", fair=2,
          extra=["Planung von Kampagnen für Handelspartner und Verkaufsförderung im Lebensmittelhandel",
                 "Erstellung von Produktbroschüren und Verkaufsunterlagen"])],
      D("ba_mkt_de", 2019), "native", "C1",
      summary="Erfahrene Key Account Managerin mit Leidenschaft für den Lebensmittelhandel.",
      override={"ka": ("partial", "UNSURE: key accounts only claimed in the profile text, no job shows it")},
      tests="Claims key account experience in the profile, the jobs do not show it; fairs from marketing"),

    # ---------------- weak
    P("Henrik", "Larsen", "en", "docx", "classic", "weak", [
        R("field", "Sales Trainee (Field Sales)", "industrial", "2025-10", None, acq=1)],
      D("ba_bus", 2025), "C1", "C2", others=["Danish - native"], tests="Graduate, 14 months field sales as a trainee"),
    P("Leonie", "Baumann", "de", "pdf", "simple", "weak", [
        R("other", "Vertriebsassistentin", "packaging", "2018-03", None, ka=1, crm="SAP CRM",
          extra=["Unterstützung des Außendienstes bei Angeboten und Auftragsabwicklung",
                 "Terminplanung und Reisekostenabrechnung für das Vertriebsteam"])],
      D("buero", 2017), "native", "B1", tests="Sales assistant (back office), not a salesperson"),
    P("Malte", "Schroeder", "en", "docx", "classic", "weak", [
        R("other", "Customer Service Agent", "food", "2016-06", None,
          extra=["Answered customer questions about orders and deliveries by phone and e-mail",
                 "Entered orders into SAP and tracked deliveries"])],
      D("abitur", 2015), "native", "B2",
      override={"industry": ("full", "UNSURE: 10 years at a food company, but in customer service")},
      tests="Customer service only, but in the food industry"),
    P("Ayse", "Kaya", "en", "docx", "table", "weak", [
        R("b2c", "Store Manager", "fashion", "2014-03", None,
          extra=["Led a team of 9 sales associates", "Responsible for monthly sales targets and visual merchandising"])],
      D("ba_bus", 2013), "native", "B2", others=["Turkish - native"], licence=False,
      tests="Retail store manager (B2C), business degree"),
    P("Fabian", "Roth", "de", "docx", "classic", "weak", [
        R("other", "Marketing Manager", "packaging", "2017-05", None, fair=2,
          extra=["Verantwortung für Produktmarketing und Kampagnen für Verpackungslösungen",
                 "Erstellung von Verkaufsunterlagen für den Außendienst"])],
      D("ba_mkt", 2016), "native", "C1", tests="Marketing in packaging, organised trade fairs, no sales"),
    P("Theresa", "Brunner", "en", "pdf", "twocol", "weak", [
        R("inside", "Inside Sales Representative", "it", "2025-06", None, acq=1, crm="HubSpot")],
      D("ba_bus", 2025), "native", "C1", tests="18 months inside sales only"),
    P("Kemal", "Arslan", "en", "docx", "summary", "weak", [
        R("b2c", "Car Sales Consultant", "cars", "2012-08", None,
          extra=["Advised private customers and negotiated prices and trade-ins",
                 "Sold about 140 cars per year"])],
      D("auto_kfm", 2012), "native", "B1", others=["Turkish - native"], datefmt="mon",
      tests="Car sales to private customers (B2C), negotiation but not B2B"),
    P("Birte", "Hansen", "en", "docx", "classic", "weak", [
        R("other", "Event Manager", "none", "2015-01", None, fair=2, company="Messe & Event Nord GmbH",
          extra=["Planned and staffed trade fair stands for clients at Anuga, FachPack and Internorga",
                 "Managed budgets and suppliers for corporate events"])],
      D("ba_event", 2014), "native", "C1", tests="Trade fair expert, no sales",
      override={"industry": ("not_found", "UNSURE: event agency; organised fairs such as FachPack for clients")}),
    P("Moritz", "Engel", "de", "docx", "table", "weak", [
        R("field", "Junior Vertriebsmitarbeiter Außendienst", "packaging", "2026-06", None, acq=1)],
      D("bwl_de_bsc", 2026), "native", "C1", tests="Graduate, 6 months field sales"),
    P("Jana", "Voigt", "en", "pdf", "simple", "weak", [
        R("b2c", "Telesales Agent", "none", "2019-05", None, company="DirektDialog Service GmbH",
          extra=["Sold mobile phone contracts to private customers by phone",
                 "Reached 110% of the monthly call targets"])],
      D("abitur", 2018), "native", "B2", licence=False, tests="B2C telesales"),

    # ---------------- other professions
    P("Ole", "Martens", "en", "docx", "classic", "off", [
        R("other", "Head Chef", "gastronomy", "2012-04", None,
          extra=["Led a kitchen team of 8 and planned seasonal menus", "Ordered goods and negotiated with suppliers"])],
      D("koch", 2011), "native", "B1", tests="Chef (food, but gastronomy)"),
    P("Frieda", "Sommer", "de", "docx", "classic", "off", [
        R("other", "Gesundheits- und Krankenpflegerin", "none", "2013-10", None, company="Asklepios-Klinik Nord",
          extra=["Pflege und Betreuung von Patientinnen und Patienten auf der Inneren Station",
                 "Einarbeitung neuer Kolleginnen und Kollegen"])],
      D("pflege", 2013), "native", "B1", tests="Nurse"),
    P("Rafael", "Costa", "en", "pdf", "simple", "off", [
        R("other", "Software Developer", "none", "2016-02", None, company="Codehafen GmbH",
          extra=["Developed web applications in Java and TypeScript",
                 "Built the Salesforce API integration for the sales team's order data"])],
      D("bsc_cs", 2015), "B2", "C1", others=["Portuguese - native"], licence=False,
      override={"crm": ("partial", "UNSURE: built a Salesforce integration as a developer, did not use the CRM in sales")},
      tests="Developer; 'Salesforce' appears, but as an integration project"),
    P("Zoe", "Klein", "en", "docx", "table", "off", [
        R("other", "Primary School Teacher", "none", "2017-08", None, company="Grundschule am Park",
          extra=["Taught German and mathematics in classes 1 to 4", "Organised parent evenings and school events"])],
      D("med", 2017, 2), "native", "C1", tests="Teacher"),
    P("Vincent", "Weber", "en", "docx", "classic", "off", [
        R("other", "Accountant", "none", "2015-09", None, company="Nordkontor Steuerberatung",
          extra=["Prepared monthly and annual financial statements in SAP FI", "Handled accounts payable and receivable"])],
      D("ba_acc", 2015), "native", "C1", tests="Accountant with a business degree"),
    P("Wiebke", "Thomsen", "de", "pdf", "twocol", "off", [
        R("other", "Fachkraft für Lagerlogistik", "packaging", "2013-08", None,
          extra=["Wareneingang, Kommissionierung und Versand von Verpackungsmaterial",
                 "Staplerschein vorhanden, Inventuren"])],
      D("lager", 2013), "native", "A2",
      override={"industry": ("full", "UNSURE: works in a packaging company, but in the warehouse")},
      tests="Warehouse worker in packaging; English A2"),
    P("Arjun", "Mehta", "en", "docx", "summary", "off", [
        R("other", "Data Analyst", "none", "2020-03", None, company="Shopwelle GmbH",
          extra=["Built sales dashboards in Power BI for the e-commerce team", "Analysed customer data with SQL and Python"])],
      D("msc_ds", 2019, 2), "B1", "C2", others=["Hindi - native"], licence=False, tests="Data analyst"),
    P("Mirela", "Popescu", "en", "pdf", "simple", "off", [
        R("other", "Laboratory Technician, Quality Control", "food", "2014-05", None,
          extra=["Tested dairy products for quality and food safety", "Documented results according to IFS standards"])],
      D("bsc_foodchem", 2014), "C1", "B2", others=["Romanian - native"], tests="Food lab technician"),
    P("Konstantin", "Bauer", "en", "docx", "classic", "off", [
        R("other", "Field Service Technician", "packaging", "2012-09", None,
          extra=["Installed and repaired packaging machines at customer sites across Northern Germany",
                 "Trained customer staff on the operation of the machines"])],
      D("mecha", 2012), "native", "B1",
      override={"b2b": ("not_found", "UNSURE: field-based at B2B customers, but service, not sales")},
      tests="Field SERVICE technician at packaging customers (not sales)"),
    P("Selin", "Ozturk", "en", "docx", "table", "off", [
        R("other", "HR Recruiter", "none", "2018-01", None, company="Personalwerk Nord GmbH",
          extra=["Recruited sales and logistics staff for client companies",
                 "Represented the company at career fairs and university events"])],
      D("ba_psy", 2017), "native", "C1", others=["Turkish - native"],
      override={"fairs": ("partial", "UNSURE: career fairs, not trade fairs")},
      tests="HR recruiter; 'career fairs' is not 'trade fairs'"),
]
assert len(PEOPLE) == 50, len(PEOPLE)


# ---------------------------------------------------------------- expected results (the answer key)

def ym(text):
    y, m = text.split("-")
    return int(y), int(m)


def months(role):
    sy, sm = ym(role.start)
    if role.end:
        ey, em = ym(role.end)
        return (ey - sy) * 12 + em - sm
    return (TODAY.year - sy) * 12 + TODAY.month - sm + TODAY.day / 31


LEVEL = ["not_found", "partial", "full"]


def expected(p):
    out = {}
    field_m = sum(months(r) for r in p.roles if r.kind == "field")
    inside_m = sum(months(r) for r in p.roles if r.kind == "inside")
    fy, iy = field_m / 12, inside_m / 12
    if fy >= 3:
        assert fy >= 3.3, f"{p.first}: {fy:.1f} field years is too close to 3"
        out["b2b"] = ("full", f"{fy:.1f} years B2B field sales")
    elif fy >= 1:
        assert fy <= 2.7, f"{p.first}: {fy:.1f} field years is too close to 3"
        out["b2b"] = ("partial", f"only {fy:.1f} years B2B field sales")
    elif iy >= 2:
        out["b2b"] = ("partial", f"no field sales, {iy:.1f} years B2B inside sales")
    else:
        out["b2b"] = ("not_found", f"{fy:.1f} years field sales" if fy else "no B2B sales")

    sales = [r for r in p.roles if r.kind in ("field", "inside", "other")]
    out["acq"] = (LEVEL[max([r.acq for r in sales], default=0)], "")
    out["ka"] = (LEVEL[max([r.ka for r in sales], default=0)], "")

    used = [r.crm for r in p.roles if r.crm]
    if used:
        out["crm"] = ("full", "uses " + used[0] + " in a job")
    elif any(is_crm for _, is_crm in p.certs):
        out["crm"] = ("partial", "CRM only as a certificate")
    elif p.crm_list:
        out["crm"] = ("partial", "CRM only named in the skills list")
    else:
        out["crm"] = ("not_found", "")

    out["german"] = {"native": ("full", "native"), "C2": ("full", "C2"), "C1": ("full", "C1"),
                     "fluent": ("full", "UNSURE: 'fluent' without a CEFR level"),
                     "B2": ("partial", "B2, below C1"),
                     "B1": ("not_found", "UNSURE: B1 is named, but far below C1")}[p.german]
    out["english"] = {"C2": ("full", "C2"), "C1": ("full", "C1"), "B2": ("full", "B2 meets 'B2 or higher'"),
                      "fluent": ("full", "fluent"), "B1": ("partial", "B1, below B2"),
                      "A2": ("not_found", "UNSURE: A2 is named, but far below B2"),
                      "none": ("not_found", "")}[p.english]
    out["licence"] = ("full", "class B") if p.licence else ("not_found", "no licence in the CV")

    kind = p.degree[0]
    out["degree"] = {"full": ("full", p.degree[1]),
                     "partial": ("partial", p.degree[1] + " (other field)"),
                     "apprent_comm": ("partial", "UNSURE: commercial apprenticeship - 'comparable qualification'?"),
                     "apprent_other": ("not_found", "UNSURE: non-commercial apprenticeship"),
                     "none": ("not_found", "no degree")}[kind]

    best = ("not_found", "")
    for r in p.roles:
        truth = IND[r.industry]["truth"]
        if LEVEL.index(truth) > LEVEL.index(best[0]):
            best = (truth, IND[r.industry].get("note", r.industry))
    out["industry"] = best
    out["fairs"] = (LEVEL[max(r.fair for r in p.roles)], "")
    out.update(p.override)
    return out, fy


def fit(exp):
    points = sum(FIT_WEIGHTS[k] * {"full": 1, "partial": 0.5, "not_found": 0}[exp[k][0]] for k in FIT_WEIGHTS)
    pct = 100 * points / sum(FIT_WEIGHTS.values())
    label = ("strong" if pct >= 95 else "good" if pct >= 80 else "medium" if pct >= 60 else
             "weak" if pct >= 35 else "no fit")
    return round(pct), label


# ---------------------------------------------------------------- CV text

def fmt_date(text, p):
    if text is None:
        return "heute" if p.lang == "de" else rng.choice(["present", "Present"])
    y, m = ym(text)
    if p.datefmt == "mon" and p.lang == "en":
        return date(y, m, 1).strftime("%b %Y")
    return f"{m:02d}/{y}"


def bullets(role, p):
    ind = IND[role.industry]
    de = p.lang == "de"
    product = rng.choice((ind["de"] if de else ind["en"]) or ["-"])
    region = rng.choice(REGIONS_DE if de else REGIONS_EN)
    out = []
    if role.kind == "field":
        visits = rng.randint(8, 15)
        out.append(f"Außendienst: Vertrieb von {product} an {ind['cust_de']} im Gebiet {region} (B2B), "
                   f"ca. {visits} Kundenbesuche pro Woche" if de else
                   f"Field-based sales of {product} to {ind['cust_en']} across {region} (B2B), "
                   f"about {visits} customer visits per week")
        out.append("Erstellung von Angeboten, Preis- und Jahresgespräche sowie Vertragsabschlüsse" if de else
                   "Prepared offers, negotiated prices and annual agreements and closed deals")
    elif role.kind == "inside":
        out.append(f"Innendienst: Bearbeitung von Anfragen, Angeboten und Aufträgen von Geschäftskunden "
                   f"per Telefon und E-Mail ({product})" if de else
                   f"Inside sales of {product}: handled enquiries, quotes and orders from business customers "
                   "by phone and e-mail")
    elif role.kind == "b2c" and not role.extra:
        out.append(f"Beratung und Verkauf von {product} an Endkunden im Geschäft" if de else
                   f"Advised walk-in customers and sold {product} in the store")
    if role.acq == 2:
        k, x = rng.randint(8, 25), rng.randint(3, 15) * 100
        out.append(f"Gewinnung von {k} Neukunden, zusätzlicher Jahresumsatz von {x} Tsd. EUR" if de else
                   f"Acquired {k} new customers, adding EUR {x}k in annual revenue")
    elif role.acq == 1:
        out.append("Unterstützung des Teams bei der Recherche und Ansprache potenzieller Neukunden" if de else
                   "Supported the team in researching and contacting potential new customers")
    if role.ka == 2:
        k, x, pct = rng.randint(12, 30), rng.randint(3, 12), rng.randint(8, 25)
        out.append(f"Betreuung von {k} Key Accounts mit einem Jahresvolumen von {x} Mio. EUR; "
                   f"Umsatzsteigerung um {pct} %" if de else
                   f"Managed {k} key accounts with an annual volume of EUR {x}m and grew sales with them by {pct}%")
    elif role.ka == 1:
        out.append("Betreuung kleinerer Bestandskunden und Unterstützung des Key Account Managers bei Großkunden"
                   if de else
                   "Looked after smaller existing customers and supported the key account manager with large customers")
    if role.crm:
        out.append(f"Pflege von Pipeline, Besuchsberichten und Forecasts in {role.crm}" if de else
                   f"Kept the pipeline, visit reports and forecasts up to date in {role.crm}")
    fairs = ind["fairs"] or ["Anuga"]
    if role.fair == 2:
        n = rng.randint(3, 7)
        out.append(f"Planung und Personalplanung des Messestands auf der {rng.choice(fairs)} ({n} Messen pro Jahr), "
                   "inklusive Nachbereitung der Leads" if de else
                   f"Planned and staffed our stand at {rng.choice(fairs)} and other trade fairs ({n} per year), "
                   "including lead follow-up")
    elif role.fair == 1:
        out.append(f"Vertretung des Unternehmens auf Messen wie der {rng.choice(fairs)}" if de else
                   f"Represented the company at trade fairs such as {rng.choice(fairs)}")
    return out + role.extra


def summary(p):
    if p.summary:
        return p.summary
    de = p.lang == "de"
    field_y = sum(months(r) for r in p.roles if r.kind in ("field", "inside")) / 12
    main = p.roles[0]
    if main.kind in ("field", "inside"):
        industries = sorted({SECTOR[r.industry][1 if de else 0] for r in p.roles
                             if r.kind in ("field", "inside") and r.industry in SECTOR})
        what = ", ".join(industries)
        years = f"{field_y:.0f}" if field_y >= 3 else f"{field_y:.1f}".replace(".", "," if de else ".")
        return (f"Vertriebsprofi mit {years} Jahren Erfahrung im B2B-Vertrieb ({what}). "
                "Ich baue gern langfristige Kundenbeziehungen auf." if de else
                f"Sales professional with {years} years of experience in B2B sales ({what}). "
                "I enjoy building long-term customer relationships.")
    total = sum(months(r) for r in p.roles) / 12
    return (f"{main.title} mit {total:.0f} Jahren Berufserfahrung." if de else
            f"{main.title} with {total:.0f} years of professional experience.")


GERMAN_LINE = {"en": {"native": "German - native speaker", "C2": "German - C2", "C1": "German - C1 (business fluent)",
                      "fluent": "German - fluent", "B2": "German - B2", "B1": "German - B1"},
               "de": {"native": "Deutsch - Muttersprache", "C2": "Deutsch - C2", "C1": "Deutsch - C1",
                      "fluent": "Deutsch - fließend", "B2": "Deutsch - B2", "B1": "Deutsch - B1"}}
ENGLISH_LINE = {"en": {"C2": "English - C2 (near native)", "C1": "English - C1 (business fluent)", "B2": "English - B2",
                       "fluent": "English - fluent", "B1": "English - B1 (good working knowledge)",
                       "A2": "English - A2 (basic)"},
                "de": {"C2": "Englisch - C2", "C1": "Englisch - verhandlungssicher (C1)", "B2": "Englisch - B2",
                       "fluent": "Englisch - fließend", "B1": "Englisch - gute Kenntnisse (B1)",
                       "A2": "Englisch - Grundkenntnisse (A2)"}}


def sections(p):
    """The CV as (heading, list of blocks). A block is ('p', text), ('b', text) bullet, ('role', dict)."""
    de = p.lang == "de"
    H = (dict(profile="Profil", exp="Berufserfahrung", edu="Ausbildung", skills="Kenntnisse",
              langs="Sprachen", other="Sonstiges", certs="Zertifikate", ach="Wichtigste Erfolge") if de else
         dict(profile="Profile", exp="Work experience", edu="Education", skills="Skills",
              langs="Languages", other="Other", certs="Certificates", ach="Key achievements"))
    roles = []
    for r in p.roles:
        company = r.company or rng.choice(IND[r.industry]["companies"] or ["Nordwerk GmbH"])
        roles.append(dict(title=r.title, company=company, city=r.city,
                          dates=f"{fmt_date(r.start, p)} - {fmt_date(r.end, p)}", bullets=bullets(r, p)))
    kind, text, school, (y0, y1) = p.degree
    edu = f"{text}, {school}, {y0} - {y1}" if kind in ("full", "partial") else f"{text}, {school}, {y1}"
    crms = sorted({r.crm for r in p.roles if r.crm} | ({p.crm_list} if p.crm_list else set()))
    skills = p.skills or (["MS Office (Excel, PowerPoint)"] + crms +
                          (["Verhandlungsführung", "Präsentation"] if de else ["negotiation", "presentations"]))
    langs = [GERMAN_LINE[p.lang][p.german]] + ([ENGLISH_LINE[p.lang][p.english]] if p.english != "none" else []) + p.others
    if de:
        langs = [l.replace("Turkish", "Türkisch").replace("native", "Muttersprache") for l in langs]
    other = []
    if p.licence:
        other.append(rng.choice(["Führerschein Klasse B, reisebereit", "Führerschein Klasse B"]) if de else
                     rng.choice(["Driving licence class B, happy to travel", "Driving licence: class B"]))
    out = [(H["profile"], [("p", summary(p))])]
    if p.layout == "summary":
        top = [b for r in roles for b in r["bullets"] if any(w in b for w in ("Acquired", "Managed", "Gewinnung", "Betreuung von"))]
        if top:
            out.append((H["ach"], [("b", b) for b in top[:3]]))
    out.append((H["exp"], [("role", r) for r in roles]))
    out.append((H["edu"], [("p", edu)]))
    if p.certs:
        out.append((H["certs"], [("b", c) for c, _ in p.certs]))
    out.append((H["skills"], [("p", ", ".join(skills))]))
    out.append((H["langs"], [("p", l) for l in langs]))
    if other:
        out.append((H["other"], [("p", o) for o in other]))
    return out


def contact(p, idx):
    return (f"{p.city} | {p.first.lower()}.{p.last.lower()}@example.com | +49 151 0000 {idx:04d}")


# ---------------------------------------------------------------- writers

def write_docx(p, idx, path):
    d = docx.Document()
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(10.5)
    d.add_heading(f"{p.first} {p.last}", 0)
    d.add_paragraph(contact(p, idx))
    for heading, blocks in sections(p):
        d.add_heading(heading, 1)
        if p.layout == "table" and blocks and blocks[0][0] == "role":
            table = d.add_table(rows=0, cols=2)
            table.style = "Table Grid"
            for _, r in blocks:
                cells = table.add_row().cells
                cells[0].text = r["dates"]
                cells[1].text = f"{r['title']}, {r['company']}, {r['city']}"
                for b in r["bullets"]:
                    cells[1].add_paragraph("- " + b)
            continue
        if p.layout == "table" and heading in ("Languages", "Sprachen"):
            table = d.add_table(rows=0, cols=2)
            for _, line in blocks:
                name, _, level = line.partition(" - ")
                cells = table.add_row().cells
                cells[0].text, cells[1].text = name, level
            continue
        for kind, value in blocks:
            if kind == "role":
                para = d.add_paragraph()
                para.add_run(value["title"]).bold = True
                para.add_run(f" - {value['company']}, {value['city']}")
                d.add_paragraph(value["dates"])
                for b in value["bullets"]:
                    d.add_paragraph(b, style="List Bullet")
            elif kind == "b":
                d.add_paragraph(value, style="List Bullet")
            else:
                d.add_paragraph(value)
    d.core_properties.author = "Test data generator"
    d.core_properties.comments = "Fictional test CV"
    d.save(path)


pdfmetrics.registerFont(TTFont("DejaVu", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
ST = dict(
    name=ParagraphStyle("name", fontName="DejaVu-Bold", fontSize=18, leading=22, spaceAfter=4),
    h=ParagraphStyle("h", fontName="DejaVu-Bold", fontSize=11.5, leading=15, spaceBefore=8, spaceAfter=3),
    p=ParagraphStyle("p", fontName="DejaVu", fontSize=9.5, leading=12.5),
    b=ParagraphStyle("b", fontName="DejaVu", fontSize=9.5, leading=12.5, leftIndent=10, bulletIndent=0),
    role=ParagraphStyle("role", fontName="DejaVu-Bold", fontSize=10, leading=13, spaceBefore=4),
)


def esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def story_for(blocks_by_heading):
    story = []
    for heading, blocks in blocks_by_heading:
        story.append(Paragraph(esc(heading), ST["h"]))
        for kind, value in blocks:
            if kind == "role":
                story.append(Paragraph(esc(f"{value['title']} - {value['company']}, {value['city']}"), ST["role"]))
                story.append(Paragraph(esc(value["dates"]), ST["p"]))
                for b in value["bullets"]:
                    story.append(Paragraph(esc(b), ST["b"], bulletText="•"))
            elif kind == "b":
                story.append(Paragraph(esc(value), ST["b"], bulletText="•"))
            else:
                story.append(Paragraph(esc(value), ST["p"]))
    return story


def write_pdf(p, idx, path):
    secs = sections(p)
    head = [Paragraph(esc(f"{p.first} {p.last}"), ST["name"]), Paragraph(esc(contact(p, idx)), ST["p"]),
            Spacer(1, 4)]
    if p.layout != "twocol":
        doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                                topMargin=18 * mm, bottomMargin=18 * mm, title=f"CV {p.first} {p.last}",
                                author="Test data generator")
        doc.build(head + story_for(secs))
        return
    side_names = {"Skills", "Kenntnisse", "Languages", "Sprachen", "Other", "Sonstiges", "Certificates", "Zertifikate"}
    side = [s for s in secs if s[0] in side_names]
    main = [s for s in secs if s[0] not in side_names]
    w, h = A4
    left = Frame(15 * mm, 15 * mm, 55 * mm, h - 30 * mm, id="side")
    right = Frame(75 * mm, 15 * mm, w - 90 * mm, h - 30 * mm, id="main")
    full = Frame(15 * mm, 15 * mm, w - 30 * mm, h - 30 * mm, id="full")
    doc = BaseDocTemplate(path, pagesize=A4, title=f"CV {p.first} {p.last}", author="Test data generator")
    doc.addPageTemplates([PageTemplate("first", [left, right]), PageTemplate("later", [full])])
    doc.build(story_for(side) + [NextPageTemplate("later"), FrameBreak()] + head + story_for(main))


def write_scanned(path):
    """A CV as an image only (no text layer): the app should report it as unreadable."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 28)
    lines = ["Max Scanmann", "Key Account Manager", "", "Work experience",
             "03/2018 - present  Key Account Manager, Weserpack GmbH",
             "Managed 20 key accounts, Salesforce", "", "Languages: German native, English C1",
             "Driving licence class B"]
    for i, line in enumerate(lines):
        draw.text((100, 120 + i * 50), line, fill="black", font=font)
    img.save(path, "PDF", resolution=150)


# ---------------------------------------------------------------- main

def main(out_dir):
    os.makedirs(os.path.join(out_dir, "cvs"), exist_ok=True)
    os.makedirs(os.path.join(out_dir, "extras"), exist_ok=True)
    key_rows, overview = [], []
    for idx, p in enumerate(PEOPLE, start=1):
        name = f"CV_{p.first}_{p.last}.{p.fmt}"
        path = os.path.join(out_dir, "cvs", name)
        (write_docx if p.fmt == "docx" else write_pdf)(p, idx, path)
        exp, fy = expected(p)
        for req, key in KEYS.items():
            status, note = exp[req]
            key_rows.append(dict(candidate=p.first.lower(), req_key=key, expected=status, note=note))
        pct, label = fit(exp)
        overview.append({"candidate": p.first.lower(), "file": name, "language": p.lang, "layout": p.layout,
                         "group": p.tier, "expected_fit": label, "expected_fit_pct": pct,
                         "b2b_field_years": round(fy, 1), "what_it_tests": p.tests,
                         **{req: exp[req][0] for req in KEYS}})
    write_scanned(os.path.join(out_dir, "extras", "CV_Max_Scanmann_scanned.pdf"))
    with open(os.path.join(out_dir, "answer_key_jd6.csv"), "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["candidate", "req_key", "expected", "note"])
        writer.writeheader()
        writer.writerows(key_rows)
    overview.sort(key=lambda r: -r["expected_fit_pct"])
    with open(os.path.join(out_dir, "overview.csv"), "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(overview[0]))
        writer.writeheader()
        writer.writerows(overview)
    print(f"{len(PEOPLE)} CVs, {len(key_rows)} answer-key rows -> {out_dir}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "jd6_test_cvs")
