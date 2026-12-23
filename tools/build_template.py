from datetime import date
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.comments import Comment

import sys
from pathlib import Path

OUT = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[1] / "templates" / "Mon patrimoine - import.xlsx")
# Modèle vierge : aucune donnée personnelle, les valeurs propres à chacun restent vides.
PERSONAL = {"solde_mensuel_prevu", "epargne_voiture_budget", "depenses_mensuelles", "revenu_net_imposable",
            "tmi", "plafond_per", "tmi_retraite", "cet_jours", "cet_valeur_jour", "abondement_percol",
            "volatilite_actions"}

F = "Arial"
BLUE = Font(name=F, color="0000FF")
BLACK = Font(name=F, color="000000")
GREEN = Font(name=F, color="008000")
BOLD = Font(name=F, bold=True)
HEAD = Font(name=F, bold=True, color="FFFFFF")
TITLE = Font(name=F, bold=True, size=14)
SUB = Font(name=F, italic=True, color="595959")
HEAD_FILL = PatternFill("solid", fgColor="1F2937")
YELLOW = PatternFill("solid", fgColor="FFFF00")
EX_FILL = PatternFill("solid", fgColor="F2F2F2")
thin = Side(style="thin", color="BFBFBF")
BORDER = Border(bottom=thin)

EUR = '#,##0.00 €;-#,##0.00 €;"-"'
EUR0 = '#,##0 €;-#,##0 €;"-"'
PCT = '0.00%;-0.00%;"-"'
DATE = "DD/MM/YYYY"

wb = Workbook()

# ---------- Listes (hidden) ----------
lists = {
    "types_compte": ["Livret A", "LDDS", "LEP", "Livret Jeune", "PEL", "PEA", "CTO",
                     "Assurance-vie", "PER", "PERCOL", "PEE", "Compte courant",
                     "Crypto", "Immobilier", "Crédit"],
    "poches": ["Sécurité", "Voiture", "Maison", "Retraite", "Plaisir"],
    "types_operation": ["dépôt", "retrait", "achat", "vente", "dividende", "intérêts",
                        "frais", "abondement"],
    "classes": ["action", "obligation", "monétaire", "fonds euros", "crypto", "or",
                "immobilier"],
    "oui_non": ["oui", "non"],
    "disponibilite": ["Immédiate", "Quelques jours", "Bloqué"],
}
ws_l = wb.active
ws_l.title = "Listes"
ranges = {}
for col, (name, vals) in enumerate(lists.items(), start=1):
    c = ws_l.cell(row=1, column=col, value=name)
    c.font = BOLD
    for i, v in enumerate(vals, start=2):
        ws_l.cell(row=i, column=col, value=v).font = BLACK
    letter = ws_l.cell(row=1, column=col).column_letter
    ranges[name] = f"Listes!${letter}$2:${letter}${len(vals) + 1}"


def table(ws, headers, widths, formats=None):
    for i, (h, w) in enumerate(zip(headers, widths), start=1):
        c = ws.cell(row=1, column=i, value=h)
        c.font = HEAD
        c.fill = HEAD_FILL
        c.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[c.column_letter].width = w
    ws.row_dimensions[1].height = 30
    ws.freeze_panes = "A2"
    if formats:
        for col, fmt in formats.items():
            for r in range(2, 501):
                ws[f"{col}{r}"].number_format = fmt
                ws[f"{col}{r}"].font = BLUE


def dv_list(ws, rng_name, cells, allow_blank=True):
    dv = DataValidation(type="list", formula1=f"={ranges[rng_name]}", allow_blank=allow_blank)
    dv.error = "Choisis une valeur de la liste."
    dv.errorTitle = "Valeur non prévue"
    ws.add_data_validation(dv)
    dv.add(cells)


def dv_compte(ws, cells):
    dv = DataValidation(type="list", formula1="=Comptes!$A$2:$A$200", allow_blank=True)
    dv.error = "Cet id_compte n'existe pas dans l'onglet Comptes."
    dv.errorTitle = "Compte inconnu"
    ws.add_data_validation(dv)
    dv.add(cells)


