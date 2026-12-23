"""Crée un classeur de DÉMO (données fictives) pour tester l'app en local.

Usage : python tools/make_demo.py [sortie.xlsx]
Les cours de démo sont simulés : après import, clique sur « Mettre à jour les cours »
pour les remplacer par les vrais cours Yahoo Finance des ETF.
"""
import sys
from pathlib import Path

from demo_data import ROOT, build_demo_workbook, synthetic_prices

out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "demo.xlsx"
print("démo :", build_demo_workbook(out, synthetic_prices()))
