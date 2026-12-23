"""Ce que contiennent les ETF courants : pays, secteurs et premières entreprises de l'indice suivi.

Chiffres relevés dans les fiches officielles, à la date indiquée. À rafraîchir de temps en temps : un indice bouge lentement."""

TECH, FIN, SANTE, LOISIR = "Technologie", "Banques et assurances", "Santé", "Loisirs, auto et commerce"
MEDIA, INDUS, QUOTID, ENERGIE = "Internet et médias", "Industrie", "Produits du quotidien", "Énergie"
ELEC, IMMO, MATER = "Électricité et eau", "Immobilier", "Matériaux"
AUTRES = "Autres pays"

INDICES = {
    "sp500": {
        "indice": "S&P 500", "date": "2026-11-30", "source": "fiche Amundi", "entreprises": 503, "inclus_dans": "world",
        "pays": {"États-Unis": 100.0},
        "secteurs": {TECH: 34.86, FIN: 12.77, SANTE: 10.58, LOISIR: 9.76, MEDIA: 8.91, INDUS: 8.35, QUOTID: 5.36,
                     ENERGIE: 3.55, ELEC: 2.17, IMMO: 1.90, MATER: 1.79},
        "top": {"Apple": 8.32, "Microsoft": 5.82, "Nvidia": 5.79, "Alphabet (Google)": 4.63, "Amazon": 3.97, "Broadcom": 2.36,
                "Meta (Facebook)": 2.21, "Tesla": 1.79, "Eli Lilly": 1.77}},
    "china": {
        "indice": "MSCI China Screened", "date": "2026-06-30", "source": "fiche Amundi", "entreprises": 502,
        "pays": {"Chine": 100.0},
        "secteurs": {LOISIR: 23.64, FIN: 20.68, MEDIA: 19.84, TECH: 13.46, INDUS: 5.47, SANTE: 5.37, MATER: 3.73,
                     QUOTID: 3.02, ENERGIE: 2.06, IMMO: 1.58, ELEC: 1.14},
        "top": {"Tencent": 14.87, "Alibaba": 8.95, "China Construction Bank": 3.98, "ICBC": 2.48, "Xiaomi": 2.15,
                "NetEase": 2.01, "PDD (Temu)": 1.96, "Meituan": 1.96, "Bank of China": 1.96, "Ping An": 1.94}},
    "world": {
        "indice": "MSCI World", "date": "2026-11-30", "source": "fiche MSCI", "entreprises": 1248,
        "pays": {"États-Unis": 72.85, "Japon": 5.67, "Royaume-Uni": 3.52, "Canada": 3.42, "Suisse": 2.37, AUTRES: 12.17},
        "secteurs": {TECH: 27.78, FIN: 16.48, INDUS: 10.92, SANTE: 10.43, LOISIR: 9.35, MEDIA: 7.75, QUOTID: 5.61,
                     ENERGIE: 4.19, MATER: 3.20, ELEC: 2.61, IMMO: 1.66},
        "top": {"Apple": 5.99, "Nvidia": 4.04, "Microsoft": 3.96, "Alphabet (Google)": 3.57, "Amazon": 2.89, "Broadcom": 1.69,
                "Meta (Facebook)": 1.60, "Tesla": 1.36, "Eli Lilly": 1.29}},
}

# ISIN -> (indice, réinvestit ses dividendes)
ETF = {"FR0011871136": ("sp500", True), "FR0011871128": ("sp500", True), "FR0011550185": ("sp500", True),
       "FR0011871078": ("china", True), "LU1681043599": ("world", True), "IE00B4L5Y983": ("world", True)}


def of(isin: str) -> dict | None:
    e = ETF.get(isin)
    return {**INDICES[e[0]], "cle": e[0], "capitalisant": e[1]} if e else None