def fill_row(ws, r, values, font=BLUE):
    for i, v in enumerate(values, start=1):
        c = ws.cell(row=r, column=i, value=v)
        c.font = font


# ---------- Comptes ----------
ws = wb.create_sheet("Comptes")
table(ws,
      ["id_compte", "nom", "établissement", "type", "poche", "frais_enveloppe_%",
       "date_ouverture", "propriétaire", "entité", "taux_%", "plafond_€", "disponibilité",
       "remarque"],
      [18, 26, 20, 16, 12, 14, 14, 13, 10, 10, 13, 15, 60],
      {"F": PCT, "G": DATE, "J": PCT, "K": EUR0})
comptes = [
]
for r, row in enumerate(comptes, start=2):
    fill_row(ws, r, row)
dv_list(ws, "types_compte", "D2:D200")
dv_list(ws, "poches", "E2:E200")
dv_list(ws, "disponibilite", "L2:L200")

# ---------- Opérations ----------
ws = wb.create_sheet("Opérations")
table(ws,
      ["date", "id_compte", "type", "isin", "quantité", "prix_unitaire", "montant", "frais",
       "devise", "libellé"],
      [12, 18, 13, 16, 10, 13, 13, 10, 8, 40],
      {"A": DATE, "E": "#,##0.####", "F": EUR, "G": EUR, "H": EUR})
dv_compte(ws, "B2:B500")
dv_list(ws, "types_operation", "C2:C500")

# ---------- Soldes ----------
ws = wb.create_sheet("Soldes")
table(ws, ["date", "id_compte", "solde", "source"], [12, 18, 14, 50],
      {"A": DATE, "C": EUR})
dv_compte(ws, "B2:B500")

# ---------- Supports ----------
ws = wb.create_sheet("Supports")
table(ws,
      ["isin", "ticker", "nom", "classe", "TER_%", "zone", "secteur", "taille", "devise",
       "cours_auto"],
      [16, 10, 36, 13, 9, 14, 16, 10, 8, 11],
      {"E": PCT})
dv_list(ws, "classes", "D2:D300")
dv_list(ws, "oui_non", "J2:J300")

# ---------- Valeurs_manuelles ----------
ws = wb.create_sheet("Valeurs_manuelles")
table(ws, ["date", "id_compte", "isin", "valeur", "source"], [12, 18, 16, 14, 50],
      {"A": DATE, "D": EUR})
dv_compte(ws, "B2:B500")

# ---------- Hypothèses ----------
ws = wb.create_sheet("Hypothèses")
table(ws, ["clé", "libellé", "valeur", "commentaire", "source"], [26, 46, 13, 60, 70])
H = "'Hypothèses'"
hyp = [
    ("solde_mensuel_prevu", "Solde mensuel prévu", None, EUR,
     "Ce qui reste chaque mois après dépenses.", "À renseigner"),
    ("epargne_voiture_budget", "Épargne déjà prévue dans le budget pour un projet", None, EUR,
     "", "À renseigner"),
    ("depenses_mensuelles", "Dépenses mensuelles prévues", None, EUR,
     "Sert au calcul de l'objectif Sécurité.", "À renseigner"),
    ("mois_securite", "Mois de dépenses à garder en sécurité", 3, "0",
     "Repère courant : 3 à 6 mois.", "Méthode des poches d'épargne"),
    ("rendement_actions", "Rendement annuel moyen supposé des actions (ETF monde)", 0.06, PCT,
     "Hypothèse prudente, sans garantie.", "Hypothèse à ajuster"),
    ("frais_etf", "Frais annuels d'un ETF monde (ordre de grandeur)", 0.003, PCT,
     "Hors frais du contrat.", "Ordre de grandeur, à vérifier sur la fiche de l'ETF"),
    ("inflation", "Inflation annuelle supposée", 0.02, PCT,
     "Même hypothèse que l'objectif d'indépendance financière de Finary.", "finary.com/fr/objectifs, consulté le 21/12/2026"),
    ("taux_retrait", "Taux de retrait pour vivre de son capital (simulation)", 0.04, PCT,
     "Cible d'indépendance financière = dépenses annuelles / ce taux. 4 % est un repère courant, à ajuster.", "Hypothèse à ajuster"),
    ("volatilite_actions", "Volatilité annuelle des actions (simulation)", None, PCT,
     "À renseigner avant la V2 (simulateur Monte-Carlo).", "À compléter"),
    ("revenu_net_imposable", "Revenu net imposable annuel", None, EUR0,
     "Cumul net imposable de la fiche de paie de décembre.", "À renseigner"),
    ("tmi", "Tranche marginale d'imposition", None, PCT,
     "À comparer avec l'avis d'imposition.", "Méthode des poches d'épargne"),
    ("plafond_per", "Plafond de déduction PER", None, EUR0,
     "Le plafond exact figure sur l'avis d'imposition.", "À renseigner"),
    ("tmi_retraite", "TMI supposée à la retraite", None, PCT, "", "Hypothèse personnelle"),
    ("taxe_sortie_per", "Taxe sur les gains à la sortie du PER", 0.314, PCT,
     "12,8 % d'impôt + 18,6 % de prélèvements sociaux.", "service-public.gouv.fr A18841, consulté le 14/12/2026"),
    ("indice_reference", "Indice de référence (ticker Yahoo Finance)", "CW8.PA", "@",
     "Sert à comparer ta performance. CW8.PA = ETF MSCI World coté à Paris.", "Choix par défaut, modifiable"),
    ("cet_jours", "Jours de CET transférés par an sur le PERCOL", None, "0",
     "", "À renseigner"),
    ("cet_valeur_jour", "Valeur brute d'une journée de CET", None, EUR0,
     "Valeur figurant sur le relevé CET.", "À renseigner"),
    ("abondement_percol", "Abondement de l'entreprise sur le PERCOL", None, PCT,
     "", "À renseigner"),
    ("csg_crds", "CSG-CRDS sur les jours de CET et l'abondement", 0.097, PCT,
     "", "malakoffhumanis.com, consulté le 14/12/2026"),
]
for r, (key, lab, val, fmt, com, src) in enumerate(hyp, start=2):
    if key in PERSONAL:
        val, src = None, "À renseigner"
    ws.cell(row=r, column=1, value=key).font = BLACK
    ws.cell(row=r, column=2, value=lab).font = BLACK
    c = ws.cell(row=r, column=3, value=val)
    c.font = BLUE
    c.number_format = fmt
    if val is None or "À compléter" in src or "Estimation" in src:
        c.fill = YELLOW
    ws.cell(row=r, column=4, value=com).font = BLACK
    ws.cell(row=r, column=5, value=src).font = BLACK
# derived: monthly CET amount net placed on PERCOL
r = len(hyp) + 2
ws.cell(row=r, column=1, value="percol_mensuel_net").font = BLACK
ws.cell(row=r, column=2, value="Équivalent mensuel net placé sur le PERCOL").font = BLACK


def hv(key):
    return f"INDEX({H}!$C:$C,MATCH(\"{key}\",{H}!$A:$A,0))"


c = ws.cell(row=r, column=3,
            value=f"={hv('cet_jours')}*{hv('cet_valeur_jour')}*(1+{hv('abondement_percol')})*(1-{hv('csg_crds')})/12")
c.font = BLACK
c.number_format = EUR0
ws.cell(row=r, column=4, value="Jours × valeur × (1 + abondement) × (1 − CSG) / 12.").font = BLACK
ws.cell(row=r, column=5, value="Calcul").font = BLACK

# ---------- Objectifs ----------
ws = wb.create_sheet("Objectifs")
table(ws,
      ["poche", "nom", "montant_cible", "date_cible", "part_du_solde_%", "versement_fixe",
       "versement_mensuel", "rendement_visé_%", "profil_risque", "supports_adaptés", "règle_de_gestion"],
      [11, 22, 14, 12, 13, 13, 15, 13, 18, 44, 60])
obj = [
    ["Sécurité", "Épargne de précaution", None, None, None, None, None, "Aucun risque",
     "Livret A, LDDS, LEP si éligible", "Disponible tout de suite. À reconstituer en premier si tu y touches."],
    ["Voiture", "Voiture", None, None, None, None, None, "Aucun risque",
     "Livrets, LEP, compte à terme court, fonds euros", "Capital garanti : la date d'achat peut arriver plus tôt que prévu."],
    ["Maison", "Apport maison", None, None, None, None, None, "Modéré, puis prudent",
     "PEL, fonds euros, PEA, PEE, PERCOL", "Réduire la part en actions à 2 ou 3 ans de l'achat."],
    ["Retraite", "Retraite", None, None, None, None, None, "Dynamique",
     "PER, PERECO, PEA, assurance-vie en ETF", "Argent laissé de côté jusqu'à la retraite, versements réguliers."],
    ["Plaisir", "Plaisir", None, None, None, None, None, "Aucun risque",
     "Livret A, LDDS, Livret Jeune, livret boosté", "Se remplit et se vide chaque année."],
]
for r, row in enumerate(obj, start=2):
    poche, nom, cible, dcible, part, fixe, rdt, profil, supp, regle = row
    vals = [poche, nom, cible, dcible, part, fixe, None, rdt, profil, supp, regle]
    for i, v in enumerate(vals, start=1):
        c = ws.cell(row=r, column=i, value=v)
        c.font = BLUE
    ws[f"C{r}"].number_format = EUR0
    ws[f"D{r}"].number_format = DATE
    ws[f"E{r}"].number_format = PCT
    ws[f"F{r}"].number_format = EUR0
    ws[f"G{r}"].number_format = EUR0
    ws[f"H{r}"].number_format = PCT
    ws[f"G{r}"] = f"=E{r}*{hv('solde_mensuel_prevu')}+F{r}"
    ws[f"G{r}"].font = BLACK
# Sécurité target = dépenses × mois ; Maison fixed contribution = CET monthly
ws["C2"] = f"={hv('depenses_mensuelles')}*{hv('mois_securite')}"
ws["C2"].font = BLACK
ws["C2"].comment = Comment("Calculé : dépenses mensuelles × mois de sécurité (onglet Hypothèses).", "Claude")
tr = len(obj) + 2
ws.cell(row=tr, column=1, value="Total").font = BOLD
for col in ("C", "E", "F", "G"):
    c = ws[f"{col}{tr}"]
    c.value = f"=SUM({col}2:{col}{tr - 1})"
    c.font = BOLD
    c.number_format = PCT if col == "E" else EUR0
dv_list(ws, "poches", "A2:A50")

# ---------- Crédits ----------
ws = wb.create_sheet("Crédits")
table(ws,
      ["id_compte", "montant", "taux_%", "durée_mois", "date_début", "assurance_mensuelle", "bien_lié"],
      [18, 13, 9, 11, 12, 18, 20],
      {"B": EUR, "C": PCT, "E": DATE, "F": EUR})

# ---------- Mouvements ----------
ws = wb.create_sheet("Mouvements")
table(ws, ["date", "id_compte", "libellé", "montant", "catégorie"], [12, 18, 50, 13, 22],
      {"A": DATE, "D": EUR})
dv_compte(ws, "B2:B500")

# ---------- Règles ----------
ws = wb.create_sheet("Règles")
table(ws, ["mot_clé", "catégorie", "sous_catégorie"], [30, 22, 22])

# ---------- Allocation_cible ----------
ws = wb.create_sheet("Allocation_cible")
table(ws, ["classe", "part_cible_%"], [22, 14], {"B": PCT})
dv = DataValidation(type="list", allow_blank=True,
                    formula1='"Actions,Obligations,Monétaire,Fonds euros,Livrets,Liquidités,Crypto,Or,Immobilier"')
dv.error = "Choisis une classe de la liste."
dv.errorTitle = "Classe non prévue"
ws.add_data_validation(dv)
dv.add("A2:A30")
ws["D1"] = "Total"
ws["D1"].font = HEAD
ws["D1"].fill = HEAD_FILL
ws["E1"] = "=SUM(B2:B30)"
ws["E1"].number_format = PCT
ws["E1"].font = BLACK
ws["D2"] = "Le total doit faire 100 %."
ws["D2"].font = SUB

# ---------- Lisez-moi (first) ----------
ws = wb.create_sheet("Lisez-moi", 0)
ws.column_dimensions["A"].width = 20
for col in "BCDEFGHIJ":
    ws.column_dimensions[col].width = 16
ws["A1"] = "Mon patrimoine : fichier d'import"
ws["A1"].font = TITLE
ws["A2"] = ("Ce classeur alimente l'app locale. Une ligne = un fait ; on ajoute des lignes, "
            "on ne réécrit pas le passé.")
ws["A2"].font = SUB
ws["A4"] = "Légende"
ws["A4"].font = BOLD
ws["A5"] = "Texte bleu"
ws["A5"].font = BLUE
ws["B5"] = "valeur saisie à la main"
ws["A6"] = "Texte noir"
ws["A6"].font = BLACK
ws["B6"] = "calcul automatique, ne pas toucher"
ws["A7"] = "Texte vert"
ws["A7"].font = GREEN
ws["B7"] = "valeur reprise d'un autre onglet"
ws["A8"] = "Fond jaune"
ws["A8"].fill = YELLOW
ws["A8"].font = BLACK
ws["B8"] = "à compléter (relevés, avis d'imposition, fiche de paie)"
for r in range(5, 9):
    ws[f"B{r}"].font = BLACK

ws["A10"] = "Onglets"
ws["A10"].font = BOLD
tabs = [
    ("Comptes", "un compte ou une enveloppe", "Un id_compte court et unique par compte (ex. PEA)."),
    ("Opérations", "un mouvement sur un compte investi (PEA, PERCOL)", "Montants toujours positifs, le type donne le sens."),
    ("Soldes", "le solde d'un compte sans positions, à une date (Livret A)", "Montants toujours positifs, le type donne le sens."),
    ("Supports", "un titre ou un fonds détenu", "ticker au format Yahoo Finance (ex. CW8.PA)."),
    ("Valeurs_manuelles", "la valeur d'un actif non coté, à une date", "Vide."),
    ("Objectifs", "un objectif par poche", "Versement mensuel calculé : part du solde + versement fixe."),
    ("Crédits", "un prêt", "Vide."),
    ("Mouvements", "une ligne du relevé du compte courant (écran Budget)", "Montant signé : négatif pour une dépense."),
    ("Règles", "un mot du libellé et la catégorie qu'il donne", "La première règle qui correspond l'emporte."),
    ("Allocation_cible", "la part visée pour une classe d'actifs", "Facultatif. Sert au rééquilibrage, total 100 %."),
    ("Hypothèses", "un paramètre de calcul", "Les valeurs vides sont à renseigner."),
]
for col, h in (("A", "Onglet"), ("B", "Une ligne ="), ("F", "À savoir")):
    ws[f"{col}11"] = h
    ws[f"{col}11"].font = HEAD
    ws[f"{col}11"].fill = HEAD_FILL
for col in "CDEGHIJ":
    ws[f"{col}11"].fill = HEAD_FILL
ws["D11"] = None
for r, (name, line, state) in enumerate(tabs, start=12):
    ws[f"A{r}"] = name
    ws[f"A{r}"].font = BOLD
    ws[f"B{r}"] = line
    ws[f"B{r}"].font = BLACK
    ws[f"F{r}"] = state
    ws[f"F{r}"].font = BLACK

r0 = 12 + len(tabs) + 1
ws[f"A{r0}"] = "Exemples de lignes (format attendu, à ne pas recopier tel quel)"
ws[f"A{r0}"].font = BOLD
examples = [
    ("Opérations", ["date", "id_compte", "type", "isin", "quantité", "prix_unitaire", "montant", "frais", "devise"],
     [date(2027, 1, 15), "PEA", "achat", "LU1681043599", 2, 550.00, 1100.00, 1.99, "EUR"]),
    ("Opérations", ["date", "id_compte", "type", "isin", "quantité", "prix_unitaire", "montant", "frais", "devise"],
     [date(2027, 3, 1), "PERCOL", "abondement", None, None, None, 247.50, 0, "EUR"]),
    ("Soldes", ["date", "id_compte", "solde", "source"],
     [date(2026, 12, 31), "LIVRET_A", 1500.00, "Relevé de décembre 2026"]),
    ("Supports", ["isin", "ticker", "nom", "classe", "TER_%", "zone", "secteur", "taille", "devise"],
     ["LU1681043599", "CW8.PA", "Amundi MSCI World UCITS ETF", "action", 0.0038, "Monde", "Diversifié", "Grande", "EUR"]),
]
r = r0 + 1
for tab, heads, vals in examples:
    ws[f"A{r}"] = tab
    ws[f"A{r}"].font = BOLD
    for i, h in enumerate(heads):
        c = ws.cell(row=r, column=2 + i, value=h)
        c.font = Font(name=F, bold=True, color="595959")
    for i, v in enumerate(vals):
        c = ws.cell(row=r + 1, column=2 + i, value=v)
        c.font = BLUE
        c.fill = EX_FILL
        if isinstance(v, date):
            c.number_format = DATE
        elif heads[i] in ("prix_unitaire", "montant", "frais", "solde"):
            c.number_format = EUR
        elif heads[i] == "TER_%":
            c.number_format = PCT
    r += 3
ws[f"A{r}"] = ("Les exemples ci-dessus sont fictifs (montants inventés pour montrer le format) ; "
               "seuls les onglets de données sont importés par l'app.")
ws[f"A{r}"].font = SUB
notes = [
    "Bon à savoir",
    "• ticker : le code Yahoo Finance, avec le suffixe de la place (CW8.PA = Paris, .AS = Amsterdam, .DE = Francfort). Laisse vide pour un fonds non coté (FCPE du PERCOL, fonds euros).",
    "• Valeurs_manuelles : avec un isin, valeur = prix d'une part (valeur liquidative) ; sans isin, valeur = valeur totale du compte à cette date, lue sur le relevé.",
    "• Opérations : si tu ne saisis que tes achats, l'app compte automatiquement les versements qui les ont financés.",
    "• Pourcentages en fraction : 1,7 % s'écrit 0,017 (le format % de la cellule l'affiche 1,70 %).",
    "• Relevés CSV : dépose les exports de ta banque dans un dossier « Relevés » à côté de ce fichier, un sous-dossier par id_compte (ex. Relevés/COURANT). Ils s'ajoutent à Mouvements ou Opérations à chaque import, sans doublon.",
]
for i, n in enumerate(notes):
    ws[f"A{r + 2 + i}"] = n
    ws[f"A{r + 2 + i}"].font = BOLD if i == 0 else BLACK

# fonts everywhere default Arial for unstyled cells
for sh in wb.worksheets:
    for row in sh.iter_rows():
        for c in row:
            if c.value is not None and (c.font is None or c.font.name != F):
                c.font = Font(name=F, bold=c.font.bold if c.font else False,
                              italic=c.font.italic if c.font else False,
                              color=c.font.color if c.font else None,
                              size=c.font.size if c.font else 11)

ws_l.sheet_state = "hidden"
wb.active = 0
wb.save(OUT)
print("saved", OUT)
